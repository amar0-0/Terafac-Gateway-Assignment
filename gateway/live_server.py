"""Live interactive Gateway + HTTP/WebSocket telemetry server for the Phase 5 Three.js 3D app."""
from __future__ import annotations

import asyncio
import functools
import http.server
import json
import socketserver
import sys
import threading
import time
from pathlib import Path
from typing import Any

import websockets

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gateway.bridge_core import GatewayBridge
from gateway.config_loader import load_design
from gateway.enip_endpoint import EnipAdapterEndpoint, EnipScannerEndpoint
from gateway.modbus_endpoint import ModbusGatewayClient, ModbusGatewayServer
from sim.endpoints import (
    SimulatedEnipPlcScanner,
    SimulatedEnipRobotAdapter,
    SimulatedModbusPlcClient,
    SimulatedModbusRobot,
)


class LiveGatewayRuntime:
    """Manages one active simulated setup + live WebSocket broadcasting."""

    def __init__(self) -> None:
        self.design = load_design()
        self.cfg = self.design["config"]["simulation"]
        self.clients: set[Any] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

        self.mode: str = "setup1"
        self.cmd_seq: int = 0
        self.last_job_params: dict[str, int] = {"job_id": 101, "job_op": 1, "speed": 300, "x": 1200, "y": 400, "z": 200}
        self.state_file = ROOT / "data" / "live_gateway_state.json"
        self.log_file = ROOT / "logs" / "live_gateway_events.jsonl"
        self.bridge: GatewayBridge | None = None

        self._tasks: list[asyncio.Task] = []
        self._robot_task: asyncio.Task | None = None
        self._stops: list[Any] = []
        self._plc = None
        self._robot = None
        self._enip_ep = None
        self._mb_ep = None
        self._last_activity: dict[str, float] = {"enip": 0.0, "mb_tcp": 0.0, "mb_rtu": 0.0}
        self._link_dropped: bool = False

    def _on_bridge_event(self, rec: dict[str, Any]) -> None:
        ev = rec.get("event", "")
        now = time.monotonic()
        if "enip" in str(rec.get("source", "")) or ev.startswith("enip") or ev == "cmd_forwarded":
            self._last_activity["enip"] = now
        if rec.get("source") == "modbus_tcp" or self.mode in ("setup1", "setup2"):
            self._last_activity["mb_tcp"] = now
        if rec.get("source") == "modbus_rtu" or self.mode == "setup3":
            self._last_activity["mb_rtu"] = now

        if self.loop is not None and self.clients:
            msg = json.dumps({"type": "gateway_event", "event": rec})
            asyncio.run_coroutine_threadsafe(self._broadcast(msg), self.loop)

    async def _broadcast(self, message: str) -> None:
        if not self.clients:
            return
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def start_mode(self, mode: str, reset_state: bool = True) -> None:
        await self.stop_active()
        self.mode = mode
        self._link_dropped = False
        if reset_state and self.state_file.exists():
            self.state_file.unlink()
            self.cmd_seq = 0

        self.bridge = GatewayBridge(
            state_file=self.state_file,
            log_file=self.log_file,
            stale_timeout_ms=self.cfg["stale_timeout_ms"],
            event_sink=self._on_bridge_event,
        )

        if mode == "setup1":
            self._robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=self.cfg["modbus_tcp_port"], step_delay_s=0.18)
            self._robot_task = asyncio.create_task(self._robot.run())
            await asyncio.sleep(0.2)
            self._mb_ep = ModbusGatewayClient(self.bridge, mode="tcp", host="127.0.0.1", port=self.cfg["modbus_tcp_port"])
            self._tasks.append(asyncio.create_task(self._mb_ep.run()))
            self._enip_ep = EnipAdapterEndpoint(
                self.bridge, ip=self.cfg["enip_adapter_ip"], tcp_port=self.cfg["enip_tcp_port"], udp_port=self.cfg["enip_udp_port"]
            )
            self._enip_ep.start()
            await asyncio.sleep(0.2)
            self._plc = SimulatedEnipPlcScanner(target_ip=self.cfg["enip_adapter_ip"], rpi_ms=self.cfg["enip_rpi_ms"])
            self._plc.connect()

        elif mode == "setup2":
            self._robot = SimulatedEnipRobotAdapter(
                ip=self.cfg["enip_adapter_ip"], tcp_port=self.cfg["enip_tcp_port"], udp_port=self.cfg["enip_udp_port"], step_delay_s=0.18
            )
            self._robot.start()
            await asyncio.sleep(0.15)
            self._enip_ep = EnipScannerEndpoint(self.bridge, target_ip=self.cfg["enip_adapter_ip"], rpi_ms=self.cfg["enip_rpi_ms"])
            self._enip_ep.start()
            self._mb_ep = ModbusGatewayServer(self.bridge, mode="tcp", host="127.0.0.1", port=self.cfg["modbus_tcp_port"])
            self._tasks.append(asyncio.create_task(self._mb_ep.run()))
            await asyncio.sleep(0.25)
            self._plc = SimulatedModbusPlcClient(host="127.0.0.1", port=self.cfg["modbus_tcp_port"])
            await self._plc.connect()

        elif mode == "setup3":
            self._robot = SimulatedModbusRobot(
                mode="rtu", serial_port=self.cfg["modbus_rtu_port"], baudrate=self.cfg["modbus_rtu_baud"], step_delay_s=0.18
            )
            self._robot_task = asyncio.create_task(self._robot.run())
            await asyncio.sleep(0.2)
            self._mb_ep = ModbusGatewayClient(
                self.bridge, mode="rtu", serial_port=self.cfg["modbus_rtu_port"], baudrate=self.cfg["modbus_rtu_baud"]
            )
            self._tasks.append(asyncio.create_task(self._mb_ep.run()))
            self._enip_ep = EnipAdapterEndpoint(
                self.bridge, ip=self.cfg["enip_adapter_ip"], tcp_port=self.cfg["enip_tcp_port"], udp_port=self.cfg["enip_udp_port"]
            )
            self._enip_ep.start()
            await asyncio.sleep(0.2)
            self._plc = SimulatedEnipPlcScanner(target_ip=self.cfg["enip_adapter_ip"], rpi_ms=self.cfg["enip_rpi_ms"])
            self._plc.connect()

        if self.cmd_seq > 0 and self._plc is not None:
            # Re-apply old command on PLC buffer to prove restart non-replay!
            p = self.last_job_params
            if isinstance(self._plc, SimulatedModbusPlcClient):
                await self._plc.send_job(self.cmd_seq, p["job_id"], p["job_op"], p["speed"], p["x"], p["y"], p["z"])
            else:
                self._plc.send_job(self.cmd_seq, p["job_id"], p["job_op"], p["speed"], p["x"], p["y"], p["z"])

        self.bridge.emit("mode_started", {"mode": mode, "reset_state": reset_state})

    async def stop_active(self) -> None:
        if self._plc is not None:
            try:
                self._plc.close()
            except Exception:
                pass
            self._plc = None
        if self._enip_ep is not None:
            try:
                self._enip_ep.stop()
            except Exception:
                pass
            self._enip_ep = None
        if self._mb_ep is not None:
            try:
                self._mb_ep.stop()
            except Exception:
                pass
            self._mb_ep = None
        if self._robot is not None:
            try:
                self._robot.stop()
            except Exception:
                pass
            self._robot = None
        if self._robot_task is not None:
            await asyncio.gather(self._robot_task, return_exceptions=True)
            self._robot_task = None
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
            self._tasks.clear()

    async def recover_link(self) -> None:
        """Restore only the simulated downstream peer without rebooting GatewayBridge."""
        if not self._link_dropped:
            return
        if self._robot_task is not None:
            await asyncio.gather(self._robot_task, return_exceptions=True)
            self._robot_task = None
        if self.mode == "setup1":
            self._robot = SimulatedModbusRobot(mode="tcp", host="127.0.0.1", port=self.cfg["modbus_tcp_port"], step_delay_s=0.18)
            self._robot_task = asyncio.create_task(self._robot.run())
        elif self.mode == "setup2":
            self._robot = SimulatedEnipRobotAdapter(
                ip=self.cfg["enip_adapter_ip"], tcp_port=self.cfg["enip_tcp_port"], udp_port=self.cfg["enip_udp_port"], step_delay_s=0.18
            )
            self._robot.start()
        elif self.mode == "setup3":
            self._robot = SimulatedModbusRobot(
                mode="rtu", serial_port=self.cfg["modbus_rtu_port"], baudrate=self.cfg["modbus_rtu_baud"], step_delay_s=0.18
            )
            self._robot_task = asyncio.create_task(self._robot.run())
        await asyncio.sleep(0.35)
        self._link_dropped = False
        if self.bridge:
            self.bridge.emit("user_recovered_link", {"mode": self.mode})

    async def handle_action(self, msg: dict[str, Any]) -> None:
        action = msg.get("action")
        if action == "switch_setup":
            await self.start_mode(msg.get("mode", "setup1"), reset_state=True)
        elif action == "send_job":
            self.cmd_seq += 1
            self.last_job_params = {
                "job_id": int(msg.get("job_id", 100 + self.cmd_seq)),
                "job_op": int(msg.get("job_op", 1)),
                "speed": int(msg.get("speed", 300)),
                "x": int(msg.get("x", 1200)),
                "y": int(msg.get("y", 400)),
                "z": int(msg.get("z", 200)),
            }
            p = self.last_job_params
            if isinstance(self._plc, SimulatedModbusPlcClient):
                await self._plc.send_job(self.cmd_seq, p["job_id"], p["job_op"], p["speed"], p["x"], p["y"], p["z"])
            elif self._plc is not None:
                self._plc.send_job(self.cmd_seq, p["job_id"], p["job_op"], p["speed"], p["x"], p["y"], p["z"])
        elif action == "drop_link":
            if self._robot is not None and not self._link_dropped:
                self._link_dropped = True
                self._robot.stop()
                if self._robot_task is not None:
                    await asyncio.gather(self._robot_task, return_exceptions=True)
                    self._robot_task = None
                if self.bridge:
                    self.bridge.emit("user_dropped_link", {"mode": self.mode})
        elif action == "recover_link":
            await self.recover_link()
        elif action == "restart_gateway":
            await self.start_mode(self.mode, reset_state=False)

    def snapshot(self) -> dict[str, Any]:
        now = time.monotonic()
        b = self.bridge
        regs = b.get_full_register_image() if b else [0] * 16
        stale = regs[13]
        fault_active = (regs[12] != 0) or (stale != 0)
        enip_ok = bool(b and b.enip_connected and not (stale & 0x01))
        mb_ok = bool(b and b.modbus_connected and not (stale & 0x06))
        return {
            "type": "snapshot",
            "mode": self.mode,
            "cmd_seq": self.cmd_seq,
            "link_dropped": self._link_dropped,
            "registers": regs,
            "led_source": "software_simulated_telemetry",
            "leds": {
                "LED1": b is not None,
                "LED2": enip_ok,
                "LED3": mb_ok and self.mode in ("setup1", "setup2"),
                "LED4": mb_ok and self.mode == "setup3",
                "LED5": fault_active,
            },
            "pulse": {
                "enip": enip_ok and (now - self._last_activity["enip"]) < 0.35,
                "mb_tcp": mb_ok and (now - self._last_activity["mb_tcp"]) < 0.35 and self.mode in ("setup1", "setup2"),
                "mb_rtu": mb_ok and (now - self._last_activity["mb_rtu"]) < 0.35 and self.mode == "setup3",
            },
            "latency": b.latency_summary() if b else {"count": 0, "min_ms": 0, "avg_ms": 0, "max_ms": 0},
        }


