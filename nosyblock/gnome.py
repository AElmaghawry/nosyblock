"""GNOME integration: shortcut (custom keybinding) and start-at-login."""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

from gi.repository import Gio, GLib

from . import core

MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = MEDIA + ".custom-keybinding"
BINDING_SCHEMAS = [
    "org.gnome.desktop.wm.keybindings",
    "org.gnome.shell.keybindings",
    "org.gnome.mutter.keybindings",
    "org.gnome.mutter.wayland.keybindings",
    MEDIA,
]


def _schema(sid):
    src = Gio.SettingsSchemaSource.get_default()
    return src.lookup(sid, True) if src else None


def launch_command(*args):
    exe = shutil.which("nosyblock")
    if exe:
        parts = [exe] + list(args)
    else:  # running from a source checkout
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        parts = ["env", "PYTHONPATH=" + root, sys.executable, "-m", "nosyblock"] + list(args)
    return " ".join(shlex.quote(p) for p in parts)


def taken_shortcuts():
    """{label: [accels]} for every GNOME binding except NosyBlock's own."""
    taken = {}
    for sid in BINDING_SCHEMAS:
        schema = _schema(sid)
        if not schema:
            continue
        s = Gio.Settings.new(sid)
        for key in schema.list_keys():
            v = s.get_value(key)
            t = v.get_type_string()
            if t == "as":
                accels = [a for a in v.unpack() if a]
            elif t == "s" and key not in ("custom-keybindings",) and v.unpack().startswith("<"):
                accels = [v.unpack()]
            else:
                continue
            if accels:
                taken["%s (%s)" % (key, sid.rsplit(".", 1)[-1])] = accels
    if _schema(MEDIA):
        for path in Gio.Settings.new(MEDIA).get_strv("custom-keybindings"):
            if path == core.KEYBINDING_PATH:
                continue
            c = Gio.Settings.new_with_path(CUSTOM, path)
            if c.get_string("binding"):
                taken["custom: " + (c.get_string("name") or path)] = [c.get_string("binding")]
    return taken


def set_shortcut(accel):
    media = Gio.Settings.new(MEDIA)
    media.set_strv("custom-keybindings", core.add_keybinding_path(media.get_strv("custom-keybindings")))
    c = Gio.Settings.new_with_path(CUSTOM, core.KEYBINDING_PATH)
    c.set_string("name", "NosyBlock toggle")
    c.set_string("command", launch_command("--toggle"))
    c.set_string("binding", accel)
    Gio.Settings.sync()


def remove_shortcut():
    media = Gio.Settings.new(MEDIA)
    media.set_strv("custom-keybindings", core.remove_keybinding_path(media.get_strv("custom-keybindings")))
    c = Gio.Settings.new_with_path(CUSTOM, core.KEYBINDING_PATH)
    for k in ("name", "command", "binding"):
        c.reset(k)
    Gio.Settings.sync()


def set_autostart(on):
    if on:
        os.makedirs(os.path.dirname(core.AUTOSTART_PATH), exist_ok=True)
        with open(core.AUTOSTART_PATH, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=NosyBlock\n"
                    "Exec=%s --background\nIcon=nosyblock\n"
                    "X-GNOME-Autostart-enabled=true\nNoDisplay=true\n" % launch_command())
    elif os.path.exists(core.AUTOSTART_PATH):
        os.remove(core.AUTOSTART_PATH)


def is_wayland():
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def connectors():
    """{(x, y): connector} from GNOME. Xwayland itself only knows names like XWAYLAND0."""
    try:
        state = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig",
            "GetCurrentState", None, None, Gio.DBusCallFlags.NONE, 2000, None).unpack()
    except GLib.Error:
        return {}
    return {(lm[0], lm[1]): lm[5][0][0] for lm in state[2] if lm[5]}


def screenshot():
    """PNG bytes of the whole desktop, or None. Wayland apps may not read the screen themselves."""
    try:
        # XDG_RUNTIME_DIR is private to the user and lives in memory, so the picture never reaches the disk
        with tempfile.TemporaryDirectory(prefix="nosyblock-", dir=os.environ["XDG_RUNTIME_DIR"]) as d:
            path = os.path.join(d, "screen.png")
            subprocess.run(["gnome-screenshot", "-f", path], capture_output=True, timeout=5)
            with open(path, "rb") as f:
                return f.read()
    except (KeyError, OSError, subprocess.SubprocessError):
        return None
