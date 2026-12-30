"""NosyBlock background app: shortcut toggle, mouse-follow, Wi-Fi guard, top-bar icon."""
import datetime
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

# Only X11 windows can cover the whole screen, top bar included, so on Wayland run through Xwayland.
# GTK reads this at import; restore it so child processes keep their own backend.
_backend = os.environ.get("GDK_BACKEND")
os.environ["GDK_BACKEND"] = "x11"
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
if _backend is None:
    del os.environ["GDK_BACKEND"]
else:
    os.environ["GDK_BACKEND"] = _backend

from . import core, gnome, overlay  # noqa: E402

__version__ = "0.1.0"


def _today():
    return datetime.date.today().isoformat()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=core.APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        for name, desc in (("toggle", "Blur / unblur now"), ("settings", "Open settings"),
                           ("background", "Start without opening settings"), ("quit", "Quit NosyBlock"),
                           ("remove-integration", "Remove shortcut + start-at-login, then quit"),
                           ("version", "Print version")):
            self.add_main_option(name, 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE, desc, None)
        self.cfg = core.load_config()
        self.stats = core.load_stats()
        self.manual = False
        self.wifi_ok = True
        self.covers = None
        self.tray = None
        self.settings_win = None
        self.preview_timer = 0
        self.before_preview = False

    # ---- lifecycle ----
    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()  # keep running in the background with no window
        self.covers = overlay.Covers()
        try:
            from . import tray
            self.tray = tray.Tray(self)
        except (ImportError, ValueError):
            self.tray = None  # no AppIndicator: shortcut and settings still work
        self.wifi_ok = core.wifi_allowed(core.current_ssid(), self.cfg["networks"])
        Gdk.Screen.get_default().connect("monitors-changed", lambda *_: self.refresh())
        GLib.timeout_add(150, self._tick_mouse)
        GLib.timeout_add_seconds(3, self._tick_wifi)

    def do_command_line(self, cl):
        opts = cl.get_options_dict().end().unpack()
        if opts.get("version"):
            cl.print_literal("NosyBlock %s\n" % __version__)
        elif opts.get("remove-integration"):
            try:
                gnome.remove_shortcut()
            except Exception:  # no GNOME settings schema: nothing to remove
                pass
            gnome.set_autostart(False)
            cl.print_literal("NosyBlock shortcut and start-at-login removed.\n")
            self.covers.clear()
            self.quit()
        elif opts.get("quit"):
            self.covers.clear()
            self.quit()
        elif opts.get("toggle"):
            if not core.config_exists():
                self.open_settings()
            else:
                self.toggle()
        elif opts.get("settings") or not opts.get("background") or not core.config_exists():
            self.open_settings()
        return 0

    # ---- behaviour ----
    def _wanted(self):
        mons = overlay.monitors()
        names = [n for n, _, _ in mons]
        primary = next((n for n, _, p in mons if p), names[0] if names else None)
        sel = core.selected_screens(names, primary, self.cfg["screens"])
        # Xwayland cannot see the pointer over native Wayland windows, so no mouse-follow there
        follow = self.cfg["mouse_follow"] and self.wifi_ok and not gnome.is_wayland()
        ptr = overlay.pointer_monitor() if follow else None
        return core.screens_to_blur(names, sel, ptr, follow, self.manual)

    def refresh(self):
        if self.covers.set(self._wanted(), self.cfg):
            self.stats = core.bump_stats(self.stats, _today())
            core.save_json(self.stats, core.STATS_PATH)
        if self.tray:
            self.tray.update()

    def toggle(self):
        """Shortcut: force-blur all chosen screens, or go back to normal / mouse-follow."""
        if self.manual:
            self.manual = self.before_preview = False
            self.refresh()  # mouse-follow (if on) decides what stays covered
            return
        self.wifi_ok = core.wifi_allowed(core.current_ssid(), self.cfg["networks"])
        if not self.wifi_ok:
            return
        self.manual = self.before_preview = True
        self.refresh()

    def preview(self, cfg, seconds=3):
        """Show the given settings for a few seconds without saving them."""
        if self.preview_timer:
            GLib.source_remove(self.preview_timer)
        else:
            self.before_preview = self.manual
        saved, self.cfg = self.cfg, cfg
        self.covers.restyle(cfg)
        self.manual = True
        self.refresh()
        self.cfg = saved

        def end():
            self.preview_timer = 0
            self.manual = self.before_preview  # stay blurred if the user already was
            self.covers.restyle(self.cfg)
            self.refresh()
            return False
        self.preview_timer = GLib.timeout_add_seconds(seconds, end)

    def apply_config(self, cfg):
        self.cfg = cfg
        self.covers.restyle(cfg)
        self.wifi_ok = core.wifi_allowed(core.current_ssid(), cfg["networks"])
        self.refresh()

    def set_mouse_follow(self, on):
        self.cfg["mouse_follow"] = on
        core.save_config(self.cfg)
        self.refresh()

    def _tick_mouse(self):
        if self.cfg["mouse_follow"] and not self.manual and self.wifi_ok:
            if self._wanted() != self.covers.active():
                self.refresh()
        return True

    def _tick_wifi(self):
        ok = core.wifi_allowed(core.current_ssid(), self.cfg["networks"])
        if ok != self.wifi_ok:
            self.wifi_ok = ok
            if not ok and self.cfg["auto_unblur"]:
                self.manual = self.before_preview = False
            self.refresh()
        return True

    def today_count(self):
        return core.today_count(self.stats, _today())

    def open_settings(self):
        from . import settings
        if self.settings_win is None:
            self.settings_win = settings.SettingsWindow(self)
            self.settings_win.connect("destroy", lambda *_: setattr(self, "settings_win", None))
        self.settings_win.present()


def main():
    if "--version" in sys.argv[1:]:  # answer without starting/holding the app
        print("NosyBlock %s" % __version__)
        return 0
    GLib.set_prgname("nosyblock")
    GLib.set_application_name("NosyBlock")
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
