"""Automated verification suite for Phases 2, 3, and 4 (EtherNet/IP, Modbus TCP, Modbus RTU, fault/recovery/restart)."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import pytest

from gateway.bridge_core import (
    FAULT_NONE,
    FAULT_ROBOT_JOB,
    FAULT_STALE_DATA,
    JOB_ACK,
    JOB_BUSY,
    JOB_COMPLETE,
    JOB_FAULT,
    STALE_MB_RTU,
    STALE_MB_TCP,
    STALE_RESTART_HOLD,
    GatewayBridge,
)
from gateway.config_loader import load_design
from gateway.enip_endpoint import EnipAdapterEndpoint, EnipScannerEndpoint
from gateway.modbus_endpoint import ModbusGatewayClient, ModbusGatewayServer
from sim.endpoints import (
    SimulatedEnipPlcScanner,
    SimulatedEnipRobotAdapter,
    SimulatedModbusPlcClient,
    SimulatedModbusRobot,
)


async def _wait_for_states(read_fn, target_states: set[int], timeout_s: float = 4.0) -> tuple[list[int], dict]:
    seen: list[int] = []
    deadline = time.monotonic() + timeout_s
    last_status = {}
    while time.monotonic() < deadline:
        res = read_fn()
        last_status = await res if asyncio.iscoroutine(res) else res
        st = last_status["job_state"]
        if not seen or seen[-1] != st:
            seen.append(st)
        if st in target_states and last_status["ack_seq"] != 0:
            return seen, last_status
        await asyncio.sleep(0.025)
    raise AssertionError(f"Timed out waiting for states {target_states}; seen={seen}, last={last_status}")


@pytest.mark.asyncio
async def test_setup1_gateway_enip_adapter_to_modbus_tcp(tmp_path: Path):
    design = load_design()
    sim_cfg = design["config"]["simulation"]
    bridge = GatewayBridge(
        state_file=tmp_path / "state.json",
        log_file=tmp_path / "events.jsonl",
        stale_timeout_ms=sim_cfg["stale_timeout_ms"],
    )

    robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=15601, step_delay_s=0.06)
    robot_task = asyncio.create_task(robot.run())
    await asyncio.sleep(0.2)

    mb_client = ModbusGatewayClient(bridge, mode="tcp", host="127.0.0.1", port=15601)
    mb_task = asyncio.create_task(mb_client.run())
    enip_adapter = EnipAdapterEndpoint(bridge, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    enip_adapter.start()
    await asyncio.sleep(0.2)

    plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=40)
    plc.connect()
    try:
        # Normal job: ACK -> BUSY -> COMPLETE
        plc.send_job(cmd_seq=1, job_id=101, job_op=1, speed=350, x=1200)
        seen, st = await _wait_for_states(plc.read_status, {JOB_COMPLETE})
        assert st["ack_seq"] == 1
        assert st["ack_job_id"] == 101
        assert st["progress_pct"] == 100
        assert st["actual_x"] == 1200
        assert st["fault_code"] == FAULT_NONE
        assert any(s in seen for s in (JOB_ACK, JOB_BUSY))

        # Fault job (job_op=3)
        plc.send_job(cmd_seq=2, job_id=102, job_op=3, speed=100, x=500)
        _, st_fault = await _wait_for_states(plc.read_status, {JOB_FAULT})
        assert st_fault["ack_seq"] == 2
        assert st_fault["ack_job_id"] == 102
        assert st_fault["fault_code"] == FAULT_ROBOT_JOB
        assert bridge.latency_summary()["count"] >= 2
    finally:
        plc.close()
        enip_adapter.stop()
        mb_client.stop()
        robot.stop()
        await asyncio.gather(mb_task, robot_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_setup2_gateway_enip_scanner_to_modbus_tcp(tmp_path: Path):
    bridge = GatewayBridge(
        state_file=tmp_path / "state.json",
        log_file=tmp_path / "events.jsonl",
        stale_timeout_ms=500,
    )

    enip_robot = SimulatedEnipRobotAdapter(ip="127.0.0.2", tcp_port=44818, udp_port=2222, step_delay_s=0.06)
    enip_robot.start()
    await asyncio.sleep(0.15)

    enip_scanner = EnipScannerEndpoint(bridge, target_ip="127.0.0.2", rpi_ms=40)
    enip_scanner.start()
    mb_server = ModbusGatewayServer(bridge, mode="tcp", host="127.0.0.1", port=15602)
    mb_srv_task = asyncio.create_task(mb_server.run())
    await asyncio.sleep(0.25)

    plc = SimulatedModbusPlcClient(host="127.0.0.1", port=15602)
    await plc.connect()
    try:
        await plc.send_job(cmd_seq=1, job_id=201, job_op=1, speed=400, x=1800)
        seen, st = await _wait_for_states(plc.read_status, {JOB_COMPLETE})
        assert st["ack_seq"] == 1
        assert st["ack_job_id"] == 201
        assert st["progress_pct"] == 100
        assert st["actual_x"] == 1800
        assert any(s in seen for s in (JOB_ACK, JOB_BUSY))
        assert enip_robot.engine.executed_jobs == [(1, 201)]
    finally:
        plc.close()
        mb_server.stop()
        enip_scanner.stop()
        enip_robot.stop()
        await asyncio.gather(mb_srv_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_phase3_modbus_rtu_virtual_serial(tmp_path: Path):
    bridge = GatewayBridge(
        state_file=tmp_path / "state.json",
        log_file=tmp_path / "events.jsonl",
        stale_timeout_ms=500,
    )
    serial_url = "socket://127.0.0.1:15603"

    rtu_robot = SimulatedModbusRobot(mode="rtu", serial_port=serial_url, baudrate=115200, step_delay_s=0.05)
    robot_task = asyncio.create_task(rtu_robot.run())
    await asyncio.sleep(0.25)

    rtu_client = ModbusGatewayClient(bridge, mode="rtu", serial_port=serial_url, baudrate=115200)
    rtu_task = asyncio.create_task(rtu_client.run())
    enip_adapter = EnipAdapterEndpoint(bridge, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    enip_adapter.start()
    await asyncio.sleep(0.25)

    plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=40)
    plc.connect()
    try:
        plc.send_job(cmd_seq=1, job_id=301, job_op=2, speed=200, x=900)
        _, st = await _wait_for_states(plc.read_status, {JOB_COMPLETE})
        assert st["ack_seq"] == 1
        assert st["ack_job_id"] == 301
        assert st["progress_pct"] == 100
        assert len(rtu_client.rtu_frames) > 0
    finally:
        plc.close()
        enip_adapter.stop()
        rtu_client.stop()
        rtu_robot.stop()
        await asyncio.gather(rtu_task, robot_task, return_exceptions=True)


@pytest.mark.asyncio
async def test_phase4_connection_loss_stale_recovery_and_no_repeat_on_restart(tmp_path: Path):
    state_file = tmp_path / "gateway_state.json"
    log_file = tmp_path / "gateway_events.jsonl"

    # Persistent robot survives gateway restart and tracks every executed job
    robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=15604, step_delay_s=0.05)
    robot_task = asyncio.create_task(robot.run())
    await asyncio.sleep(0.2)

    bridge1 = GatewayBridge(state_file=state_file, log_file=log_file, stale_timeout_ms=250)
    mb_client1 = ModbusGatewayClient(bridge1, mode="tcp", host="127.0.0.1", port=15604)
    mb_task1 = asyncio.create_task(mb_client1.run())
    enip1 = EnipAdapterEndpoint(bridge1, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    enip1.start()
    await asyncio.sleep(0.2)

    plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=40)
    plc.connect()
    try:
        # 1) Execute Job 501 (seq=1)
        plc.send_job(cmd_seq=1, job_id=501, job_op=1, speed=250, x=1000)
        _, st1 = await _wait_for_states(plc.read_status, {JOB_COMPLETE})
        assert st1["ack_seq"] == 1
        assert robot.engine.executed_jobs == [(1, 501)]

        # 2) Simulate connection loss: stop robot server while PLC stays connected
        robot.stop()
        await asyncio.gather(robot_task, return_exceptions=True)

        # Wait until Gateway flags stale/link loss
        deadline = time.monotonic() + 2.5
        fault_seen = False
        while time.monotonic() < deadline:
            st_lost = plc.read_status()
            if st_lost["fault_code"] != 0 and st_lost["stale_flags"] != 0:
                fault_seen = True
                break
            await asyncio.sleep(0.05)
        assert fault_seen, "Expected Gateway to report link loss / stale data"

        # 3) Simulate full Gateway restart while PLC STILL holds old cmd_seq=1, job_id=501!
        plc.close()
        enip1.stop()
        mb_client1.stop()
        await asyncio.gather(mb_task1, return_exceptions=True)

        # Restart robot on same port (preserve executed_jobs check by reusing engine state)
        robot2 = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=15604, step_delay_s=0.05)
        robot2.engine.last_seq = robot.engine.last_seq
        robot2.engine.executed_jobs = list(robot.engine.executed_jobs)
        robot_task2 = asyncio.create_task(robot2.run())
        await asyncio.sleep(0.2)

        # Boot new GatewayBridge instance loading persisted state_file!
        bridge2 = GatewayBridge(state_file=state_file, log_file=log_file, stale_timeout_ms=300)
        assert bridge2.last_accepted_seq == 1
        assert bridge2.restart_hold_active is True

        mb_client2 = ModbusGatewayClient(bridge2, mode="tcp", host="127.0.0.1", port=15604)
        mb_task2 = asyncio.create_task(mb_client2.run())
        enip2 = EnipAdapterEndpoint(bridge2, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
        enip2.start()
        await asyncio.sleep(0.2)

        plc2 = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=40)
        plc2.connect()
        # PLC re-sends old seq=1 held in its cyclic output table after reconnect/restart
        plc2.send_job(cmd_seq=1, job_id=501, job_op=1, speed=250, x=1000)
        await asyncio.sleep(0.35)
        st_hold = plc2.read_status()
        assert st_hold["stale_flags"] & STALE_RESTART_HOLD
        assert robot2.engine.executed_jobs == [(1, 501)], "Old job repeated after restart!"

        # 4) Send brand-new seq=2, job_id=502 -> recovers cleanly and executes once
        plc2.send_job(cmd_seq=2, job_id=502, job_op=1, speed=300, x=1400)
        _, st2 = await _wait_for_states(plc2.read_status, {JOB_COMPLETE})
        assert st2["ack_seq"] == 2
        assert st2["ack_job_id"] == 502
        assert st2["fault_code"] == FAULT_NONE
        assert robot2.engine.executed_jobs == [(1, 501), (2, 502)]
        plc2.close()
        enip2.stop()
        mb_client2.stop()
        robot2.stop()
        await asyncio.gather(mb_task2, robot_task2, return_exceptions=True)
    finally:
        plc.close()


@pytest.mark.asyncio
async def test_bidirectional_commands_and_data_both_directions(tmp_path: Path):
    """Prove commands and telemetry cross the gateway in both ENIP->Modbus and Modbus->ENIP directions."""
    # Direction 1: EtherNet/IP PLC originates job -> Gateway -> Modbus TCP Robot -> status returns to ENIP PLC
    b1 = GatewayBridge(tmp_path / "dir1_state.json", tmp_path / "dir1.jsonl", stale_timeout_ms=500)
    mb_robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=15605, step_delay_s=0.04)
    rt1 = asyncio.create_task(mb_robot.run())
    await asyncio.sleep(0.2)
    mb_cli = ModbusGatewayClient(b1, mode="tcp", host="127.0.0.1", port=15605)
    mt1 = asyncio.create_task(mb_cli.run())
    enip_adp = EnipAdapterEndpoint(b1, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    enip_adp.start()
    await asyncio.sleep(0.2)

    enip_plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=40)
    enip_plc.connect()
    try:
        enip_plc.send_job(cmd_seq=1, job_id=701, job_op=1, speed=333, x=1440, y=220, z=110)
        _, st1 = await _wait_for_states(enip_plc.read_status, {JOB_COMPLETE})
        assert st1["ack_job_id"] == 701
        assert st1["actual_x"] == 1440
        assert mb_robot.engine.executed_jobs == [(1, 701)]
        assert b1.get_forwarded_command_words()[3] == 333  # param_speed crossed ENIP -> Modbus
    finally:
        enip_plc.close()
        enip_adp.stop()
        mb_cli.stop()
        mb_robot.stop()
        await asyncio.gather(mt1, rt1, return_exceptions=True)

    # Direction 2: Modbus TCP PLC originates job -> Gateway -> EtherNet/IP Robot -> status returns to Modbus PLC
    b2 = GatewayBridge(tmp_path / "dir2_state.json", tmp_path / "dir2.jsonl", stale_timeout_ms=500)
    enip_robot = SimulatedEnipRobotAdapter(ip="127.0.0.2", tcp_port=44818, udp_port=2222, step_delay_s=0.04)
    enip_robot.start()
    await asyncio.sleep(0.15)
    enip_scn = EnipScannerEndpoint(b2, target_ip="127.0.0.2", rpi_ms=40)
    enip_scn.start()
    mb_srv = ModbusGatewayServer(b2, mode="tcp", host="127.0.0.1", port=15606)
    mst2 = asyncio.create_task(mb_srv.run())
    await asyncio.sleep(0.25)

    mb_plc = SimulatedModbusPlcClient(host="127.0.0.1", port=15606)
    await mb_plc.connect()
    try:
        await mb_plc.send_job(cmd_seq=1, job_id=802, job_op=1, speed=444, x=1990, y=330, z=150)
        _, st2 = await _wait_for_states(mb_plc.read_status, {JOB_COMPLETE})
        assert st2["ack_job_id"] == 802
        assert st2["actual_x"] == 1990
        assert enip_robot.engine.executed_jobs == [(1, 802)]
        assert b2.get_forwarded_command_words()[3] == 444  # param_speed crossed Modbus -> ENIP
    finally:
        mb_plc.close()
        mb_srv.stop()
        enip_scn.stop()
        enip_robot.stop()
        await asyncio.gather(mst2, return_exceptions=True)


def test_evaluate_stale_sets_rtu_bit_in_rtu_mode(tmp_path: Path):
    """Ensure evaluate_stale() sets STALE_MB_RTU (not STALE_MB_TCP) when active Modbus bus is RTU."""
    bridge = GatewayBridge(
        state_file=tmp_path / "rtu_state.json",
        log_file=tmp_path / "rtu_events.jsonl",
        stale_timeout_ms=60,
    )
    bridge.mark_modbus_rx(True, bus="modbus_rtu")
    time.sleep(0.1)
    flags = bridge.evaluate_stale()
    assert flags & STALE_MB_RTU
    assert not (flags & STALE_MB_TCP)
    assert bridge.fault_code == FAULT_STALE_DATA


@pytest.mark.asyncio
async def test_live_recover_link_clears_fault_and_does_not_repeat_old_job(tmp_path: Path, monkeypatch):
    """Verify LiveGatewayRuntime.recover_link restores peer without rebooting GatewayBridge,
    clears LED5/fault, never replays old job, and executes a subsequent new job."""
    from gateway.live_server import LiveGatewayRuntime

    rt = LiveGatewayRuntime()
    rt.state_file = tmp_path / "live_state.json"
    rt.log_file = tmp_path / "live_events.jsonl"
    rt.cfg = dict(rt.cfg, modbus_tcp_port=15607, stale_timeout_ms=250)

    await rt.start_mode("setup1", reset_state=True)
    orig_bridge = rt.bridge
    try:
        # 1) Send job 101 (seq=1) and wait for COMPLETE
        await rt.handle_action({"action": "send_job", "job_id": 101, "job_op": 1, "speed": 300, "x": 1200})
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and rt.bridge.get_status_words()[2] != JOB_COMPLETE:
            await asyncio.sleep(0.03)
        assert rt.bridge.get_status_words()[2] == JOB_COMPLETE
        assert rt._robot.engine.executed_jobs == [(1, 101)]

        # 2) Drop link -> LED5 FAULT turns on
        await rt.handle_action({"action": "drop_link"})
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline and not rt.snapshot()["leds"]["LED5"]:
            await asyncio.sleep(0.04)
        assert rt.snapshot()["leds"]["LED5"] is True

        # 3) Recover link WITHOUT rebooting GatewayBridge -> FAULT clears & old job never replays on fresh robot
        await rt.handle_action({"action": "recover_link"})
        assert rt.bridge is orig_bridge
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline:
            snap = rt.snapshot()
            if not snap["leds"]["LED5"] and snap["leds"]["LED3"]:
                break
            await asyncio.sleep(0.04)
        snap_rec = rt.snapshot()
        assert snap_rec["leds"]["LED5"] is False
        assert snap_rec["registers"][12] == FAULT_NONE
        assert snap_rec["registers"][13] == 0
        assert rt._robot.engine.executed_jobs == []  # Fresh robot must NOT receive old seq=1!

        # 4) Send new job 102 (seq=2) -> completes cleanly
        await rt.handle_action({"action": "send_job", "job_id": 102, "job_op": 1, "speed": 350, "x": 1500})
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and rt.bridge.get_status_words()[0] != 2:
            await asyncio.sleep(0.03)
        while time.monotonic() < deadline and rt.bridge.get_status_words()[2] != JOB_COMPLETE:
            await asyncio.sleep(0.03)
        assert rt.bridge.get_status_words()[1] == 102
        assert rt.bridge.get_status_words()[2] == JOB_COMPLETE
        assert rt._robot.engine.executed_jobs == [(2, 102)]
    finally:
        await rt.stop_active()

