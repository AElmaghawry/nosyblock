"""Win32 calls: shortcut, Wi-Fi, start-at-login, window order. DLLs load on use, so this imports anywhere."""
import ctypes
import os
import re
import subprocess
import sys
from ctypes import POINTER, byref, c_int, c_uint, c_ulong, c_void_p, c_wchar, c_wchar_p, cast
from xml.etree import ElementTree

from .. import core

WM_HOTKEY = 0x0312
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "NosyBlock"
LOCATION_SETTINGS = "ms-settings:privacy-location"
_MODS = {"alt": 1, "control": 2, "shift": 4}
_MOD_NOREPEAT = 0x4000


class WifiUnknown(Exception):
    """Windows refused to tell which Wi-Fi network we are on (usually: Location is off)."""


# ---- shortcut ----
def parse_accel(accel):
    """'<Control><Alt>b' -> (modifier bits, virtual key). ValueError if Windows cannot offer it."""
    *mods, key = core.normalize_accel(accel).split("+")
    if any(m not in _MODS for m in mods):
        raise ValueError("use Ctrl, Alt or Shift (Windows keeps the Windows key for itself)")
    f = re.fullmatch(r"f([1-9]|1[01])", key)
    if f:
        vk = 0x6F + int(f.group(1))
    elif re.fullmatch(r"[a-z0-9]", key):
        if not {"alt", "control"} & set(mods):
            raise ValueError("use Ctrl or Alt with the key")
        vk = ord(key.upper())
    else:
        raise ValueError("use a letter, a digit or F1–F11")
    return sum(_MODS[m] for m in set(mods)), vk


def accel_label(accel):
    mods, key = re.findall(r"<([^>]+)>", accel), re.sub(r"<[^>]+>", "", accel)
    return "+".join(["Ctrl" if m.lower() in ("control", "primary", "ctrl") else m.capitalize() for m in mods]
                    + [key.upper()])


def register_hotkey(hwnd, hotkey_id, accel):
    """False if another app (or Windows) already owns the keys."""
    mods, vk = parse_accel(accel)
    return bool(ctypes.WinDLL("user32").RegisterHotKey(c_void_p(hwnd), hotkey_id, mods | _MOD_NOREPEAT, vk))


def unregister_hotkey(hwnd, hotkey_id):
    ctypes.WinDLL("user32").UnregisterHotKey(c_void_p(hwnd), hotkey_id)


def hotkey_message(address):
    """Hotkey id if the native MSG at this address is a hotkey press, else None."""
    from ctypes import wintypes
    msg = wintypes.MSG.from_address(address)
    return msg.wParam if msg.message == WM_HOTKEY else None


# ---- windows and processes ----
def keep_on_top(hwnd):
    # HWND_TOPMOST; SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
    ctypes.WinDLL("user32").SetWindowPos(c_void_p(hwnd), c_void_p(-1), 0, 0, 0, 0, 0x0013)


