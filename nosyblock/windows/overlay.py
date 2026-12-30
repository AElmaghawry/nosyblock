"""Cover monitors with a blurred snapshot (or decoy) plus an optional message. Qt twin of ../overlay.py."""
import html
import os
import random
import textwrap

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QLayout, QVBoxLayout, QWidget

from .. import core
from . import winapi


def monitors():
    """[(name, QScreen, is_primary)] in display order."""
    out, seen = [], set()
    primary = QGuiApplication.primaryScreen()
    for i, s in enumerate(QGuiApplication.screens()):
        name = s.name() or "monitor-%d" % i
        if name in seen:  # two monitors of the same model
            name = "%s-%d" % (name, i)
        seen.add(name)
        out.append((name, s, s == primary))
    return out


def pointer_monitor():
    at = QGuiApplication.screenAt(QCursor.pos())
    return next((name for name, s, _ in monitors() if s == at), None)


def shrink(pix, width, height, strength):
    """Blur by shrinking; the cover stretches it back. width/height are logical, so 150% screens
    (more pixels per letter) lose as much detail as 100% ones."""
    pix.setDevicePixelRatio(1)
    f = max(2, int(strength))
    return pix.scaled(max(1, width // f), max(1, height // f), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def blurred_snapshot(screen, strength):
    pix = screen.grabWindow(0)
    if pix.isNull():
        return None
    return shrink(pix, screen.geometry().width(), screen.geometry().height(), strength)


def draw_decoy(p, w, h):
    """A fake dark code editor, so the screen looks busy instead of hidden."""
    p.fillRect(0, 0, w, h, QColor.fromRgbF(0.11, 0.12, 0.15))
    font = QFont("Consolas")
    font.setStyleHint(QFont.Monospace)
    size = max(12, h // 50)
    font.setPixelSize(size)
    p.setFont(font)
    advance = QFontMetricsF(font).horizontalAdvance
    rng = random.Random(7)
    lh = int(size * 1.5)
    y, n = lh * 2, 1
    while y < h - lh:
        p.setPen(QColor.fromRgbF(0.4, 0.42, 0.48))
        p.drawText(size, y, "%4d" % n)
        x = size * 5.0
        for word in core.DECOY_CODE[(n - 1) % len(core.DECOY_CODE)].split(" "):
            if word:
                p.setPen(QColor.fromRgbF(*rng.choice(core.DECOY_COLORS)))
                p.drawText(int(x), y, word)
            x += advance(word + " ")
        y += lh
        n += 1


class Cover(QWidget):
    def __init__(self, screen, cfg, background):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setWindowTitle("NosyBlock cover")
        self.cfg, self.bg = cfg, background
        self.place(screen)
        if cfg["show_message"] and (cfg["message"] or cfg["emoji"]):
            box = QVBoxLayout(self)
            box.setSizeConstraint(QLayout.SetNoConstraint)  # a long message must not widen the cover
            size = int(cfg["font_size"])
            label = self._label(size)
            while size > 10 and label.sizeHint().width() > screen.geometry().width() * 0.95:
                size -= 2  # portrait or small screen: smaller text instead of a cut-off message
                label = self._label(size)
            box.addWidget(label, 0, Qt.AlignCenter)

    def place(self, screen):
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def _label(self, size):
        c = self.cfg
        lines = []
        if c["message"]:
            lines.append("<b>%s</b>" % html.escape(textwrap.fill(c["message"], 50)).replace("\n", "<br>"))
        if c["author"]:
            lines.append('<span style="font-size:%dpt">— %s</span>' % (size * 5 // 6, html.escape(c["author"])))
        if c["emoji"]:
            lines.append(html.escape(c["emoji"]))
        lbl = QLabel("<br>".join(lines))
        lbl.setTextFormat(Qt.RichText)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("background: rgba(0,0,0,153); color: white; padding: 30px 50px;"
                          "border-radius: 20px; font-size: %dpt;" % size)
        return lbl

    def paintEvent(self, _):
        p = QPainter(self)
        if self.bg is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(self.rect(), self.bg)
        elif self.cfg["mode"] == "blur":
            p.fillRect(self.rect(), QColor.fromRgbF(0.08, 0.08, 0.1))  # capture failed: still cover the screen
        else:
            draw_decoy(p, self.width(), self.height())
        t = float(self.cfg["tint"])
        if t and self.cfg["mode"] == "blur":
            v = 0 if t > 0 else 255
            p.fillRect(self.rect(), QColor(v, v, v, int(min(abs(t), 0.9) * 255)))
        p.end()


def make_background(screen, cfg):
    """Pixmap to show, or None for the drawn decoy. Call BEFORE covering that monitor."""
    if cfg["mode"] == "decoy":
        img = cfg.get("decoy_image")
        pix = QPixmap(img) if img and os.path.isfile(img) else QPixmap()
        return None if pix.isNull() else pix
    return blurred_snapshot(screen, cfg["strength"])


class Covers:
    """Keeps one Cover per monitor; set() shows exactly the wanted ones."""

    def __init__(self):
        self.windows = {}

    def set(self, wanted, cfg):
        screens = {name: s for name, s, _ in monitors()}
        for name in list(self.windows):
            if name not in wanted or name not in screens:
                w = self.windows.pop(name)
                w.hide()
                w.deleteLater()
            elif self.windows[name].geometry() != screens[name].geometry():
                self.windows[name].place(screens[name])  # never uncover a screen just because it was resized
        new = [n for n in wanted if n in screens and n not in self.windows]
        bgs = {n: make_background(screens[n], cfg) for n in new}  # snapshot all before showing any
        for n in new:
            w = self.windows[n] = Cover(screens[n], cfg, bgs[n])
            w.show()
        self.keep_on_top()
        return bool(new)

    def keep_on_top(self):
        for w in self.windows.values():
            winapi.keep_on_top(int(w.winId()))

    def clear(self):
        self.set(set(), None)

    def active(self):
        return set(self.windows)
