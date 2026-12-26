"""Windowed Windows entry point support: diagnostics and single-instance activation."""
import ctypes
import hashlib
import io
import os
from pathlib import Path
import sys
import threading
from collections import deque


class LogBuffer(io.TextIOBase):
    """Bounded in-memory diagnostic text; the GUI never logs QR codes."""
    def __init__(self):
        self.lines = deque(maxlen=250)
        self.pending = ""
        self.lock = threading.Lock()

    @property
    def encoding(self):
        return "utf-8"

    def writable(self):
        return True

    def write(self, text):
        with self.lock:
            for part in text.splitlines(keepends=True):
                self.pending += part
                if part.endswith(("\n", "\r")):
                    self.lines.append(self.pending.rstrip()[:2000])
                    self.pending = ""
                else:
                    self.pending = self.pending[-2000:]
        return len(text)

    def flush(self):
        pass

    def snapshot(self):
        with self.lock:
            return "\n".join([*self.lines, self.pending]).strip()


LOG = LogBuffer()


def init_output(args):
    """Explicit diagnostic file for automation, attach a console only on CLI request."""
    if "--diagnostic-output" in args:
        i = args.index("--diagnostic-output")
        if i + 1 >= len(args):
            raise SystemExit(2)
        path = Path(args[i + 1])
        del args[i:i+2]
        stream = path.open("w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = stream
        return True
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return False
    cli = any(a in ("--console", "--sensor-self-test", "--list-devices", "--revoke-devices", "--help", "-h") for a in args)
    if cli and sys.stdout is None:
        try:
            k = ctypes.windll.kernel32
            # Only explicit CLI commands attach/allocate a console.
            if not k.AttachConsole(ctypes.c_ulong(0xffffffff)) and not k.GetConsoleWindow():
                k.AllocConsole()
            stream = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            sys.stdout = sys.stderr = stream
        except OSError:
            pass
    if sys.stdout is None:
        sys.stdout = LOG
    if sys.stderr is None:
        sys.stderr = LOG
    return False


class WindowsInstance:
    """One GUI per user data directory; a second launch requests window activation."""
    def __init__(self, data_dir):
        self.k = ctypes.windll.kernel32
        self.k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        self.k.CreateEventW.restype = ctypes.c_void_p
        self.k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        self.k.CreateMutexW.restype = ctypes.c_void_p
        self.k.SetEvent.argtypes = [ctypes.c_void_p]
        self.k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.k.CloseHandle.argtypes = [ctypes.c_void_p]
        suffix = hashlib.sha256(str(Path(data_dir).resolve()).casefold().encode()).hexdigest()[:24]
        self.event = self.k.CreateEventW(None, 0, 0, "Local\\DeskPetShow-" + suffix)
        self.mutex = self.k.CreateMutexW(None, 0, "Local\\DeskPetInstance-" + suffix)
        error = self.k.GetLastError()
        if not self.event or not self.mutex:
            self.close()
            raise OSError("DeskPet instance initialization failed")
        self.existing = error == 183

    def activate(self):
        self.k.SetEvent(self.event)

    def requested(self):
        return self.k.WaitForSingleObject(self.event, 0) == 0

    def close(self):
        for key in ("mutex", "event"):
            handle = getattr(self, key, None)
            if handle:
                self.k.CloseHandle(handle)
                setattr(self, key, None)
