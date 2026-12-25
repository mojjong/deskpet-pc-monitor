import os, re
from pathlib import Path
text = Path("android/app/build.gradle.kts").read_text(encoding="utf-8")
version = re.search(r'versionName = "([^"]+)"', text).group(1)
pin = os.environ.get("DESKPET_CERT_SHA256", "").lower()
if not re.fullmatch(r"[0-9a-f]{64}", pin):
    raise SystemExit("Persistent release certificate fingerprint is missing")
Path("deskpet_build_info.py").write_text(f"VERSION = {version!r}\nSIGNER_SHA256 = {pin!r}\n", encoding="utf-8")
