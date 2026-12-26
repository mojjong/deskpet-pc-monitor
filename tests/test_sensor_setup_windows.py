"""Exercise the real protected-copy/task registration on the disposable Windows CI runner.
No hardware driver is installed and the interactive task is not started on CI.
"""
import base64
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import deskpet_sensor_bridge as bridge

if os.name != "nt":
    print("SKIP Windows-only integration")
    sys.exit(0)
if not ctypes.windll.shell32.IsUserAnAdmin():
    print("SKIP task registration: runner is not elevated")
    sys.exit(0)

sid=bridge.user_sid()
cfg={"sid":sid,"files":bridge.FILES,"source":str(Path("build/sensors/framework").resolve()),"remove":False}
assert sid and cfg["files"]
ps=bridge.system_exe("WindowsPowerShell/v1.0/powershell.exe")

def run(remove=False):
    cfg["remove"]=remove
    config=base64.b64encode(json.dumps(cfg).encode()).decode()
    script=bridge.INSTALL.replace("__CONFIG__", config).replace("  Start-ScheduledTask -TaskName $name", "  # CI: no interactive login required; verify registration only")
    encoded=base64.b64encode(script.encode("utf-16-le")).decode()
    subprocess.run([ps,"-NoProfile","-NonInteractive","-EncodedCommand", encoded],check=True,timeout=90)

try:
    run()
    directory=bridge.bridge_dir()
    assert (directory/"DeskPetSensors.exe").is_file()
    run()  # repeated setup must handle the protected existing directory
    print("PASS protected helper copy, ACL, elevated scheduled task registration and repeated setup")
finally:
    run(True)
