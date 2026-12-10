"""Settings window: simple card layout in GTK3."""
import copy

from gi.repository import Gdk, Gtk

from . import core, gnome, overlay

CSS = b"""
.nb-body { padding: 18px; }
.nb-card { background: alpha(@theme_fg_color, 0.04); border: 1px solid alpha(@theme_fg_color, 0.10);
           border-radius: 12px; padding: 6px 16px; }
.nb-row { padding: 8px 0; }
.nb-title { font-weight: bold; font-size: 85%; opacity: 0.6; margin: 14px 4px 6px 4px; }
.nb-hint { font-size: 85%; opacity: 0.6; }
.nb-stats { font-size: 110%; margin: 0 4px 4px 4px; }
.nb-ok { color: #2ec27e; } .nb-bad { color: #e01b24; }
"""
CUSTOM = "Custom…"


def _cls(w, *names):
    for n in names:
        w.get_style_context().add_class(n)
    return w


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="NosyBlock")
        self.app = app
        self.cfg = copy.deepcopy(app.cfg)
        self.quotes = core.load_quotes()
        self.capturing = False
        self.set_default_size(560, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        p = Gtk.CssProvider()
        p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._header()
        body = _cls(Gtk.Box(orientation=Gtk.Orientation.VERTICAL), "nb-body")
        if gnome.is_wayland():
            bar = Gtk.InfoBar(message_type=Gtk.MessageType.WARNING)
            bar.get_content_area().add(Gtk.Label(
                label="NosyBlock needs an X11 session. Log out, click ⚙ on the login screen and choose “Ubuntu on Xorg”.",
                wrap=True, xalign=0))
            body.pack_start(bar, False, False, 0)
            self.save_btn.set_sensitive(False)
            self.try_btn.set_sensitive(False)
        self.stats = _cls(Gtk.Label(xalign=0), "nb-stats")
        body.pack_start(self.stats, False, False, 0)
        for title, rows in (("SCREENS", self._screens()), ("LOOK", self._look()),
                            ("MESSAGE", self._message()), ("SHORTCUT", self._shortcut()),
                            ("AUTOMATIC", self._automatic()), ("WI-FI", self._wifi()),
                            ("SYSTEM", self._system())):
            body.pack_start(_cls(Gtk.Label(label=title, xalign=0), "nb-title"), False, False, 0)
            card = _cls(Gtk.Box(orientation=Gtk.Orientation.VERTICAL), "nb-card")
            for r in rows:
                card.pack_start(r, False, False, 0)
            body.pack_start(card, False, False, 0)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        sw.add(body)
        self.add(sw)
        self.connect("key-press-event", self._on_key)
        self._refresh_stats()
        self.show_all()
        self._sync_visibility()

    # ---- helpers ----
    def _row(self, label, widget, hint=None):
        box = _cls(Gtk.Box(spacing=12), "nb-row")
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        left.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
        if hint:
            left.pack_start(_cls(Gtk.Label(label=hint, xalign=0, wrap=True), "nb-hint"), False, False, 0)
        box.pack_start(left, True, True, 0)
        widget.set_valign(Gtk.Align.CENTER)
        box.pack_end(widget, False, False, 0)
        return box

    def _switch(self, key):
        sw = Gtk.Switch(active=self.cfg[key])
        sw.connect("notify::active", lambda w, _: self.cfg.__setitem__(key, w.get_active()))
        return sw

    def _scale(self, key, lo, hi, step, digits=0):
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_value(self.cfg[key])
        sc.set_digits(digits)
        sc.set_size_request(200, -1)
        sc.connect("value-changed", lambda w: self.cfg.__setitem__(
            key, round(w.get_value(), 2) if digits else int(w.get_value())))
        return sc

    # ---- sections ----
    def _header(self):
        hb = Gtk.HeaderBar(show_close_button=True, title="NosyBlock", subtitle="Keep your screen yours")
        self.save_btn = _cls(Gtk.Button(label="Save"), "suggested-action")
        self.save_btn.connect("clicked", self._save)
        self.try_btn = Gtk.Button(label="Try it")
        self.try_btn.set_tooltip_text("Show the current look for 3 seconds")
        self.try_btn.connect("clicked", lambda *_: self.app.preview(self._collect()))
        menu = Gtk.Menu()
        rm = Gtk.MenuItem(label="Remove shortcut (before uninstalling)")
        rm.connect("activate", self._remove_shortcut)
        menu.append(rm)
        menu.show_all()
        mb = Gtk.MenuButton(popup=menu)
        mb.add(Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))
        hb.pack_end(mb)
        hb.pack_end(self.save_btn)
        hb.pack_end(self.try_btn)
        self.set_titlebar(hb)

    def _screens(self):
        mons = overlay.monitors()
        names = [n for n, _, _ in mons]
        primary = next((n for n, _, p in mons if p), None)
        chosen = core.selected_screens(names, primary, self.cfg["screens"])
        self.all_check = Gtk.CheckButton(label="All screens", active=self.cfg["screens"] == "all")
        self.screen_checks = {}
        rows = []
        for n, g, p in mons:
            desc = "laptop / main screen" if p else "extra screen"
            cb = Gtk.CheckButton(active=n in chosen)
            self.screen_checks[n] = cb
            rows.append(self._row(n, cb, "%s · %d×%d" % (desc, g.width, g.height)))
        self.all_check.connect("toggled", lambda *_: self._sync_visibility())
        rows.append(self._row("Blur every screen", self.all_check))
        return rows

    def _look(self):
        self.mode = Gtk.ComboBoxText()
        self.mode.append("blur", "Blur")
        self.mode.append("decoy", "Decoy (fake busy screen)")
        self.mode.set_active_id(self.cfg["mode"])
        self.mode.connect("changed", lambda w: (self.cfg.__setitem__("mode", w.get_active_id()),
                                                self._sync_visibility()))
        self.decoy = Gtk.FileChooserButton(title="Decoy image", action=Gtk.FileChooserAction.OPEN)
        f = Gtk.FileFilter()
        f.set_name("Images")
        f.add_pixbuf_formats()
        self.decoy.add_filter(f)
        if self.cfg["decoy_image"]:
            self.decoy.set_filename(self.cfg["decoy_image"])
        self.decoy.connect("file-set", lambda w: self.cfg.__setitem__("decoy_image", w.get_filename() or ""))
        self.decoy_row = self._row("Decoy image", self.decoy, "Leave empty for a built-in fake code editor")
        self.blur_rows = [self._row("Blur strength", self._scale("strength", 5, 40, 1)),
                          self._row("Tint", self._scale("tint", -1, 1, 0.05, 2), "left = lighter · right = darker")]
        return [self._row("Mode", self.mode), self.decoy_row] + self.blur_rows

    def _message(self):
        self.quote = Gtk.ComboBoxText()
        self.quote.set_size_request(260, -1)
        match = None
        for i, q in enumerate(self.quotes):
            short = q["text"] if len(q["text"]) <= 45 else q["text"][:44] + "…"
            self.quote.append(str(i), short + ("  — " + q["author"] if q["author"] else ""))
            if q["text"] == self.cfg["message"]:
                match = str(i)
        self.quote.append("custom", CUSTOM)
        self.quote.set_active_id(match or "custom")
        self.quote.connect("changed", lambda *_: self._sync_visibility())
        self.custom = Gtk.Entry(text="" if match else self.cfg["message"], placeholder_text="Type your own message")
        self.custom.set_width_chars(28)
        self.custom_row = self._row("Your message", self.custom)
        self.emoji = Gtk.Entry(text=self.cfg["emoji"], show_emoji_icon=True, width_chars=8,
                               placeholder_text="none")
        return [self._row("Show a message", self._switch("show_message")),
                self._row("Quote", self.quote), self.custom_row,
                self._row("Emoji", self.emoji, "Click the smiley to pick, or leave empty"),
                self._row("Text size", self._scale("font_size", 20, 80, 2))]

    def _shortcut(self):
        self.accel_btn = Gtk.Button()
        self.accel_btn.connect("clicked", self._start_capture)
        self.accel_status = _cls(Gtk.Label(xalign=0), "nb-hint")
        self._show_accel()
        return [self._row("Blur / unblur", self.accel_btn, "Click, then press the keys you want"),
                self.accel_status]

    def _automatic(self):
        return [self._row("Mouse-follow", self._switch("mouse_follow"),
                          "Chosen screens blur when your mouse leaves them"),
                self._row("Unblur when leaving Wi-Fi", self._switch("auto_unblur"),
                          "Remove the blur if you leave the allowed networks")]

    def _wifi(self):
        nets = sorted(set(core.saved_wifi_networks()) | set(self.cfg["networks"]))
        self.net_checks = {}
        rows = [_cls(Gtk.Label(label="Blur only works on ticked networks. Tick none = works everywhere.",
                               xalign=0, wrap=True), "nb-hint", "nb-row")]
        cur = core.current_ssid()
        for n in nets:
            cb = Gtk.CheckButton(active=n in self.cfg["networks"])
            self.net_checks[n] = cb
            rows.append(self._row(n, cb, "connected now" if n == cur else None))
        if not nets:
            rows.append(self._row("No saved Wi-Fi networks found", Gtk.Label()))
        return rows

    def _system(self):
        return [self._row("Start at login", self._switch("autostart"),
                          "Needed for mouse-follow and the top-bar icon")]

    # ---- shortcut capture ----
    def _show_accel(self, msg=None, ok=True):
        self.accel_btn.set_label(Gtk.accelerator_get_label(*Gtk.accelerator_parse(self.cfg["shortcut"]))
                                 or self.cfg["shortcut"])
        clash = core.find_clash(self.cfg["shortcut"], gnome.taken_shortcuts())
        if msg is None:
            msg, ok = ("✓ free", True) if not clash else ("✗ already used by %s" % clash, False)
        self.accel_status.set_text(msg)
        ctx = self.accel_status.get_style_context()
        ctx.remove_class("nb-ok")
        ctx.remove_class("nb-bad")
        ctx.add_class("nb-ok" if ok else "nb-bad")
        self.shortcut_ok = ok

    def _start_capture(self, *_):
        self.capturing = True
        self.accel_btn.set_label("Press keys… (Esc to cancel)")

    def _on_key(self, _w, ev):
        if not self.capturing:
            return False
        if ev.keyval == Gdk.KEY_Escape:
            self.capturing = False
            self._show_accel()
            return True
        mods = ev.state & Gtk.accelerator_get_default_mod_mask()
        if Gdk.keyval_to_lower(ev.keyval) in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Control_L,
                                              Gdk.KEY_Control_R, Gdk.KEY_Alt_L, Gdk.KEY_Alt_R,
                                              Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_Meta_L, Gdk.KEY_Meta_R):
            return True  # wait for the real key
        self.capturing = False
        if not mods and not (Gdk.KEY_F1 <= ev.keyval <= Gdk.KEY_F35):
            self._show_accel("✗ use a modifier (Super, Ctrl, Alt) with the key", False)
            return True
        self.cfg["shortcut"] = Gtk.accelerator_name(Gdk.keyval_to_lower(ev.keyval), mods)
        self._show_accel()
        return True

    # ---- state ----
    def _sync_visibility(self):
        all_on = self.all_check.get_active()
        for cb in self.screen_checks.values():
            cb.set_sensitive(not all_on)
        decoy = self.mode.get_active_id() == "decoy"
        self.decoy_row.set_visible(decoy)
        for r in self.blur_rows:
            r.set_visible(not decoy)
        self.custom_row.set_visible(self.quote.get_active_id() == "custom")

    def _refresh_stats(self):
        s = self.app.stats
        self.stats.set_text("👀 Blurred %d× today · %d total" % (self.app.today_count(), s.get("total", 0)))

    def _collect(self):
        c = copy.deepcopy(self.cfg)
        if self.all_check.get_active():
            c["screens"] = "all"
        else:
            c["screens"] = [n for n, cb in self.screen_checks.items() if cb.get_active()]
        qid = self.quote.get_active_id()
        if qid == "custom":
            c["message"], c["author"] = self.custom.get_text().strip(), ""
        else:
            q = self.quotes[int(qid)]
            c["message"], c["author"] = q["text"], q["author"]
        c["emoji"] = self.emoji.get_text().strip()
        c["networks"] = [n for n, cb in self.net_checks.items() if cb.get_active()]
        return c

    def _save(self, *_):
        if not self.shortcut_ok:
            return
        c = self._collect()
        if c["screens"] == []:
            self.accel_status.set_text("✗ tick at least one screen")
            return
        core.save_config(c)
        try:
            gnome.set_shortcut(c["shortcut"])
        except Exception as e:  # GSettings missing (non-GNOME desktop)
            self.accel_status.set_text("Saved, but the shortcut could not be set: %s" % e)
        gnome.set_autostart(c["autostart"])
        self.app.apply_config(c)
        self.cfg = c
        self.save_btn.set_label("Saved ✓")
        from gi.repository import GLib
        GLib.timeout_add_seconds(2, lambda: (self.save_btn.set_label("Save"), False)[1])

    def _remove_shortcut(self, *_):
        gnome.remove_shortcut()
        self.accel_status.set_text("Shortcut removed. You can now uninstall NosyBlock safely.")
