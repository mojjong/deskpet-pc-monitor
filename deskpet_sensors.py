"""Read-only CPU helper and opt-in pinned official PawnIO installer."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from deskpet_sensor_bridge import bridge_read

def is_admin():
    if os.name != "nt": return False
    import ctypes
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError: return False


DRIVER_URL = "https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe"
DRIVER_SHA256 = "1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032"
DRIVER_SIZE = 3410960

def helper_paths():
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "sensors"
    candidates = [base / "framework" / "DeskPetSensors.exe", base / "DeskPetSensors.exe"]
    return [p for p in candidates if p.is_file()] if os.name == "nt" else []

def helper_path():
    return next(iter(helper_paths()), None)

def driver_installed():
    if os.name != "nt":
        return None
    import winreg
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO",
                    0, winreg.KEY_READ | view) as key:
                if winreg.QueryValueEx(key, "DisplayVersion")[0]:
                    return True
        except FileNotFoundError:
            continue
        except OSError:
            return None
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\PawnIO"):
            return True   # a shared driver may be registered without an uninstall record
    except FileNotFoundError:
        return False
    except OSError:
        return None

def parse_reading(line):
    try:
        obj = json.loads(line)
        status = obj.get("status")
        if status not in ("ok", "driver_missing", "unavailable"):
            return None
        t, label = obj.get("temp_c"), obj.get("label")
        if status == "ok":
            if type(t) not in (int, float) or not math.isfinite(t) or not 5 <= t <= 120:
                return None
            return float(t), str(label or "CPU")[:100], status
        return None, None, status
    except (ValueError, TypeError, AttributeError):
        return None

class SensorReader:
    def __init__(self, path=None):
        self.paths = [path] if path is not None else helper_paths()
        self.index = 0
        self.path = self.paths[0] if self.paths else None
        self.bad_samples = 0
        self.reason = 'not_bundled' if not self.path else 'waiting'
        self.lock = threading.Lock()
        self.proc = None
        self.latest = None
        self.started = self.received = 0.0
        self.next_start = 0.0
        self.active_event = None

    def _signal_active(self):
        if self.active_event is not None: return
        import ctypes
        try:
            k = ctypes.windll.kernel32
            k.CreateEventW.restype = ctypes.c_void_p
            k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
            self.active_event = k.CreateEventW(None, 1, 1, r"Local\DeskPetSensorActive-v1") or None
        except (OSError, AttributeError): pass

    def _read_lines(self, proc):
        try:
            for line in proc.stdout:
                result = parse_reading(line)
                if result is not None:
                    with self.lock:
                        if self.proc is not proc:
                            return
                        self.latest, self.received = result, time.monotonic()
                        self.bad_samples = self.bad_samples + 1 if result[2] == 'unavailable' else 0
                        self.reason = result[2]
        except (OSError, ValueError):
            pass
        finally:
            try: proc.stdout.close()
            except OSError: pass

    def _close_locked(self):
        proc, self.proc = self.proc, None
        self.latest, self.received = None, 0.0
        self.bad_samples = 0
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                try: proc.kill()
                except OSError: pass

    def close(self):
        with self.lock:
            self._close_locked()
            if self.active_event is not None:
                import ctypes
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self.active_event))
                self.active_event = None

    def restart(self):
        with self.lock:
            self._close_locked()
            self.next_start = 0.0
            self.index = 0
            self.path = self.paths[0] if self.paths else None
            self.reason = 'waiting'

    def _switch_locked(self):
        if self.index + 1 >= len(self.paths):
            return False
        self._close_locked()
        self.index += 1
        self.path = self.paths[self.index]
        self.next_start = 0.0
        self.reason = 'runtime_fallback'
        return True

    def read(self):
        if os.name == "nt":
            self._signal_active()
            bridge = bridge_read()
            if bridge is not None and bridge[2] == "ok":
                with self.lock:
                    self._close_locked()
                return bridge
        if not self.path:
            return None, None, "not_bundled"
        if os.name == "nt" and driver_installed() is True and not is_admin():
            with self.lock:
                self._close_locked()
            return None, None, "permission_required"
        with self.lock:
            now = time.monotonic()
            if self.proc is not None and self.bad_samples >= 3 and self.index + 1 < len(self.paths):
                self._switch_locked()
            if self.proc is not None and self.bad_samples >= 3 and self.index + 1 >= len(self.paths):
                self._close_locked()
                self.reason = 'unavailable'
                self.next_start = now + 60
            if self.proc is not None and (self.proc.poll() is not None or now - (self.received or self.started) > 15):
                if not self._switch_locked():
                    self._close_locked()
                    self.reason = 'helper_exit_or_timeout'
                    self.next_start = now + 15
            if self.proc is None and now >= self.next_start:
                try:
                    self.proc = subprocess.Popen([str(self.path), "--parent", str(os.getpid())],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, cwd=str(self.path.parent),
                        text=True, encoding="utf-8", errors="replace",
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    self.started = now
                    threading.Thread(target=self._read_lines, args=(self.proc,), daemon=True).start()
                except OSError:
                    self.reason = 'helper_launch_failed'
                    if not self._switch_locked(): self.next_start = now + 30
            if self.latest and now - self.received <= 10:
                return self.latest
            return None, None, self.reason

def needs_driver(status, source, installed):
    return status == "driver_missing" and source not in ("embedded_lhm", "lhm") and installed is False

def install_driver():
    if driver_installed() is not False:
        raise RuntimeError("드라이버가 이미 설치되었거나 설치 상태를 확인할 수 없습니다.")
    with tempfile.TemporaryDirectory(prefix="deskpet-pawnio-") as tmp:
        path = Path(tmp) / "PawnIO_setup.exe"
        digest = hashlib.sha256()
        total = 0
        req = urllib.request.Request(DRIVER_URL, headers={"User-Agent": "DeskPetAgent"})
        with urllib.request.urlopen(req, timeout=20) as response, path.open("wb") as out:
            while True:
                chunk = response.read(65536)
                if not chunk: break
                total += len(chunk)
                if total > DRIVER_SIZE: raise RuntimeError("설치 파일 크기 검증 실패")
                digest.update(chunk)
                out.write(chunk)
        if total != DRIVER_SIZE or digest.hexdigest() != DRIVER_SHA256:
            raise RuntimeError("공식 설치 파일 SHA-256 검증 실패")
        ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        env = dict(os.environ, DESKPET_PAWNIO_INSTALLER=str(path))
        command = "$ErrorActionPreference='Stop'; $p=$env:DESKPET_PAWNIO_INSTALLER; " \
                  "if ((Get-AuthenticodeSignature -LiteralPath $p).Status -ne 'Valid') { exit 3 }; " \
                  "$r=Start-Process -FilePath $p -Verb RunAs -Wait -PassThru; exit $r.ExitCode"
        result = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command", command],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=600)
        if result.returncode != 0 or driver_installed() is not True:
            raise RuntimeError("공식 드라이버 설치를 완료하지 못했습니다 (취소/서명/설치 상태 확인).")


