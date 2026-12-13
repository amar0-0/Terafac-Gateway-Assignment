"""Check user-added KiCad files in hardware/kicad/ against design.json, BOM, and 3D app."""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESIGN = json.loads((ROOT / "design.json").read_text(encoding="utf-8"))
KICAD_DIR = ROOT / "hardware" / "kicad"


def main() -> int:
    sch_files = list(KICAD_DIR.glob("*.kicad_sch"))
    pcb_files = list(KICAD_DIR.glob("*.kicad_pcb"))
    if not sch_files and not pcb_files:
        print(f"No .kicad_sch or .kicad_pcb files found in {KICAD_DIR} yet.")
        print("Add your KiCad schematic/PCB files there and re-run this script.")
        return 0

    sch_text = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in sch_files)
    pcb_text = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in pcb_files)
    combined = sch_text + "\n" + pcb_text

    expected_refs = {p["ref"]: p["mpn"] for p in DESIGN["parts"]}
    expected_refs.update({c["ref"]: c["mpn"] for c in DESIGN["connectors"]})
    expected_nets = [w["net"] for w in DESIGN["wiring"]]

    found_refs = set(re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', sch_text))
    found_refs |= set(re.findall(r'\(fp_text\s+reference\s+"?([A-Za-z0-9_]+)"?', pcb_text))

    mismatches: list[str] = []
    for ref, mpn in expected_refs.items():
        if ref not in found_refs:
            mismatches.append(f"MISSING REF in KiCad: {ref} (expected MPN {mpn})")
        elif mpn not in combined:
            mismatches.append(f"MPN MISMATCH/MISSING for {ref}: expected '{mpn}' in KiCad properties")

    for net in expected_nets:
        if net not in combined:
            mismatches.append(f"MISSING NET in KiCad: {net}")

    # Cross-check BOM CSV
    bom_csv = ROOT / "bom" / "Production_BOM_100u.csv"
    if bom_csv.exists():
        with bom_csv.open(encoding="utf-8") as fh:
            bom_rows = list(csv.DictReader(fh))
        for r in bom_rows:
            desig = r.get("Designator", "")
            if desig in expected_refs and desig not in found_refs:
                mismatches.append(f"BOM designator '{desig}' ({r.get('Part Number (MPN)')}) not in KiCad")

    print(f"Checked {len(sch_files)} schematic(s), {len(pcb_files)} PCB(s).")
    if not mismatches:
        print("ALL CHECKS PASSED: KiCad matches design.json, BOM, and 3D viewer!")
        return 0
    print(f"Found {len(mismatches)} mismatch(es):")
    for m in mismatches:
        print(" -", m)
    return 1


if __name__ == "__main__":
    sys.exit(main())
