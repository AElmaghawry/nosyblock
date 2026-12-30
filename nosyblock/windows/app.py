"""NosyBlock background app for Windows: shortcut toggle, mouse-follow, Wi-Fi guard, tray icon."""
import argparse
import datetime
import getpass
import os
import sys
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from .. import __version__, core
from . import overlay, winapi

COMMANDS = {"toggle": "Blur / unblur now", "settings": "Open settings",
            "background": "Start without opening settings", "quit": "Quit NosyBlock",
            "remove-integration": "Remove start-at-login, then quit", "version": "Print version"}
WIFI_UNKNOWN = "Windows will not say which Wi-Fi you are on. Turn on Location for desktop apps."


def server_name():
    return "nosyblock-" + getpass.getuser()  # pipe names are shared by everyone on the PC


def icon():
    base = getattr(sys, "_MEIPASS", None) or os.path.join(os.path.dirname(core.__file__), "..")
    return QIcon(os.path.join(base, "data", "nosyblock.ico"))


def _today():
    return datetime.date.today().isoformat()


class HotkeyWindow(QWidget):
    """Never shown; owns the shortcut. A window (not the thread) gets it even while a menu is open."""

    def __init__(self, pressed):
        super().__init__()
        self.pressed = pressed
        self.setWindowTitle("NosyBlock shortcut")
        self.id, self.accel = 1, None
        self.hwnd = int(self.winId())

    def nativeEvent(self, kind, message):
        if winapi.hotkey_message(int(message)) == self.id:
            QTimer.singleShot(0, self.pressed)
            return True, 0
        return False, 0

    def set(self, accel):
        """Take the new keys before giving up the old ones. False (old ones kept) if they are in use."""
        if self.accel and core.normalize_accel(accel) == core.normalize_accel(self.accel):
            return True
        new = 3 - self.id
        if not winapi.register_hotkey(self.hwnd, new, accel):
            return False
        if self.accel:
            winapi.unregister_hotkey(self.hwnd, self.id)
        self.id, self.accel = new, accel
        return True

    def is_free(self, accel):
        if self.accel and core.normalize_accel(accel) == core.normalize_accel(self.accel):
            return True
        if not winapi.register_hotkey(self.hwnd, 3, accel):
            return False
        winapi.unregister_hotkey(self.hwnd, 3)
        return True


class Tray(QSystemTrayIcon):
    def __init__(self, app):
        super().__init__()
        self.app = app
        colour = icon()
        grey = QIcon(colour.pixmap(32, 32, QIcon.Disabled))
        self.icons = {True: colour, False: grey}
        self.menu = m = QMenu()
        self.toggle = m.addAction("Blur now", app.toggle)
        self.follow = m.addAction("Mouse-follow")
        self.follow.setCheckable(True)
        self.follow.triggered.connect(app.set_mouse_follow)  # triggered: only on a real click
        m.addSeparator()
        self.count = m.addAction("")
        self.count.setEnabled(False)
        m.addSeparator()
        m.addAction("Settings…", app.open_settings)
        m.addAction("Quit", app.quit)
        self.setContextMenu(m)
        self.activated.connect(self._clicked)
        self.on_message_click = None
        self.messageClicked.connect(lambda: self.on_message_click and self.on_message_click())
        self.update()
        self.show()

    def _clicked(self, reason):
        if reason == QSystemTrayIcon.MiddleClick:
            self.app.toggle()
        elif reason == QSystemTrayIcon.Trigger:
            self.menu.popup(self.geometry().center())
            self.menu.activateWindow()  # so a click elsewhere closes it

    def notify(self, text, on_click):
        self.on_message_click = on_click
        self.showMessage("NosyBlock", text, QSystemTrayIcon.Warning)

    def update(self):
        covered = bool(self.app.covers.active())
        self.setIcon(self.icons[covered])
        self.setToolTip("NosyBlock: blurred" if covered else "NosyBlock")
        self.toggle.setText("Unblur" if self.app.manual else "Blur now")
        self.follow.setChecked(self.app.cfg["mouse_follow"])
        self.count.setText("👀 Blurred %d× today" % self.app.today_count())


