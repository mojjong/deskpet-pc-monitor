"""Current-user Windows startup registration (no admin or scheduled task)."""
import os
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "DeskPetAgent"


def startup_command(executable):
    path = str(Path(executable).resolve())
    if '"' in path:
        raise ValueError("Invalid executable path")
    return '"' + path + '" --hidden'


def get_startup(key_path=RUN_KEY, value=VALUE):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            command, _ = winreg.QueryValueEx(key, value)
            return str(command)
    except FileNotFoundError:
        return None


def set_startup(enabled, executable, key_path=RUN_KEY, value=VALUE):
    import winreg
    if enabled:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, value, 0, winreg.REG_SZ, startup_command(executable))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, value)
        except FileNotFoundError:
            pass


def initialize_startup(executable, data_dir):
    """Enable once on normal launch; never silently re-enable after user turns it off."""
    marker = Path(data_dir) / "startup-configured"
    current = get_startup()
    if not marker.exists():
        set_startup(True, executable)
        marker.write_text("1", encoding="ascii")
    elif current is not None and current != startup_command(executable):
        # Repair the entry when an enabled installation is moved.
        set_startup(True, executable)
    return get_startup() is not None

