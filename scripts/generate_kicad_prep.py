"""Generate Phase 7 hardware deliverables from design.json (NO KiCad schematic files created)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESIGN = json.loads((ROOT / "design.json").read_text(encoding="utf-8"))
HW_DIR = ROOT / "hardware"


def write_wiring_table() -> None:
    lines = [
        "# Pin-to-Pin Wiring Table (`TRFC-GW-PI4-01`)",
        "",
        "Generated directly from `design.json` for **Raspberry Pi 4 Model B + Waveshare RS485 CAN HAT (B)**.",
        "Official HAT reference: https://www.waveshare.com/wiki/RS485_CAN_HAT_(B)",
        "",
        "## 1. Inter-Board & Fieldbus Net Table",
        "",
        "| Net ID | Net Name | From Pin / Block | To Pin / Block | Signal / Role |",
        "|---|---|---|---|---|",
    ]
    for w in DESIGN["wiring"]:
        lines.append(f"| `{w['id']}` | `{w['net']}` | {w['from']} | {w['to']} | {w['signal']} |")

    lines += [
        "",
        "## 2. Connector Pinouts (`J1`–`J6`)",
        "",
    ]
    for c in DESIGN["connectors"]:
        lines.append(f"### `{c['ref']}` — {c['name']} (`{c['mpn']}`)")
        lines.append(f"- **Purpose:** {c['purpose']}")
        lines.append(f"- **BOM Line:** `{c.get('bom_line', 'N/A')}`")
        lines.append(f"- **Nets:** {', '.join(c.get('nets', []))}")
        lines.append("")
        lines.append("| Pin | Signal / Mapping |")
        lines.append("|---|---|")
        for pin, sig in c["pinout"].items():
            lines.append(f"| `{pin}` | {sig} |")
        lines.append("")

    lines += [
        "## 3. Circuit & Layout Details Pending Physical Validation",
        "- `100 ohm` differential pair impedance control on RGMII (`U1`–`U2`) and MDI (`U2`–`J2` RJ45).",
        "- `120 ohm` RS-485 (`J3`) and CAN (`J4`) bus termination & IEC 61000-4-2 / 4-5 ESD/surge testing on `D1`/`D2`.",
        "- Thermal rise of `U7` (8–28V to 5V buck) inside sealed `ENC1` (`CBRPI-DR-4-CLR`) at full Pi 4 CPU + HAT load.",
        "- Exact manufacturer MPNs on Waveshare HAT (B) buck regulator (`U7`), digital isolators (`U8`, `U9`, `U10`), TVS diodes (`D1`, `D2`), and Sheet 2 passives/crystals (`C1`–`C16`, `R1`–`R7`, `F1`, `L1`, `X1`–`X2`) against physical PCB inspection.",
    ]
    (HW_DIR / "wiring_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_wiring_svg() -> None:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="680" viewBox="0 0 1120 680" font-family="Segoe UI, Arial, sans-serif">
  <rect width="1120" height="680" fill="#0f172a"/>
  <text x="24" y="34" fill="#f8fafc" font-size="20" font-weight="bold">TRFC-GW-PI4-01 — Pin-to-Pin Block &amp; Wiring Diagram (from design.json)</text>
  <text x="24" y="56" fill="#94a3b8" font-size="13">Raspberry Pi 4 Model B (BRD1) &lt;-&gt; J1 40-Pin GPIO &lt;-&gt; Waveshare RS485 CAN HAT (B) (BRD2)</text>

  <!-- BRD1: Raspberry Pi 4 -->
  <rect x="30" y="90" width="300" height="470" rx="10" fill="#14532d" stroke="#22c55e" stroke-width="2"/>
  <text x="48" y="118" fill="#dcfce7" font-size="16" font-weight="bold">BRD1: Raspberry Pi 4 Model B</text>
  <text x="48" y="138" fill="#86efac" font-size="12">U1: BCM2711 | U2: BCM54213PE GbE PHY</text>

  <rect x="48" y="160" width="264" height="75" rx="6" fill="#0f172a" stroke="#38bdf8"/>
  <text x="60" y="182" fill="#38bdf8" font-size="13" font-weight="bold">J2: RJ45 1000BASE-T (ETH_MDI / W10)</text>
  <text x="60" y="202" fill="#e2e8f0" font-size="11">Pins 1,2 (DA+/-), 3,6 (DB+/-), 4,5,7,8</text>
  <text x="60" y="220" fill="#94a3b8" font-size="11">eth0: ENIP TCP 44818 / UDP 2222 | MB TCP 502</text>

  <rect x="48" y="255" width="264" height="90" rx="6" fill="#0f172a" stroke="#38bdf8"/>
  <text x="60" y="277" fill="#38bdf8" font-size="13" font-weight="bold">J6: USB-C &amp; Debug Console (W11)</text>
  <text x="60" y="297" fill="#e2e8f0" font-size="11">Pin 8: BCM 14 UART_TXD0 (115200 8N1)</text>
  <text x="60" y="314" fill="#e2e8f0" font-size="11">Pin 10: BCM 15 UART_RXD0</text>
  <text x="60" y="331" fill="#94a3b8" font-size="11">USB-C 5V Bench | microSD Boot Slot</text>

  <rect x="48" y="370" width="264" height="165" rx="6" fill="#0f172a" stroke="#fbbf24"/>
  <text x="60" y="392" fill="#fbbf24" font-size="13" font-weight="bold">J1: 40-Pin GPIO Header (SSQ-120-03-G-D)</text>
  <text x="60" y="414" fill="#e2e8f0" font-size="11">Pins 2,4: 5V_SYS | Pins 1,17: 3V3 | GND: 6,9,14...</text>
  <text x="60" y="434" fill="#f59e0b" font-size="11">SPI1 (RS485): P40=BCM21, P38=20, P35=19, P12=18</text>
  <text x="60" y="452" fill="#f59e0b" font-size="11">RS485 IRQ (INT_1): Pin 18 = BCM 24</text>
  <text x="60" y="476" fill="#a78bfa" font-size="11">SPI0 (CAN): P23=BCM11, P19=10, P21=9, P24=8</text>
  <text x="60" y="494" fill="#a78bfa" font-size="11">CAN INT (INT_0): Pin 22 = BCM 25</text>

  <!-- Inter-board wiring arrows -->
  <line x1="330" y1="414" x2="430" y2="175" stroke="#22c55e" stroke-width="3"/>
  <text x="336" y="280" fill="#4ade80" font-size="11" font-weight="bold">W2: 5V_SYS</text>
  <line x1="330" y1="442" x2="430" y2="290" stroke="#f59e0b" stroke-width="3"/>
  <text x="336" y="362" fill="#fbbf24" font-size="11" font-weight="bold">W3/W4/W5: SPI1+IRQ</text>
  <line x1="330" y1="485" x2="430" y2="475" stroke="#a78bfa" stroke-width="3"/>
  <text x="336" y="505" fill="#c4b5fd" font-size="11" font-weight="bold">W8: SPI0+INT_0</text>

  <!-- BRD2: Waveshare HAT B -->
  <rect x="430" y="90" width="420" height="470" rx="10" fill="#1e3a8a" stroke="#3b82f6" stroke-width="2"/>
  <text x="448" y="118" fill="#dbeafe" font-size="16" font-weight="bold">BRD2: Waveshare RS485 CAN HAT (B)</text>
  <text x="448" y="138" fill="#93c5fd" font-size="12">65 x 56.5 mm | Galvanically Isolated 2-Ch RS485 + 1-Ch CAN</text>

  <!-- Power Buck Block -->
  <rect x="448" y="155" width="380" height="70" rx="6" fill="#0f172a" stroke="#22c55e"/>
  <text x="460" y="176" fill="#4ade80" font-size="13" font-weight="bold">U7: 8-28V to 5V Buck (TPS54302 Ref) + D2 TVS (SMBJ28A)</text>
  <text x="460" y="196" fill="#e2e8f0" font-size="11">W1: J5.1 (VIN+ 24V) -&gt; Fuse/D2 -&gt; U7.3 VIN -&gt; 5V_SYS (W2)</text>
  <text x="460" y="213" fill="#94a3b8" font-size="11">Powers Pi 4 via J1 Pins 2,4 + Isolated DC-DC for Field Bus</text>

  <!-- RS485 Chain -->
  <rect x="448" y="245" width="120" height="125" rx="6" fill="#0f172a" stroke="#f59e0b"/>
  <text x="458" y="268" fill="#fbbf24" font-size="12" font-weight="bold">U3: SC16IS752</text>
  <text x="458" y="286" fill="#e2e8f0" font-size="10">SPI1-&gt;Dual UART</text>
  <text x="458" y="302" fill="#94a3b8" font-size="10">/dev/ttySC0</text>
  <text x="458" y="318" fill="#94a3b8" font-size="10">TXA/RXA + RTSA</text>
  <text x="458" y="334" fill="#94a3b8" font-size="10">CE1=18 | IRQ=24</text>

  <line x1="568" y1="305" x2="594" y2="305" stroke="#f59e0b" stroke-width="2.5"/>
  <rect x="594" y="245" width="108" height="125" rx="6" fill="#0f172a" stroke="#38bdf8"/>
  <text x="602" y="268" fill="#38bdf8" font-size="12" font-weight="bold">U8 + U10 Iso</text>
  <text x="602" y="286" fill="#e2e8f0" font-size="10">ADUM1201ARZ x2</text>
  <text x="602" y="302" fill="#94a3b8" font-size="10">U8: TXA/RXA</text>
  <text x="602" y="318" fill="#94a3b8" font-size="10">U10: RTSA-&gt;DE/RE</text>
  <text x="602" y="334" fill="#94a3b8" font-size="10">GND | ISO_GND</text>

  <line x1="702" y1="305" x2="722" y2="305" stroke="#f59e0b" stroke-width="2.5"/>
  <rect x="722" y="245" width="110" height="125" rx="6" fill="#0f172a" stroke="#f59e0b"/>
  <text x="730" y="268" fill="#fbbf24" font-size="12" font-weight="bold">U4: SP3485</text>
  <text x="730" y="286" fill="#e2e8f0" font-size="10">RS-485 Xcvr</text>
  <text x="730" y="302" fill="#e2e8f0" font-size="10">Pin 6: A (D+)</text>
  <text x="730" y="318" fill="#e2e8f0" font-size="10">Pin 7: B (D-)</text>
  <text x="730" y="334" fill="#fca5a5" font-size="10">D1: SM712 TVS</text>

  <!-- CAN Chain -->
  <rect x="448" y="400" width="120" height="135" rx="6" fill="#0f172a" stroke="#a78bfa"/>
  <text x="456" y="423" fill="#c4b5fd" font-size="12" font-weight="bold">U5: MCP2515</text>
  <text x="456" y="443" fill="#e2e8f0" font-size="10">SPI0 CAN 2.0B</text>
  <text x="456" y="460" fill="#94a3b8" font-size="10">CE0=8, INT=25</text>
  <text x="456" y="478" fill="#94a3b8" font-size="10">X1: 16MHz Osc</text>

  <line x1="568" y1="468" x2="594" y2="468" stroke="#a78bfa" stroke-width="2.5"/>
  <rect x="594" y="400" width="108" height="135" rx="6" fill="#0f172a" stroke="#38bdf8"/>
  <text x="602" y="423" fill="#38bdf8" font-size="12" font-weight="bold">U9: CAN Iso</text>
  <text x="602" y="443" fill="#e2e8f0" font-size="10">ADUM1201ARZ</text>
  <text x="602" y="460" fill="#94a3b8" font-size="10">TXCAN / RXCAN</text>
  <text x="602" y="478" fill="#94a3b8" font-size="10">GND | ISO_GND</text>

  <line x1="702" y1="468" x2="722" y2="468" stroke="#a78bfa" stroke-width="2.5"/>
  <rect x="722" y="400" width="110" height="135" rx="6" fill="#0f172a" stroke="#a78bfa"/>
  <text x="730" y="423" fill="#c4b5fd" font-size="12" font-weight="bold">U6: SN65HVD230</text>
  <text x="730" y="443" fill="#e2e8f0" font-size="10">CAN Transceiver</text>
  <text x="730" y="460" fill="#e2e8f0" font-size="10">Pin 7: CANH -&gt; J4.1</text>
  <text x="730" y="478" fill="#e2e8f0" font-size="10">Pin 6: CANL -&gt; J4.2</text>

  <!-- Field Terminals on Right -->
  <line x1="832" y1="185" x2="900" y2="185" stroke="#22c55e" stroke-width="3"/>
  <rect x="900" y="145" width="190" height="75" rx="6" fill="#052e16" stroke="#22c55e" stroke-width="2"/>
  <text x="912" y="168" fill="#4ade80" font-size="13" font-weight="bold">J5: 24V Power (1729128)</text>
  <text x="912" y="188" fill="#e2e8f0" font-size="11">1: VIN+ (8-28V DC)</text>
  <text x="912" y="205" fill="#e2e8f0" font-size="11">2: GND_IN (0V)</text>

  <line x1="832" y1="305" x2="900" y2="305" stroke="#f59e0b" stroke-width="3"/>
  <rect x="900" y="260" width="190" height="90" rx="6" fill="#451a03" stroke="#f59e0b" stroke-width="2"/>
  <text x="912" y="283" fill="#fbbf24" font-size="13" font-weight="bold">J3: RS-485 (1729131)</text>
  <text x="912" y="303" fill="#e2e8f0" font-size="11">1: RS485_0_A (D+)</text>
  <text x="912" y="320" fill="#e2e8f0" font-size="11">2: RS485_0_B (D-)</text>
  <text x="912" y="337" fill="#e2e8f0" font-size="11">3: ISO_GND | 120R Jumper</text>

  <line x1="830" y1="468" x2="900" y2="468" stroke="#a78bfa" stroke-width="3"/>
  <rect x="900" y="425" width="190" height="80" rx="6" fill="#2e1065" stroke="#a78bfa" stroke-width="2"/>
  <text x="912" y="448" fill="#c4b5fd" font-size="13" font-weight="bold">J4: CAN Bus (1729128)</text>
  <text x="912" y="468" fill="#e2e8f0" font-size="11">1: CAN_H</text>
  <text x="912" y="485" fill="#e2e8f0" font-size="11">2: CAN_L | Future CANopen</text>

  <!-- LEDs footer -->
  <rect x="30" y="585" width="1060" height="70" rx="8" fill="#1e293b" stroke="#475569"/>
  <text x="48" y="612" fill="#38bdf8" font-size="13" font-weight="bold">Virtual Telemetry Indicators (WebSocket 3D App ONLY — NOT physical parts on the Waveshare HAT):</text>
  <text x="48" y="636" fill="#e2e8f0" font-size="12">LED1: PWR (Virtual)  |  LED2: ENIP (Virtual)  |  LED3: MB_TCP (Virtual)  |  LED4: MB_RTU (Virtual)  |  LED5: FAULT (Virtual)</text>
</svg>
"""
    (HW_DIR / "wiring_diagram.svg").write_text(svg, encoding="utf-8")


