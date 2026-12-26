"""Signed Windows update manifest, staged download and transactional restart."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.parse

import psutil
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

try:
    from deskpet_build_info import VERSION, SIGNER_SHA256
except ImportError:
    VERSION, SIGNER_SHA256 = "0.5.0-beta.6", ""

REPO = "mojjong/deskpet-pc-monitor"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
DOMAIN = b"DeskPet Windows Update v1\x00"
MAX_EXE = 100 * 1024 * 1024
HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com", "github-releases.githubusercontent.com"}

def version(value):
    m = re.fullmatch(r"v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})(?:-beta\.(\d{1,5}))?", str(value))
    if not m:
        raise ValueError("Invalid release version")
    a,b,c,d = m.groups()
    return int(a),int(b),int(c),int(d) if d else 1000000

def payload(manifest):
    return DOMAIN + json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()

def verify_manifest(envelope, pin):
    m = envelope["manifest"]
    if set(m) != {"version", "name", "size", "sha256"} or m["name"] != "DeskPetAgent.exe":
        raise ValueError("Invalid update manifest")
    version(m["version"])
    if type(m["size"]) is not int or not 0 < m["size"] <= MAX_EXE or not re.fullmatch(r"[0-9a-f]{64}", m["sha256"]):
        raise ValueError("Invalid update size/checksum")
    cert = base64.b64decode(envelope["certificate"], validate=True)
    if not re.fullmatch(r"[0-9a-f]{64}", pin.lower()) or hashlib.sha256(cert).hexdigest() != pin.lower():
        raise ValueError("Untrusted release signer")
    pub = x509.load_der_x509_certificate(cert).public_key()
    if not isinstance(pub, rsa.RSAPublicKey):
        raise ValueError("Unsupported signer")
    pub.verify(base64.b64decode(envelope["signature"], validate=True), payload(m), padding.PKCS1v15(), hashes.SHA256())
    return m

def allowed_url(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" and u.hostname in HOSTS and u.username is None and u.password is None and u.port in (None,443)

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_url(newurl):
            raise ValueError("Untrusted redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def open_url(url):
    if not allowed_url(url):
        raise ValueError("Untrusted update URL")
    req = urllib.request.Request(url, headers={"User-Agent":"DeskPetAgent","Accept":"application/octet-stream, application/vnd.github+json"})
    return urllib.request.build_opener(SafeRedirect()).open(req, timeout=15)

def read_json(url, limit):
    with open_url(url) as r:
        data = r.read(limit+1)
    if len(data)>limit:
        raise ValueError("Update metadata too large")
    return json.loads(data)

def select_release(releases, current=VERSION):
    choices = []
    for rel in releases:
        try:
            if rel.get("draft") or version(rel["tag_name"]) <= version(current):
                continue
            tag = rel["tag_name"]
            if not tag.startswith("v"):
                continue
            assets = {a["name"]:a for a in rel.get("assets",[]) if a.get("state")=="uploaded"}
            root = f"https://github.com/{REPO}/releases/download/{tag}/"
            if all(assets.get(n,{}).get("browser_download_url")==root+n
                   for n in ("DeskPetAgent.exe", "DeskPetAgent.update.json")):
                choices.append((version(tag), tag, root))
        except (KeyError, ValueError, TypeError):
            continue
    return max(choices, default=None)

def fetch_update(data_dir, blocked=None):
    if not SIGNER_SHA256:
        raise ValueError("This build has no pinned release signer")
    choice = select_release(read_json(API, 2_000_000))
    if not choice:
        return None
    _,tag,root = choice
    if tag == blocked:
        return None
    envelope = read_json(root+"DeskPetAgent.update.json", 65536)
    m = verify_manifest(envelope, SIGNER_SHA256)
    if m["version"] != tag or version(tag) <= version(VERSION):
        raise ValueError("Update version mismatch")
    directory = Path(data_dir)/"updates"/tag
    directory.mkdir(parents=True, exist_ok=True)
    staged = directory/"DeskPetAgent.exe"
    tmp = directory/"download.tmp"
    try:
        with open_url(root+"DeskPetAgent.exe") as r, tmp.open("wb") as f:
            n = 0
            began = time.monotonic()
            while True:
                b = r.read(1024*1024)
                if not b:
                    break
                n += len(b)
                if n > m["size"]:
                    raise ValueError("Update exceeds signed size")
                f.write(b)
                remaining = n / (1024 * 1024) - (time.monotonic() - began)
                if remaining > 0: time.sleep(remaining)
        if tmp.stat().st_size != m["size"] or sha_file(tmp) != m["sha256"]:
            raise ValueError("Update integrity check failed")
        os.replace(tmp, staged)
        return staged, envelope
    finally:
        tmp.unlink(missing_ok=True)

def process_identity(pid):
    p = psutil.Process(pid)
    return [pid, p.create_time()]

def wait_old(identities, timeout=45):
    deadline = time.monotonic()+timeout
    for pid, born in identities:
        while time.monotonic()<deadline:
            try:
                p=psutil.Process(pid)
                if abs(p.create_time()-born)>0.01 or not p.is_running():
                    break
            except psutil.NoSuchProcess:
                break
            time.sleep(.2)
        else:
            raise TimeoutError("Previous agent did not exit")

def start_process(exe, args, cwd):
    env=os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
    return subprocess.Popen([str(exe),*args], cwd=cwd, env=env,
                            creationflags=getattr(subprocess,"CREATE_NEW_CONSOLE",0))

def launch_update(staged, envelope, data_dir, original_args):
    target=Path(sys.executable).resolve()
    if target.name.lower()!="deskpetagent.exe":
        raise ValueError("Rename the agent to DeskPetAgent.exe to enable updates")
    if not os.access(target.parent, os.W_OK):
        raise OSError("Agent folder is not writable")
    identities=[process_identity(os.getpid())]
    parent=psutil.Process().parent()
    if parent and Path(parent.exe()).resolve()==target:
        identities.append(process_identity(parent.pid))
    plan=staged.parent/"plan.json"
    args=list(original_args)
    if "--update-health-file" in args:
        i=args.index("--update-health-file"); del args[i:i+2]
    content={"target":str(target),"old_hash":sha_file(target),"identities":identities,
             "args":args,"cwd":os.getcwd(),"data_dir":str(Path(data_dir).resolve()),"envelope":envelope}
    plan.write_text(json.dumps(content),encoding="utf-8")
    return start_process(staged, ["--apply-update",str(plan)], str(staged.parent))

def kill_tree(pid):
    try:
        p=psutil.Process(pid)
        children=p.children(recursive=True)
        for c in children:
            try: c.kill()
            except psutil.Error: pass
        p.kill()
        psutil.wait_procs(children+[p],timeout=10)
    except psutil.Error:
        pass

def apply_update(plan_path):
    """Run from the signed staged binary. Only replace after both onefile processes exit."""
    plan=json.loads(Path(plan_path).read_text(encoding="utf-8"))
    target=Path(plan["target"]).resolve()
    data_dir=Path(plan["data_dir"]).resolve()
    staged=Path(sys.executable).resolve()
    m=verify_manifest(plan["envelope"],SIGNER_SHA256)
    if (m["version"].removeprefix("v")!=VERSION or staged.stat().st_size!=m["size"] or
        sha_file(staged)!=m["sha256"] or target.name.lower()!="deskpetagent.exe" or target==staged):
        raise ValueError("Invalid staged update")
    wait_old(plan["identities"])
    backup=target.with_name(target.name+".previous")
    health=Path(plan_path).parent/"healthy"
    health.unlink(missing_ok=True)
    proc=None
    moved=False
    replaced=False
    temp=None
    try:
        if sha_file(target)!=plan["old_hash"]:
            raise ValueError("Original executable changed")
        fd,name=tempfile.mkstemp(prefix=".deskpet-",suffix=".exe",dir=target.parent)
        os.close(fd); temp=Path(name)
        shutil.copyfile(staged,temp)
        if sha_file(temp)!=m["sha256"]:
            raise ValueError("Copy verification failed")
        os.replace(target,backup); moved=True
        os.replace(temp,target); replaced=True
        proc=start_process(target,[*plan["args"],"--update-health-file",str(health)],plan["cwd"])
        deadline=time.monotonic()+45
        while time.monotonic()<deadline:
            if proc.poll() is not None:
                raise RuntimeError("New agent exited before startup check")
            if health.exists():
                time.sleep(2)
                if proc.poll() is None:
                    backup.unlink(missing_ok=True)
                    return
            time.sleep(.25)
        raise RuntimeError("New agent startup timeout")
    except Exception:
        if proc and proc.poll() is None:
            kill_tree(proc.pid)
        if moved:
            if replaced:
                target.unlink(missing_ok=True)
            os.replace(backup,target)
        # Avoid a loop when a broken release is offered again.
        (data_dir/"update-blocked.txt").write_text(m["version"],encoding="utf-8")
        if target.exists():
            start_process(target,plan["args"],plan["cwd"])
        raise
    finally:
        if temp: temp.unlink(missing_ok=True)

