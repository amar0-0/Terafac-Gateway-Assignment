"""Simulated robot peripherals and PLC controllers for EtherNet/IP, Modbus TCP, and Modbus RTU."""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Literal

import ethernetip
from ethernetip.adapter import EtherNetIPAdapter, IO_TYPE_CONSUME, IO_TYPE_PRODUCE
from ethernetip.cip_objects import IdentityObject
from pymodbus import FramerType
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.server import ModbusSerialServer, ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

from gateway.bridge_core import (
    FAULT_NONE,
    FAULT_ROBOT_JOB,
    JOB_ACK,
    JOB_BUSY,
    JOB_COMPLETE,
    JOB_FAULT,
    JOB_IDLE,
    bytes_to_words,
    words_to_bytes,
)
from gateway.enip_endpoint import bits_to_bytes, bytes_to_bits


class _RobotJobEngine:
    """Shared deterministic job lifecycle: IDLE -> ACK -> BUSY -> COMPLETE / FAULT."""

    def __init__(self, step_delay_s: float = 0.04) -> None:
        self.step_delay_s = step_delay_s
        self.last_seq: int = 0
        self.executed_jobs: list[tuple[int, int]] = []  # (cmd_seq, job_id)
        self.status_words: list[int] = [0] * 8
        self._active_seq: int = 0
        self._active_job: int = 0
        self._active_op: int = 0
        self._target_x: int = 0
        self._phase: int = 0
        self._last_step_mono: float = 0.0
        self._hb: int = 0

    def step(self, cmd_words: list[int]) -> list[int]:
        now = time.monotonic()
        self._hb = (self._hb + 1) & 0xFFFF
        cmd_seq, job_id, job_op, _speed, target_x = cmd_words[0], cmd_words[1], cmd_words[2], cmd_words[3], cmd_words[4]

        if cmd_seq != 0 and cmd_seq != self.last_seq:
            self.last_seq = cmd_seq
            self.executed_jobs.append((cmd_seq, job_id))
            self._active_seq = cmd_seq
            self._active_job = job_id
            self._active_op = job_op
            self._target_x = target_x
            self._phase = 1
            self._last_step_mono = now
            self.status_words = [cmd_seq, job_id, JOB_ACK, 0, FAULT_NONE, 0, self.status_words[6], self._hb]
            return list(self.status_words)

        if self._phase == 1 and (now - self._last_step_mono) >= self.step_delay_s:
            self._phase = 2
            self._last_step_mono = now
            self.status_words = [
                self._active_seq,
                self._active_job,
                JOB_BUSY,
                50,
                FAULT_NONE,
                0,
                self._target_x // 2,
                self._hb,
            ]
        elif self._phase == 2 and (now - self._last_step_mono) >= self.step_delay_s:
            self._phase = 3
            if self._active_op == 3:
                self.status_words = [
                    self._active_seq,
                    self._active_job,
                    JOB_FAULT,
                    50,
                    FAULT_ROBOT_JOB,
                    0,
                    self._target_x // 2,
                    self._hb,
                ]
            else:
                self.status_words = [
                    self._active_seq,
                    self._active_job,
                    JOB_COMPLETE,
                    100,
                    FAULT_NONE,
                    0,
                    self._target_x,
                    self._hb,
                ]
        else:
            self.status_words[7] = self._hb

        return list(self.status_words)


class SimulatedModbusRobot:
    """Modbus TCP or Modbus RTU Robot/Peripheral Server."""

    def __init__(
        self,
        mode: Literal["tcp", "rtu"] = "tcp",
        host: str = "127.0.0.1",
        port: int = 5502,
        serial_port: str = "socket://127.0.0.1:15502",
        baudrate: int = 115200,
        unit_id: int = 1,
        step_delay_s: float = 0.04,
    ) -> None:
        self.mode = mode
        self.host = host
        self.port = port
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.unit_id = unit_id
        self.engine = _RobotJobEngine(step_delay_s=step_delay_s)
        self._sim_device = SimDevice(
            id=unit_id, simdata=[SimData(0, datatype=DataType.REGISTERS, values=[0] * 16)]
        )
        self._server = None
        self._stop = False
        self.rtu_frames: list[tuple[str, str]] = []

    def _trace_rtu(self, sending: bool, data: bytes) -> bytes:
        self.rtu_frames.append(("TX" if sending else "RX", data.hex()))
        if len(self.rtu_frames) > 200:
            self.rtu_frames.pop(0)
        return data

    async def run(self) -> None:
        if self.mode == "tcp":
            self._server = ModbusTcpServer(self._sim_device, address=(self.host, self.port))
        else:
            self._server = ModbusSerialServer(
                self._sim_device,
                port=self.serial_port,
                framer=FramerType.RTU,
                baudrate=self.baudrate,
                trace_packet=self._trace_rtu,
            )

        srv_task = asyncio.create_task(self._server.serve_forever())
        try:
            while not self._stop:
                cmd_words = list(await self._server.context.async_getValues(self.unit_id, 3, 0, 8))
                status_words = self.engine.step(cmd_words)
                await self._server.context.async_setValues(self.unit_id, 16, 8, status_words)
                await asyncio.sleep(0.015)
        finally:
            await self._server.shutdown()
            srv_task.cancel()

    def stop(self) -> None:
        self._stop = True


