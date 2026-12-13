"""Core protocol-agnostic bridge state machine, job guard, fault/stale tracker, and event logger."""
from __future__ import annotations

import json
import struct
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

# Job states (HR[10])
JOB_IDLE = 0
JOB_ACK = 1
JOB_BUSY = 2
JOB_COMPLETE = 3
JOB_FAULT = 4

# Fault codes (HR[12])
FAULT_NONE = 0
FAULT_ROBOT_JOB = 1
FAULT_ENIP_LOSS = 2
FAULT_MODBUS_TCP_LOSS = 3
FAULT_MODBUS_RTU_LOSS = 4
FAULT_STALE_DATA = 5

# Stale bitmask (HR[13])
STALE_ENIP = 1 << 0
STALE_MB_TCP = 1 << 1
STALE_MB_RTU = 1 << 2
STALE_RESTART_HOLD = 1 << 3

WORD_STRUCT = struct.Struct("<8H")


def words_to_bytes(words: list[int]) -> bytes:
    return WORD_STRUCT.pack(*(int(w) & 0xFFFF for w in words[:8]))


def bytes_to_words(data: bytes | bytearray) -> list[int]:
    padded = (bytes(data) + b"\x00" * 16)[:16]
    return list(WORD_STRUCT.unpack(padded))