def start_http_server(port: int) -> None:
    class RootRouter(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path: str) -> str:
            clean = path.split("?", 1)[0].split("#", 1)[0]
            if clean == "/design.json":
                return str(ROOT / "design.json")
            rel = clean.lstrip("/") or "index.html"
            return str(ROOT / "web" / rel)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    class ReusableTCP(socketserver.TCPServer):
        allow_reuse_address = True

    with ReusableTCP(("127.0.0.1", port), RootRouter) as httpd:
        httpd.serve_forever()


async def main() -> None:
    rt = LiveGatewayRuntime()
    rt.loop = asyncio.get_running_loop()
    http_port = rt.cfg["http_port"]
    ws_port = rt.cfg["websocket_port"]

    http_thread = threading.Thread(target=functools.partial(start_http_server, http_port), daemon=True)
    http_thread.start()

    await rt.start_mode("setup1", reset_state=True)

    async def ws_handler(ws) -> None:
        rt.clients.add(ws)
        await ws.send(json.dumps(rt.snapshot()))
        try:
            async for raw in ws:
                msg = json.loads(raw)
                await rt.handle_action(msg)
                await ws.send(json.dumps(rt.snapshot()))
        except Exception:
            pass
        finally:
            rt.clients.discard(ws)

    async def telemetry_loop() -> None:
        while True:
            if rt.clients:
                await rt._broadcast(json.dumps(rt.snapshot()))
            await asyncio.sleep(0.1)

    async with websockets.serve(ws_handler, "127.0.0.1", ws_port):
        print(f"Live 3D App URL: http://127.0.0.1:{http_port}")
        print(f"Live WebSocket : ws://127.0.0.1:{ws_port}")
        await telemetry_loop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
