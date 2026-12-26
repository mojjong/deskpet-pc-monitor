"""Pin the exact Framework helper files in the frozen Agent, not in its writable extraction directory."""
import hashlib
from pathlib import Path
import re

root = Path("build/sensors/framework")
files = {}
for p in sorted(root.rglob("*")):
    if p.is_dir():
        continue
    if p.suffix.lower() == ".pdb":
        continue
    name = p.relative_to(root).as_posix()
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) and part not in (".", "..") for part in name.split("/")):
        raise SystemExit(f"Unexpected helper filename: {p}")
    files[name] = hashlib.sha256(p.read_bytes()).hexdigest()
if "DeskPetSensors.exe" not in files or not any("LibreHardwareMonitor" in name for name in files):
    raise SystemExit("Framework helper incomplete")
Path("deskpet_sensor_manifest.py").write_text("FILES = " + repr(files) + "\n", encoding="utf-8")
