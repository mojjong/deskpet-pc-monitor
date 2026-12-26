"""DeskPet v4 LAN/Tailscale monitor agent. Python 3.10+, pip install psutil (optional: qrcode).

v4 adds one-time QR pairing with persistent per-device tokens:
  - startup prints/QR-encodes a short single-use pairing code (#pair=CODE, 5 min TTL)
  - POST /api/v1/pair exchanges it once for a random device token (only its SHA-256 is stored in
    <data-dir>/devices.json), so the phone reconnects after reopening the browser or rebooting the PC
  - GET /api/v1/metrics accepts any paired device token (and --legacy-token session token / --no-auth)
  - PyInstaller: bundled index.html is read from sys._MEIPASS when present

CPU temperature sources (in order):
  0. Embedded LibreHardwareMonitor CPU-only helper on Windows
  1. LibreHardwareMonitor / OpenHardwareMonitor Remote Web Server (http://127.0.0.1:8085/data.json)
  2. psutil.sensors_temperatures() (Linux/macOS: coretemp, k10temp, zenpower, cpu_thermal ...)
  3. Windows WMI MSAcpi_ThermalZoneTemperature via PowerShell (light, cached 5s+)
"""
import argparse
import csv
import ctypes
import hashlib
import hmac
import ipaddress
import json
import math
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import psutil
from deskpet_sensors import SensorReader, needs_driver, driver_installed, helper_paths, parse_reading
from deskpet_desktop import LOG, init_output, WindowsInstance

# LibreHardwareMonitor Remote Web Server: bind it to 127.0.0.1:8085 (loopback only, no auth on that port).
DEFAULT_LHM_URL = "http://127.0.0.1:8085/data.json"
# Tailscale uses the CGNAT range 100.64.0.0/10, but CGNAT alone is not proof of Tailscale
# (some ISPs / carrier NATs use it too) — prefer the interface named 'tailscale' when available.
TAILSCALE_NET = ipaddress.ip_network("100.64.0.0/10")
LAN_192 = ipaddress.ip_network("192.168.0.0/16")
LAN_10 = ipaddress.ip_network("10.0.0.0/8")
VIRTUAL_HINTS = ("vethernet", "wsl", "docker", "hyper-v", "vmnet", "virtualbox", "vbox",
                 "vmware", "hamachi", "zerotier", "loopback", "bluetooth", "teredo", "isatap")

PAGE = """<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DeskPet Agent Test</title>
<style>body{background:#101a20;color:#a9f6c1;font:18px monospace;padding:20px}main{max-width:600px;margin:auto}pre{white-space:pre-wrap}h1{font-size:24px}</style>
<main><h1>DeskPet / 연결 테스트</h1><h2 id="pet">연결 중</h2>
<pre id="metrics">대기 중</pre></main>
<script>
const token = new URLSearchParams(location.hash.slice(1)).get('token')
  || sessionStorage.getItem('deskpetToken');
if (token) { sessionStorage.setItem('deskpetToken',token);
  history.replaceState(null,'',location.pathname); }
let state='offline', candidate='', count=0, last=0, delay=1000;
let seq=-1, session=null, since=0;
function getState(m) {
  const cpu=m.cpu.usage_pct, ram=m.memory.usage_pct;
  const u=m.gpus.map(g=>g.usage_pct).filter(Number.isFinite);
  const t=m.gpus.map(g=>g.temp_c).concat(m.cpu.temp_c).filter(Number.isFinite);
  const gpu=Math.max(-1,...u), temp=Math.max(-1,...t);
  if(temp >= (state==='hot'?78:85)) return 'hot';
  if(cpu >= (state==='busy'?65:80) || gpu >= (state==='busy'?70:85) || ram>=90) return 'busy';
  if(m.activity.idle_s !== null && m.activity.idle_s>=300 && cpu<15 && u.every(x=>x<15)) return 'sleep';
  return 'normal';
}
function render() {
  document.querySelector('#pet').textContent=({
    offline:'OFFLINE / 대기', hot:'HOT / 부채질', busy:'BUSY / 작업',
    sleep:'SLEEP / 잠들기', normal:'NORMAL / 일상'
  })[state];
}
setInterval(()=>{if(Date.now()-last>=5000){state='offline';candidate='';count=0;render();}},500);
async function poll(){
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),2000);
  try{
    if(!token) throw Error('접속 URL의 token이 필요합니다.');
    const res=await fetch('/api/v1/metrics',{headers:{Authorization:'Bearer '+token},cache:'no-store',signal:controller.signal});
    if(!res.ok) throw Error('HTTP '+res.status);
    const m=await res.json();
    if(m.v!==1) throw Error('지원하지 않는 스키마');
    if(session!==m.session_id){session=m.session_id;seq=-1;candidate='';count=0;}
    if(m.seq!==seq){
      seq=m.seq;last=Date.now();
      const next=getState(m);
      if(next!==candidate){candidate=next;count=1;since=Date.now();}
      else count++;
      if(state==='offline' || (count>=3 && Date.now()-since >= 1800)) state=next;
      render();
      document.querySelector('#metrics').textContent=JSON.stringify(m,null,2);
    }
    delay=1000;
  }catch(e){
    document.querySelector('#metrics').textContent='연결 문제: '+e.message;
    candidate='';count=0;
    delay=Math.min(delay*2,10000);
  }finally{clearTimeout(timeout);setTimeout(poll,delay);}
}
poll();
</script></html>"""