class App:
    def __init__(self, qapp):
        self.qapp = qapp
        self.cfg = core.load_config()
        self.stats = core.load_stats()
        self.manual = False
        self.covers = overlay.Covers()
        self.settings_win = None
        self.wifi_ok = winapi.wifi_state(self.cfg["networks"])
        self.frozen = set()  # what mouse-follow covered when the network became unknown
        self.tray = Tray(self)
        self.hotkey = HotkeyWindow(self._shortcut_pressed)
        self._claim_shortcut()
        self.preview_timer = QTimer(singleShot=True)
        self.preview_timer.timeout.connect(self._end_preview)
        for s in qapp.screens():
            s.geometryChanged.connect(self.refresh)
        qapp.screenAdded.connect(self._screen_added)
        qapp.screenRemoved.connect(self.refresh)
        qapp.primaryScreenChanged.connect(self.refresh)
        self.refresh()
        self.timers = []
        for ms, tick in ((150, self._tick_mouse), (15000, self._tick_wifi)):
            t = QTimer()
            t.timeout.connect(tick)
            t.start(ms)
            self.timers.append(t)
        self._warn_if_follow_is_stuck()

    # ---- commands ----
    def handle(self, command):
        if command == "quit":
            self.quit()
        elif command == "toggle" and core.config_exists():
            self.toggle()
        elif command != "background" or not core.config_exists():
            self.open_settings()

    def quit(self):
        self.covers.clear()
        self.tray.hide()  # otherwise Windows leaves a ghost icon
        self.qapp.quit()

    def _claim_shortcut(self):
        try:
            ok = self.hotkey.set(self.cfg["shortcut"])
        except ValueError:
            ok = False
        if not ok:
            self.tray.notify("The shortcut %s does not work: another app uses it. Click to choose another."
                             % winapi.accel_label(self.cfg["shortcut"]), self.open_settings)

    def _shortcut_pressed(self):
        if self.settings_win and self.settings_win.capturing and self.settings_win.isActiveWindow():
            self.settings_win.captured(self.hotkey.accel)
        else:
            self.toggle()

    # ---- behaviour ----
    def _wanted(self):
        mons = overlay.monitors()
        names = [n for n, _, _ in mons]
        primary = next((n for n, _, p in mons if p), names[0] if names else None)
        # Names are monitor models here, so another desk can match none of them: then use the default.
        # shortcut: two identical monitors are told apart by order only; use serial numbers if that mixes them up
        sel = (core.selected_screens(names, primary, self.cfg["screens"])
               or core.selected_screens(names, primary, "secondary"))
        follow = self.cfg["mouse_follow"]
        if follow and self.wifi_ok is None and not self.manual:
            return self.frozen & set(names)  # network unknown: neither blur more nor reveal anything
        follow = follow and self.wifi_ok
        ptr = overlay.pointer_monitor() if follow else None
        return core.screens_to_blur(names, sel, ptr, follow, self.manual)

    def refresh(self, *_):
        if self.covers.set(self._wanted(), self.cfg):
            self.stats = core.bump_stats(self.stats, _today())
            core.save_json(self.stats, core.STATS_PATH)
        self.tray.update()

    def _screen_added(self, screen):
        screen.geometryChanged.connect(self.refresh)
        self.refresh()

    def _set_wifi(self, state):
        if state is None and self.wifi_ok is not None:
            self.frozen = set() if self.manual else self.covers.active()
        self.wifi_ok = state

    def _warn_if_follow_is_stuck(self):
        if self.cfg["mouse_follow"] and self.wifi_ok is None:
            self._wifi_unknown()

    def _wifi_unknown(self):
        self.tray.notify(WIFI_UNKNOWN + " Click to open that setting.",
                         lambda: QDesktopServices.openUrl(QUrl(winapi.LOCATION_SETTINGS)))

    def toggle(self):
        """Shortcut: force-blur all chosen screens, or go back to normal / mouse-follow."""
        if self.preview_timer.isActive():
            self._end_preview()
            return
        if self.manual:
            self.manual = False
            self.refresh()  # mouse-follow (if on) decides what stays covered
            return
        self._set_wifi(winapi.wifi_state(self.cfg["networks"]))
        if self.wifi_ok is None:
            if self.covers.active():
                self.frozen = set()  # left over from mouse-follow: the user must be able to remove it
                self.refresh()
            else:
                self._wifi_unknown()
            return
        if not self.wifi_ok:
            return
        if not self.hotkey.accel:
            self._claim_shortcut()
            if not self.hotkey.accel:  # covering every screen now would lock the user out
                self.open_settings()
                return
        self.manual = True
        self.refresh()

    def _redraw(self):
        self.covers.restyle(self.cfg)
        self.refresh()

    def preview(self, cfg, seconds=3):
        """Show the given settings for a few seconds without saving them."""
        if not self.preview_timer.isActive():
            self.before_preview = (self.cfg, self.manual)
        self.cfg, self.manual = cfg, True
        self._redraw()
        self.preview_timer.start(seconds * 1000)

    def _end_preview(self):
        self.preview_timer.stop()
        self.cfg, self.manual = self.before_preview
        self._redraw()

    def apply_config(self, cfg):
        if self.preview_timer.isActive():
            self.preview_timer.stop()
            self.manual = self.before_preview[1]
        self.cfg = cfg
        self._set_wifi(winapi.wifi_state(cfg["networks"]))
        self._redraw()
        self._warn_if_follow_is_stuck()

    def set_mouse_follow(self, on):
        if self.preview_timer.isActive():
            self._end_preview()  # or we would save settings the user is only trying out
        self.cfg["mouse_follow"] = on
        core.save_config(self.cfg)
        self.refresh()
        self._warn_if_follow_is_stuck()

    def _tick_mouse(self):
        self.covers.keep_on_top()  # the taskbar and other apps can be topmost too
        if self.cfg["mouse_follow"] and not self.manual and self._wanted() != self.covers.active():
            self.refresh()

    def _tick_wifi(self):
        ok = winapi.wifi_state(self.cfg["networks"])
        if ok == self.wifi_ok:
            return
        if self.preview_timer.isActive():
            self._end_preview()  # a preview's covers must not be mistaken for mouse-follow's
        self._set_wifi(ok)
        if ok is None:
            self._wifi_unknown()
        elif not ok and self.cfg["auto_unblur"]:
            self.manual = False
        self.refresh()

    def today_count(self):
        return core.today_count(self.stats, _today())

    def open_settings(self):
        from . import settings
        if self.settings_win is None or not self.settings_win.isVisible():
            self.settings_win = settings.SettingsWindow(self)
        self.settings_win.showNormal()
        self.settings_win.raise_()
        self.settings_win.activateWindow()