def claim_single_instance():
    """True if we are the first copy in this login session. Windows frees the claim when we exit."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = c_void_p
    k.CreateMutexW.argtypes = [c_void_p, c_int, c_wchar_p]
    if not k.CreateMutexW(None, 0, "Local\\" + core.APP_ID):
        raise ctypes.WinError(ctypes.get_last_error())
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def allow_foreground():
    """Let the running copy bring its settings window to the front on our behalf."""
    ctypes.WinDLL("user32").AllowSetForegroundWindow(c_uint(0xFFFFFFFF))


def wait_for_exit(pid, ms):
    """True once the process is gone."""
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = c_void_p
    k.WaitForSingleObject.argtypes = [c_void_p, c_ulong]
    k.CloseHandle.argtypes = [c_void_p]
    h = k.OpenProcess(0x00100000, 0, pid)  # SYNCHRONIZE
    if not h:
        return True
    try:
        return k.WaitForSingleObject(h, ms) == 0
    finally:
        k.CloseHandle(h)


# ---- start at login ----
def launch_command(*args):
    if getattr(sys, "frozen", False):
        parts = [sys.executable]
    else:  # running from a source checkout
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        parts = [sys.executable, os.path.join(root, "packaging", "windows", "launcher.py")]
    return subprocess.list2cmdline(parts + list(args))


def set_autostart(on):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, launch_command("--background"))
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


# ---- Wi-Fi ----
class _Guid(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]


class _Interface(ctypes.Structure):
    _fields_ = [("guid", _Guid), ("description", c_wchar * 256), ("state", c_uint)]


class _Connection(ctypes.Structure):  # start of WLAN_CONNECTION_ATTRIBUTES; the rest is not needed
    _fields_ = [("state", c_uint), ("mode", c_uint), ("profile", c_wchar * 256),
                ("ssid_len", c_uint), ("ssid", ctypes.c_ubyte * 32)]


class _Profile(ctypes.Structure):
    _fields_ = [("name", c_wchar * 256), ("flags", c_uint)]


def _items(ptr, item):
    """Copy the array out of a WLAN_*_LIST {count, index, items[]}."""
    n = cast(ptr, POINTER(c_uint))[0]
    return list((item * n).from_buffer_copy(ctypes.string_at(ptr.value + 8, n * ctypes.sizeof(item))))


class _Wlan:
    """Open WLAN handle; .interfaces is empty on a PC without Wi-Fi."""

    def __enter__(self):
        self.h, self.interfaces = c_void_p(), []
        try:
            self.dll = ctypes.WinDLL("wlanapi")
        except OSError:  # Windows edition without Wi-Fi support
            return self
        self.dll.WlanFreeMemory.argtypes = [c_void_p]
        self.dll.WlanFreeMemory.restype = None
        ver, ptr = c_ulong(), c_void_p()
        if self.dll.WlanOpenHandle(2, None, byref(ver), byref(self.h)):
            raise WifiUnknown("Wi-Fi service not answering")
        if self.dll.WlanEnumInterfaces(self.h, None, byref(ptr)):
            self.__exit__()
            raise WifiUnknown("cannot list Wi-Fi adapters")
        self.interfaces = _items(ptr, _Interface)
        self.dll.WlanFreeMemory(ptr)
        return self

    def __exit__(self, *_):
        if self.h:
            self.dll.WlanCloseHandle(self.h, None)


def current_ssid():
    """Connected network name, None if not on Wi-Fi. WifiUnknown if Windows will not say."""
    with _Wlan() as w:
        for i in w.interfaces:
            if i.state != 1:  # wlan_interface_state_connected
                continue
            size, data = c_ulong(), c_void_p()
            err = w.dll.WlanQueryInterface(w.h, byref(i.guid), 7, None, byref(size), byref(data), None)
            if err == 5023:  # ERROR_INVALID_STATE: disconnected in the meantime
                continue
            if err:
                raise WifiUnknown(err)
            c = cast(data, POINTER(_Connection)).contents
            ssid = bytes(c.ssid[:c.ssid_len]).decode("utf-8", "replace")
            w.dll.WlanFreeMemory(data)
            return ssid
    return None


def ssids_from_profile(xml):
    """Network names in a WLAN profile; the profile's own name can be different."""
    out = []
    for el in ElementTree.fromstring(xml).iter():
        if el.tag.endswith("}SSID"):
            parts = {c.tag.rsplit("}", 1)[-1]: c.text or "" for c in el}
            if parts.get("hex"):
                out.append(bytes.fromhex(parts["hex"]).decode("utf-8", "replace"))
            elif parts.get("name"):
                out.append(parts["name"])
    return out


def saved_wifi_networks():
    try:
        return _saved_wifi_networks()
    except WifiUnknown:
        return []


def _saved_wifi_networks():
    names = set()
    with _Wlan() as w:
        for i in w.interfaces:
            ptr = c_void_p()
            if w.dll.WlanGetProfileList(w.h, byref(i.guid), None, byref(ptr)):
                continue
            profiles = _items(ptr, _Profile)
            w.dll.WlanFreeMemory(ptr)
            for p in profiles:
                xml, flags = c_void_p(), c_ulong(0)  # flags 0: Windows leaves the password encrypted
                if w.dll.WlanGetProfile(w.h, byref(i.guid), c_wchar_p(p.name), None, byref(xml),
                                        byref(flags), None):
                    continue
                names.update(ssids_from_profile(ctypes.wstring_at(xml.value)))
                w.dll.WlanFreeMemory(xml)
    return sorted(names)


def wifi_state(networks):
    """True = blurring allowed, False = on another network, None = Windows will not say."""
    if not networks:
        return True  # do not read the network name (and trigger the location indicator) for nothing
    try:
        return core.wifi_allowed(current_ssid(), networks)
    except WifiUnknown:
        return None
