"""Compile Python bytecode and build reproducible Pi 4 target deployment archive in dist/."""
from __future__ import annotations

import compileall
import hashlib
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DIST = ROOT / "dist"


def main() -> None:
    DIST.mkdir(exist_ok=True)
    # 1. Bytecode compile gateway/, sim/, target/pi4/
    for folder in (ROOT / "gateway", ROOT / "sim", ROOT / "target" / "pi4"):
        ok = compileall.compile_dir(folder, force=True, quiet=1)
        assert ok, f"Bytecode compile failed in {folder}"

    # 2. Build deterministic tar.gz deployment bundle
    archive_path = DIST / "terafac-gateway-pi4-arm64.tar.gz"
    include_paths = [
        "design.json",
        "pyproject.toml",
        "README.md",
        "gateway",
        "target/pi4",
        "web",
    ]

    with tarfile.open(archive_path, "w:gz") as tar:
        for rel in include_paths:
            full = ROOT / rel
            if full.is_file():
                tar.add(full, arcname=rel)
            else:
                for p in sorted(full.rglob("*")):
                    if "__pycache__" in p.parts:
                        continue
                    tar.add(p, arcname=p.relative_to(ROOT).as_posix())

    # 3. Write SHA256SUMS.txt
    sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    sums_path = DIST / "SHA256SUMS.txt"
    sums_path.write_text(f"{sha}  {archive_path.name}\n", encoding="utf-8")

    print(f"Packaged for Pi 4 (untested on target): {archive_path.relative_to(ROOT)} ({archive_path.stat().st_size} bytes)")
    print(f"SHA256: {sha}")


if __name__ == "__main__":
    main()
