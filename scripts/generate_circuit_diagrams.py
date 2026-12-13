"""Generate circuit diagrams (SVG + PNG) directly from design.json.

Clearly separates the existing Waveshare RS485 CAN HAT (B) from proposed
production carrier circuits and labels each diagram:
'CIRCUIT DIAGRAM - NOT A VALIDATED KICAD SCHEMATIC'.
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DESIGN = json.loads((ROOT / "design.json").read_text(encoding="utf-8"))
OUT_DIR = ROOT / "hardware" / "circuits"

W, H = 1600, 980


class DualCanvas:
    """Renders identical vector primitives to both SVG and high-res PNG."""

    def __init__(self, title: str, subtitle: str) -> None:
        self.svg: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">',
            f'<rect width="{W}" height="{H}" fill="#0b1120"/>',
        ]
        self.img = Image.new("RGB", (W, H), "#0b1120")
        self.draw = ImageDraw.Draw(self.img)
        try:
            self.font_lg = ImageFont.truetype("arialbd.ttf", 22)
            self.font_md = ImageFont.truetype("arialbd.ttf", 15)
            self.font_sm = ImageFont.truetype("arial.ttf", 13)
            self.font_xs = ImageFont.truetype("arial.ttf", 11)
        except Exception:
            self.font_lg = self.font_md = self.font_sm = self.font_xs = ImageFont.load_default()

        # Header & mandatory disclaimer banner
        self.rect(18, 14, W - 36, 78, fill="#111827", stroke="#334155", lw=2)
        self.text(34, 24, title, color="#f8fafc", size="lg")
        self.text(34, 56, subtitle, color="#94a3b8", size="sm")
        self.rect(W - 515, 22, 480, 40, fill="#7f1d1d", stroke="#ef4444", lw=2)
        self.text(W - 498, 33, "CIRCUIT DIAGRAM - NOT A VALIDATED KICAD SCHEMATIC", color="#fecaca", size="md")

    def _font(self, size: str):
        return {"lg": self.font_lg, "md": self.font_md, "sm": self.font_sm, "xs": self.font_xs}[size]

    def rect(self, x: int, y: int, w: int, h: int, fill: str, stroke: str, lw: int = 2, dashed: bool = False) -> None:
        dash_attr = ' stroke-dasharray="8,5"' if dashed else ""
        self.svg.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{lw}"{dash_attr}/>'
        )
        self.draw.rectangle([x, y, x + w, y + h], fill=fill, outline=stroke, width=lw)

    def line(self, x1: int, y1: int, x2: int, y2: int, color: str = "#38bdf8", lw: int = 2) -> None:
        self.svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{lw}"/>')
        self.draw.line([(x1, y1), (x2, y2)], fill=color, width=lw)

    def poly(self, pts: list[tuple[int, int]], color: str = "#38bdf8", lw: int = 2) -> None:
        p_str = " ".join(f"{px},{py}" for px, py in pts)
        self.svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="{lw}" points="{p_str}"/>')
        self.draw.line(pts, fill=color, width=lw)

    def text(self, x: int, y: int, txt: str, color: str = "#e2e8f0", size: str = "sm") -> None:
        px_map = {"lg": 22, "md": 15, "sm": 13, "xs": 11}
        bold = " font-weight=\"bold\"" if size in ("lg", "md") else ""
        self.svg.append(
            f'<text x="{x}" y="{y + px_map[size]}" fill="{color}" font-size="{px_map[size]}"{bold}>{escape(txt)}</text>'
        )
        self.draw.text((x, y), txt, fill=color, font=self._font(size))

    def ic_box(self, x: int, y: int, w: int, h: int, ref: str, mpn: str, role: str,
               pins: list[tuple[str, str]], stroke: str = "#38bdf8", fill: str = "#0f172a") -> None:
        self.rect(x, y, w, h, fill=fill, stroke=stroke, lw=2)
        self.rect(x, y, w, 46, fill="#1e293b", stroke=stroke, lw=1)
        self.text(x + 10, y + 6, f"{ref}: {mpn}", color="#f8fafc", size="md")
        self.text(x + 10, y + 26, role, color="#93c5fd", size="xs")
        py = y + 56
        for pin, sig in pins:
            self.text(x + 12, py, f"{pin} : {sig}", color="#e2e8f0", size="xs")
            py += 18

    def save(self, stem: str) -> tuple[Path, Path]:
        self.svg.append("</svg>")
        svg_path = OUT_DIR / f"{stem}.svg"
        png_path = OUT_DIR / f"{stem}.png"
        svg_path.write_text("\n".join(self.svg), encoding="utf-8")
        self.img.save(png_path, format="PNG")
        return svg_path, png_path


def find_item(ref: str) -> dict:
    for item in DESIGN["parts"] + DESIGN["connectors"]:
        if item["ref"] == ref:
            return item
    raise KeyError(ref)


def build_diagram_1() -> tuple[Path, Path]:
    c = DualCanvas(
        "01. Processor, Ethernet PHY, GPIO Header & Debug Interface",
        f"Derived from design.json ({DESIGN['project']['code']}) | Target: Raspberry Pi 4B (BRD1) <-> J1 GPIO <-> HAT (BRD2)",
    )
    u1 = find_item("U1")
    u2 = find_item("U2")
    j1 = find_item("J1")
    j2 = find_item("J2")
    j6 = find_item("J6")

    c.rect(25, 110, 1550, 840, fill="#09131d", stroke="#22c55e", lw=2, dashed=True)
    c.text(42, 120, "EXISTING TARGET HARDWARE: Raspberry Pi 4 Model B (BRD1 - Off-the-Shelf SBC)", color="#4ade80", size="md")

    c.ic_box(55, 165, 390, 340, "U1", u1["mpn"], "Quad Cortex-A72 SoC (BRD1)",
             list(u1["pinout"].items()), stroke="#22c55e")
    c.ic_box(530, 165, 340, 180, "U2", u2["mpn"], "1000BASE-T Gigabit Ethernet PHY",
             list(u2["pinout"].items()), stroke="#3b82f6")
    c.ic_box(970, 165, 560, 250, "J2", f"{j2['name']} ({j2['mpn']})",
             "Fieldbus Ethernet (ENIP 44818/2222 + Modbus TCP 502)",
             [(f"Pin {k}", v) for k, v in j2["pinout"].items()], stroke="#3b82f6")

    c.line(445, 235, 530, 235, "#3b82f6", 3)
    c.text(452, 214, "RGMII", "#93c5fd", "xs")
    c.line(870, 235, 970, 235, "#3b82f6", 3)
    c.text(882, 214, "W10: ETH_MDI", "#93c5fd", "xs")

    c.ic_box(530, 410, 520, 380, "J1", f"{j1['name']} ({j1['mpn']})",
             "Board-to-Board 40-Pin Header (Pi 4 <-> HAT B)",
             list(j1["pinout"].items()), stroke="#fbbf24")
    c.ic_box(1130, 470, 400, 190, "J6", f"{j6['name']} ({j6['mpn']})",
             "Debug Serial Console (115200 8N1) & microSD Flash",
             list(j6["pinout"].items()), stroke="#06b6d4")

    # Wires from U1 to J1 and J1 to J6
    c.poly([(445, 320), (490, 320), (490, 520), (530, 520)], "#f59e0b", 3)
    c.text(355, 528, "SPI0 (CAN) + SPI1 (RS485) + UART0", "#fbbf24", "xs")
    c.poly([(1050, 520), (1090, 520), (1090, 550), (1130, 550)], "#06b6d4", 3)
    c.text(1058, 500, "W11: DBG_UART", "#67e8f9", "xs")

    c.rect(55, 540, 390, 250, fill="#0f172a", stroke="#475569")
    c.text(70, 555, "Assigned Net Summary (design.json):", color="#38bdf8", size="md")
    nets_summary = [
        "W10 (ETH_MDI): U1 RGMII -> U2 BCM54213PE -> J2 RJ45",
        "W11 (DBG_UART): J1 Pins 8,10 (BCM14/15) -> J6 Console",
        "W3/4/5 (SPI1): J1 Pins 40,38,35,12,18 -> HAT RS485",
        "W8 (SPI0): J1 Pins 23,19,21,24,22 -> HAT CAN",
        "W2 (5V_SYS): HAT Buck -> J1 Pins 2,4 -> Pi 4 5V",
    ]
    for i, line in enumerate(nets_summary):
        c.text(70, 590 + i * 26, line, color="#cbd5e1", size="xs")

    return c.save("01_processor_connectors_debug")


def build_diagram_2() -> tuple[Path, Path]:
    c = DualCanvas(
        "02. Power Supply, Input Protection & Reset Supervisor Circuits",
        "Separates Existing HAT (B) 8-28V Input Block from Proposed Production Carrier Circuit (Reference Equivalents)",
    )
    j5 = find_item("J5")
    d2 = find_item("D2")
    u7 = find_item("U7")

    # Left: Existing HAT B boundary
    c.rect(30, 115, 480, 790, fill="#0c1a2e", stroke="#3b82f6", lw=2, dashed=True)
    c.text(46, 126, "EXISTING HAT (BRD2: Waveshare RS485 CAN HAT B)", color="#60a5fa", size="md")
    c.text(46, 148, "Confirmed: 8-28V DC screw input, fuse, TVS, 5V/3.3V reg", color="#93c5fd", size="xs")

    c.ic_box(60, 190, 410, 150, "J5", f"{j5['name']} ({j5['mpn']})",
             "Industrial DC Power Input (Nominal 24V DC)",
             [(f"Pin {k}", v) for k, v in j5["pinout"].items()], stroke="#22c55e")
    c.ic_box(60, 390, 410, 175, "HAT-PWR", "Onboard 8-28V Buck + ISO DC-DC",
             "Integrated Power Stage on BRD2",
             [
                 ("VIN_8_28V", "From J5.1 via onboard auto-recovery fuse + TVS"),
                 ("5V_SYS", "Outputs 5.0V to Pi 4 via J1 Pins 2,4 (W2)"),
                 ("3V3_LOGIC", "Onboard 3.3V logic rail for SC16IS752 / MCP2515"),
                 ("ISO_3V3", "Isolated DC-DC rail for field SP3485 / SN65HVD230"),
             ], stroke="#3b82f6")
    c.line(260, 340, 260, 390, "#22c55e", 3)
    c.text(270, 355, "W1: VIN_24V_PROT", "#4ade80", "xs")

    # Right: Proposed Production Carrier Circuit
    c.rect(545, 115, 1025, 790, fill="#1a140c", stroke="#f59e0b", lw=2, dashed=True)
    c.text(565, 126, "PROPOSED PRODUCTION CARRIER CIRCUIT (Discrete Reference Equivalents - Unverified on HAT PCB)", color="#fbbf24", size="md")
    c.text(565, 148, "Simulated in hardware/sim/power_24v_to_5v_3v3.cir & reset_supervisor.cir via KiCad ngspice.dll", color="#fde68a", size="xs")

    c.ic_box(575, 190, 290, 155, "F1 + D2 + R6", f"PTC Fuse + {d2['mpn']} (Ref Eq.)",
             "28V TVS Placeholder (Surge NOT Simulated)",
             list(d2["pinout"].items()) + [("F1", "2.0A Polyfuse (UNVERIFIED)"), ("R6 / SPICE", "0R GND_IN tie; 1M clamp only")], stroke="#f97316")
    c.ic_box(920, 190, 330, 225, "U7", f"{u7['mpn']} (Ref Eq.)",
             "8-28V->5V/3A (Cin 10uF+100nF, Cout 2x22uF)",
             list(u7["pinout"].items()) + [("FB Div", "R1=100k, R2=13.3k (Cboot C1=100nF)")], stroke="#22c55e")
    c.ic_box(1300, 190, 240, 180, "U_LDO", "3.3V LDO + ISO DC-DC",
             "5V_SYS -> +3V3 & +3V3_ISO (UNVERIFIED)",
             [("IN", "5V_SYS (W2)"), ("OUT", "+3V3 (3.28V sim) + +3V3_ISO"), ("Caps", "C7-C16: 100nF/IC (UNVERIFIED)")], stroke="#38bdf8")

    c.line(865, 255, 920, 255, "#22c55e", 3)
    c.text(868, 232, "VIN_24V_PROT", "#4ade80", "xs")
    c.line(1250, 255, 1300, 255, "#22c55e", 3)
    c.text(1254, 232, "W2: 5V_SYS", "#4ade80", "xs")

    # Reset Supervisor Box
    c.ic_box(575, 460, 460, 195, "RST1", "RC Power-On Reset Supervisor (Simulated)",
             "Holds MCP2515 / SC16IS752 NRST low during 3V3 ramp",
             [
                 ("Rpu", "10k ohm pull-up to 3V3_HAT"),
                 ("Crst", "1.0 uF to GND (tau = 10 ms)"),
                 ("Threshold", "1.8V Schmitt buffer -> RUN_OK"),
                 ("ngspice Sim", "Reset release delay = 8.425 ms; VDD = 3.300 V"),
             ], stroke="#a78bfa")
    c.ic_box(1080, 460, 460, 195, "SPICE Results", "KiCad ngspice-46 Transient Verification",
             "hardware/sim/spice_summary.json",
             [
                 ("VIN Final", "24.000 V DC"),
                 ("5V_SYS Final", "4.984 V (soft-start overshoot 5.041 V)"),
                 ("3V3 Final", "3.280 V under load"),
                 ("D2 TVS Note", "1M resistor placeholder; surge clamping NOT simulated"),
             ], stroke="#22c55e")

    return c.save("02_power_and_protection")


def build_diagram_3() -> tuple[Path, Path]:
    c = DualCanvas(
        "03. RS-485, CAN Bus, Galvanic Isolation & Surge Protection",
        "Shows SPI1 (RS485) & SPI0 (CAN) pin mapping from Waveshare HAT (B) Wiki + Reference Isolation/TVS BOM",
    )
    u3, u8, u9, u10, u4, d1, j3 = (
        find_item("U3"), find_item("U8"), find_item("U9"), find_item("U10"),
        find_item("U4"), find_item("D1"), find_item("J3"),
    )
    u5, u6, j4 = find_item("U5"), find_item("U6"), find_item("J4")

    # Logic Side Zone (GND)
    c.rect(30, 115, 760, 815, fill="#0c1a2e", stroke="#3b82f6", lw=2, dashed=True)
    c.text(46, 126, "LOGIC DOMAIN (BRD2 GND: Pi SPI1/SPI0 + Digital Isolator Side 1)", color="#60a5fa", size="md")

    c.ic_box(55, 170, 330, 230, "U3", f"{u3['mpn']} (SPI1)",
             "Dual SPI-to-UART Bridge (/dev/ttySC0, C7 100nF)",
             [(k, v if len(v) <= 32 else v[:30] + "..") for k, v in u3["pinout"].items()], stroke="#f59e0b")
    c.ic_box(430, 165, 335, 160, "U8", f"{u8['mpn']} (RS485 TX/RX)",
             "2.5 kVrms Barrier + C8/C9 100nF",
             [(k, v if len(v) <= 32 else v[:30] + "..") for k, v in u8["pinout"].items()], stroke="#38bdf8")
    c.ic_box(430, 340, 335, 160, "U10", f"{u10['mpn']} (RS485 DE/RE)",
             "Direction Iso + R7 10k PD + C10/C11 100nF",
             [(k, v if len(v) <= 32 else v[:30] + "..") for k, v in u10["pinout"].items()], stroke="#38bdf8")

    c.ic_box(55, 520, 330, 220, "U5", f"{u5['mpn']} (SPI0)",
             "CAN 2.0B Controller (X1 16MHz, C13 100nF)",
             [(k, v if len(v) <= 30 else v[:28] + "..") for k, v in u5["pinout"].items()], stroke="#a78bfa")
    c.ic_box(430, 520, 335, 165, "U9", f"{u9['mpn']} (CAN TX/RX)",
             "CAN 2.5 kVrms Barrier + C14/C15 100nF",
             [(k, v if len(v) <= 30 else v[:28] + "..") for k, v in u9["pinout"].items()], stroke="#38bdf8")

    c.line(385, 240, 430, 240, "#f59e0b", 3)
    c.text(387, 218, "TX/RX", "#fbbf24", "xs")
    c.line(385, 380, 430, 380, "#f59e0b", 3)
    c.text(387, 358, "RTSA", "#fbbf24", "xs")
    c.line(385, 600, 430, 600, "#a78bfa", 3)
    c.text(387, 578, "TX/RXCAN", "#c4b5fd", "xs")

    # Isolated Field Domain Zone (ISO_GND)
    c.rect(825, 115, 745, 815, fill="#1a140c", stroke="#f59e0b", lw=2, dashed=True)
    c.text(845, 126, "ISOLATED FIELD DOMAIN (ISO_GND: Transceivers, TVS, Field Connectors)", color="#fbbf24", size="md")

    c.ic_box(855, 170, 325, 200, "U4", f"{u4['mpn']} (ISO_GND)",
             "3.3V RS-485 Xcvr + C12 100nF",
             [(k, v if len(v) <= 30 else v[:28] + "..") for k, v in u4["pinout"].items()], stroke="#f59e0b")
    c.ic_box(855, 385, 325, 145, "D1 + R4", f"{d1['mpn']} (Ref Eq.)",
             "RS-485 TVS + R4 120R Termination",
             list(d1["pinout"].items()) + [("R4", "120 ohm across RS485_0_A/B")], stroke="#ef4444")

    c.ic_box(1220, 170, 320, 185, "J3", f"{j3['name']} ({j3['mpn']})",
             "Modbus RTU Fieldbus (/dev/ttySC0, 115200 8N1)",
             [(f"Pin {k}", v) for k, v in j3["pinout"].items()], stroke="#22c55e")
    c.ic_box(855, 550, 325, 165, "U6 + R5", f"{u6['mpn']} (ISO_GND)",
             "3.3V CAN Xcvr + C16 100nF + R5 120R",
             list(u6["pinout"].items()), stroke="#a78bfa")
    c.ic_box(1220, 550, 320, 165, "J4", f"{j4['name']} ({j4['mpn']})",
             "CAN 2.0B Fieldbus (can0, Future CANopen)",
             [(f"Pin {k}", v) for k, v in j4["pinout"].items()], stroke="#a78bfa")

    c.line(765, 240, 855, 240, "#38bdf8", 3)
    c.text(770, 218, "DI/RO", "#38bdf8", "xs")
    c.line(765, 360, 855, 330, "#38bdf8", 3)
    c.text(770, 318, "DE/RE", "#38bdf8", "xs")
    c.line(765, 600, 855, 600, "#38bdf8", 3)
    c.text(770, 578, "CAN_ISO", "#38bdf8", "xs")

    c.line(1180, 265, 1220, 265, "#f59e0b", 3)
    c.text(1182, 243, "W7", "#fbbf24", "xs")
    c.line(1180, 620, 1220, 620, "#a78bfa", 3)
    c.text(1182, 598, "W9", "#c4b5fd", "xs")

    c.ic_box(855, 735, 685, 170, "SPICE & Bus Spec", "RS-485 Interface Simulation (ngspice-46)",
             "hardware/sim/rs485_interface.cir @ 921.6 kbps + 75pF TVS + 120R + 560R Bias",
             [
                 ("Vdiff Max / Min", "+2.654 V / -2.515 V (TIA/EIA-485 >= +/-1.5V spec MET)"),
                 ("RS485 SPI1 Nets", "W3 (BCM19,20,21), W4 (CE1=BCM18), W5 (IRQ=BCM24)"),
                 ("CAN SPI0 Nets", "W8 (BCM11,10,9, CE0=BCM8, INT=BCM25) -> U9 -> U6"),
                 ("Note", "Pending physical ESD/surge & 120-ohm termination lab tests"),
             ], stroke="#22c55e")

    return c.save("03_rs485_can_and_isolation")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outputs = [build_diagram_1(), build_diagram_2(), build_diagram_3()]
    for svg_p, png_p in outputs:
        print(f"Created {svg_p.relative_to(ROOT)} and {png_p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
