"""Top-bar icon (AppIndicator)."""
import gi

try:  # Ubuntu 22.04+ ships Ayatana; 20.04 has the legacy library
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator3
except (ValueError, ImportError):
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3
from gi.repository import Gtk  # noqa: E402

from . import gnome  # noqa: E402

ICON_OFF = "security-medium-symbolic"
ICON_ON = "security-high-symbolic"


class Tray:
    def __init__(self, app):
        self.app = app
        self.ind = AppIndicator3.Indicator.new("nosyblock", ICON_OFF,
                                               AppIndicator3.IndicatorCategory.APPLICATION_STATUS)
        self.ind.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.ind.set_title("NosyBlock")
        m = Gtk.Menu()
        self.item_toggle = Gtk.MenuItem(label="Blur now")
        self.item_toggle.connect("activate", lambda *_: app.toggle())
        self.item_follow = Gtk.CheckMenuItem(label="Mouse-follow")
        self.follow_handler = self.item_follow.connect("toggled", lambda w: app.set_mouse_follow(w.get_active()))
        self.item_follow.set_sensitive(not gnome.is_wayland())
        self.item_count = Gtk.MenuItem(label="")
        self.item_count.set_sensitive(False)
        item_settings = Gtk.MenuItem(label="Settings…")
        item_settings.connect("activate", lambda *_: app.open_settings())
        item_quit = Gtk.MenuItem(label="Quit")
        item_quit.connect("activate", lambda *_: (app.covers.clear(), app.quit()))
        for it in (self.item_toggle, self.item_follow, Gtk.SeparatorMenuItem(), self.item_count,
                   Gtk.SeparatorMenuItem(), item_settings, item_quit):
            m.append(it)
        m.show_all()
        self.ind.set_menu(m)
        self.ind.set_secondary_activate_target(self.item_toggle)  # middle-click toggles
        self.update()

    def update(self):
        on = self.app.manual
        covered = bool(self.app.covers.active())
        self.ind.set_icon_full(ICON_ON if covered else ICON_OFF, "blurred" if covered else "clear")
        self.item_toggle.set_label("Unblur" if on else "Blur now")
        self.item_follow.handler_block(self.follow_handler)
        self.item_follow.set_active(self.app.cfg["mouse_follow"])
        self.item_follow.handler_unblock(self.follow_handler)
        self.item_count.set_label("👀 Blurred %d× today" % self.app.today_count())
