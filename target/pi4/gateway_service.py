"""Production Raspberry Pi 4 Target Gateway Service (reads design.json['config']['target_pi4'])."""
from __future__ import annotations

import argparse
import asyncio
import signal
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gateway.bridge_core import GatewayBridge
from gateway.config_loader import load_design
from gateway.enip_endpoint import EnipAdapterEndpoint, EnipScannerEndpoint
from gateway.modbus_endpoint import ModbusGatewayClient, ModbusGatewayServer


async def run_target(mode: str, rtu_port_override: str | None = None) -> None:
    design = load_design(ROOT / "design.json")
    tcfg = design["config"]["target_pi4"]
    sim_cfg = design["config"]["simulation"]

    state_file = Path(tcfg["state_file"])
    log_file = Path("/var/log/terafac-gateway/gateway_events.jsonl")
    bridge = GatewayBridge(
        state_file=state_file,
        log_file=log_file,
        stale_timeout_ms=sim_cfg["stale_timeout_ms"],
    )

    stop_evt = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (getattr(signal, "SIGINT", None), getattr(signal, "SIGTERM", None)):
        if sig is not None:
            try:
                loop.add_signal_handler(sig, stop_evt.set)
            except NotImplementedError:
                pass

    enip_ep = None
    mb_ep = None
    mb_task = None

    try:
        if mode == "enip_adapter_modbus_tcp":
            mb_ep = ModbusGatewayClient(
                bridge, mode="tcp", host=tcfg["modbus_tcp_target_host"], port=tcfg["modbus_tcp_port"]
            )
            mb_task = asyncio.create_task(mb_ep.run())
            enip_ep = EnipAdapterEndpoint(
                bridge, ip="0.0.0.0", tcp_port=tcfg["enip_tcp_port"], udp_port=tcfg["enip_udp_port"]
            )
            enip_ep.start()
        elif mode == "enip_scanner_modbus_tcp":
            enip_ep = EnipScannerEndpoint(
                bridge, target_ip=tcfg["enip_scanner_target_ip"], rpi_ms=sim_cfg["enip_rpi_ms"]
            )
            enip_ep.start()
            mb_ep = ModbusGatewayServer(bridge, mode="tcp", host="0.0.0.0", port=tcfg["modbus_tcp_port"])
            mb_task = asyncio.create_task(mb_ep.run())
        elif mode == "enip_adapter_modbus_rtu":
            serial_dev = rtu_port_override or tcfg["modbus_rtu_port"]
            mb_ep = ModbusGatewayClient(
                bridge, mode="rtu", serial_port=serial_dev, baudrate=tcfg["modbus_rtu_baud"]
            )
            mb_task = asyncio.create_task(mb_ep.run())
            enip_ep = EnipAdapterEndpoint(
                bridge, ip="0.0.0.0", tcp_port=tcfg["enip_tcp_port"], udp_port=tcfg["enip_udp_port"]
            )
            enip_ep.start()
        else:
            raise ValueError(f"Unsupported mode: {mode}")

        bridge.emit("target_service_started", {"mode": mode, "rtu_port": tcfg["modbus_rtu_port"]})
        await stop_evt.wait()
    finally:
        if enip_ep is not None:
            enip_ep.stop()
        if mb_ep is not None:
            mb_ep.stop()
        if mb_task is not None:
            await asyncio.gather(mb_task, return_exceptions=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Terafac Pi 4 Robotics Gateway Service")
    parser.add_argument(
        "--mode",
        default="enip_adapter_modbus_rtu",
        choices=["enip_adapter_modbus_tcp", "enip_scanner_modbus_tcp", "enip_adapter_modbus_rtu"],
    )
    parser.add_argument("--rtu-port", default=None, help="Override serial device (e.g. /dev/ttySC0)")
    args = parser.parse_args()
    asyncio.run(run_target(args.mode, args.rtu_port))


if __name__ == "__main__":
    main()
