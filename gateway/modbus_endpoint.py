"""Modbus TCP and Modbus RTU (virtual serial) endpoints built on pymodbus 3.16."""
from __future__ import annotations

import asyncio
from typing import Literal

from pymodbus import FramerType
from pymodbus.client import AsyncModbusSerialClient, AsyncModbusTcpClient
from pymodbus.server import ModbusSerialServer, ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

from .bridge_core import (
    FAULT_MODBUS_RTU_LOSS,
    FAULT_MODBUS_TCP_LOSS,
    GatewayBridge,
)


class ModbusGatewayClient:
    """Polls/writes a remote Modbus TCP or Modbus RTU peripheral using the unified 16-word map."""

    def __init__(
        self,
        bridge: GatewayBridge,
        mode: Literal["tcp", "rtu"],
        host: str = "127.0.0.1",
        port: int = 5502,
        serial_port: str = "socket://127.0.0.1:15502",
        baudrate: int = 115200,
        unit_id: int = 1,
        poll_interval_s: float = 0.025,
    ) -> None:
        self.bridge = bridge
        self.mode = mode
        self.bridge.active_modbus_bus = "modbus_rtu" if mode == "rtu" else "modbus_tcp"
        self.host = host
        self.port = port
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.unit_id = unit_id
        self.poll_interval_s = poll_interval_s
        self.rtu_frames: list[tuple[str, str]] = []
        self._stop = False
        self._client = None

    def _trace_rtu(self, sending: bool, data: bytes) -> bytes:
        direction = "TX" if sending else "RX"
        self.rtu_frames.append((direction, data.hex()))
        if len(self.rtu_frames) > 200:
            self.rtu_frames.pop(0)
        return data

    def _make_client(self):
        if self.mode == "tcp":
            return AsyncModbusTcpClient(self.host, port=self.port, timeout=0.4, retries=1)
        return AsyncModbusSerialClient(
            self.serial_port,
            framer=FramerType.RTU,
            baudrate=self.baudrate,
            timeout=0.4,
            retries=1,
            trace_packet=self._trace_rtu,
        )

    async def run(self) -> None:
        source = "modbus_tcp" if self.mode == "tcp" else "modbus_rtu"
        fault = FAULT_MODBUS_TCP_LOSS if self.mode == "tcp" else FAULT_MODBUS_RTU_LOSS
        last_sent_cmd = [-1] * 8

        while not self._stop:
            if self._client is None or not self._client.connected:
                self._client = self._make_client()
                ok = await self._client.connect()
                if not ok:
                    self.bridge.set_link_loss(source, fault)
                    self._client.close()
                    self._client = None
                    await asyncio.sleep(0.15)
                    continue
                self.bridge.mark_modbus_rx(True, bus=source)

            try:
                cmd_words = self.bridge.get_forwarded_command_words()
                if cmd_words != last_sent_cmd:
                    wr = await self._client.write_registers(0, cmd_words, device_id=self.unit_id)
                    if wr.isError():
                        raise IOError(f"Modbus write error: {wr}")
                    last_sent_cmd = list(cmd_words)

                rr = await self._client.read_holding_registers(8, count=8, device_id=self.unit_id)
                if rr.isError():
                    raise IOError(f"Modbus read error: {rr}")
                self.bridge.update_status_from_downstream(list(rr.registers), source=source)
            except Exception as exc:
                self.bridge.emit("modbus_io_error", {"bus": source, "error": str(exc)})
                self.bridge.set_link_loss(source, fault)
                last_sent_cmd = [-1] * 8
                if self._client is not None:
                    self._client.close()
                    self._client = None
                await asyncio.sleep(0.15)
                continue

            await asyncio.sleep(self.poll_interval_s)

        if self._client is not None:
            self._client.close()
            self._client = None

    def stop(self) -> None:
        self._stop = True


class ModbusGatewayServer:
    """Hosts the 16-word Modbus TCP (or RTU) slave inside the Gateway when Modbus PLC is upstream."""

    def __init__(
        self,
        bridge: GatewayBridge,
        mode: Literal["tcp", "rtu"] = "tcp",
        host: str = "127.0.0.1",
        port: int = 5502,
        serial_port: str = "socket://127.0.0.1:15502",
        baudrate: int = 115200,
        unit_id: int = 1,
    ) -> None:
        self.bridge = bridge
        self.mode = mode
        self.bridge.active_modbus_bus = "modbus_rtu" if mode == "rtu" else "modbus_tcp"
        self.host = host
        self.port = port
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.unit_id = unit_id
        self._sim_device = SimDevice(
            id=unit_id, simdata=[SimData(0, datatype=DataType.REGISTERS, values=[0] * 16)]
        )
        self._server = None
        self._stop = False

    async def run(self) -> None:
        if self.mode == "tcp":
            self._server = ModbusTcpServer(self._sim_device, address=(self.host, self.port))
        else:
            self._server = ModbusSerialServer(
                self._sim_device, port=self.serial_port, framer=FramerType.RTU, baudrate=self.baudrate
            )

        srv_task = asyncio.create_task(self._server.serve_forever())
        source = "modbus_tcp" if self.mode == "tcp" else "modbus_rtu"
        last_cmd = [0] * 8

        try:
            while not self._stop:
                cmd_words = list(await self._server.context.async_getValues(self.unit_id, 3, 0, 8))
                if cmd_words != last_cmd:
                    self.bridge.update_command_from_upstream(cmd_words, source=source)
                    last_cmd = list(cmd_words)
                elif cmd_words[0] != 0:
                    self.bridge.mark_modbus_rx(True, bus=source)

                status_words = self.bridge.get_status_words()
                await self._server.context.async_setValues(self.unit_id, 16, 8, status_words)
                await asyncio.sleep(0.02)
        finally:
            await self._server.shutdown()
            srv_task.cancel()

    def stop(self) -> None:
        self._stop = True
