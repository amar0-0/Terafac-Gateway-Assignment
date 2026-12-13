"""Run real ngspice circuit simulations (power, reset, RS-485) using KiCad's ngspice.dll."""
from __future__ import annotations

import csv
import ctypes
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM_DIR = ROOT / "hardware" / "sim"
KICAD_BIN = Path(r"D:\softwares\KicadFiles\bin")

# Netlists modeled for our Raspberry Pi 4 + Waveshare RS485 CAN HAT (B) design
NETLISTS = {
    "power_24v_to_5v_3v3.cir": """* 24V DC Input -> Surge Clamp -> Buck Equivalent -> 5V -> 3.3V Rail
.title Power Rail Transient Simulation (24V -> 5V -> 3.3V)
V24 vin_raw 0 PWL(0 0 0.2m 24 5m 24)
Rfuse vin_raw vin_prot 0.15
* Resistor placeholder only (Rclamp=1M); SMBJ28A surge clamping is NOT simulated
Rclamp vin_prot 0 1e6
Cin vin_prot 0 22u
* Buck regulator closed-loop averaged switch model with 0.8ms soft-start (target 5.0V @ 1.5A load)
Bbuck sw_avg 0 V = min(V(vin_prot), max(0, 5.02 * min(1.0, time/0.8m) + 2.5*(5.0 * min(1.0, time/0.8m) - V(v5))))
Rl1 sw_avg sw_l 0.05
L1 sw_l v5 10u
C5 v5 0 47u IC=0
Rload5 v5 0 3.33
* 3.3V LDO Stage for HAT logic (SC16IS752, MCP2515, SP3485)
Bldo v33_int 0 V = max(0, min(V(v5) - 0.3, 3.3))
Rldo v33_int v33 0.1
C33 v33 0 10u IC=0
Rload33 v33 0 16.5
.tran 10u 5m
.end
""",
    "reset_supervisor.cir": """* 3.3V Power-On RC Reset Delay Simulation (for MCP2515 / SC16IS752 / MCU NRST)
.title Power-On Reset Supervisor Simulation
V33 vdd 0 PWL(0 0 1m 3.3 25m 3.3)
Rpu vdd nrst 10k
Crst nrst 0 1u IC=0
* Schmitt buffer reset-out (active high RUN when V(nrst) > 1.8V)
Brun run_ok 0 V = (V(nrst) > 1.8) ? 3.3 : 0
.tran 50u 25m
.end
""",
    "rs485_interface.cir": """* SP3485 RS-485 Differential Driver + 120R Termination + Fail-Safe Bias + SM712 Cap @ 921.6 kbps
.title RS-485 Differential Interface Simulation (J3 A/B)
Vdrv_p tx_p 0 PULSE(0 3.3 0.2u 10n 10n 0.54u 1.085u)
Vdrv_n tx_n 0 PULSE(3.3 0 0.2u 10n 10n 0.54u 1.085u)
Rdrv_a tx_p bus_a 15
Rdrv_b tx_n bus_b 15
* 120-ohm line termination + SM712 TVS capacitance (75pF)
Rterm bus_a bus_b 120
Ctvs_a bus_a 0 75p
Ctvs_b bus_b 0 75p
* Fail-safe bias (560R to 3.3V on A, 560R to GND on B)
V33 v33 0 3.3
Rbias_a v33 bus_a 560
Rbias_b bus_b 0 560
.tran 5n 4u
.end
""",
}


class VectorInfo(ctypes.Structure):
    _fields_ = [
        ("v_name", ctypes.c_char_p),
        ("v_type", ctypes.c_int),
        ("v_flags", ctypes.c_short),
        ("v_realdata", ctypes.POINTER(ctypes.c_double)),
        ("v_compdata", ctypes.c_void_p),
        ("v_length", ctypes.c_int),
    ]


SendCharCB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
SendStatCB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
ControlledExitCB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)


