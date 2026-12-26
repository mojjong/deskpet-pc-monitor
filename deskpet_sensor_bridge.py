"""Opt-in elevated CPU-only task. Never elevate the LAN server or load code from its temp directory.

A fixed PowerShell command is sent to Windows UAC. It copies only build-time pinned
Framework files to a new, administrator-owned directory before registering a task.
The task runs as the consenting administrator at logon, with no network listener.
"""
import base64
import functools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

try:
    from deskpet_sensor_manifest import FILES
except ImportError:
    FILES = {}

def system_exe(name):
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name)

@functools.lru_cache(maxsize=1)
def user_sid():
    if os.name != "nt":
        return None
    try:
        res = subprocess.run([system_exe("whoami.exe"), "/user", "/fo", "csv", "/nh"],
                             capture_output=True, text=True, errors="replace", timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
        m = re.search(r"S-1-5-[0-9-]+", res.stdout)
        return m.group(0) if m else None
    except (OSError, subprocess.SubprocessError):
        return None

def bridge_dir():
    sid = user_sid()
    if not sid:
        return None
    return Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / ("DeskPetSensorBridge-v1-" + sid)

def bridge_read(directory=None):
    from deskpet_sensors import parse_reading
    directory = directory if directory is not None else bridge_dir()
    if directory is None:
        return None
    path = directory / "reading.json"
    try:
        age = time.time() - path.stat().st_mtime
        if not -2 <= age <= 12:
            return None
        with path.open("rb") as f:
            data = f.read(2049)
        if len(data) > 2048:
            return None
        return parse_reading(data)
    except (OSError, ValueError):
        return None

# The elevated side never executes scripts from disk, accepts no arbitrary command,
# and checks all bytes against hashes embedded at build time before copying.
INSTALL = r"""
$ErrorActionPreference='Stop'
$env:PSModulePath=Join-Path $PSHOME 'Modules'
$env:Path=[Environment]::GetFolderPath('System')
try {
  $cfg=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__CONFIG__')) | ConvertFrom-Json
  $id=[Security.Principal.WindowsIdentity]::GetCurrent()
  if ($id.User.Value -ne $cfg.sid -or -not ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Use the same Windows administrator account.' }
  $name='DeskPetSensorBridge-v1-'+$cfg.sid
  $dir=Join-Path ([Environment]::GetFolderPath('ProgramFiles')) $name
  $admin=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
  $system=[Security.Principal.SecurityIdentifier]::new('S-1-5-18')
  $users=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
  $acl=New-Object Security.AccessControl.DirectorySecurity
  $acl.SetAccessRuleProtection($true,$false)
  $acl.SetOwner($admin)
  foreach($entry in @(@($admin,'FullControl'),@($system,'FullControl'),@($users,'ReadAndExecute'))) {
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($entry[0],$entry[1],'ContainerInherit,ObjectInherit','None','Allow'))
  }
  if ($cfg.remove) {
    Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'Could not remove task' }
    exit 0
  }
  if (Test-Path -LiteralPath $dir) {
    $existing=Get-Item -LiteralPath $dir -Force
    $actual=Get-Acl -LiteralPath $dir
    if (($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $actual.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value -or
        -not $actual.AreAccessRulesProtected) { throw 'Existing sensor directory is not trusted' }
    $expected=$acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | ForEach-Object { $_.IdentityReference.Value+':'+[int]$_.FileSystemRights+':'+[int]$_.InheritanceFlags+':'+[int]$_.PropagationFlags+':'+[int]$_.AccessControlType }
    $found=$actual.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | ForEach-Object { $_.IdentityReference.Value+':'+[int]$_.FileSystemRights+':'+[int]$_.InheritanceFlags+':'+[int]$_.PropagationFlags+':'+[int]$_.AccessControlType }
    if (Compare-Object $expected $found) { throw 'Existing sensor directory ACL differs' }
  } else {
    [IO.Directory]::CreateDirectory($dir,$acl) | Out-Null
  }
  # Stop old task before replacing any previously installed code.
  Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
  # Walk without following reparse points, and never execute anything from the source tree.
  function Clear-Protected([string]$folder) {
    foreach($old in Get-ChildItem -LiteralPath $folder -Force) {
      if ($old.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected reparse point in sensor directory' }
      if ($old.PSIsContainer) { Clear-Protected $old.FullName }
      Remove-Item -LiteralPath $old.FullName -Force
    }
  }
  Clear-Protected $dir
  foreach($f in $cfg.files.PSObject.Properties) {
    if ($f.Name -notmatch '^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$' -or ($f.Name.Split('/') | Where-Object { $_ -in @('.','..') })) { throw 'Invalid file name' }
    $bytes=[IO.File]::ReadAllBytes((Join-Path $cfg.source $f.Name))
    $sha=[Security.Cryptography.SHA256]::Create()
    try { $hash=([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-','').ToLowerInvariant() } finally { $sha.Dispose() }
    if ($hash -ne $f.Value) { throw 'Sensor helper checksum mismatch' }
    $dest=Join-Path $dir $f.Name
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
    [IO.File]::WriteAllBytes($dest,$bytes)
  }
  $exe=Join-Path $dir 'DeskPetSensors.exe'
  $action=New-ScheduledTaskAction -Execute $exe -Argument '--bridge' -WorkingDirectory $dir
  $trigger=New-ScheduledTaskTrigger -AtLogOn -User $id.Name
  $principal=New-ScheduledTaskPrincipal -UserId $id.Name -LogonType Interactive -RunLevel Highest
  $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
  # A fixed task name; the scheduler's security descriptor allows only administrators/SYSTEM to change it.
  Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
  $svc=New-Object -ComObject 'Schedule.Service'
  $svc.Connect()
  $task=$svc.GetFolder('\').GetTask($name)
  try {
    $task.SetSecurityDescriptor('O:BAG:BAD:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGX;;;'+$cfg.sid+')',0x10)
    $sd=[Security.AccessControl.RawSecurityDescriptor]::new($task.GetSecurityDescriptor(7))
    if ($sd.Owner.Value -ne $admin.Value) { throw 'Task owner is not Administrators' }
  } catch {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    throw
  }
  Start-ScheduledTask -TaskName $name
  exit 0
} catch {
  Write-Host $_.Exception.Message
  Start-Sleep -Seconds 4
  exit 1
}
"""

def setup_bridge(remove=False):
    if not getattr(sys, "frozen", False) or not FILES:
        raise RuntimeError("배포용 CPU 센서 모듈이 없습니다.")
    sid = user_sid()
    if not sid:
        raise RuntimeError("Windows 사용자 SID 확인 실패")
    source = Path(sys._MEIPASS) / "sensors" / "framework"
    cfg = {"sid": sid, "files": FILES, "source": str(source), "remove": bool(remove)}
    encoded_cfg = base64.b64encode(json.dumps(cfg, ensure_ascii=True).encode()).decode()
    script = INSTALL.replace("__CONFIG__", encoded_cfg)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    ps = system_exe("WindowsPowerShell/v1.0/powershell.exe")
    # Avoid nested shell parsing: only the encoded command is interpolated, not a user path.
    # The outer shell starts the fixed System32 PowerShell path with UAC consent.
    outer = ("$ErrorActionPreference='Stop'; "
             "$p=Join-Path ([Environment]::GetFolderPath('System')) 'WindowsPowerShell/v1.0/powershell.exe'; "
             "$r=Start-Process -FilePath $p -Verb RunAs -Wait -PassThru "
             "-ArgumentList @('-NoProfile','-NonInteractive','-EncodedCommand','" + encoded + "'); exit $r.ExitCode")
    if len(outer) > 29000:
        raise RuntimeError("센서 설정 명령이 너무 큽니다.")
    result = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", outer],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=180)
    if result.returncode:
        raise RuntimeError("센서 권한 설정 실패 또는 관리자 승인 취소 (동일한 관리자 계정 필요)")