class SimulatedEnipRobotAdapter:
    """EtherNet/IP Adapter simulating an industrial robot controller (used when Gateway is Scanner)."""

    def __init__(
        self,
        ip: str = "127.0.0.2",
        tcp_port: int = 44818,
        udp_port: int = 2222,
        step_delay_s: float = 0.04,
    ) -> None:
        self.engine = _RobotJobEngine(step_delay_s=step_delay_s)
        identity = IdentityObject(
            vendor_id=0x1400,
            device_type=0x000C,
            product_code=0x0099,
            product_name="SIM-ROBOT-ENIP",
        )
        self.adapter = EtherNetIPAdapter(ip=ip, identity=identity, tcp_port=tcp_port, udp_port=udp_port)
        self._latest_cmd = [0] * 8
        self._lock = threading.Lock()
        self.consume_asm = self.adapter.registerAssembly(150, 16, IO_TYPE_CONSUME, on_update=self._on_cmd)
        self.produce_asm = self.adapter.registerAssembly(100, 16, IO_TYPE_PRODUCE)
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

    def _on_cmd(self, data: bytes) -> None:
        with self._lock:
            self._latest_cmd = bytes_to_words(data)

    def _loop(self) -> None:
        while not self._stop_evt.is_set():
            with self._lock:
                cmd = list(self._latest_cmd)
            status_words = self.engine.step(cmd)
            self.produce_asm.data[:16] = words_to_bytes(status_words)
            time.sleep(0.015)

    def start(self) -> None:
        self.adapter.start()
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        self.adapter.stop()


class SimulatedEnipPlcScanner:
    """EtherNet/IP Scanner simulating an upstream PLC (used when Gateway is Adapter)."""

    def __init__(self, target_ip: str = "127.0.0.2", rpi_ms: int = 50) -> None:
        self.target_ip = target_ip
        self.rpi_ms = rpi_ms
        self._enip: ethernetip.EtherNetIP | None = None
        self._conn = None
        self._in_bits = None
        self._out_bits = None
        self._hb = 0

    def connect(self) -> None:
        enip = ethernetip.EtherNetIP(self.target_ip)
        enip.startIO(udp_port=0)
        conn = enip.explicit_conn(self.target_ip)
        assert conn.registerSession() is not None, "ENIP RegisterSession failed"
        in_bits = enip.registerAssembly(ethernetip.EtherNetIP.ENIP_IO_TYPE_INPUT, 16, 100, conn)
        out_bits = enip.registerAssembly(ethernetip.EtherNetIP.ENIP_IO_TYPE_OUTPUT, 16, 150, conn)
        rc = conn.sendFwdOpenReq(
            inputinst=100,
            outputinst=150,
            configinst=1,
            torpi=self.rpi_ms,
            otrpi=self.rpi_ms,
            originator_udp_port=enip.originator_udp_port,
        )
        assert rc == 0, f"ForwardOpen failed with code {rc}"
        conn.produce()
        self._enip = enip
        self._conn = conn
        self._in_bits = in_bits
        self._out_bits = out_bits

    def send_job(
        self,
        cmd_seq: int,
        job_id: int,
        job_op: int = 1,
        speed: int = 250,
        x: int = 1200,
        y: int = 500,
        z: int = 300,
    ) -> None:
        self._hb = (self._hb + 1) & 0xFFFF
        payload = words_to_bytes([cmd_seq, job_id, job_op, speed, x, y, z, self._hb])
        bits = bytes_to_bits(payload)
        for idx, b in enumerate(bits):
            self._out_bits[idx] = b

    def read_status(self) -> dict[str, int]:
        words = bytes_to_words(bits_to_bytes(self._in_bits))
        return {
            "ack_seq": words[0],
            "ack_job_id": words[1],
            "job_state": words[2],
            "progress_pct": words[3],
            "fault_code": words[4],
            "stale_flags": words[5],
            "actual_x": words[6],
            "status_heartbeat": words[7],
        }

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.stopProduce()
                self._conn.sendFwdCloseReq(100, 150, 1)
                self._conn.unregisterSession()
            except Exception:
                pass
        if self._enip is not None:
            try:
                self._enip.stopIO()
            except Exception:
                pass
        self._conn = None
        self._enip = None


class SimulatedModbusPlcClient:
    """Modbus TCP Master/Client simulating an upstream PLC when Gateway is ENIP Scanner."""

    def __init__(self, host: str = "127.0.0.1", port: int = 5502, unit_id: int = 1) -> None:
        self.client = AsyncModbusTcpClient(host, port=port, timeout=1.0)
        self.unit_id = unit_id
        self._hb = 0

    async def connect(self) -> None:
        ok = await self.client.connect()
        assert ok, "Modbus TCP PLC failed to connect to Gateway"

    async def send_job(
        self,
        cmd_seq: int,
        job_id: int,
        job_op: int = 1,
        speed: int = 300,
        x: int = 1500,
        y: int = 400,
        z: int = 200,
    ) -> None:
        self._hb = (self._hb + 1) & 0xFFFF
        wr = await self.client.write_registers(
            0, [cmd_seq, job_id, job_op, speed, x, y, z, self._hb], device_id=self.unit_id
        )
        assert not wr.isError(), f"Modbus write error: {wr}"

    async def read_status(self) -> dict[str, int]:
        rr = await self.client.read_holding_registers(8, count=8, device_id=self.unit_id)
        assert not rr.isError(), f"Modbus read error: {rr}"
        w = list(rr.registers)
        return {
            "ack_seq": w[0],
            "ack_job_id": w[1],
            "job_state": w[2],
            "progress_pct": w[3],
            "fault_code": w[4],
            "stale_flags": w[5],
            "actual_x": w[6],
            "status_heartbeat": w[7],
        }

    def close(self) -> None:
        self.client.close()
