"""EtherNet/IP Adapter and Scanner endpoints using ethernetip2 Class 1 cyclic I/O."""
from __future__ import annotations

import threading
import time

import ethernetip
from ethernetip.adapter import EtherNetIPAdapter, IO_TYPE_CONSUME, IO_TYPE_PRODUCE
from ethernetip.cip_objects import IdentityObject

from .bridge_core import GatewayBridge, FAULT_ENIP_LOSS, bytes_to_words, words_to_bytes


def bytes_to_bits(data: bytes) -> list[bool]:
    bits: list[bool] = []
    for byte in data:
        for i in range(8):
            bits.append(bool((byte >> i) & 1))
    return bits


def bits_to_bytes(bits: list[bool | int]) -> bytes:
    out = bytearray(len(bits) // 8)
    for idx, bit in enumerate(bits):
        if bit:
            out[idx // 8] |= 1 << (idx % 8)
    return bytes(out)


class EnipAdapterEndpoint:
    """Runs inside the Gateway when Gateway acts as EtherNet/IP Adapter/Device."""

    def __init__(
        self,
        bridge: GatewayBridge,
        ip: str = "127.0.0.2",
        tcp_port: int = 44818,
        udp_port: int = 2222,
        o_to_t_inst: int = 150,
        t_to_o_inst: int = 100,
        size_bytes: int = 16,
        role_mode: str = "upstream_cmd",
    ) -> None:
        self.bridge = bridge
        self.role_mode = role_mode  # 'upstream_cmd' (PLC writes O->T)
        identity = IdentityObject(
            vendor_id=0x1337,
            device_type=0x000C,
            product_code=0x0401,
            product_name="TRFC-GW-PI4-ENIP",
        )
        self.adapter = EtherNetIPAdapter(ip=ip, identity=identity, tcp_port=tcp_port, udp_port=udp_port)
        self.consume_asm = self.adapter.registerAssembly(
            o_to_t_inst, size_bytes, IO_TYPE_CONSUME, on_update=self._on_ot_update
        )
        self.produce_asm = self.adapter.registerAssembly(t_to_o_inst, size_bytes, IO_TYPE_PRODUCE)
        self._stop_evt = threading.Event()
        self._sync_thread: threading.Thread | None = None

    def _on_ot_update(self, data: bytes) -> None:
        words = bytes_to_words(data)
        self.bridge.update_command_from_upstream(words, source="enip")

    def _sync_loop(self) -> None:
        while not self._stop_evt.is_set():
            status_bytes = words_to_bytes(self.bridge.get_status_words())
            self.produce_asm.data[: len(status_bytes)] = status_bytes
            self.bridge.evaluate_stale()
            time.sleep(0.02)

    def start(self) -> None:
        self.adapter.start()
        self._stop_evt.clear()
        self._sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self._sync_thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        if self._sync_thread is not None:
            self._sync_thread.join(timeout=1.0)
        self.adapter.stop()


class EnipScannerEndpoint:
    """Runs inside the Gateway when Gateway acts as EtherNet/IP Scanner/Controller."""

    def __init__(
        self,
        bridge: GatewayBridge,
        target_ip: str = "127.0.0.2",
        t_to_o_inst: int = 100,
        o_to_t_inst: int = 150,
        config_inst: int = 1,
        size_bytes: int = 16,
        rpi_ms: int = 50,
    ) -> None:
        self.bridge = bridge
        self.target_ip = target_ip
        self.t_to_o_inst = t_to_o_inst
        self.o_to_t_inst = o_to_t_inst
        self.config_inst = config_inst
        self.size_bytes = size_bytes
        self.rpi_ms = rpi_ms

        self._enip: ethernetip.EtherNetIP | None = None
        self._conn = None
        self._in_bits = None
        self._out_bits = None
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

    def _connect(self) -> bool:
        try:
            enip = ethernetip.EtherNetIP(self.target_ip)
            enip.startIO(udp_port=0)
            conn = enip.explicit_conn(self.target_ip)
            if conn.registerSession() is None:
                enip.stopIO()
                return False
            in_bits = enip.registerAssembly(
                ethernetip.EtherNetIP.ENIP_IO_TYPE_INPUT, self.size_bytes, self.t_to_o_inst, conn
            )
            out_bits = enip.registerAssembly(
                ethernetip.EtherNetIP.ENIP_IO_TYPE_OUTPUT, self.size_bytes, self.o_to_t_inst, conn
            )
            rc = conn.sendFwdOpenReq(
                inputinst=self.t_to_o_inst,
                outputinst=self.o_to_t_inst,
                configinst=self.config_inst,
                torpi=self.rpi_ms,
                otrpi=self.rpi_ms,
                originator_udp_port=enip.originator_udp_port,
            )
            if rc != 0:
                conn.unregisterSession()
                enip.stopIO()
                return False
            conn.produce()
            self._enip = enip
            self._conn = conn
            self._in_bits = in_bits
            self._out_bits = out_bits
            self.bridge.mark_enip_rx(True)
            return True
        except Exception as exc:
            self.bridge.emit("enip_connect_error", {"error": str(exc)})
            self._disconnect()
            return False

    def _disconnect(self) -> None:
        if self._conn is not None:
            try:
                self._conn.stopProduce()
                self._conn.sendFwdCloseReq(self.t_to_o_inst, self.o_to_t_inst, self.config_inst)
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
        self._in_bits = None
        self._out_bits = None

    def _run_loop(self) -> None:
        while not self._stop_evt.is_set():
            if self._conn is None:
                if not self._connect():
                    self.bridge.set_link_loss("enip", FAULT_ENIP_LOSS)
                    time.sleep(0.2)
                    continue

            # Push guarded O->T command words to remote EtherNet/IP robot adapter
            cmd_bytes = words_to_bytes(self.bridge.get_forwarded_command_words())
            bits = bytes_to_bits(cmd_bytes)
            for idx, val in enumerate(bits):
                self._out_bits[idx] = val

            # Read T->O cyclic status and check cyclic freshness
            if self._enip.last_io_recv is not None:
                age_ms = (time.monotonic() - self._enip.last_io_recv) * 1000.0
                if age_ms > self.bridge.stale_timeout_ms:
                    self.bridge.set_link_loss("enip", FAULT_ENIP_LOSS)
                    self._disconnect()
                    time.sleep(0.15)
                    continue
                status_words = bytes_to_words(bits_to_bytes(self._in_bits))
                self.bridge.update_status_from_downstream(status_words, source="enip")

            self.bridge.evaluate_stale()
            time.sleep(0.02)

    def start(self) -> None:
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._disconnect()