def serve(app):
    """Listen for commands from later copies ('nosyblock --toggle')."""
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    if not server.listen(server_name()):
        raise RuntimeError(server.errorString())

    def connected():
        sock = server.nextPendingConnection()

        def read():
            if sock.canReadLine():
                command = bytes(sock.readLine().data()).decode().strip()
                sock.write(b"%d\n" % os.getpid())
                sock.waitForBytesWritten(1000)
                QTimer.singleShot(0, lambda: app.handle(command))
        sock.readyRead.connect(read)
        sock.disconnected.connect(sock.deleteLater)
        read()
    server.newConnection.connect(connected)
    return server


def send(command):
    """Hand the command to the running copy. For quit, return only once that copy is gone."""
    winapi.allow_foreground()
    for _ in range(50):  # it may still be starting
        sock = QLocalSocket()
        sock.connectToServer(server_name())
        if sock.waitForConnected(200):
            sock.write(command.encode() + b"\n")
            if sock.waitForReadyRead(5000):
                pid = int(sock.readLine().data())
                return command != "quit" or winapi.wait_for_exit(pid, 10000)
            return False
        time.sleep(0.1)
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="nosyblock")
    group = ap.add_mutually_exclusive_group()
    for name, text in COMMANDS.items():
        group.add_argument("--" + name, dest="command", action="store_const", const=name, help=text)
    command = ap.parse_args(argv).command or "settings"
    if command == "version":
        if sys.stdout:  # None in the installed, windowed .exe
            print("NosyBlock %s" % __version__)
        return 0
    if command == "remove-integration":
        winapi.set_autostart(False)
        command = "quit"
    qapp = QApplication(sys.argv[:1])
    if not winapi.claim_single_instance():
        return 0 if send(command) else 1
    if command == "quit":
        return 0
    qapp.setApplicationName("NosyBlock")
    qapp.setWindowIcon(icon())
    qapp.setQuitOnLastWindowClosed(False)  # keep running in the background with no window
    app = App(qapp)
    server = serve(app)
    QTimer.singleShot(0, lambda: app.handle(command))
    code = qapp.exec()
    server.close()
    return code
