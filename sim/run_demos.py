"""Runnable end-to-end demonstration runner for Phases 2, 3, and 4 with real logs & latency report."""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
from pathlib import Path

from pymodbus.logging import Log as ModbusLog

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gateway.bridge_core import JOB_COMPLETE, JOB_FAULT, GatewayBridge
from gateway.config_loader import load_design
from gateway.enip_endpoint import EnipAdapterEndpoint, EnipScannerEndpoint
from gateway.modbus_endpoint import ModbusGatewayClient, ModbusGatewayServer
from sim.endpoints import (
    SimulatedEnipPlcScanner,
    SimulatedEnipRobotAdapter,
    SimulatedModbusPlcClient,
    SimulatedModbusRobot,
)


async def _wait_job(read_fn, target: int, timeout: float = 4.0) -> tuple[list[int], dict]:
    seen = []
    end = time.monotonic() + timeout
    last = {}
    while time.monotonic() < end:
        r = read_fn()
        last = await r if asyncio.iscoroutine(r) else r
        if not seen or seen[-1] != last["job_state"]:
            seen.append(last["job_state"])
        if last["job_state"] == target and last["ack_seq"] != 0:
            return seen, last
        await asyncio.sleep(0.025)
    raise TimeoutError(f"Timeout waiting for state {target}; seen={seen}, last={last}")


async def run_all_demos() -> dict:
    design = load_design()
    cfg = design["config"]["simulation"]
    logs_dir = ROOT / "logs"
    data_dir = ROOT / "data"
    logs_dir.mkdir(exist_ok=True)
    data_dir.mkdir(exist_ok=True)

    log_file = logs_dir / "gateway_events.jsonl"
    if log_file.exists():
        log_file.unlink()

    report: dict = {"status": "SIMULATED_ON_HOST", "setups": {}}

    # --- Setup 1: Gateway as ENIP Adapter <-> Modbus TCP Robot ---
    state1 = data_dir / "demo_setup1_state.json"
    if state1.exists():
        state1.unlink()
    b1 = GatewayBridge(state1, log_file, stale_timeout_ms=cfg["stale_timeout_ms"])
    robot1 = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=cfg["modbus_tcp_port"], step_delay_s=0.06)
    rt1 = asyncio.create_task(robot1.run())
    await asyncio.sleep(0.2)
    mc1 = ModbusGatewayClient(b1, mode="tcp", host="127.0.0.1", port=cfg["modbus_tcp_port"])
    mt1 = asyncio.create_task(mc1.run())
    ea1 = EnipAdapterEndpoint(b1, ip=cfg["enip_adapter_ip"], tcp_port=cfg["enip_tcp_port"], udp_port=cfg["enip_udp_port"])
    ea1.start()
    await asyncio.sleep(0.2)
    plc1 = SimulatedEnipPlcScanner(target_ip=cfg["enip_adapter_ip"], rpi_ms=cfg["enip_rpi_ms"])
    plc1.connect()
    plc1.send_job(cmd_seq=1, job_id=101, job_op=1, speed=300, x=1250)
    seen1, st1 = await _wait_job(plc1.read_status, JOB_COMPLETE)
    plc1.send_job(cmd_seq=2, job_id=102, job_op=3, speed=150, x=500)
    seen1f, st1f = await _wait_job(plc1.read_status, JOB_FAULT)
    plc1.close()
    ea1.stop()
    mc1.stop()
    await asyncio.gather(mt1, return_exceptions=True)
    robot1.stop()
    await asyncio.gather(rt1, return_exceptions=True)
    report["setups"]["setup1_enip_adapter_modbus_tcp"] = {
        "job_101_states": seen1,
        "job_101_final": st1,
        "job_102_fault_states": seen1f,
        "job_102_final": st1f,
        "latency_ms": b1.latency_summary(),
    }

    # --- Setup 2: Gateway as ENIP Scanner <-> Modbus TCP PLC ---
    state2 = data_dir / "demo_setup2_state.json"
    if state2.exists():
        state2.unlink()
    b2 = GatewayBridge(state2, log_file, stale_timeout_ms=cfg["stale_timeout_ms"])
    enip_robot = SimulatedEnipRobotAdapter(ip=cfg["enip_adapter_ip"], tcp_port=cfg["enip_tcp_port"], udp_port=cfg["enip_udp_port"], step_delay_s=0.06)
    enip_robot.start()
    await asyncio.sleep(0.15)
    es2 = EnipScannerEndpoint(b2, target_ip=cfg["enip_adapter_ip"], rpi_ms=cfg["enip_rpi_ms"])
    es2.start()
    ms2 = ModbusGatewayServer(b2, mode="tcp", host="127.0.0.1", port=cfg["modbus_tcp_port"])
    mst2 = asyncio.create_task(ms2.run())
    await asyncio.sleep(0.25)
    plc2 = SimulatedModbusPlcClient(host="127.0.0.1", port=cfg["modbus_tcp_port"])
    await plc2.connect()
    await plc2.send_job(cmd_seq=1, job_id=201, job_op=1, speed=450, x=1800)
    seen2, st2 = await _wait_job(plc2.read_status, JOB_COMPLETE)
    plc2.close()
    ms2.stop()
    await asyncio.gather(mst2, return_exceptions=True)
    es2.stop()
    enip_robot.stop()
    report["setups"]["setup2_enip_scanner_modbus_tcp"] = {
        "job_201_states": seen2,
        "job_201_final": st2,
        "latency_ms": b2.latency_summary(),
    }

    # --- Setup 3: Modbus RTU over virtual serial port ---
    state3 = data_dir / "demo_setup3_rtu_state.json"
    if state3.exists():
        state3.unlink()
    b3 = GatewayBridge(state3, log_file, stale_timeout_ms=cfg["stale_timeout_ms"])
    rtu_robot = SimulatedModbusRobot(mode="rtu", serial_port=cfg["modbus_rtu_port"], baudrate=cfg["modbus_rtu_baud"], step_delay_s=0.05)
    rt3 = asyncio.create_task(rtu_robot.run())
    await asyncio.sleep(0.25)
    mc3 = ModbusGatewayClient(b3, mode="rtu", serial_port=cfg["modbus_rtu_port"], baudrate=cfg["modbus_rtu_baud"])
    mt3 = asyncio.create_task(mc3.run())
    ea3 = EnipAdapterEndpoint(b3, ip=cfg["enip_adapter_ip"], tcp_port=cfg["enip_tcp_port"], udp_port=cfg["enip_udp_port"])
    ea3.start()
    await asyncio.sleep(0.25)
    plc3 = SimulatedEnipPlcScanner(target_ip=cfg["enip_adapter_ip"], rpi_ms=cfg["enip_rpi_ms"])
    plc3.connect()
    plc3.send_job(cmd_seq=1, job_id=301, job_op=2, speed=200, x=950)
    seen3, st3 = await _wait_job(plc3.read_status, JOB_COMPLETE)
    plc3.close()
    ea3.stop()
    mc3.stop()
    await asyncio.gather(mt3, return_exceptions=True)
    rtu_robot.stop()
    await asyncio.gather(rt3, return_exceptions=True)
    report["setups"]["setup3_enip_adapter_modbus_rtu"] = {
        "job_301_states": seen3,
        "job_301_final": st3,
        "sample_rtu_frames_hex": mc3.rtu_frames[:6],
        "latency_ms": b3.latency_summary(),
    }

    (logs_dir / "demo_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    ModbusLog.setLevel(logging.CRITICAL)
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    asyncio.run(run_all_demos())
