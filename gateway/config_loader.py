"""Load unified hardware, mapping, and network configuration from design.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DESIGN_PATH = ROOT_DIR / "design.json"


def load_design(path: Path | str | None = None) -> dict[str, Any]:
    target = Path(path) if path else DESIGN_PATH
    return json.loads(target.read_text(encoding="utf-8"))
