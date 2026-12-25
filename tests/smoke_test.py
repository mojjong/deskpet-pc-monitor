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
    proc = subprocess.Popen(
        [*command, "--bind", "127.0.0.1", "--port", "0", "--no-gpu", *mode,
         "--lhm-url", "", "--data-dir", str(data_dir)],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    lines = queue.Queue()

    def reader():
        for line in proc.stdout:
            lines.put(line)

    threading.Thread(target=reader, daemon=True).start()
    try:
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"Agent exited with status {proc.returncode} before listening")
            try:
                line = lines.get(timeout=0.25)
            except queue.Empty:
                continue
            match = re.search(r"(http://127\.0\.0\.1:\d+)/#pair=([A-Z0-9]+)", line)
            if match:
                if tray:
                    while not health.exists() and time.monotonic() < deadline:
                        if proc.poll() is not None:
                            raise RuntimeError('Tray process exited')
                        time.sleep(.2)
                    if not health.exists():
                        raise RuntimeError('Tray did not signal readiness')
                return proc, match.group(1), match.group(2)
        raise RuntimeError("Agent did not print its local connection URL")
    except BaseException:
        stop(proc)
        raise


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
        finally:
            stop(proc)
        proc, base, _ = launch(cmd, data_dir, args.tray)
        try:
            wait_metrics(base, token)
            print("PASS persistent token after agent restart")
        finally:
            stop(proc)
        subprocess.run([*cmd, "--data-dir", str(data_dir), "--revoke-devices"],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        proc, base, _ = launch(cmd, data_dir, args.tray)
        try:
            assert request(base, "/api/v1/metrics", token=token)[0] == 401
            print("PASS server-side credential revocation")
        finally:
            stop(proc)


if __name__ == "__main__":
    main()
