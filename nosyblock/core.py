"""Pure logic for NosyBlock: no GTK imports, so it is unit-testable."""
import copy
import json
import math
import os
import re
import subprocess

APP_ID = "io.github.aelmaghawry.NosyBlock"
CONFIG_PATH = os.path.join(os.path.expanduser("~/.config"), "nosyblock", "config.json")
STATS_PATH = os.path.join(os.path.expanduser("~/.local/share"), "nosyblock", "stats.json")
AUTOSTART_PATH = os.path.join(os.path.expanduser("~/.config"), "autostart", APP_ID + ".desktop")
KEYBINDING_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/nosyblock/"
QUOTES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quotes.json")

DEFAULTS = {
    "message": "Curiosity is great — just not on my screen.",
    "author": "",
    "show_picture": True,
    "picture": "",            # image or animated GIF, shown with or without the message
    "emoji": "",
    "show_message": True,
    "font_size": 44,
    "shortcut": "<Super>b",
    "screens": "secondary",   # "secondary" | "all" | [connector names]
    "networks": [],           # empty = every network
    "auto_unblur": True,
    "mouse_follow": False,
    "mode": "blur",           # "blur" | "decoy"
    "decoy_image": "",
    "strength": 20,           # downscale factor 5..40
    "tint": 0.25,             # -1 (white) .. 1 (black)
    "autostart": True,
}


RANGES = {"font_size": (10, 120), "strength": (2, 60), "tint": (-1.0, 1.0)}


def _valid(key, value):
    d = DEFAULTS[key]
    if key == "screens":
        return value in ("secondary", "all") or (isinstance(value, list) and all(isinstance(s, str) for s in value))
    if key == "networks":
        return isinstance(value, list) and all(isinstance(s, str) for s in value)
    if isinstance(d, bool):
        return isinstance(value, bool)
    if key == "mode":
        return value in ("blur", "decoy")
    if isinstance(d, (int, float)):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return False
        lo, hi = RANGES[key]
        return lo <= value <= hi
    return isinstance(value, type(d))


def load_config(path=CONFIG_PATH):
    cfg = copy.deepcopy(DEFAULTS)
    try:
        with open(path) as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return cfg
    if isinstance(raw, dict):
        for k in DEFAULTS:
            if k in raw and _valid(k, raw[k]):
                cfg[k] = raw[k]
    return cfg


def save_json(data, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written file


def save_config(cfg, path=CONFIG_PATH):
    save_json({k: cfg[k] for k in DEFAULTS}, path)


def config_exists(path=CONFIG_PATH):
    return os.path.exists(path)


def load_quotes(path=QUOTES_PATH):
    with open(path) as f:
        return json.load(f)


# ---- Wi-Fi ----
def current_ssid():
    try:
        out = subprocess.run(["iwgetid", "-r"], capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return out or None


def wifi_allowed(ssid, networks):
    return not networks or ssid in networks


def saved_wifi_networks():
    try:
        out = subprocess.run(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"],
                             capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    names = []
    for line in out.splitlines():
        name, _, typ = line.rpartition(":")
        if typ == "802-11-wireless" and name:
            names.append(name.replace("\\:", ":"))
    return sorted(set(names))


# ---- Screens ----
def selected_screens(monitors, primary, setting):
    """monitors: connector names in order; primary: primary connector."""
    if setting == "all":
        return set(monitors)
    if setting == "secondary":
        others = [m for m in monitors if m != primary]
        return set(others or monitors)
    return set(monitors) & set(setting)


def screens_to_blur(monitors, selected, pointer, mouse_follow, manual):
    """selected: set/list of connectors or 'all'. manual = user pressed the shortcut."""
    sel = set(monitors) if selected == "all" else set(monitors) & set(selected)
    if manual:
        return sel
    if mouse_follow:
        return sel - {pointer}
    return set()


def crop_rect(geom, bounds, size):
    """Where geom (x, y, w, h) lies in a size=(w, h) picture of the whole desktop bounds (x, y, w, h)."""
    sx, sy = size[0] / bounds[2], size[1] / bounds[3]
    x, y = round((geom[0] - bounds[0]) * sx), round((geom[1] - bounds[1]) * sy)
    x, y = min(max(x, 0), size[0] - 1), min(max(y, 0), size[1] - 1)
    return (x, y, max(1, min(round(geom[2] * sx), size[0] - x)), max(1, min(round(geom[3] * sy), size[1] - y)))


# ---- Keybindings ----
def add_keybinding_path(existing, path=KEYBINDING_PATH):
    return list(existing) if path in existing else list(existing) + [path]


def remove_keybinding_path(existing, path=KEYBINDING_PATH):
    return [p for p in existing if p != path]


_MOD_ALIASES = {"primary": "control", "ctrl": "control", "control": "control"}


def normalize_accel(accel):
    mods = sorted(_MOD_ALIASES.get(m.lower(), m.lower()) for m in re.findall(r"<([^>]+)>", accel))
    key = re.sub(r"<[^>]+>", "", accel).lower()
    return "+".join(mods + [key])


def find_clash(accel, taken):
    """taken: {name: [accels]}. Returns the clashing name or None."""
    want = normalize_accel(accel)
    for name, accels in taken.items():
        if any(normalize_accel(a) == want for a in accels):
            return name
    return None


# ---- Stats ----
def bump_stats(stats, today):
    same = stats.get("date") == today
    return {"date": today, "today": (stats.get("today", 0) if same else 0) + 1,
            "total": stats.get("total", 0) + 1}


def today_count(stats, today):
    return stats.get("today", 0) if stats.get("date") == today else 0


def load_stats(path=STATS_PATH):
    try:
        with open(path) as f:
            s = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(s, dict):
        return {}
    ok = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0  # noqa: E731
    return {"date": s["date"] if isinstance(s.get("date"), str) else "",
            "today": s["today"] if ok(s.get("today")) else 0,
            "total": s["total"] if ok(s.get("total")) else 0}