@dataclass
class GatewayBridge:
    """Maintains bidirectional 16-word image, persistent replay guard, stale checks, and event log."""

    state_file: Path
    log_file: Path
    stale_timeout_ms: int = 500
    event_sink: Callable[[dict[str, Any]], None] | None = None

    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    # Upstream command words (HR 0..7 / ENIP O->T Assembly 150)
    raw_cmd_words: list[int] = field(default_factory=lambda: [0] * 8, init=False)
    # Safe gated command words forwarded downstream (HR 0..7 after replay/stale guard)
    forwarded_cmd_words: list[int] = field(default_factory=lambda: [0] * 8, init=False)
    # Downstream status words (HR 8..15 / ENIP T->O Assembly 100)
    status_words: list[int] = field(default_factory=lambda: [0] * 8, init=False)

    last_accepted_seq: int = field(default=0, init=False)
    restart_hold_active: bool = field(default=False, init=False)
    enip_last_rx_mono: float | None = field(default=None, init=False)
    modbus_last_rx_mono: float | None = field(default=None, init=False)
    enip_connected: bool = field(default=False, init=False)
    modbus_connected: bool = field(default=False, init=False)
    active_modbus_bus: str = field(default="modbus_tcp", init=False)
    stale_flags: int = field(default=0, init=False)
    fault_code: int = field(default=FAULT_NONE, init=False)

    latencies_ms: list[float] = field(default_factory=list, init=False)
    _pending_cmd_ns: dict[int, int] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_persisted_state()

    def _load_persisted_state(self) -> None:
        if self.state_file.exists():
            try:
                saved = json.loads(self.state_file.read_text(encoding="utf-8"))
                self.last_accepted_seq = int(saved.get("last_accepted_seq", 0))
                if self.last_accepted_seq > 0:
                    self.restart_hold_active = True
                self.emit(
                    "gateway_boot",
                    {
                        "restored_last_seq": self.last_accepted_seq,
                        "restart_hold_active": self.restart_hold_active,
                    },
                )
            except Exception as exc:
                self.emit("state_load_error", {"error": str(exc)})

    def _save_persisted_state(self) -> None:
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"last_accepted_seq": self.last_accepted_seq}, indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.state_file)

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        record = {
            "ts": round(time.time(), 6),
            "mono": round(time.monotonic(), 6),
            "event": event_type,
            **payload,
        }
        try:
            with self.log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")
        except Exception:
            pass
        if self.event_sink is not None:
            try:
                self.event_sink(record)
            except Exception:
                pass

    def mark_enip_rx(self, connected: bool = True) -> None:
        with self._lock:
            was = self.enip_connected
            self.enip_connected = connected
            if connected:
                self.enip_last_rx_mono = time.monotonic()
            if not was and connected:
                self.emit("enip_link_up", {})

    def mark_modbus_rx(self, connected: bool = True, bus: str = "modbus_tcp") -> None:
        with self._lock:
            was = self.modbus_connected
            self.modbus_connected = connected
            self.active_modbus_bus = bus
            if connected:
                self.modbus_last_rx_mono = time.monotonic()
            if not was and connected:
                self.emit("modbus_link_up", {"bus": bus})

    def set_link_loss(self, source: str, fault: int) -> None:
        with self._lock:
            if source == "enip":
                self.enip_connected = False
                self.stale_flags |= STALE_ENIP
            elif source == "modbus_tcp":
                self.modbus_connected = False
                self.active_modbus_bus = "modbus_tcp"
                self.stale_flags |= STALE_MB_TCP
            elif source == "modbus_rtu":
                self.modbus_connected = False
                self.active_modbus_bus = "modbus_rtu"
                self.stale_flags |= STALE_MB_RTU
            self.fault_code = fault
            self.forwarded_cmd_words[0] = 0  # Disarm active cmd_seq so recovery never replays old job
            self.status_words[4] = self.fault_code
            self.status_words[5] = self.stale_flags
            self.emit("link_loss", {"source": source, "fault_code": fault, "stale_flags": self.stale_flags})

    def update_command_from_upstream(self, words: list[int], source: str) -> bool:
        """Accept incoming 8-word command; returns True only if a brand-new job seq was armed."""
        now = time.monotonic()
        now_ns = time.perf_counter_ns()
        with self._lock:
            self.raw_cmd_words = [int(w) & 0xFFFF for w in words[:8]]
            if source == "enip":
                self.enip_connected = True
                self.enip_last_rx_mono = now
                self.stale_flags &= ~STALE_ENIP
            else:
                self.modbus_connected = True
                self.active_modbus_bus = source
                self.modbus_last_rx_mono = now
                self.stale_flags &= ~(STALE_MB_TCP | STALE_MB_RTU)

            cmd_seq = self.raw_cmd_words[0]
            job_id = self.raw_cmd_words[1]

            # Always pass heartbeat word through when link is live
            self.forwarded_cmd_words[7] = self.raw_cmd_words[7]

            if cmd_seq == 0:
                return False

            # Replay guard: ignore same sequence number (e.g., after reconnect or gateway restart)
            if cmd_seq == self.last_accepted_seq:
                if self.restart_hold_active:
                    self.stale_flags |= STALE_RESTART_HOLD
                    self.status_words[5] = self.stale_flags
                return False

            # New sequence number received while link is healthy -> arm and forward!
            self.last_accepted_seq = cmd_seq
            self.restart_hold_active = False
            self.stale_flags &= ~STALE_RESTART_HOLD
            self.forwarded_cmd_words = list(self.raw_cmd_words)
            self._pending_cmd_ns[cmd_seq] = now_ns
            self._save_persisted_state()
            self.emit(
                "cmd_forwarded",
                {
                    "source": source,
                    "cmd_seq": cmd_seq,
                    "job_id": job_id,
                    "job_op": self.raw_cmd_words[2],
                    "speed": self.raw_cmd_words[3],
                },
            )
            return True

    def get_forwarded_command_words(self) -> list[int]:
        with self._lock:
            return list(self.forwarded_cmd_words)

    def update_status_from_downstream(self, words: list[int], source: str) -> None:
        now = time.monotonic()
        now_ns = time.perf_counter_ns()
        with self._lock:
            incoming = [int(w) & 0xFFFF for w in words[:8]]
            if source == "enip":
                self.enip_connected = True
                self.enip_last_rx_mono = now
                self.stale_flags &= ~STALE_ENIP
            else:
                self.modbus_connected = True
                self.active_modbus_bus = source
                self.modbus_last_rx_mono = now
                self.stale_flags &= ~(STALE_MB_TCP | STALE_MB_RTU)

            ack_seq = incoming[0]
            if ack_seq in self._pending_cmd_ns and incoming[2] in (JOB_ACK, JOB_BUSY, JOB_COMPLETE, JOB_FAULT):
                rtt_ms = (now_ns - self._pending_cmd_ns.pop(ack_seq)) / 1_000_000.0
                self.latencies_ms.append(rtt_ms)
                self.emit("latency_sample", {"cmd_seq": ack_seq, "rtt_ms": round(rtt_ms, 3), "source": source})

            # Overlay gateway fault/stale flags if link error active
            if self.stale_flags == 0 and incoming[4] == FAULT_NONE:
                self.fault_code = FAULT_NONE
            elif incoming[4] != FAULT_NONE:
                self.fault_code = incoming[4]

            incoming[4] = self.fault_code if self.fault_code != FAULT_NONE else incoming[4]
            incoming[5] = incoming[5] | self.stale_flags
            self.status_words = incoming

    def evaluate_stale(self) -> int:
        """Check timeouts on both sides and update stale flags/faults if expired."""
        now = time.monotonic()
        timeout_s = self.stale_timeout_ms / 1000.0
        with self._lock:
            new_stale = self.stale_flags & STALE_RESTART_HOLD
            if self.enip_last_rx_mono is not None and (now - self.enip_last_rx_mono) > timeout_s:
                new_stale |= STALE_ENIP
                self.enip_connected = False
            if self.modbus_last_rx_mono is not None and (now - self.modbus_last_rx_mono) > timeout_s:
                new_stale |= STALE_MB_RTU if self.active_modbus_bus == "modbus_rtu" else STALE_MB_TCP
                self.modbus_connected = False

            prev_stale = self.stale_flags
            self.stale_flags = new_stale
            if new_stale & (STALE_ENIP | STALE_MB_TCP | STALE_MB_RTU):
                self.fault_code = FAULT_STALE_DATA
                self.forwarded_cmd_words[0] = 0  # Disarm active cmd_seq while link is stale
            elif self.fault_code == FAULT_STALE_DATA:
                self.fault_code = FAULT_NONE

            self.status_words[4] = self.fault_code
            self.status_words[5] = self.stale_flags
            if new_stale != prev_stale:
                self.emit("stale_state_changed", {"stale_flags": new_stale, "fault_code": self.fault_code})
            return new_stale

    def get_status_words(self) -> list[int]:
        with self._lock:
            return list(self.status_words)

    def get_full_register_image(self) -> list[int]:
        with self._lock:
            return list(self.forwarded_cmd_words) + list(self.status_words)

    def latency_summary(self) -> dict[str, float]:
        with self._lock:
            if not self.latencies_ms:
                return {"count": 0, "min_ms": 0.0, "avg_ms": 0.0, "max_ms": 0.0}
            return {
                "count": len(self.latencies_ms),
                "min_ms": round(min(self.latencies_ms), 3),
                "avg_ms": round(sum(self.latencies_ms) / len(self.latencies_ms), 3),
                "max_ms": round(max(self.latencies_ms), 3),
            }