# ---------------------------------------------------------------------------
# v4: pairing codes + persistent device tokens
# ---------------------------------------------------------------------------
PAIR_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L (easy to read from terminal)
PAIR_CODE_LENGTH = 8
PAIR_TTL_SECONDS = 300  # 5 minutes, single-use
MAX_BODY_BYTES = 4096
_devices_lock = threading.Lock()


def default_data_dir():
    """Per-user data folder: %APPDATA%\\DeskPetAgent on Windows, ~/.config/deskpet-agent elsewhere."""
    if os.name == "nt":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / "DeskPetAgent"
        return Path.home() / "AppData" / "Roaming" / "DeskPetAgent"
    return Path.home() / ".config" / "deskpet-agent"


def devices_file(data_dir):
    return Path(data_dir) / "devices.json"


def hash_token(token):
    """Raw tokens are never written to disk — only their SHA-256 hex digest."""
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def load_devices(data_dir):
    try:
        data = json.loads(devices_file(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = data.get("devices") if isinstance(data, dict) else None
    devices = []
    for entry in entries or []:
        if isinstance(entry, dict) and isinstance(entry.get("token_hash"), str) and entry["token_hash"]:
            devices.append(entry)
    return devices


def save_devices(data_dir, devices):
    directory = Path(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = devices_file(data_dir)
    tmp = directory / "devices.json.tmp"
    tmp.write_text(json.dumps({"devices": devices}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def add_device(data_dir, device_name):
    """Create a new device token; store only its hash. Returns (device_record, raw_token)."""
    token = secrets.token_urlsafe(32)  # 32 random bytes, URL-safe
    record = {
        "id": "dev-" + secrets.token_hex(4),
        "token_hash": hash_token(token),
        "name": (str(device_name or "").strip() or "unknown")[:64],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with _devices_lock:
        devices = load_devices(data_dir)
        devices.append(record)
        save_devices(data_dir, devices)
    return record, token


def find_device_by_token(data_dir, token):
    """Return the device record whose stored SHA-256 matches token (constant-time), else None."""
    if not token:
        return None
    digest = hash_token(token).encode("ascii")
    matched = None
    for device in load_devices(data_dir):
        stored = str(device.get("token_hash", "")).encode("ascii", errors="ignore")
        if hmac.compare_digest(digest, stored):
            matched = device
    return matched


def revoke_devices(data_dir):
    with _devices_lock:
        count = len(load_devices(data_dir))
        save_devices(data_dir, [])
    return count


def generate_pair_code(length=PAIR_CODE_LENGTH):
    return "".join(secrets.choice(PAIR_CODE_ALPHABET) for _ in range(length))


def normalize_pair_code(code):
    """Uppercase alphanumerics only, so 'abcd-efgh' or 'abcd efgh' typed by hand still match."""
    return "".join(ch for ch in str(code or "").strip().upper() if ch.isalnum())


class Pairing:
    """In-memory single-use pairing code. Never persisted; one code at a time."""

    def __init__(self, ttl=PAIR_TTL_SECONDS):
        self.ttl = float(ttl)
        self.lock = threading.Lock()
        self.code = None
        self.expires_at = 0.0
        self.used = False

    def issue(self):
        with self.lock:
            self.code = generate_pair_code()
            self.expires_at = time.time() + self.ttl
            self.used = False
            return self.code

    def redeem(self, code):
        """Validate and consume the code atomically. True only once, before expiry."""
        candidate = normalize_pair_code(code).encode("utf-8")
        with self.lock:
            if not self.code or self.used or time.time() > self.expires_at:
                return False
            if not hmac.compare_digest(candidate, self.code.encode("ascii")):
                return False
            self.used = True
            return True

    def status(self):
        with self.lock:
            if not self.code or self.used:
                return "used" if self.used else "none"
            return "expired" if time.time() > self.expires_at else "active"


def read_page(html_path):
    """--html if given, else bundled/app index.html (PyInstaller _MEIPASS aware), else built-in PAGE."""
    if html_path:
        return Path(html_path).read_bytes()
    candidates = []
    mei = getattr(sys, "_MEIPASS", "")
    if mei:
        candidates.append(Path(mei) / "index.html")
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).with_name("index.html"))
    try:
        candidates.append(Path(__file__).with_name("index.html"))
    except NameError:
        pass
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate.read_bytes()
        except OSError:
            continue
    return PAGE.encode("utf-8")


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def idle_seconds():
    if os.name != "nt":
        return None
    try:
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint32)]
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        tick = ctypes.windll.kernel32.GetTickCount
        tick.restype = ctypes.c_uint32
        # GetLastInputInfo is scoped to the current Windows session.
        return ((tick() - info.dwTime) & 0xFFFFFFFF) // 1000
    except Exception:
        return None


def locate_smi():
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    if os.name == "nt":
        p = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "NVIDIA Corporation" / "NVSMI" / "nvidia-smi.exe"
        if p.is_file():
            return str(p)
    return None


def read_gpus(exe):
    if not exe:
        return [], "unsupported"
    try:
        result = subprocess.run(
            [exe, "--query-gpu=index,name,utilization.gpu,temperature.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, errors="replace", timeout=1.5,
            check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        gpus = []
        for row in csv.reader(result.stdout.splitlines()):
            if len(row) != 4:
                continue
            idx, name, usage, temp = [field.strip() for field in row]
            gpus.append({"id": "nvidia:" + idx, "name": name,
                         "usage_pct": number(usage), "temp_c": number(temp)})
        return gpus, "ok" if gpus else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return [], "unavailable"


# ---------------------------------------------------------------------------
# IP priority (Tailscale CGNAT first, then normal LAN, virtual adapters last)
# ---------------------------------------------------------------------------

def _is_tailscale_iface(name):
    n = str(name or "").lower()
    return "tailscale" in n or n.startswith("ts0")


def ip_priority(address, iface=""):
    """Smaller = preferred. 0 Tailscale, 1 LAN (192.168/10), 2 other IPv4, 9 loopback/invalid.

    Tailscale is detected by interface name ('tailscale') first, then by the CGNAT range
    100.64.0.0/10 — CGNAT alone can also be an ISP/carrier NAT, so the name wins.
    """
    try:
        ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    except ValueError:
        return 9
    if ip.version != 4 or ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
        return 9
    if _is_tailscale_iface(iface) or ip in TAILSCALE_NET:
        return 0
    if ip in LAN_192 or ip in LAN_10:
        return 1
    return 2


def ip_label(address, iface=""):
    try:
        ip = ipaddress.ip_address(str(address).split("%", 1)[0])
    except ValueError:
        return "Other"
    if ip.version == 4 and ip.is_loopback:
        return "Local"
    if ip.version == 4 and (_is_tailscale_iface(iface) or ip in TAILSCALE_NET):
        return "Tailscale"
    if ip.version == 4 and (ip in LAN_192 or ip in LAN_10 or ip in ipaddress.ip_network("172.16.0.0/12")):
        return "LAN"
    return "Other"


def _is_virtual_name(name):
    n = str(name or "").lower()
    return any(h in n for h in VIRTUAL_HINTS)


def sort_lan_ips(entries):
    """Sort IPv4 addresses by priority. entries: list of 'a.b.c.d' or (address, interface_name)."""
    items = []
    for i, entry in enumerate(entries or []):
        if isinstance(entry, (tuple, list)):
            addr = str(entry[0])
            iface = str(entry[1]) if len(entry) > 1 else ""
        else:
            addr, iface = str(entry), ""
        prio = ip_priority(addr, iface)
        if prio >= 9:
            continue
        # named 'tailscale' adapter first; virtual adapters (WSL/Docker/Hyper-V ...) demoted
        virtual = _is_virtual_name(iface) and not _is_tailscale_iface(iface)
        eff = prio + (0.5 if virtual and prio > 0 else 0)
        named_ts = 0 if _is_tailscale_iface(iface) else 1
        items.append(((eff, named_ts, i), addr))
    items.sort(key=lambda x: x[0])
    out = []
    for _, addr in items:
        if addr not in out:
            out.append(addr)
    return out


# ---------------------------------------------------------------------------
# CPU temperature readers
# ---------------------------------------------------------------------------

def _temp_ok(value):
    n = number(value)
    return n if n is not None and 5.0 <= n <= 120.0 else None


def parse_lhm_value(text):
    """Parse '45.0 °C' / '45,0 °C' into a float °C (5..120) or None."""
    if text is None:
        return None
    s = str(text).strip()
    if not s or s in ("-", "N/A"):
        return None
    for ch in ("°C", "℃", "C", "c", " "):
        s = s.replace(ch, "")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    return _temp_ok(s)


def _lhm_is_cpu_hardware(node):
    text = str(node.get("Text", "")).lower()
    img = str(node.get("ImageURL", "")).lower()
    hw_type = str(node.get("HardwareType", "")).lower()
    if any(x in text for x in ("gpu", "graphics", "radeon", "geforce", "nvidia", "arc ", "uhd")):
        return False
    if hw_type in ("2", "cpu"):
        return True
    if "cpu" in img:
        return True
    return any(h in text for h in ("ryzen", "intel", "core i", "epyc", "xeon", "threadripper",
                                   "athlon", "processor", "cpu"))


def _lhm_is_temp_group(node):
    text = str(node.get("Text", "")).lower()
    img = str(node.get("ImageURL", "")).lower()
    return "temperature" in text or "temperature" in img


def parse_lhm_json(data):
    """Return (temp_c, sensor_label) from a LibreHardwareMonitor data.json tree, or (None, None)."""
    candidates = []  # (tier, -temp, temp, label)

    def visit(node, under_cpu=False, under_temp=False):
        if not isinstance(node, dict):
            return
        children = node.get("Children") or []
        text = str(node.get("Text", "")).strip()
        if children:
            if not under_cpu and _lhm_is_cpu_hardware(node):
                for ch in children:
                    visit(ch, True, _lhm_is_temp_group(ch) or under_temp)
                return
            for ch in children:
                visit(ch, under_cpu, under_temp or (_lhm_is_cpu_hardware(node) and _lhm_is_temp_group(ch)))
            return
        if under_cpu and under_temp:
            temp = parse_lhm_value(node.get("Value"))
            if temp is None:
                return
            low = text.lower()
            if "package" in low:
                tier = 0
            elif "tctl" in low or "tdie" in low:
                tier = 1
            elif "cpu core" in low or low.startswith("core"):
                tier = 2
            elif "ccd" in low:
                tier = 3
            else:
                tier = 4
            candidates.append((tier, -temp, temp, text or "sensor"))

    root = data[-1] if isinstance(data, list) and data else data
    visit(root)
    if not candidates:
        return None, None
    candidates.sort(key=lambda c: (c[0], c[1]))
    best = candidates[0]
    return best[2], best[3]


def fetch_json(url, timeout=0.8):
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=timeout) as resp:
        raw = resp.read(4 * 1024 * 1024)
    return json.loads(raw.decode("utf-8", errors="replace"))


def read_lhm_cpu_temp(url):
    if not url:
        return None, None
    try:
        data = fetch_json(url, timeout=0.8)
    except Exception:
        return None, None
    try:
        return parse_lhm_json(data)
    except Exception:
        return None, None


def read_psutil_cpu_temp():
    fn = getattr(psutil, "sensors_temperatures", None)
    if fn is None:
        return None, None
    try:
        temps = fn() or {}
    except Exception:
        return None, None
    entries = []
    for chip, sensors in temps.items():
        chip_l = str(chip).lower()
        for sensor in sensors or []:
            label = str(getattr(sensor, "label", "") or "")
            temp = _temp_ok(getattr(sensor, "current", None))
            if temp is None:
                continue
            low = (chip_l + " " + label.lower())
            if "package" in low:
                tier = 0
            elif "tctl" in low or "tdie" in low:
                tier = 1
            elif any(k in chip_l for k in ("coretemp", "k10temp", "zenpower", "cpu_thermal",
                                           "cpu-thermal", "x86_pkg_temp", "soc_thermal")):
                tier = 2
            elif "cpu" in low:
                tier = 3
            else:
                tier = 4
            entries.append((tier, -temp, temp, f"{chip}/{label}" if label else str(chip)))
    if not entries:
        return None, None
    entries.sort(key=lambda e: (e[0], e[1]))
    return entries[0][2], entries[0][3]


class WmiThermalReader:
    """Windows MSAcpi_ThermalZoneTemperature via PowerShell. Light, cached 5s (30s after failure)."""

    def __init__(self):
        self.next_try = 0.0
        self.cached = None

    def read(self):
        if os.name != "nt":
            return None
        now = time.monotonic()
        if now < self.next_try:
            return self.cached
        temp = self._query()
        self.cached = temp
        self.next_try = now + (5.0 if temp is not None else 30.0)
        return temp

    def _query(self):
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if not ps:
            return None
        cmd = [ps, "-NoProfile", "-NonInteractive", "-Command",
               "Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature | "
               "ForEach-Object { $_.CurrentTemperature }"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                                    timeout=4.0, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError):
            return None
        best = None
        for tok in result.stdout.split():
            n = number(tok)
            if n is None or n <= 0:
                continue
            c = n / 10.0 - 273.15
            ok = _temp_ok(c)
            if ok is not None and (best is None or ok > best):
                best = ok
        return best


def describe_cpu_temp_source(source, label=None):
    if source in (None, "unavailable"):
        return ("CPU Temp source: unavailable "
                "(Tip: install LibreHardwareMonitor + Enable Remote Web Server on 127.0.0.1:8085, loopback only)")
    return f"CPU Temp source: {source}" + (f" ({label})" if label else "")


class Sampler:
    def __init__(self, stop, gpu_enabled=True, lhm_url=DEFAULT_LHM_URL, cpu_temp_enabled=True):
        self.stop = stop
        self.lock = threading.Lock()
        self.latest = None
        self.gpus = []
        self.gpu_status = "unavailable" if gpu_enabled else "disabled"
        self.gpu_sampled_at = None
        self.gpu_enabled = gpu_enabled
        self.cpu_temp_enabled = cpu_temp_enabled
        self.lhm_url = lhm_url or ""
        self.lhm_next_try = 0.0
        self.lhm_cached = (None, None)
        self.cpu_temp = None
        self.cpu_temp_source = "unavailable"
        self.cpu_temp_label = None
        self.cpu_temp_sampled_at = None
        self._reported_source = None
        self.wmi = WmiThermalReader()
        self.sensor_reader = SensorReader()
        self.sensor_status = 'not_bundled'
        self.last_driver_installed = driver_installed()
        self.session_id = secrets.token_hex(8)

    def read_cpu_temp(self):
        if not self.cpu_temp_enabled:
            return None, "unavailable", None
        temp, label, self.sensor_status = self.sensor_reader.read()
        if temp is not None:
            return temp, 'embedded_lhm', label
        if self.sensor_status == 'driver_missing':
            installed = driver_installed()
            if installed is True and self.last_driver_installed is False:
                self.sensor_reader.restart()
                self.sensor_status = 'waiting'
            self.last_driver_installed = installed
        if self.lhm_url:
            now = time.monotonic()
            if now >= self.lhm_next_try:
                self.lhm_cached = read_lhm_cpu_temp(self.lhm_url)
                self.lhm_next_try = now + (3 if self.lhm_cached[0] is not None else 15)
            temp, label = self.lhm_cached
            if temp is not None:
                return temp, "lhm", label
        temp, label = read_psutil_cpu_temp()
        if temp is not None:
            return temp, "psutil", label
        temp = self.wmi.read()
        if temp is not None:
            return temp, "wmi", "WMI ThermalZone"
        return None, "unavailable", None

    def cpu_driver_needed(self):
        return needs_driver(self.sensor_status, self.cpu_temp_source, driver_installed())

    def cpu_temp_loop(self):
        while not self.stop.is_set():
            started = time.monotonic()
            temp, source, label = self.read_cpu_temp()
            with self.lock:
                self.cpu_temp = temp
                self.cpu_temp_source = source
                self.cpu_temp_label = label
                self.cpu_temp_sampled_at = datetime.now(timezone.utc).isoformat()
            key = (source, label, self.sensor_status)
            if self._reported_source is None or key != self._reported_source:
                self._reported_source = key
                print(describe_cpu_temp_source(source, label) + f' | helper: {self.sensor_status}', flush=True)
            self.stop.wait(max(0.1, 2 - (time.monotonic() - started)))

    def gpu_loop(self):
        while not self.stop.is_set():
            started = time.monotonic()
            gpus, status = read_gpus(locate_smi())
            with self.lock:
                self.gpus, self.gpu_status = gpus, status
                self.gpu_sampled_at = datetime.now(timezone.utc).isoformat()
            interval = 4 if status == "ok" else 15
            self.stop.wait(max(0.1, interval - (time.monotonic() - started)))

    def run(self):
        psutil.cpu_percent(interval=None)
        seq = 0
        while not self.stop.wait(1):
            usage = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
            idle = idle_seconds()
            with self.lock:
                self.latest = {
                    "v": 1, "type": "metrics", "session_id": self.session_id,
                    "seq": seq, "ts": datetime.now(timezone.utc).isoformat(),
                    "cpu": {"usage_pct": usage, "temp_c": self.cpu_temp},
                    "cpu_temp_source": self.cpu_temp_source,
                    "memory": {"usage_pct": ram},
                    "gpus": self.gpus,
                    "gpu_status": self.gpu_status,
                    "gpu_sampled_at": self.gpu_sampled_at,
                    "activity": {"idle_s": idle},
                }
            seq += 1

    def snapshot(self):
        with self.lock:
            return self.latest


def main(diagnostic_output=False):
    if sys.argv[1:] in (["--sensor-self-test"], ["--sensor-self-test", "--strict"]):
        helpers = helper_paths()
        if not helpers:
            raise SystemExit("Embedded sensor helper is missing")
        strict = "--strict" in sys.argv
        passed = 0
        for helper in helpers:
            runtime = ".NET Framework" if helper.parent.name == "framework" else ".NET 8"
            print(f"--- {runtime} ---", flush=True)
            try:
                check = subprocess.run([str(helper), "--self-test"], check=True, cwd=str(helper.parent), timeout=20,
                                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                print(check.stdout.strip(), flush=True)
                result = subprocess.run([str(helper), "--diagnose"], capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", check=True, cwd=str(helper.parent), timeout=30,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                print(result.stdout.strip(), flush=True)
                reading = next((v for l in result.stdout.splitlines() if (v := parse_reading(l)) is not None), None)
                if reading is None:
                    raise ValueError("No valid helper response")
                print("Embedded sensor helper verified:", reading[2], flush=True)
                passed += 1
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                print("Embedded sensor helper failed:", type(exc).__name__, flush=True)
                if strict:
                    raise
        if not passed or (strict and passed != 2):
            raise SystemExit("Embedded sensor helper check failed")
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--apply-update":
        from deskpet_update import apply_update
        apply_update(sys.argv[2])
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="0.0.0.0", help="IPv4 bind address; use 127.0.0.1 for PC-only test")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--html", type=Path, help="Optional existing single HTML file with same-origin polling")
    parser.add_argument("--no-cpu-temp", action="store_true", help="Disable CPU temperature polling for troubleshooting")
    parser.add_argument("--no-gpu", action="store_true", help="Disable GPU query, e.g. laptop battery testing")
    parser.add_argument("--no-auth", action="store_true",
                        help="DEV/TEST ONLY: skip Bearer token check for a short URL on a trusted LAN/Tailscale (never on shared/public Wi-Fi)")
    parser.add_argument("--lhm-url", default=DEFAULT_LHM_URL,
                        help="LibreHardwareMonitor data.json URL (pass '' to disable LHM probing)")
    parser.add_argument("--qr-ip", default=None, help="IPv4 address to encode in the terminal QR code (default: highest-priority Tailscale/LAN IP)")
    parser.add_argument("--data-dir", type=Path, default=None,
                        help="Folder for devices.json (default: %%APPDATA%%\\DeskPetAgent on Windows, ~/.config/deskpet-agent elsewhere)")
    parser.add_argument("--legacy-token", action="store_true",
                        help="v3 compatibility: print #token=<session token> URLs (token changes each restart) instead of #pair= code")
    parser.add_argument("--new-pair", action="store_true",
                        help="Force a fresh single-use pairing code even if devices are already paired")
    parser.add_argument("--list-devices", action="store_true",
                        help="Print paired device IDs/names/dates from devices.json and exit (no hashes/tokens)")
    parser.add_argument("--revoke-devices", action="store_true",
                        help="Remove all paired devices from devices.json and exit")
    parser.add_argument("--console", action="store_true", help="Run using the console instead of the system tray")
    parser.add_argument("--hidden", action="store_true", help="Start in the notification area")
    parser.add_argument("--update-health-file", type=Path, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args()
    data_dir = Path(args.data_dir) if args.data_dir else default_data_dir()

    if args.list_devices:
        devices = load_devices(data_dir)
        if not devices:
            print(f"No paired devices ({devices_file(data_dir)})", flush=True)
        else:
            print(f"Paired devices: {len(devices)}  ({devices_file(data_dir)})", flush=True)
            for d in devices:
                print(f"  {d.get('id', '?')}  {d.get('name', '')}  {d.get('created_at', '')}", flush=True)
        return
    if args.revoke_devices:
        removed = revoke_devices(data_dir)
        print(f"Revoked {removed} device(s). {devices_file(data_dir)} cleared.", flush=True)
        return

    gui_mode = os.name == "nt" and getattr(sys, "frozen", False) and not args.console
    instance = WindowsInstance(data_dir) if gui_mode else None
    if instance and instance.existing:
        if not args.hidden:
            instance.activate()
        instance.close()
        return
    show_cli = not gui_mode or diagnostic_output
    page = read_page(args.html)
    session_token = secrets.token_urlsafe(24)
    expected = ("Bearer " + session_token).encode("ascii")
    legacy_token = bool(args.legacy_token) and not args.no_auth
    pairing = None
    pair_code = None
    if not args.no_auth:
        pairing = Pairing()
        pair_code = pairing.issue()
    stop = threading.Event()
    sampler = Sampler(stop, not args.no_gpu, lhm_url=args.lhm_url, cpu_temp_enabled=not args.no_cpu_temp)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, mime):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def read_json(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return None
            if length <= 0 or length > MAX_BODY_BYTES:
                return None
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8", errors="replace"))
            except (ValueError, OSError):
                return None
            return body if isinstance(body, dict) else None

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                return self.reply(200, page, "text/html; charset=utf-8")
            if path != "/api/v1/metrics":
                return self.reply(404, b"Not found", "text/plain")
            if not args.no_auth:
                auth = self.headers.get("Authorization", "").encode("utf-8")
                authorized = False
                if auth.startswith(b"Bearer "):
                    presented = auth[7:].decode("utf-8", errors="replace").strip()
                    if legacy_token and hmac.compare_digest(auth, expected):
                        authorized = True
                    elif find_device_by_token(data_dir, presented):
                        authorized = True
                if not authorized:
                    return self.reply(401, b'{"error":"unauthorized"}', "application/json")
            data = sampler.snapshot()
            if data is None:
                return self.reply(503, b'{"error":"warming_up"}', "application/json")
            return self.reply(200, json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8"),
                              "application/json; charset=utf-8")

        def do_POST(self):
            path = urlsplit(self.path).path
            if path != "/api/v1/pair":
                return self.reply(404, b"Not found", "text/plain")
            body = self.read_json()
            code = body.get("code") if body else None
            if body is None or not isinstance(code, str) or not pairing or not pairing.redeem(code):
                return self.reply(403, b'{"error":"invalid_or_expired_code"}', "application/json")
            record, token = add_device(data_dir, body.get("device_name"))
            print(f"[pair] device paired: {record['id']} ({record['name']})", flush=True)
            payload = json.dumps({"ok": True, "device_id": record["id"], "token": token}).encode("utf-8")
            return self.reply(200, payload, "application/json; charset=utf-8")

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    server.daemon_threads = True
    port = server.server_address[1]
    threading.Thread(target=sampler.run, daemon=True).start()
    if sampler.gpu_enabled:
        threading.Thread(target=sampler.gpu_loop, daemon=True).start()
    if sampler.cpu_temp_enabled:
        threading.Thread(target=sampler.cpu_temp_loop, daemon=True).start()
    print("LAN/Tailscale only; allow Windows Firewall on Private networks only.", flush=True)
    addresses = ["127.0.0.1"]
    iface_by_addr = {}
    if args.bind == "0.0.0.0":
        stats = psutil.net_if_stats()
        entries = []
        for name, addrs in psutil.net_if_addrs().items():
            st = stats.get(name)
            if not st or not st.isup:
                continue
            for a in addrs:
                if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254.")):
                    entries.append((a.address, name))
                    iface_by_addr.setdefault(a.address, name)
        addresses = sort_lan_ips(entries) + ["127.0.0.1"]
    else:
        addresses = [args.bind]

    def make_url(address):
        if args.no_auth:
            return f"http://{address}:{port}/"
        if legacy_token:
            return f"http://{address}:{port}/#token={session_token}"
        return f"http://{address}:{port}/#pair={pair_code}"

    urls = []
    for address in dict.fromkeys(addresses):
        url = make_url(address)
        urls.append((address, url))
        iface = iface_by_addr.get(address, "")
        print(f"[{ip_label(address, iface)}] {url if show_cli else url.split('#',1)[0]}", flush=True)

    if show_cli and pair_code:
        print(f"Pair code: {pair_code}  (single-use, valid {PAIR_TTL_SECONDS // 60} min)", flush=True)
    if show_cli and args.new_pair and pair_code:
        print(f"[--new-pair] Forced a fresh pairing code: {pair_code}", flush=True)
    if not args.no_auth:
        print(f"Paired devices: {len(load_devices(data_dir))}  ({devices_file(data_dir)})", flush=True)

    qr_url = None
    if args.qr_ip:
        qr_ip = args.qr_ip.strip()
        qr_url = next((u for a, u in urls if a == qr_ip), None) or make_url(qr_ip)
    else:
        qr_url = next((u for a, u in urls if a != "127.0.0.1"), None)
    if qr_url and show_cli:
        try:
            import qrcode
            qr = qrcode.QRCode(border=1)
            qr.add_data(qr_url)
            qr.make(fit=True)
            print(f"\nQR encodes: {qr_url}", flush=True)
            print("[DeskPet 앱 PC 연결 설정에서 QR 스캔 / 브라우저에서도 열기 가능]", flush=True)
            qr.print_ascii(invert=True)
        except ImportError:
            print(f"\nQR encodes: {qr_url}  (pip install qrcode to draw the QR)", flush=True)
    if not show_cli:
        print("서버 실행 중 · QR은 PC 연결 메뉴에서 발급합니다.", flush=True)
    elif args.no_auth:
        print("Ctrl+C to stop. (--no-auth: 개발·테스트 전용 / DEV-TEST ONLY — trusted LAN/Tailscale only!)", flush=True)
    elif legacy_token:
        print("Ctrl+C to stop. (--legacy-token: v3 #token= URL — token changes each restart)", flush=True)
    else:
        print("Ctrl+C to stop. Paired devices keep their token across PC restarts. "
              "Add a device: --new-pair · Reset all: --revoke-devices", flush=True)
    def pair_urls():
        nonlocal pair_code
        if pairing and not legacy_token:
            pair_code = pairing.issue()
        current = []
        if args.qr_ip:
            current.append(args.qr_ip.strip())
        if args.bind == "0.0.0.0":
            stats = psutil.net_if_stats()
            entries = [(a.address, name) for name, addrs in psutil.net_if_addrs().items()
                       if stats.get(name) and stats[name].isup for a in addrs
                       if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254."))]
            current.extend(sort_lan_ips(entries))
        else:
            current.append(args.bind)
        current.append("127.0.0.1")
        return [make_url(a) for a in dict.fromkeys(current)]

    try:
        if gui_mode:
            from deskpet_tray import run_tray
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run_tray(data_dir, stop, server, pair_urls, sys.argv[1:], args.update_health_file, sampler,
                         hidden=args.hidden, instance=instance, connection_urls=[(ip_label(a, iface_by_addr.get(a,"")), u.split("#",1)[0]) for a,u in urls],
                         paired_count=lambda:len(load_devices(data_dir)))
            finally:
                server.shutdown()
        else:
            if args.update_health_file:
                args.update_health_file.write_text("ready", encoding="utf-8")
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        sampler.sensor_reader.close()
        server.server_close()
        if instance:
            instance.close()


if __name__ == "__main__":
    try:
        diagnostic_output = init_output(sys.argv)
        main(diagnostic_output)
    except Exception as exc:
        traceback.print_exc()
        if os.name == "nt" and getattr(sys, "frozen", False) and not any(a in sys.argv for a in ("--console", "--sensor-self-test", "--apply-update")):
            try:
                import tkinter as tk
                from tkinter import messagebox
                error_root=tk.Tk()
                error_root.withdraw()
                messagebox.showerror("DeskPet Agent", "프로그램을 시작하지 못했습니다.\n"+str(exc),parent=error_root)
                error_root.destroy()
            except Exception:
                pass
        raise SystemExit(1)


