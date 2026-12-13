"""Measure gateway round-trip delay over 100+ jobs per setup (min, avg, p95, max) + error/retry/timeout counts."""
from __future__ import annotations

import asyncio
import json
import logging
import math
import sys
import tempfile
import time
from pathlib import Path

from pymodbus.logging import Log as ModbusLog

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gateway.bridge_core import JOB_COMPLETE, GatewayBridge
from gateway.enip_endpoint import EnipAdapterEndpoint, EnipScannerEndpoint
from gateway.modbus_endpoint import ModbusGatewayClient, ModbusGatewayServer
from sim.endpoints import (
    SimulatedEnipPlcScanner,
    SimulatedEnipRobotAdapter,
    SimulatedModbusPlcClient,
    SimulatedModbusRobot,
)

NUM_JOBS = 105


def summarize(samples: list[float], failures: int, timeouts: int, io_errors: int) -> dict:
    ordered = sorted(samples)
    n = len(ordered)
    p95_idx = min(n - 1, math.ceil(0.95 * n) - 1) if n else 0
    return {
        "count": n,
        "failures": failures,
        "timeouts": timeouts,
        "io_errors": io_errors,
        "min_ms": round(ordered[0], 3) if n else 0.0,
        "avg_ms": round(sum(ordered) / n, 3) if n else 0.0,
        "p95_ms": round(ordered[p95_idx], 3) if n else 0.0,
        "max_ms": round(ordered[-1], 3) if n else 0.0,
    }


