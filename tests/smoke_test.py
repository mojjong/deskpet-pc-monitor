"""End-to-end localhost smoke test for source or packaged Windows executable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def request(base, path, data=None, token=None):
    headers = {}
    if data is not None:
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=3) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def stop(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        # Kill the onefile bootloader and its child process.
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def launch(command, data_dir, tray=False):
    health = data_dir / 'tray-health'
    health.unlink(missing_ok=True)
    mode = ['--update-health-file', str(health)] if tray else ['--console']
    log = data_dir / "startup-test.log"
    log.unlink(missing_ok=True)
    proc = subprocess.Popen(
        [*command, "--bind", "127.0.0.1", "--port", "0", "--no-gpu", *mode,
         "--lhm-url", "", "--data-dir", str(data_dir), "--diagnostic-output",str(log)],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"Agent exited with status {proc.returncode} before listening")
            try: output=log.read_text(encoding="utf-8",errors="replace")
            except OSError: output=""
            match = re.search(r"(http://127\.0\.0\.1:\d+)/#pair=([A-Z0-9]+)", output)
            if match and (not tray or health.exists()):
                return proc, match.group(1), match.group(2)
            time.sleep(.2)
        raise RuntimeError("Agent did not signal readiness: "+output[-1500:])
    except BaseException:
        stop(proc)
        raise


def check_desktop(command, data_dir, base, token):
    # Actual Win32 visibility and close/reopen flow, not a mocked Tk callback.
    import ctypes
    user32=ctypes.windll.user32
    user32.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p]
    user32.FindWindowW.restype=ctypes.c_void_p
    user32.IsWindowVisible.argtypes=[ctypes.c_void_p]
    user32.PostMessageW.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_void_p,ctypes.c_void_p]
    def wait_visibility(expected):
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            hwnd=user32.FindWindowW(None,"DeskPet Agent")
            if hwnd and bool(user32.IsWindowVisible(hwnd)) == expected:
                return hwnd
            time.sleep(.2)
        raise RuntimeError(f"Dashboard visibility did not become {expected}")
    hwnd=wait_visibility(True)
    user32.PostMessageW(hwnd,0x0010,None,None) # WM_CLOSE / X
    wait_visibility(False)
    wait_metrics(base,token)
    duplicate=subprocess.Popen([*command,"--data-dir",str(data_dir)],cwd=ROOT)
    try:
        duplicate.wait(timeout=20)
        assert duplicate.returncode==0
        wait_visibility(True)
        wait_metrics(base,token)
    finally:
        stop(duplicate)
    print("PASS native dashboard X hides to tray, duplicate launch reopens, metrics remain LIVE")


def wait_metrics(base, token):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        status, body = request(base, "/api/v1/metrics", token=token)
        if status == 200:
            result = json.loads(body)
            assert result["v"] == 1
            assert isinstance(result["cpu"]["usage_pct"], (int, float))
            assert result["gpus"] == []
            assert result["gpu_status"] == "disabled"
            return result
        assert status == 503, f"Unexpected metrics status: {status}"
        time.sleep(0.25)
    raise RuntimeError("Metrics sampler did not become ready")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--tray", action="store_true")
    args = parser.parse_args()
    if args.exe and os.name=="nt":
        import struct
        with args.exe.open("rb") as exe_file:
            exe_file.seek(0x3c)
            pe=struct.unpack("<I",exe_file.read(4))[0]
            exe_file.seek(pe+24+68)
            subsystem=struct.unpack("<H",exe_file.read(2))[0]
            assert subsystem==2, "Expected Windows GUI subsystem, not console EXE"
    cmd = [str(args.exe.resolve())] if args.exe else [sys.executable, str(ROOT / "deskpet_agent.py")]
    with tempfile.TemporaryDirectory(prefix="deskpet-smoke-") as tmp:
        data_dir = Path(tmp)
        proc, base, pair = launch(cmd, data_dir, args.tray)
        try:
            status, page = request(base, "/")
            assert status == 200 and page == (ROOT / "index.html").read_bytes()
            assert request(base, "/api/v1/metrics")[0] == 401
            status, body = request(base, "/api/v1/pair", {"code": pair, "device_name": "ci-smoke-test"})
            assert status == 200
            token = json.loads(body)["token"]
            assert request(base, "/api/v1/pair", {"code": pair})[0] == 403
            data = (data_dir / "devices.json").read_text(encoding="utf-8")
            assert token not in data
            assert hashlib.sha256(token.encode()).hexdigest() in data
            first = wait_metrics(base, token)
            time.sleep(1.2)
            second = wait_metrics(base, token)
            assert second["seq"] > first["seq"]
            print("PASS bundled HTML, auth required, single-use pairing, hash-only persistence, live metrics")
            if args.tray and args.exe and os.name=="nt":
                check_desktop(cmd,data_dir,base,token)
        finally:
            stop(proc)
        proc, base, _ = launch(cmd, data_dir, args.tray)
        try:
            wait_metrics(base, token)
            print("PASS persistent token after agent restart")
        finally:
            stop(proc)
        subprocess.run([*cmd, "--data-dir", str(data_dir), "--revoke-devices", "--diagnostic-output", str(data_dir/"revoke-test.log")],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        proc, base, _ = launch(cmd, data_dir, args.tray)
        try:
            assert request(base, "/api/v1/metrics", token=token)[0] == 401
            print("PASS server-side credential revocation")
        finally:
            stop(proc)


if __name__ == "__main__":
    main()

