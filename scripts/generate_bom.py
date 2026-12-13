"""Generate Prototype & Production BOM spreadsheets (.xlsx and .csv) synchronized with design.json."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
DESIGN = json.loads((ROOT / "design.json").read_text(encoding="utf-8"))
BOM_DIR = ROOT / "bom"

# Only exact product/datasheet URLs verified HTTP 200 in this session are included;
# rows without an opened exact product/supplier URL are explicitly marked UNVERIFIED.
WS_SCHEMATIC = "https://files.waveshare.com/upload/c/cb/RS485-CAN-HAT-B-schematic.pdf"
WS_WIKI = "https://www.waveshare.com/wiki/RS485_CAN_HAT_(B)"
SP3485_PDF = "https://files.waveshare.com/upload/3/36/SP3481_SP3485.pdf"
SN65HVD230_PDF = "https://files.waveshare.com/upload/8/82/SN65HVD230.pdf"
MCP2515_PDF = "https://files.waveshare.com/upload/8/83/MCP2515.pdf"
TPS54302_PDF = "https://www.ti.com/lit/ds/symlink/tps54302.pdf"
HDR15_URL = "https://www.meanwell.com/webapp/product/search.aspx?prod=HDR-15"

PROTOTYPE_ROWS = [
    ("BOM-BRD-01", "BRD1", "RPI4-MODBP-4GB", 1, "Main Host SBC (BCM2711 Quad A72, 4GB RAM, GbE)",
     "UNVERIFIED", "UNVERIFIED", 55.00, "RPI4-MODBP-2GB / CM4 + Carrier", "UNVERIFIED (approx $55-$67.50; exact link blocked 403)"),
    ("BOM-BRD-02", "BRD2", "RS485-CAN-HAT-B (SKU 23227)", 1, "Isolated 2-ch RS485 (SC16IS752+SP3485) + 1-ch CAN (MCP2515+SN65HVD230) + 8-28V Buck",
     WS_SCHEMATIC, WS_WIKI, 21.99, "Custom carrier PCB (see Production BOM)", "VERIFIED (Waveshare wiki/schematic opened; $21.99)"),
    ("BOM-ENC-01", "ENC1", "CBRPI-DR-4-CLR", 1, "CamdenBoss Pi 4 DIN-Rail Enclosure (Clear Lid, HAT clearance; side cutouts concept-mod)",
     "UNVERIFIED", "UNVERIFIED", 16.00, "Phoenix Contact 2202874", "UNVERIFIED (MPN found via search; direct page 404)"),
    ("BOM-CONN-01", "J1", "SSQ-120-03-G-D", 1, "40-pin (2x20) 2.54mm GPIO stacking header (included/mounted on BRD2)",
     WS_WIKI, "UNVERIFIED", 0.00, "Generic 2x20 female stacking header", "UNVERIFIED (included on BRD2; Samtec PDF 403)"),
    ("BOM-CONN-02", "J2,CBL1", "RPI4-RJ45-MAG + CAT6-PATCH-1M", 1, "RJ45 GbE port integrated on BRD1 + 1m Shielded Cat6 patch cable",
     "UNVERIFIED", "UNVERIFIED", 4.00, "Any TIA-568 Cat5e/Cat6 cable", "UNVERIFIED (RJ45 on BRD1; cable price estimate)"),
    ("BOM-CONN-03", "J3", "1729131", 1, "3-pin RS-485 terminal integrated on BRD2 (Ref: Phoenix MKDSN 1,5/3-5,08)",
     WS_SCHEMATIC, "UNVERIFIED", 0.00, "OSTTA034163", "UNVERIFIED (included on BRD2; Phoenix link 403)"),
    ("BOM-CONN-04", "J4", "1729128", 1, "2-pin CAN terminal integrated on BRD2 (Ref: Phoenix MKDSN 1,5/2-5,08)",
     WS_SCHEMATIC, "UNVERIFIED", 0.00, "OSTTA024163", "UNVERIFIED (included on BRD2; Phoenix link 403)"),
    ("BOM-CONN-05", "J5", "1729128", 1, "2-pin 8-28V power terminal integrated on BRD2 (Ref: Phoenix MKDSN 1,5/2-5,08)",
     WS_SCHEMATIC, "UNVERIFIED", 0.00, "OSTTA024163", "UNVERIFIED (included on BRD2; Phoenix link 403)"),
    ("BOM-CONN-06", "J6,CBL3", "USB-C-RPI4-PWR + TTL-232R-RPI", 1, "USB-C port integrated on BRD1 + USB-to-3.3V UART console cable",
     "UNVERIFIED", "UNVERIFIED", 15.00, "CP2102 USB-UART dongle + USB-C cable", "UNVERIFIED (FTDI product link 403)"),
    ("BOM-STO-01", "MECH1", "24438 (M2.5x11mm Standoff Kit)", 1, "Brass M2.5 hex standoffs & screws securing HAT BRD2 onto Pi BRD1 (4 pcs)",
     WS_WIKI, "UNVERIFIED", 1.50, "Wurth 970110244", "UNVERIFIED (included with HAT kit; estimate)"),
    ("BOM-PWR-01", "PSU1", "HDR-15-24", 1, "Mean Well 24V DC 15W DIN-rail bench power supply feeding J5",
     HDR15_URL, "UNVERIFIED", 14.00, "Any 24V DC 1A PSU", "UNVERIFIED (Mean Well page opened 200; price estimate)"),
    ("BOM-MEM-01", "MEM1", "SDSDQAB-016G", 1, "16GB Industrial/Class-10 microSD card for Raspberry Pi OS Lite 64-bit",
     "UNVERIFIED", "UNVERIFIED", 8.00, "Kingston Industrial 16GB microSD", "UNVERIFIED (estimate)"),
    ("BOM-CBL-02", "CBL2", "BELDEN-9841-1M", 1, "120-ohm shielded twisted-pair RS-485 cable (1m) on J3 (A/B/ISO_GND)",
     "UNVERIFIED", "UNVERIFIED", 3.50, "24 AWG twisted pair + drain wire", "UNVERIFIED (estimate)"),
    ("BOM-DIN-01", "DIN1", "NS 35/ 7,5 PERF 200MM", 1, "200mm 35mm DIN rail section for bench mounting ENC1",
     "UNVERIFIED", "UNVERIFIED", 4.50, "Any EN 50022 35mm DIN rail", "UNVERIFIED (estimate)"),
]

# Proposed production unit cost (@ 100 units) - NOTE: Virtual LED1-LED5 are software-only and NOT in hardware BOM.
PRODUCTION_ROWS = [
    ("BOM-BRD-01", "BRD1", "RPI4-MODBP-4GB", 1, "Main Host SBC (BCM2711, 4GB RAM, GbE)",
     "UNVERIFIED", "UNVERIFIED", 55.00, "CM4004000 (Compute Module 4 for custom carrier)", "UNVERIFIED (unit price; exact link 403)"),
    ("BOM-IC-03", "U3", "SC16IS752IPW", 1, "Dual SPI1-to-UART bridge (TSSOP-28) for /dev/ttySC0-1",
     WS_SCHEMATIC, "UNVERIFIED", 7.20, "MAX3109ETJ+ (Dual SPI UART)", "UNVERIFIED (NXP PDF 404; price estimate)"),
    ("BOM-IC-04", "U4", "SP3485EN-L/TR", 2, "3.3V RS-485 transceiver (SOIC-8), 2 channels on HAT B",
     SP3485_PDF, "UNVERIFIED", 0.65, "MAX3485ESA+ / SN65HVD72DR", "UNVERIFIED PRICE (Waveshare datasheet PDF opened 200)"),
    ("BOM-IC-05", "U5", "MCP2515-I/SO", 1, "SPI0 CAN 2.0B controller (SOIC-18) for future CANopen",
     MCP2515_PDF, "UNVERIFIED", 1.85, "MCP2518FD (CAN-FD upgrade)", "UNVERIFIED PRICE (Waveshare datasheet PDF opened 200)"),
    ("BOM-IC-06", "U6", "SN65HVD230DR", 1, "3.3V CAN bus transceiver (SOIC-8)",
     SN65HVD230_PDF, "UNVERIFIED", 0.95, "SIT65HVD230DR (Waveshare BOM alt)", "UNVERIFIED PRICE (Waveshare datasheet PDF opened 200)"),
    ("BOM-IC-07", "U7", "TPS54302DDCR", 1, "8-28V to 5V/3A synchronous buck regulator (Ref Equivalent)",
     TPS54302_PDF, "UNVERIFIED", 0.42, "LM2596S-5.0 / LMR33630", "UNVERIFIED (TI datasheet PDF opened 200; HAT IC MPN unverified)"),
    ("BOM-IC-08", "U8", "ADUM1201ARZ", 2, "Dual-channel 2.5kVrms digital isolator (Ref Equivalent)",
     "UNVERIFIED", "UNVERIFIED", 2.80, "ISO7721DR / Si8621BB-B-IS", "UNVERIFIED (ADI PDF timed out; HAT IC MPN unverified)"),
    ("BOM-PRT-01", "D1", "SM712-02HTG", 2, "Asymmetric TVS surge diode for RS-485 A/B lines (Ref Equivalent)",
     "UNVERIFIED", "UNVERIFIED", 0.20, "PSM712-LF-T7", "UNVERIFIED (HAT diode MPN unverified)"),
    ("BOM-PRT-02", "D2", "SMBJ28A", 1, "600W 28V TVS diode at DC power input J5 (Ref Equivalent)",
     "UNVERIFIED", "UNVERIFIED", 0.22, "SMAJ28A", "UNVERIFIED (HAT diode MPN unverified)"),
    ("BOM-CONN-01", "J1", "SSQ-120-03-G-D", 1, "40-pin (2x20) 2.54mm GPIO stacking header",
     WS_WIKI, "UNVERIFIED", 2.50, "Generic 2x20 female stacking header", "UNVERIFIED (Samtec PDF 403; estimate)"),
    ("BOM-CONN-02", "J2", "RPI4-RJ45-MAG", 1, "RJ45 1000BASE-T Ethernet port (integrated on BRD1)",
     "UNVERIFIED", "UNVERIFIED", 0.00, "Integrated on BRD1", "VERIFIED ON BRD1 ($0.00 separate cost)"),
    ("BOM-CONN-03", "J3", "1729131", 1, "Phoenix Contact MKDSN 1,5/3-5,08 3-pin RS-485 terminal block",
     "UNVERIFIED", "UNVERIFIED", 0.85, "OSTTA034163", "UNVERIFIED (Phoenix link 403; estimate)"),
    ("BOM-CONN-04", "J4", "1729128", 1, "Phoenix Contact MKDSN 1,5/2-5,08 2-pin CAN bus terminal block",
     "UNVERIFIED", "UNVERIFIED", 0.65, "OSTTA024163", "UNVERIFIED (Phoenix link 403; estimate)"),
    ("BOM-CONN-05", "J5", "1729128", 1, "Phoenix Contact MKDSN 1,5/2-5,08 2-pin 8-28V power terminal block",
     "UNVERIFIED", "UNVERIFIED", 0.65, "OSTTA024163", "UNVERIFIED (Phoenix link 403; estimate)"),
    ("BOM-CONN-06", "J6", "USB-C-RPI4-PWR", 1, "USB-C power & microSD slot (integrated on BRD1)",
     "UNVERIFIED", "UNVERIFIED", 0.00, "Integrated on BRD1", "VERIFIED ON BRD1 ($0.00 separate cost)"),
    ("BOM-PAS-01", "R/C/X1", "PASSIVES-KIT-HAT", 1, "16MHz + 1.8432MHz crystals, 120R term, 10uH inductor, decoupling caps, PTC fuse",
     WS_SCHEMATIC, "UNVERIFIED", 3.50, "Standard 0603/0805 R/C + 10uH inductor", "UNVERIFIED (kit placeholder; schematic PDF opened 200)"),
    ("BOM-MEM-01", "MEM1", "SDSDQAB-016G", 1, "16GB Industrial microSD card pre-flashed with gateway image",
     "UNVERIFIED", "UNVERIFIED", 6.50, "eMMC on CM4 module", "UNVERIFIED (estimate)"),
    ("BOM-ENC-01", "ENC1", "CBRPI-DR-4-CLR", 1, "CamdenBoss Pi 4 DIN-Rail Enclosure (Clear Lid, HAT clearance)",
     "UNVERIFIED", "UNVERIFIED", 13.50, "Phoenix Contact 2202874", "UNVERIFIED (direct product URL 404; estimate)"),
    ("BOM-PCB-01", "BRD2-PCB", "CUSTOM-4L-HAT-PCB", 1, "Custom 4-layer ENIG isolated fieldbus HAT PCB fab + SMT assembly (@100u)",
     WS_SCHEMATIC, "UNVERIFIED", None, "Off-the-shelf Waveshare RS485-CAN-HAT-B ($20.97 @4+)", "UNQUOTED (Requires Gerber + fab quote)"),
    ("BOM-ENC-MOD", "ENC1-MOD", "CUSTOM-CNC-CUTOUT", 1, "CNC side-panel cutout machining on CBRPI-DR-4-CLR for J3/J4/J5 terminals",
     "UNVERIFIED", "UNVERIFIED", None, "3D-printed custom bezel / custom molded lid", "UNQUOTED (Requires CNC quote)"),
]

HEADERS = [
    "BOM ID", "Designator", "Part Number (MPN)", "Qty", "Function / Description",
    "Datasheet / Reference URL", "Supplier URL", "Unit Price (USD)",
    "Line Total (USD)", "Alternative Part", "Price / Verification Status"
]


def populate_sheet(ws, rows, title_text):
    ws.title = title_text
    ws.append(HEADERS)
    hdr_fill = PatternFill("solid", fgColor="1E293B")
    hdr_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(HEADERS) + 1):
        c = ws.cell(row=1, column=col_idx)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r_idx, row in enumerate(rows, start=2):
        bom_id, desig, mpn, qty, func, ds_url, sup_url, price, alt, status = row
        ws.cell(row=r_idx, column=1, value=bom_id)
        ws.cell(row=r_idx, column=2, value=desig)
        ws.cell(row=r_idx, column=3, value=mpn)
        ws.cell(row=r_idx, column=4, value=qty)
        ws.cell(row=r_idx, column=5, value=func)
        ws.cell(row=r_idx, column=6, value=ds_url)
        ws.cell(row=r_idx, column=7, value=sup_url)
        if price is not None:
            p_cell = ws.cell(row=r_idx, column=8, value=price)
            p_cell.number_format = "$#,##0.00"
            t_cell = ws.cell(row=r_idx, column=9, value=f"=D{r_idx}*H{r_idx}")
            t_cell.number_format = "$#,##0.00"
        else:
            ws.cell(row=r_idx, column=8, value="UNQUOTED")
            ws.cell(row=r_idx, column=9, value=0.0).number_format = "$#,##0.00"
        ws.cell(row=r_idx, column=10, value=alt)
        ws.cell(row=r_idx, column=11, value=status)

    total_row = len(rows) + 2
    ws.cell(row=total_row, column=1, value="TOTAL (Quoted Items)").font = Font(bold=True)
    tot = ws.cell(row=total_row, column=9, value=f"=SUM(I2:I{total_row - 1})")
    tot.font = Font(bold=True)
    tot.number_format = "$#,##0.00"

    widths = [14, 12, 30, 6, 50, 44, 38, 16, 16, 36, 42]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w


def write_csv(path: Path, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(HEADERS)
        quoted_sum = 0.0
        for row in rows:
            bom_id, desig, mpn, qty, func, ds_url, sup_url, price, alt, status = row
            line_tot = round(qty * price, 2) if price is not None else "UNQUOTED"
            if price is not None:
                quoted_sum += qty * price
            w.writerow([bom_id, desig, mpn, qty, func, ds_url, sup_url,
                        f"{price:.2f}" if price is not None else "UNQUOTED",
                        f"{line_tot:.2f}" if isinstance(line_tot, float) else line_tot, alt, status])
        w.writerow(["TOTAL (Quoted)", "", "", "", "", "", "", "", f"{quoted_sum:.2f}", "", ""])


def main() -> None:
    BOM_DIR.mkdir(exist_ok=True)
    wb = openpyxl.Workbook()
    ws_proto = wb.active
    populate_sheet(ws_proto, PROTOTYPE_ROWS, "Prototype_BOM")

    ws_prod = wb.create_sheet()
    populate_sheet(ws_prod, PRODUCTION_ROWS, "Production_BOM_100u")

    ws_sum = wb.create_sheet("Cost_Summary")
    ws_sum.append(["Metric", "Amount (USD)", "Notes"])
    ws_sum["A1"].font = ws_sum["B1"].font = ws_sum["C1"].font = Font(bold=True)
    proto_tot_row = len(PROTOTYPE_ROWS) + 2
    prod_tot_row = len(PRODUCTION_ROWS) + 2
    ws_sum.append(["Prototype / Development Unit Cost", f"=Prototype_BOM!I{proto_tot_row}",
                   "Includes Pi 4B, Waveshare HAT (B), enclosure, 24V PSU, microSD, cables, and DIN rail."])
    ws_sum.append(["Proposed Production Unit Cost (@100u, quoted items)", f"=Production_BOM_100u!I{prod_tot_row}",
                   "Excludes 2 unquoted custom items (BOM-PCB-01, BOM-ENC-MOD). Virtual LED1-LED5 excluded (software-only)."])
    ws_sum.append(["Unquoted Items Count", 2, "BOM-PCB-01 (4L HAT PCB + SMT) and BOM-ENC-MOD (CNC cutouts)."])
    ws_sum["B2"].number_format = "$#,##0.00"
    ws_sum["B3"].number_format = "$#,##0.00"
    ws_sum.column_dimensions["A"].width = 48
    ws_sum.column_dimensions["B"].width = 18
    ws_sum.column_dimensions["C"].width = 76

    xlsx_path = BOM_DIR / "Terafac_Gateway_BOM.xlsx"
    wb.save(xlsx_path)
    write_csv(BOM_DIR / "Prototype_BOM.csv", PROTOTYPE_ROWS)
    write_csv(BOM_DIR / "Production_BOM_100u.csv", PRODUCTION_ROWS)

    proto_sum = sum(r[3] * r[7] for r in PROTOTYPE_ROWS if r[7] is not None)
    prod_sum = sum(r[3] * r[7] for r in PRODUCTION_ROWS if r[7] is not None)
    unquoted = [r[0] for r in PRODUCTION_ROWS if r[7] is None]
    print(f"Generated {xlsx_path}")
    print(f"Prototype Total (quoted): ${proto_sum:.2f} | Production Unit (quoted @100u): ${prod_sum:.2f} | Unquoted: {unquoted}")


if __name__ == "__main__":
    main()
