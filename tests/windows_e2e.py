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
        w, h = size()
        print("windows on top:", {title_at(x, y) for x in range(2, w, w // 24) for y in range(2, h, h // 16)})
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


def start_menu_closed():
    """A fresh Windows opens Start by itself, and nothing can cover it. Close it like a user would."""
    w, h = size()
    if title_at(w // 2, h // 2) != "Start":
        return True
    for flags in (0, 2):
        user32.keybd_event(0x1B, 0, flags, 0)  # Esc
    QTest.qWait(1000)
    return False


def pattern_in_front():
    """The runner's own terminal can pop up over the pattern. Topmost and back again brings ours forward."""
    for order in (-1, -2):
        user32.SetWindowPos(wintypes.HWND(int(pattern.winId())), wintypes.HWND(order), 0, 0, 0, 0, 0x13)
    QTest.qWait(200)
    w, h = size()
    return all(title_at(x, y) == "test pattern" for x in range(2, w, w // 24) for y in range(2, h - 100, h // 16))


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
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, "NosyBlock")[0]
    except FileNotFoundError:
        return None


def start():
    subprocess.Popen([EXE, "--background"])
    check(until(lambda: any(n.startswith("nosyblock-") for n in os.listdir(r"\\.\pipe\\")), 90), "app starts")


def install():
    check(run(SETUP, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=" + os.path.join(SHOTS, "setup.log"),
              timeout=300) == 0
          and os.path.exists(EXE), "installer succeeds")


def uninstall():
    run(glob.glob(os.path.join(APP, "unins*.exe"))[0], "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
    check(until(lambda: not os.path.exists(EXE)), "uninstaller removes the app")  # it works from a temp copy


class Pattern(QWidget):
    """Fine checkerboard: yellow on the left half, cyan on the right."""

    def paintEvent(self, _):
        half = self.width() // 2
        for x, colour in ((0, Qt.yellow), (half, Qt.cyan)):
            tile = QPixmap(4, 4)
            tile.fill(colour)
            p = QPainter(tile)
            p.fillRect(0, 0, 2, 2, Qt.black)
            p.fillRect(2, 2, 2, 2, Qt.black)
            p.end()
            p = QPainter(self)
            p.fillRect(x, 0, self.width() - half, self.height(), QBrush(tile))
            p.end()


def still_a_blurred_picture():
    img = screen.grabWindow(0).toImage()
    left, right = (img.pixelColor(img.width() * n // 4, img.height() // 3) for n in (1, 3))
    return left.red() > left.blue() + 40 and right.blue() > right.red() + 40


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
check(run(EXE, "--quit") == 0 and first.wait(5) is not None, "--quit returns after the running copy has exited")

os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump({"screens": "all", "show_message": False, "tint": 0, "strength": 20}, f)
start()
check(until(start_menu_closed), "Start menu is closed")
check(until(pattern_in_front), "test pattern is in front")
check(run(EXE, "--toggle") == 0, "--toggle reaches the running copy")
check(until(cover_on_top_everywhere), "cover is on top everywhere")
check(title_at(*middle) == COVER, "including the taskbar")
QTest.qWait(500)
shot("blurred")
check(contrast() < 4, "test pattern is unreadable (contrast %.1f)" % contrast())
check(still_a_blurred_picture(), "and it is a blurred picture, not a plain fill")

red = Red(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
red.setGeometry(100, 100, 300, 200)
red.show()
went_over = False
for _ in range(200):  # the cover comes back within 150 ms, so try to catch the moment in between
    user32.SetWindowPos(wintypes.HWND(int(red.winId())), wintypes.HWND(-1), 0, 0, 0, 0, 0x13)
    went_over = went_over or title_at(*[int(v * screen.devicePixelRatio()) for v in (250, 200)]) != COVER
    QTest.qWait(10)
check(went_over, "another topmost window can get above the cover for a moment")
check(until(cover_on_top_everywhere, 3), "cover returns above another topmost window")
red.close()

run(EXE, "--toggle")
check(until(lambda: not visible(COVER)) and until(lambda: contrast() > 40), "second toggle shows the screen again")

check(until(start_menu_closed), "Start menu is still closed")
check(until(pattern_in_front), "test pattern is still in front")
pattern.activateWindow()
QTest.qWait(300)
before = user32.GetForegroundWindow()
check(before == int(pattern.winId()), "test window has focus")
for flags in (0, 2):  # press, then release Ctrl+Alt+B
    for vk in (0x11, 0x12, 0x42):
        user32.keybd_event(vk, 0, flags, 0)
check(until(lambda: visible(COVER), 5), "Ctrl+Alt+B blurs while another app has focus")
check(user32.GetForegroundWindow() == before, "focus stays in that app")

install()  # upgrade while running and blurred
check(not visible(COVER), "upgrade stops the running copy")
install()  # upgrade while not running
with open(CONFIG, "w", encoding="utf-8") as f:
    json.dump({"screens": "all", "show_message": False, "tint": 0,
               "picture": os.path.join(os.path.dirname(os.path.abspath(__file__)), "blink.gif")}, f)
start()
check(run(EXE, "--toggle") == 0 and until(lambda: visible(COVER)), "still works after an upgrade")


def centre_colour():
    img = screen.grabWindow(0).toImage()
    c = img.pixelColor(img.width() // 2, img.height() // 2)
    return "red" if c.red() > 200 > c.blue() else "blue" if c.blue() > 200 > c.red() else "other"


colours = set()
check(until(lambda: colours.add(centre_colour()) or {"red", "blue"} <= colours, 15), "GIF is shown and moves")
shot("gif")

for running in (True, False):
    if not running:
        install()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        winreg.SetValueEx(key, "NosyBlock", 0, winreg.REG_SZ, EXE)
    uninstall()
    check(run_entry() is None and not visible(COVER),
          "uninstall leaves no start-at-login entry (%srunning)" % ("" if running else "not "))
print("ALL PASSED")
