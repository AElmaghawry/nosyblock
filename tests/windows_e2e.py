"""Install the real setup .exe on a real Windows desktop and check it from the outside.

Usage: python tests/windows_e2e.py dist/NosyBlock-Setup-X.exe screenshots/
Refuses to run outside CI: it overwrites NosyBlock's settings and uninstalls it.
"""
import ctypes
import glob
import json
import os
import subprocess
import sys
import time
import winreg
from ctypes import wintypes

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

if not os.environ.get("CI"):
    sys.exit("CI only: this overwrites NosyBlock settings and uninstalls it")
SETUP, SHOTS = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
APP = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "NosyBlock")
EXE = os.path.join(APP, "NosyBlock.exe")
CONFIG = os.path.join(os.environ["APPDATA"], "nosyblock", "config.json")
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
COVER = "NosyBlock cover"
user32 = ctypes.WinDLL("user32")
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = user32.FindWindowW.restype = user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
qapp = QApplication([])
screen = qapp.primaryScreen()


def check(ok, what):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        shot("failure")
        raise SystemExit(1)


def until(cond, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cond():
            return True
        QTest.qWait(100)
    return False


def shot(name):
    screen.grabWindow(0).save(os.path.join(SHOTS, name + ".png"))


def run(*args, timeout=90):
    return subprocess.run(list(args), timeout=timeout).returncode


def visible(title):
    h = user32.FindWindowW(None, title)
    return bool(h and user32.IsWindowVisible(h))


def title_at(x, y):
    top = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(x, y)), 2)  # GA_ROOT
    buf = ctypes.create_unicode_buffer(200)
    user32.GetWindowTextW(top, buf, 200)
    return buf.value


def size():
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def cover_on_top_everywhere():
    w, h = size()
    return all(title_at(x, y) == COVER for x in range(2, w, w // 24) for y in [*range(2, h, h // 16), h - 2])


def contrast():
    """Mean difference between neighbouring pixels; the test pattern makes it huge, a blur removes it."""
    img = screen.grabWindow(0).toImage().convertToFormat(QImage.Format_Grayscale8)
    total = n = 0
    for y in range(4, img.height() - 4, 9):
        row = bytes(img.constScanLine(y))[:img.width()]
        total += sum(abs(a - b) for a, b in zip(row, row[1:]))
        n += img.width() - 1
    return total / n


def run_entry():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
        try:
            return winreg.QueryValueEx(k, "NosyBlock")[0]
        except FileNotFoundError:
            return None


def install():
    check(run(SETUP, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=" + os.path.join(SHOTS, "setup.log")) == 0
          and os.path.exists(EXE), "installer succeeds")


def uninstall():
    run(glob.glob(os.path.join(APP, "unins*.exe"))[0], "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
    check(until(lambda: not os.path.exists(EXE)), "uninstaller removes the app")  # it works from a temp copy


class Pattern(QWidget):
    def paintEvent(self, _):
        tile = QPixmap(4, 4)
        tile.fill(Qt.white)
        p = QPainter(tile)
        p.fillRect(0, 0, 2, 2, Qt.black)
        p.fillRect(2, 2, 2, 2, Qt.black)
        p.end()
        p = QPainter(self)
        p.fillRect(self.rect(), QBrush(tile))
        p.end()


class Red(QWidget):
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("red"))
        p.end()


os.makedirs(SHOTS, exist_ok=True)
pattern = Pattern(None, Qt.FramelessWindowHint)
pattern.setWindowTitle("test pattern")
pattern.setGeometry(screen.geometry())
pattern.show()
pattern.activateWindow()
check(until(lambda: contrast() > 40), "a usable desktop shows the test pattern")
taskbar = wintypes.RECT()
bar = user32.FindWindowW("Shell_TrayWnd", None)
check(bool(bar and user32.IsWindowVisible(bar)), "a taskbar is present")
user32.GetWindowRect(bar, ctypes.byref(taskbar))
middle = ((taskbar.left + taskbar.right) // 2, (taskbar.top + taskbar.bottom) // 2)

install()
first = subprocess.Popen([EXE, "--toggle"])
check(until(lambda: visible("NosyBlock"), 60), "first toggle without settings opens Settings (quotes were bundled)")
QTest.qWait(1000)
shot("settings")
check(not visible(COVER), "and does not blur")
check(run(EXE, "--quit") == 0 and first.poll() is not None, "--quit returns after the running copy has exited")

os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump({"screens": "all", "show_message": False, "tint": 0, "strength": 20}, f)
subprocess.Popen([EXE, "--background"])
check(run(EXE, "--toggle") == 0, "--toggle reaches the running copy")
check(until(cover_on_top_everywhere), "cover is on top everywhere")
check(title_at(*middle) == COVER, "including the taskbar")
QTest.qWait(500)
shot("blurred")
check(contrast() < 4, "test pattern is unreadable (contrast %.1f)" % contrast())

red = Red(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
red.setGeometry(100, 100, 300, 200)
red.show()
red.raise_()
QTest.qWait(300)
check(until(cover_on_top_everywhere, 3), "cover returns above another topmost window")
red.close()

run(EXE, "--toggle")
check(until(lambda: not visible(COVER)) and until(lambda: contrast() > 40), "second toggle shows the screen again")

pattern.activateWindow()
QTest.qWait(300)
before = user32.GetForegroundWindow()
for flags in (0, 2):  # press, then release Ctrl+Alt+B
    for vk in (0x11, 0x12, 0x42):
        user32.keybd_event(vk, 0, flags, 0)
check(until(lambda: visible(COVER), 5), "Ctrl+Alt+B blurs while another app has focus")
check(user32.GetForegroundWindow() == before, "focus stays in that app")

install()  # upgrade while running and blurred
check(not visible(COVER), "upgrade stops the running copy")
install()  # upgrade while not running
subprocess.Popen([EXE, "--background"])
check(run(EXE, "--toggle") == 0 and until(lambda: visible(COVER)), "still works after an upgrade")

for running in (True, False):
    if not running:
        install()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        winreg.SetValueEx(key, "NosyBlock", 0, winreg.REG_SZ, EXE)
    uninstall()
    check(run_entry() is None and not visible(COVER),
          "uninstall leaves no start-at-login entry (%srunning)" % ("" if running else "not "))
print("ALL PASSED")
