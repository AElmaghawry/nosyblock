"""Cover monitors with a blurred snapshot (or decoy) plus an optional message. Qt twin of ../overlay.py."""
import html
import os
import random
import textwrap

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QImageReader, QMovie,
                           QPainter, QPixmap)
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
    pix = QPixmap(pix)
    pix.setDevicePixelRatio(1)
    f = max(2, int(strength))
    return pix.scaled(max(1, width // f), max(1, height // f), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def snapshot(screen):
    """Sharp picture of a screen. Call BEFORE covering it."""
    return screen.grabWindow(0)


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


def load_picture(path, max_w, max_h):
    """Label showing an image or animated GIF, shrunk to fit; None if there is nothing to show."""
    if not path or not os.path.isfile(path):
        return None
    reader = QImageReader(path)
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)  # phone photos
    animated = reader.supportsAnimation() and reader.imageCount() != 1
    first = reader.read()
    if first.isNull():
        return None
    size = first.size()
    if size.width() > max_w or size.height() > max_h:
        size = size.scaled(int(max_w), int(max_h), Qt.KeepAspectRatio).expandedTo(QSize(1, 1))
    lbl = QLabel()
    lbl.setAlignment(Qt.AlignCenter)
    if animated:
        movie = QMovie(path, QByteArray(), lbl)
        movie.setScaledSize(size)
        lbl.setMovie(movie)
        movie.start()
    else:
        lbl.setPixmap(QPixmap.fromImage(first.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)))
    return lbl


class Cover(QWidget):
    def __init__(self, screen, cfg, picture):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setWindowTitle("NosyBlock cover")
        self.picture = picture  # kept in memory, so new settings never need the screen uncovered
        self.box = QVBoxLayout(self)
        self.box.setSizeConstraint(QLayout.SetNoConstraint)  # a long message must not widen the cover
        self.card = self.label = None
        self.place(screen)
        self.restyle(cfg)

    def restyle(self, cfg):
        self.cfg, self.bg = cfg, make_background(self.picture, self.width(), self.height(), cfg)
        if self.card:
            for movie in self.card.findChildren(QMovie):
                movie.stop()
            self.card.hide()
            self.card.deleteLater()
            self.card = self.label = None
        if cfg["show_message"] and (cfg["message"] or cfg["emoji"]):
            size = int(cfg["font_size"])
            self.label = self._label(size)
            while size > 10 and self.label.sizeHint().width() > self.width() * 0.95 - 100:
                size -= 2  # portrait or small screen: smaller text instead of a cut-off message
                self.label = self._label(size)
        image = load_picture(cfg["picture"], self.width() * 0.8, self.height() * 0.5) if cfg["show_picture"] else None
        if self.label or image:
            self.card = QWidget()
            col = QVBoxLayout(self.card)
            col.setSpacing(16)
            if self.label:  # dark card only behind text
                self.card.setObjectName("card")
                self.card.setAttribute(Qt.WA_StyledBackground)
                self.card.setStyleSheet("#card { background: rgba(0,0,0,153); border-radius: 20px; }")
                col.setContentsMargins(50, 30, 50, 30)
                col.addWidget(self.label)
            if image:
                col.addWidget(image, 0, Qt.AlignCenter)
            self.box.addWidget(self.card, 0, Qt.AlignCenter)
        self.update()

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
        lbl.setStyleSheet("color: white; font-size: %dpt;" % size)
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


def make_background(picture, width, height, cfg):
    """Pixmap to show, or None for the drawn decoy (or, in blur mode, a failed capture)."""
    if cfg["mode"] == "decoy":
        img = cfg.get("decoy_image")
        pix = QPixmap(img) if img and os.path.isfile(img) else QPixmap()
        return None if pix.isNull() else pix
    return None if picture.isNull() else shrink(picture, width, height, cfg["strength"])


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
                self.windows[name].restyle(self.windows[name].cfg)  # fit text and picture to the new size
        new = [n for n in wanted if n in screens and n not in self.windows]
        pictures = {n: snapshot(screens[n]) for n in new}  # snapshot all before showing any
        for n in new:
            w = self.windows[n] = Cover(screens[n], cfg, pictures[n])
            w.show()
        self.keep_on_top()
        return bool(new)

    def restyle(self, cfg):
        for w in self.windows.values():
            w.restyle(cfg)

    def keep_on_top(self):
        for w in self.windows.values():
            winapi.keep_on_top(int(w.winId()))

    def clear(self):
        self.set(set(), None)

    def active(self):
        return set(self.windows)