async def wait_ack_or_done(read_fn, seq: int, timeout: float = 3.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        r = read_fn()
        st = await r if asyncio.iscoroutine(r) else r
        if st["ack_seq"] == seq and st["job_state"] == JOB_COMPLETE:
            return True
        await asyncio.sleep(0.005)
    return False


async def wait_tcp_ready(host: str, port: int, timeout: float = 3.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            _r, w = await asyncio.open_connection(host, port)
            w.close()
            await w.wait_closed()
            return
        except OSError:
            await asyncio.sleep(0.05)
    raise TimeoutError(f"Server {host}:{port} did not open in time")


async def bench_setup1(tmp: Path) -> dict:
    io_errors = 0
    timeouts = 0
    failures = 0

    def sink(ev):
        nonlocal io_errors
        if ev.get("event") in ("modbus_io_error", "link_loss", "enip_connect_error"):
            io_errors += 1

    b = GatewayBridge(tmp / "s1.json", tmp / "s1.jsonl", stale_timeout_ms=1000, event_sink=sink)
    robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=15701, step_delay_s=0.002)
    rt = asyncio.create_task(robot.run())
    await asyncio.sleep(0.35)

    mc = ModbusGatewayClient(b, mode="tcp", host="127.0.0.1", port=15701, poll_interval_s=0.005)
    mt = asyncio.create_task(mc.run())
    ea = EnipAdapterEndpoint(b, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    ea.start()
    await asyncio.sleep(0.25)

    plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=25)
    plc.connect()
    print("Setup 1 starting 105 jobs...", flush=True)
    try:
        for seq in range(1, NUM_JOBS + 1):
            plc.send_job(cmd_seq=seq, job_id=1000 + seq, job_op=1, speed=300, x=1000 + seq)
            if not await wait_ack_or_done(plc.read_status, seq):
                timeouts += 1
                failures += 1
        print("Setup 1 jobs done, tearing down...", flush=True)
        return summarize(b.latencies_ms, failures, timeouts, io_errors)
    finally:
        # Clean teardown order: stop PLC & client BEFORE stopping robot server
        plc.close()
        ea.stop()
        mc.stop()
        await asyncio.gather(mt, return_exceptions=True)
        robot.stop()
        await asyncio.gather(rt, return_exceptions=True)


async def bench_setup2(tmp: Path) -> dict:
    io_errors = 0
    timeouts = 0
    failures = 0

    def sink(ev):
        nonlocal io_errors
        if ev.get("event") in ("modbus_io_error", "link_loss", "enip_connect_error"):
            io_errors += 1

    b = GatewayBridge(tmp / "s2.json", tmp / "s2.jsonl", stale_timeout_ms=1000, event_sink=sink)
    robot = SimulatedEnipRobotAdapter(ip="127.0.0.2", tcp_port=44818, udp_port=2222, step_delay_s=0.002)
    robot.start()  # socket bound synchronously inside start()
    await asyncio.sleep(0.1)

    es = EnipScannerEndpoint(b, target_ip="127.0.0.2", rpi_ms=25)
    es.start()
    ms = ModbusGatewayServer(b, mode="tcp", host="127.0.0.1", port=15702)
    mst = asyncio.create_task(ms.run())
    await asyncio.sleep(0.25)

    plc = SimulatedModbusPlcClient(host="127.0.0.1", port=15702)
    await plc.connect()
    print("Setup 2 starting 105 jobs...", flush=True)
    try:
        for seq in range(1, NUM_JOBS + 1):
            await plc.send_job(cmd_seq=seq, job_id=2000 + seq, job_op=1, speed=300, x=2000 + seq)
            if not await wait_ack_or_done(plc.read_status, seq):
                timeouts += 1
                failures += 1
        print("Setup 2 jobs done, tearing down...", flush=True)
        return summarize(b.latencies_ms, failures, timeouts, io_errors)
    finally:
        plc.close()
        ms.stop()
        await asyncio.gather(mst, return_exceptions=True)
        es.stop()
        robot.stop()


async def bench_setup3_rtu(tmp: Path) -> dict:
    io_errors = 0
    timeouts = 0
    failures = 0

    def sink(ev):
        nonlocal io_errors
        if ev.get("event") in ("modbus_io_error", "link_loss", "enip_connect_error"):
            io_errors += 1

    b = GatewayBridge(tmp / "s3.json", tmp / "s3.jsonl", stale_timeout_ms=1000, event_sink=sink)
    serial_url = "socket://127.0.0.1:15703"
    robot = SimulatedModbusRobot(mode="rtu", serial_port=serial_url, baudrate=115200, step_delay_s=0.002)
    rt = asyncio.create_task(robot.run())
    await asyncio.sleep(0.35)

    mc = ModbusGatewayClient(b, mode="rtu", serial_port=serial_url, baudrate=115200, poll_interval_s=0.005)
    mt = asyncio.create_task(mc.run())
    ea = EnipAdapterEndpoint(b, ip="127.0.0.2", tcp_port=44818, udp_port=2222)
    ea.start()
    await asyncio.sleep(0.25)

    plc = SimulatedEnipPlcScanner(target_ip="127.0.0.2", rpi_ms=25)
    plc.connect()
    print("Setup 3 RTU starting 105 jobs...", flush=True)
    try:
        for seq in range(1, NUM_JOBS + 1):
            plc.send_job(cmd_seq=seq, job_id=3000 + seq, job_op=1, speed=300, x=3000 + seq)
            if not await wait_ack_or_done(plc.read_status, seq):
                timeouts += 1
                failures += 1
        print("Setup 3 RTU jobs done, tearing down...", flush=True)
        return summarize(b.latencies_ms, failures, timeouts, io_errors)
    finally:
        plc.close()
        ea.stop()
        mc.stop()
        await asyncio.gather(mt, return_exceptions=True)
        robot.stop()
        await asyncio.gather(rt, return_exceptions=True)


async def main() -> None:
    ModbusLog.setLevel(logging.CRITICAL)
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        res = {
            "jobs_per_setup": NUM_JOBS,
            "status": "SIMULATED_ON_HOST",
            "setup1_enip_adapter_modbus_tcp": await bench_setup1(tmp),
            "setup2_enip_scanner_modbus_tcp": await bench_setup2(tmp),
            "setup3_enip_adapter_modbus_rtu": await bench_setup3_rtu(tmp),
        }
    out = ROOT / "logs" / "latency_benchmark.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