def write_svg_plot(path: Path, title: str, t_vals: list[float], series: list[tuple[str, str, list[float]]]) -> None:
    w, h = 760, 320
    pad_l, pad_r, pad_t, pad_b = 58, 20, 40, 42
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    t_max = max(t_vals) or 1.0
    all_y = [y for _, _, ys in series for y in ys]
    y_min = min(min(all_y), 0.0)
    y_max = max(all_y) * 1.1 or 1.0

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{w}" height="{h}" fill="#0b1120"/>',
        f'<text x="{pad_l}" y="24" fill="#f8fafc" font-size="14" font-weight="bold">{title}</text>',
        f'<rect x="{pad_l}" y="{pad_t}" width="{pw}" height="{ph}" fill="#0f172a" stroke="#334155"/>',
    ]
    step = max(1, len(t_vals) // 250)
    for idx, (label, color, ys) in enumerate(series):
        pts = []
        for i in range(0, len(t_vals), step):
            x = pad_l + (t_vals[i] / t_max) * pw
            y = pad_t + ph - ((ys[i] - y_min) / (y_max - y_min)) * ph
            pts.append(f"{x:.1f},{y:.1f}")
        lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{" ".join(pts)}"/>')
        lx = pad_l + 10 + idx * 170
        lines.append(f'<rect x="{lx}" y="{h-22}" width="12" height="12" fill="{color}"/>')
        lines.append(f'<text x="{lx+18}" y="{h-12}" fill="#e2e8f0" font-size="11">{label}</text>')

    lines.append(f'<text x="8" y="{pad_t+12}" fill="#94a3b8" font-size="10">{y_max:.1f}V</text>')
    lines.append(f'<text x="8" y="{pad_t+ph}" fill="#94a3b8" font-size="10">{y_min:.1f}V</text>')
    lines.append(f'<text x="{w-70}" y="{pad_t+ph+14}" fill="#94a3b8" font-size="10">t_end={t_max*1e3:.2f}ms</text>')
    lines.append("</svg>")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    SIM_DIR.mkdir(parents=True, exist_ok=True)
    os.add_dll_directory(str(KICAD_BIN))
    ng = ctypes.CDLL(str(KICAD_BIN / "ngspice.dll"))
    ng.ngGet_Vec_Info.restype = ctypes.POINTER(VectorInfo)

    @SendCharCB
    def on_char(msg, _id, _u):
        if msg:
            print("NGSPICE:", msg.decode("utf-8", errors="ignore"))
        return 0

    @SendStatCB
    def on_stat(msg, _id, _u):
        return 0

    @ControlledExitCB
    def on_exit(status, imm, quit_flag, _id, _u):
        return 0

    ng.ngSpice_Init(on_char, on_stat, on_exit, None, None, None, None)

    summary = {"simulator": "KiCad ngspice.dll (real SPICE transient solver)", "simulations": {}}

    def get_vec(name: str) -> list[float]:
        vi = ng.ngGet_Vec_Info(name.encode("ascii")).contents
        return [vi.v_realdata[i] for i in range(vi.v_length)]

    # Write and run each netlist
    for fname, netlist in NETLISTS.items():
        cir_path = SIM_DIR / fname
        cir_path.write_text(netlist, encoding="utf-8")
        ng.ngSpice_Command(b"destroy all")
        ng.ngSpice_Command(f"source {cir_path.as_posix()}".encode("ascii"))
        ng.ngSpice_Command(b"run")

        t = get_vec("time")
        if fname == "power_24v_to_5v_3v3.cir":
            v24, v5, v33 = get_vec("v(vin_prot)"), get_vec("v(v5)"), get_vec("v(v33)")
            summary["simulations"]["power_rail"] = {
                "vin_final_v": round(v24[-1], 3),
                "v5_final_v": round(v5[-1], 3),
                "v33_final_v": round(v33[-1], 3),
                "v5_overshoot_v": round(max(v5), 3),
                "surge_clamping_simulated": False,
                "note": "D2 (SMBJ28A) is a 1M resistor placeholder; surge clamping is NOT simulated.",
            }
            write_svg_plot(SIM_DIR / "power_rail.svg", "Power Rail 24V -> 5V -> 3.3V (ngspice)", t,
                           [("VIN (24V)", "#f59e0b", v24), ("5V_SYS", "#22c55e", v5), ("3V3", "#38bdf8", v33)])
            rows = zip(t, v24, v5, v33)
            hdr = ["time_s", "vin_v", "v5_v", "v33_v"]
        elif fname == "reset_supervisor.cir":
            vdd, nrst, run_ok = get_vec("v(vdd)"), get_vec("v(nrst)"), get_vec("v(run_ok)")
            rel_t = next((t[i] for i, v in enumerate(run_ok) if v > 1.5), None)
            summary["simulations"]["reset_supervisor"] = {
                "vdd_final_v": round(vdd[-1], 3),
                "nrst_final_v": round(nrst[-1], 3),
                "reset_release_delay_ms": round(rel_t * 1000, 3) if rel_t is not None else None,
            }
            write_svg_plot(SIM_DIR / "reset_supervisor.svg", "Power-On RC Reset Delay (ngspice)", t,
                           [("VDD 3.3V", "#38bdf8", vdd), ("NRST", "#f59e0b", nrst), ("RUN_OK", "#22c55e", run_ok)])
            rows = zip(t, vdd, nrst, run_ok)
            hdr = ["time_s", "vdd_v", "nrst_v", "run_ok_v"]
        else:
            va, vb = get_vec("v(bus_a)"), get_vec("v(bus_b)")
            vdiff = [a - b for a, b in zip(va, vb)]
            summary["simulations"]["rs485_interface"] = {
                "vdiff_max_v": round(max(vdiff), 3),
                "vdiff_min_v": round(min(vdiff), 3),
                "rs485_spec_met_gt_1_5v": min(abs(max(vdiff)), abs(min(vdiff))) >= 1.5,
            }
            write_svg_plot(SIM_DIR / "rs485_interface.svg", "RS-485 Differential Bus @ 921.6 kbps (ngspice)", t,
                           [("V(A)", "#38bdf8", va), ("V(B)", "#f59e0b", vb), ("Vdiff (A-B)", "#22c55e", vdiff)])
            rows = zip(t, va, vb, vdiff)
            hdr = ["time_s", "va_v", "vb_v", "vdiff_v"]

        csv_out = SIM_DIR / fname.replace(".cir", ".csv")
        with csv_out.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(hdr)
            w.writerows(rows)

    (SIM_DIR / "spice_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
