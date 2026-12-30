"""Settings window: same sections as the GTK one."""
import copy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget)

from .. import core
from . import overlay, winapi

CSS = """
#card { background: rgba(128,128,128,26); border: 1px solid rgba(128,128,128,64); border-radius: 12px; }
#title { font-weight: bold; color: gray; margin-top: 10px; }
#hint { color: gray; }
"""
CUSTOM = "Custom…"
MODIFIER_KEYS = (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_AltGr, Qt.Key_Meta)


def _named(widget, name):
    widget.setObjectName(name)
    return widget


def _plain(text):
    lbl = QLabel()
    lbl.setTextFormat(Qt.PlainText)  # network and monitor names are not ours: never render them as HTML
    lbl.setText(text)
    return lbl


def _hint(text):
    lbl = _named(_plain(text), "hint")
    lbl.setWordWrap(True)
    return lbl


class SettingsWindow(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.cfg = copy.deepcopy(app.cfg)
        self.quotes = core.load_quotes()
        self.capturing = False
        self.images = {}  # config key -> path field
        self.setWindowTitle("NosyBlock")
        self.setStyleSheet(CSS)
        self.resize(660, 720)
        outer = QVBoxLayout(self)
        outer.addLayout(self._header())
        self.stats = QLabel("👀 Blurred %d× today · %d total" % (app.today_count(), app.stats.get("total", 0)))
        outer.addWidget(self.stats)
        body = QWidget()
        col = QVBoxLayout(body)
        for title, rows in (("SCREENS", self._screens()), ("LOOK", self._look()),
                            ("MESSAGE", self._message()), ("PICTURE", self._picture()), ("SHORTCUT", self._shortcut()),
                            ("AUTOMATIC", self._automatic()), ("WI-FI", self._wifi()),
                            ("SYSTEM", self._system())):
            col.addWidget(_named(QLabel(title), "title"))
            card = _named(QFrame(), "card")
            box = QVBoxLayout(card)
            for r in rows:
                box.addWidget(r)
            col.addWidget(card)
        col.addStretch()
        area = self.area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.setMinimumWidth(560)
        area.setWidget(body)
        self.screens_status.hide()
        self._show_wifi()
        outer.addWidget(area)
        self._sync_visibility()

    # ---- helpers ----
    def _row(self, label, widget, hint=None):
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 4, 0, 4)
        left = QVBoxLayout()
        left.addWidget(_plain(label))
        if hint:
            left.addWidget(_hint(hint))
        box.addLayout(left, 1)
        box.addWidget(widget)
        widget.setAccessibleName(label)
        return row

    def _switch(self, key):
        cb = QCheckBox()
        cb.setChecked(self.cfg[key])
        cb.toggled.connect(lambda on: self.cfg.__setitem__(key, on))
        return cb

    def _scale(self, key, lo, hi, step, unit=1):
        """unit: config value of one slider step (sliders only hold whole numbers)."""
        sl = QSlider(Qt.Horizontal)
        sl.setRange(lo, hi)
        sl.setSingleStep(step)
        sl.setFixedWidth(200)
        sl.setValue(round(self.cfg[key] / unit))
        sl.valueChanged.connect(lambda v: self.cfg.__setitem__(key, round(v * unit, 2)))
        return sl

    def _image(self, key, empty):
        """Path field with a Browse button; clear the field for none."""
        field = self.images[key] = QLineEdit(self.cfg[key])
        field.setPlaceholderText(empty)
        field.setClearButtonEnabled(True)
        field.setAccessibleName("Image file")

        def pick():
            path, _ = QFileDialog.getOpenFileName(self, "Choose an image", field.text(),
                                                  "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
            if path:
                field.setText(path)
        browse = QPushButton("Browse…")
        browse.clicked.connect(pick)
        both = QWidget()
        box = QHBoxLayout(both)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(field)
        box.addWidget(browse)
        return both

    # ---- sections ----
    def _header(self):
        box = QHBoxLayout()
        box.addWidget(QLabel("<b>NosyBlock</b> · Keep your screen yours"), 1)
        self.try_btn = QPushButton("Try it")
        self.try_btn.setToolTip("Show the current look for 3 seconds")
        self.try_btn.clicked.connect(lambda: self.app.preview(self._collect()))
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._save)
        box.addWidget(self.try_btn)
        box.addWidget(self.save_btn)
        return box

    def _screens(self):
        mons = overlay.monitors()
        names = [n for n, _, _ in mons]
        primary = next((n for n, _, p in mons if p), None)
        chosen = core.selected_screens(names, primary, self.cfg["screens"])
        self.all_check = QCheckBox()
        self.all_check.setChecked(self.cfg["screens"] == "all")
        self.all_check.toggled.connect(self._sync_visibility)
        self.screen_checks = {}
        rows = []
        for n, s, p in mons:
            cb = self.screen_checks[n] = QCheckBox()
            cb.setChecked(n in chosen)
            size = s.geometry().size() * s.devicePixelRatio()
            rows.append(self._row(n, cb, "%s · %d×%d" % ("main screen" if p else "extra screen",
                                                         size.width(), size.height())))
        self.screens_status = QLabel("✗ tick at least one screen")
        self.screens_status.setStyleSheet("color: #e01b24")
        return rows + [self._row("Blur every screen", self.all_check), self.screens_status]

    def _look(self):
        self.mode = QComboBox()
        self.mode.addItem("Blur", "blur")
        self.mode.addItem("Decoy (fake busy screen)", "decoy")
        self.mode.setCurrentIndex(self.mode.findData(self.cfg["mode"]))
        self.mode.currentIndexChanged.connect(self._sync_visibility)
        self.decoy_row = self._row("Decoy image", self._image("decoy_image", "built-in"), "Leave empty for a built-in fake code editor")
        self.blur_rows = [self._row("Blur strength", self._scale("strength", 5, 40, 1)),
                          self._row("Tint", self._scale("tint", -20, 20, 1, 0.05), "left = lighter · right = darker")]
        return [self._row("Mode", self.mode), self.decoy_row] + self.blur_rows

    def _message(self):
        self.quote = QComboBox()
        self.quote.setMaximumWidth(280)
        for q in self.quotes:
            short = q["text"] if len(q["text"]) <= 45 else q["text"][:44] + "…"
            self.quote.addItem(short + ("  — " + q["author"] if q["author"] else ""), q)
        self.quote.addItem(CUSTOM)
        match = next((i for i, q in enumerate(self.quotes) if q["text"] == self.cfg["message"]), None)
        self.quote.setCurrentIndex(len(self.quotes) if match is None else match)
        self.quote.currentIndexChanged.connect(self._sync_visibility)
        self.custom = QLineEdit(self.cfg["message"] if match is None else "")
        self.custom.setPlaceholderText("Type your own message")
        self.custom.setMinimumWidth(260)
        self.custom_row = self._row("Your message", self.custom)
        self.emoji = QLineEdit(self.cfg["emoji"])
        self.emoji.setPlaceholderText("none")
        self.emoji.setFixedWidth(100)
        return [self._row("Show a message", self._switch("show_message")),
                self._row("Quote", self.quote), self.custom_row,
                self._row("Emoji", self.emoji, "Press Windows + . to pick one, or leave empty"),
                self._row("Text size", self._scale("font_size", 20, 80, 2))]

    def _picture(self):
        return [self._row("Show a picture", self._switch("show_picture"), "Works with or without a message"),
                self._row("Picture", self._image("picture", "none"), "Any image or animated GIF")]

    def _shortcut(self):
        self.accel_btn = QPushButton()
        self.accel_btn.setFocusPolicy(Qt.NoFocus)  # the pressed keys must reach the window, not the button
        self.accel_btn.clicked.connect(self._start_capture)
        self.accel_status = QLabel()
        self.accel_status.setWordWrap(True)
        self._show_accel()
        return [self._row("Blur / unblur", self.accel_btn, "Click, then press the keys you want"),
                self.accel_status]

    def _automatic(self):
        return [self._row("Mouse-follow", self._switch("mouse_follow"),
                          "Chosen screens blur when your mouse leaves them"),
                self._row("Unblur when leaving Wi-Fi", self._switch("auto_unblur"),
                          "Remove the blur if you leave the allowed networks")]

    def _wifi(self):
        self.net_checks = {}
        rows = [_hint("Blur only works on ticked networks. Tick none = works everywhere.")]
        for n in sorted(set(winapi.saved_wifi_networks()) | set(self.cfg["networks"])):
            cb = self.net_checks[n] = QCheckBox()
            cb.setChecked(n in self.cfg["networks"])
            cb.toggled.connect(self._show_wifi)
            rows.append(self._row(n, cb))
        if not self.net_checks:
            rows.append(QLabel("No saved Wi-Fi networks found"))
        self.wifi_status = QLabel()
        self.wifi_status.setWordWrap(True)
        self.wifi_status.setOpenExternalLinks(True)
        return rows + [self.wifi_status]

    def _show_wifi(self, *_):
        """Only once a network is ticked: reading its name makes Windows ask for location access."""
        text = ""
        if any(cb.isChecked() for cb in self.net_checks.values()):
            try:
                ssid = winapi.current_ssid()
                text = "Connected now: %s" % ssid if ssid else "Not connected to Wi-Fi now"
            except winapi.WifiUnknown:
                text = ("✗ Windows will not say which Wi-Fi you are on, so this rule cannot work. "
                        "<a href='%s'>Open Location settings</a> and turn on “Let desktop apps access "
                        "your location”." % winapi.LOCATION_SETTINGS)
        self.wifi_status.setTextFormat(Qt.RichText if text.startswith("✗") else Qt.PlainText)
        self.wifi_status.setText(text)
        self.wifi_status.setVisible(bool(text))

    def _system(self):
        return [self._row("Start at login", self._switch("autostart"),
                          "The shortcut, mouse-follow and tray icon only work while NosyBlock is running")]

    # ---- shortcut capture ----
    def _status(self, msg, ok):
        self.accel_status.setText(msg)
        self.accel_status.setStyleSheet("color: %s" % ("#2ec27e" if ok else "#e01b24"))
        self.shortcut_ok = ok

    def _show_accel(self):
        self.accel_btn.setText(winapi.accel_label(self.cfg["shortcut"]))
        try:
            free = self.app.hotkey.is_free(self.cfg["shortcut"])
        except ValueError as e:
            return self._status("✗ %s" % e, False)
        self._status("✓ free" if free else "✗ already used by Windows or another app", free)

    def _start_capture(self):
        self.capturing = True
        self.accel_btn.setText("Press keys… (Esc to cancel)")
        self.setFocus()

    def captured(self, accel):
        self.capturing = False
        self.cfg["shortcut"] = accel
        self._show_accel()

    def keyPressEvent(self, ev):
        if not self.capturing:
            return super().keyPressEvent(ev)
        if ev.key() in MODIFIER_KEYS:
            return  # wait for the real key
        if ev.key() == Qt.Key_Escape:
            self.capturing = False
            return self._show_accel()
        vk, mods = ev.nativeVirtualKey(), ev.modifiers()  # the key itself, whatever the keyboard language
        if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
            key = chr(vk).lower()
        elif 0x70 <= vk <= 0x87:
            key = "F%d" % (vk - 0x6F)
        else:
            key = "?"
        accel = "".join(tag for flag, tag in ((Qt.ControlModifier, "<Control>"), (Qt.AltModifier, "<Alt>"),
                                              (Qt.ShiftModifier, "<Shift>"), (Qt.MetaModifier, "<Super>"))
                        if mods & flag) + key
        try:
            winapi.parse_accel(accel)
        except ValueError as e:
            self.capturing = False
            self._show_accel()
            self.accel_status.setText("✗ %s" % e)
            return
        self.captured(accel)

    # ---- state ----
    def _sync_visibility(self, *_):
        for cb in self.screen_checks.values():
            cb.setEnabled(not self.all_check.isChecked())
        decoy = self.mode.currentData() == "decoy"
        self.decoy_row.setVisible(decoy)
        for r in self.blur_rows:
            r.setVisible(not decoy)
        self.custom_row.setVisible(self.quote.currentData() is None)

    def _collect(self):
        c = copy.deepcopy(self.cfg)
        c["screens"] = "all" if self.all_check.isChecked() else \
            [n for n, cb in self.screen_checks.items() if cb.isChecked()]
        c["mode"] = self.mode.currentData()
        c.update((key, field.text().strip()) for key, field in self.images.items())
        q = self.quote.currentData()
        c["message"], c["author"] = (q["text"], q["author"]) if q else (self.custom.text().strip(), "")
        c["emoji"] = self.emoji.text().strip()
        c["networks"] = [n for n, cb in self.net_checks.items() if cb.isChecked()]
        return c

    def _save(self):
        c = self._collect()
        self.screens_status.setVisible(not c["screens"])
        if not c["screens"]:
            return self.area.ensureWidgetVisible(self.screens_status)
        if self.shortcut_ok and not self.app.hotkey.set(c["shortcut"]):
            self._show_accel()  # taken since we checked
        if not self.shortcut_ok:
            return self.area.ensureWidgetVisible(self.accel_status)
        core.save_config(c)
        winapi.set_autostart(c["autostart"])
        self.app.apply_config(c)
        self.cfg = copy.deepcopy(c)
        self.save_btn.setText("Saved ✓")
        QTimer.singleShot(2000, self, lambda: self.save_btn.setText("Save"))