def write_placement_svg() -> None:
    # Scale: 7 px per mm, origin at center (460, 360)
    scale = 7.0
    cx, cy = 460.0, 360.0

    def to_px(x_mm: float, z_mm: float) -> tuple[float, float]:
        return cx + x_mm * scale, cy + z_mm * scale

    enc = DESIGN["enclosure"]["dimensions_mm"]
    ew, eh = enc["length"] * scale, enc["width"] * scale
    ex, ey = cx - ew / 2, cy - eh / 2

    parts_svg = []
    # Boards
    for b in DESIGN["boards"]:
        bw = b["dimensions_mm"]["length"] * scale
        bh = b["dimensions_mm"]["width"] * scale
        bx, by = to_px(b["position_mm"]["x"], b["position_mm"]["z"])
        col = "#14532d" if b["ref"] == "BRD1" else "#1e3a8a"
        stroke = "#22c55e" if b["ref"] == "BRD1" else "#60a5fa"
        dash = "" if b["ref"] == "BRD1" else 'stroke-dasharray="6,4"'
        parts_svg.append(
            f'<rect x="{bx-bw/2:.1f}" y="{by-bh/2:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
            f'fill="{col}" fill-opacity="0.45" stroke="{stroke}" stroke-width="2" {dash}/>'
        )
        parts_svg.append(
            f'<text x="{bx-bw/2+6:.1f}" y="{by-bh/2+16:.1f}" fill="#f8fafc" font-size="12" font-weight="bold">{b["ref"]}: {b["mpn"]}</text>'
        )

    # Parts & Connectors
    for item in DESIGN["parts"] + DESIGN["connectors"]:
        w = item["size_mm"]["x"] * scale
        h = item["size_mm"]["z"] * scale
        px, py = to_px(item["position_mm"]["x"], item["position_mm"]["z"])
        is_conn = item["ref"].startswith("J")
        fill = "#16a34a" if is_conn else "#334155"
        stroke = "#facc15" if is_conn else "#94a3b8"
        parts_svg.append(
            f'<rect x="{px-w/2:.1f}" y="{py-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        )
        parts_svg.append(
            f'<text x="{px:.1f}" y="{py+3:.1f}" text-anchor="middle" fill="#ffffff" font-size="10" font-weight="bold">{item["ref"]}</text>'
        )

    # Virtual Telemetry Indicators (shown in legend box, NOT physical PCB footprints)
    parts_svg.append(
        '<text x="24" y="695" fill="#94a3b8" font-size="11">'
        'Virtual Indicators (LED1-LED5): software telemetry indicators in 3D viewer only — NOT physical components on Waveshare RS485 CAN HAT (B).'
        '</text>'
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="720" viewBox="0 0 960 720" font-family="Segoe UI, Arial, sans-serif">
  <rect width="960" height="720" fill="#0b1120"/>
  <text x="24" y="32" fill="#f8fafc" font-size="18" font-weight="bold">Top-Down PCB &amp; Enclosure Placement Drawing (Scale 7px = 1mm)</text>
  <text x="24" y="54" fill="#94a3b8" font-size="12">Matches design.json coordinates and Three.js 3D assembly | ENC1: {enc["length"]} x {enc["width"]} mm ({DESIGN["enclosure"]["mpn"]})</text>
  <!-- ENC1 Outline -->
  <rect x="{ex:.1f}" y="{ey:.1f}" width="{ew:.1f}" height="{eh:.1f}" rx="8" fill="#1e293b" fill-opacity="0.4" stroke="#38bdf8" stroke-width="2.5"/>
  <text x="{ex+8:.1f}" y="{ey-8:.1f}" fill="#38bdf8" font-size="12" font-weight="bold">ENC1: {DESIGN["enclosure"]["mpn"]} ({enc["length"]}x{enc["width"]} mm)</text>
  {"".join(parts_svg)}
</svg>
"""
    (HW_DIR / "placement_drawing.svg").write_text(svg, encoding="utf-8")


def write_schematic_checklist() -> None:
    lines = [
        "# KiCad Schematic Checklist (Generated from `design.json`)",
        "",
        "Use this checklist when drawing your KiCad schematics so every Reference Designator, MPN, Pin, and Net matches `design.json`, the BOM, and the 3D viewer.",
        "",
        "## Parts & Reference Designators",
        "",
        "| Ref | MPN | Board | Category | Verified | Key Nets / Pins |",
        "|---|---|---|---|---|---|",
    ]
    for p in DESIGN["parts"]:
        pins = "; ".join(f"{k}: {v}" for k, v in p["pinout"].items())
        lines.append(
            f"| `{p['ref']}` | `{p['mpn']}` | `{p['board']}` | {p['category']} | {p.get('verified_against_vendor')} | {pins} |"
        )

    lines += [
        "",
        "## Sheet 2 Passives, Fuse, Inductor & Crystals (`proposed_production.kicad_sch`)",
        "",
        "| Ref(s) | Qty | Value / Role | BOM Line | MPN / Rating Status |",
        "|---|---:|---|---|---|",
        "| `C1, C4, C7–C16` | 12 | `100 nF` boot & IC decoupling (`U3`–`U10`) | `BOM-CAP-01` | UNVERIFIED (MPN/voltage/price) |",
        "| `C2` | 1 | `1 uF` reset delay cap (`NRST`–`GND`) | `BOM-CAP-02` | UNVERIFIED (MPN/voltage/price) |",
        "| `C3` | 1 | `10 uF` (>=35V) buck input cap (`U7 Cin`) | `BOM-CAP-03` | UNVERIFIED (MPN/voltage/price) |",
        "| `C5, C6` | 2 | `22 uF` (16V) buck output caps (`U7 Cout`) | `BOM-CAP-04` | UNVERIFIED (MPN/voltage/price) |",
        "| `R1` | 1 | `100 kohm` buck feedback top (`5V_SYS`–`BUCK_FB`) | `BOM-RES-01` | UNVERIFIED (MPN/price) |",
        "| `R2` | 1 | `13.3 kohm` buck feedback bottom (`BUCK_FB`–`GND`) | `BOM-RES-02` | UNVERIFIED (MPN/price) |",
        "| `R3, R7` | 2 | `10 kohm` (`NRST` pull-up `R3`, `U10.7` `ISO_GND` pull-down `R7`) | `BOM-RES-03` | UNVERIFIED (MPN/price) |",
        "| `R4, R5` | 2 | `120 ohm` bus termination (`RS485 R4`, `CAN R5`) | `BOM-RES-04` | UNVERIFIED (MPN/price) |",
        "| `R6` | 1 | `0 ohm` jumper (`GND_IN` to `GND`) | `BOM-RES-05` | UNVERIFIED (MPN/price) |",
        "| `F1` | 1 | `2.0A` PTC resettable polyfuse (`VIN_24V_PROT`->`VIN_FUSED`) | `BOM-FUS-01` | UNVERIFIED (MPN/price) |",
        "| `L1` | 1 | `10 uH` buck power inductor (`BUCK_SW`->`5V_SYS`) | `BOM-IND-01` | UNVERIFIED (MPN/price) |",
        "| `X1` | 1 | `16 MHz` CAN crystal (`MCP2515` `CAN_OSC1/2`) | `BOM-XTAL-01` | UNVERIFIED (MPN/load caps/price) |",
        "| `X2` | 1 | UART bridge crystal (`SC16IS752` `SC_XTAL1/2`) | `BOM-XTAL-02` | UNVERIFIED (freq/MPN/load caps/price) |",
        "",
        "## Connectors",
        "",
        "| Ref | MPN | BOM Line | Nets | Pin Count / Key Pins |",
        "|---|---|---|---|---|",
    ]
    for c in DESIGN["connectors"]:
        nets = ", ".join(c.get("nets", []))
        lines.append(f"| `{c['ref']}` | `{c['mpn']}` | `{c.get('bom_line', '')}` | {nets} | {len(c['pinout'])} pin entries |")

    lines += [
        "",
        "## Required Global / Hierarchical Net Names",
        "",
    ]
    for w in DESIGN["wiring"]:
        lines.append(f"- [ ] **`{w['net']}`** (`{w['id']}`): {w['from']} → {w['to']} ({w['signal']})")

    lines += [
        "",
        "## Once You Add Your KiCad Files",
        "Place your `.kicad_sch` and `.kicad_pcb` files inside `hardware/kicad/` and run:",
        "```powershell",
        r".\.venv\Scripts\python.exe scripts\check_kicad.py",
        "```",
    ]
    (HW_DIR / "schematic_checklist.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    HW_DIR.mkdir(exist_ok=True)
    (HW_DIR / "kicad").mkdir(exist_ok=True)
    write_wiring_table()
    write_wiring_svg()
    write_placement_svg()
    write_schematic_checklist()
    print("Generated hardware/wiring_table.md, hardware/wiring_diagram.svg, hardware/placement_drawing.svg, hardware/schematic_checklist.md")


if __name__ == "__main__":
    main()
