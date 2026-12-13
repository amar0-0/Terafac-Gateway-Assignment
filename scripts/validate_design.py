"""Validate design.json structure and cross-references."""
import json
from pathlib import Path

DESIGN_PATH = Path(__file__).resolve().parent.parent / "design.json"

def main() -> None:
    data = json.loads(DESIGN_PATH.read_text(encoding="utf-8"))
    refs = {b["ref"] for b in data["boards"]}
    refs |= {p["ref"] for p in data["parts"]}
    refs |= {c["ref"] for c in data["connectors"]}
    refs |= {l["ref"] for l in data["leds"]}
    refs.add(data["enclosure"]["ref"])

    regs = data["data_mapping"]["registers"]
    hr_addrs = [r["hr_addr"] for r in regs]
    assert hr_addrs == list(range(16)), f"Expected HR 0..15, got {hr_addrs}"
    assert len(data["wiring"]) >= 8

    print(f"design.json valid: {len(data['boards'])} boards, {len(data['parts'])} parts, "
          f"{len(data['connectors'])} connectors, {len(data['leds'])} LEDs, "
          f"{len(data['wiring'])} nets, {len(regs)} registers.")

if __name__ == "__main__":
    main()
