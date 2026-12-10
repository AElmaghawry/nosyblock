"""Cover monitors with a blurred snapshot (or decoy) plus an optional message."""
import os
import random
import textwrap

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

CSS = b"""
.nosy-msg { background: rgba(0,0,0,0.6); color: white; padding: 30px 50px; border-radius: 20px; }
.nosy-author { font-size: 60%; opacity: 0.8; }
"""
_css_done = False


def _ensure_css():
    global _css_done
    if not _css_done:
        p = Gtk.CssProvider()
        p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        _css_done = True


def monitors():
    """[(connector, Gdk.Rectangle, is_primary)] in display order."""
    d = Gdk.Display.get_default()
    out = []
    seen = set()
    for i in range(d.get_n_monitors()):
        m = d.get_monitor(i)
        name = m.get_model() or "monitor-%d" % i  # on X11 this is the connector, e.g. DP-1
        if name in seen:
            name = "%s-%d" % (name, i)
        seen.add(name)
        out.append((name, m.get_geometry(), m.is_primary()))
    return out


def pointer_monitor():
    d = Gdk.Display.get_default()
    _, x, y = d.get_default_seat().get_pointer().get_position()
    for name, g, _ in monitors():  # same names as monitors(), incl. de-duplication
        if g.x <= x < g.x + g.width and g.y <= y < g.y + g.height:
            return name
    return None


def blurred_snapshot(g, strength):
    root = Gdk.get_default_root_window()
    pix = Gdk.pixbuf_get_from_window(root, g.x, g.y, g.width, g.height)
    if pix is None:
        return None
    f = max(2, int(strength))
    small = pix.scale_simple(max(1, g.width // f), max(1, g.height // f), GdkPixbuf.InterpType.BILINEAR)
    return small.scale_simple(g.width, g.height, GdkPixbuf.InterpType.BILINEAR)


_CODE = [
    "def compute_trajectory(self, waypoints, dt=0.01):",
    "    poses = np.asarray(waypoints, dtype=np.float64)",
    "    for i, (p0, p1) in enumerate(zip(poses, poses[1:])):",
    "        seg = self.interpolate(p0, p1, steps=int(1 / dt))",
    "        self.publisher.publish(self.to_msg(seg))",
    "    return poses",
    "",
    "class PlannerNode(Node):",
    "    def __init__(self):",
    "        super().__init__('planner')",
    "        self.declare_parameter('scan_rate', 40.0)",
    "        self.sub = self.create_subscription(PointCloud2, '/scan', self.on_scan, 10)",
    "",
    "    def on_scan(self, msg):",
    "        cloud = pc2.read_points_numpy(msg, field_names=('x', 'y', 'z'))",
    "        obstacles = self.detector.find(cloud, min_size=0.05)",
    "        self.get_logger().info(f'{len(obstacles)} obstacles')",
    "",
    "if __name__ == '__main__':",
    "    rclpy.init()",
    "    rclpy.spin(PlannerNode())",
]


def draw_decoy(cr, w, h):
    """A fake dark code editor, so the screen looks busy instead of hidden."""
    cr.set_source_rgb(0.11, 0.12, 0.15)
    cr.paint()
    cr.select_font_face("Monospace")
    size = max(12, h // 50)
    cr.set_font_size(size)
    rng = random.Random(7)
    colors = [(0.78, 0.47, 0.87), (0.38, 0.69, 0.94), (0.6, 0.76, 0.47), (0.85, 0.85, 0.85), (0.9, 0.75, 0.48)]
    lh = int(size * 1.5)
    y, n = lh * 2, 1
    while y < h - lh:
        line = _CODE[(n - 1) % len(_CODE)]
        cr.set_source_rgb(0.4, 0.42, 0.48)
        cr.move_to(size, y)
        cr.show_text("%4d" % n)
        x = size * 5
        for word in line.split(" "):
            if word:
                cr.set_source_rgb(*rng.choice(colors))
            cr.move_to(x, y)
            cr.show_text(word + " ")
            x += cr.text_extents(word + " ").x_advance
        y += lh
        n += 1


class Cover(Gtk.Window):
    def __init__(self, geom, cfg, background):
        super().__init__(type=Gtk.WindowType.POPUP)
        _ensure_css()
        self.cfg, self.bg = cfg, background
        self.rect = (geom.x, geom.y, geom.width, geom.height)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.move(geom.x, geom.y)
        self.resize(geom.width, geom.height)
        ov = Gtk.Overlay()
        area = Gtk.DrawingArea()
        area.connect("draw", self._draw)
        ov.add(area)
        if cfg["show_message"] and (cfg["message"] or cfg["emoji"]):
            ov.add_overlay(self._label())
        self.add(ov)

    def _label(self):
        c = self.cfg
        esc = GLib.markup_escape_text
        parts = []
        if c["message"]:
            parts.append('<b>%s</b>' % esc(textwrap.fill(c["message"], 50)))
        if c["author"]:
            parts.append('<span size="smaller">— %s</span>' % esc(c["author"]))
        if c["emoji"]:
            parts.append(esc(c["emoji"]))
        lbl = Gtk.Label()
        lbl.set_markup('<span size="%d">%s</span>' % (int(c["font_size"]) * 1000, "\n".join(parts)))
        lbl.set_justify(Gtk.Justification.CENTER)
        lbl.set_halign(Gtk.Align.CENTER)
        lbl.set_valign(Gtk.Align.CENTER)
        lbl.get_style_context().add_class("nosy-msg")
        return lbl

    def _draw(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        if self.bg is None and self.cfg["mode"] == "blur":
            cr.set_source_rgb(0.08, 0.08, 0.1)  # capture failed: still cover the screen
            cr.paint()
        elif self.bg is None:
            draw_decoy(cr, w, h)
        else:
            Gdk.cairo_set_source_pixbuf(cr, self.bg, 0, 0)
            cr.paint()
        t = float(self.cfg["tint"])
        if t and self.cfg["mode"] == "blur":
            v = 0.0 if t > 0 else 1.0
            cr.set_source_rgba(v, v, v, min(abs(t), 0.9))
            cr.paint()
        return False


def make_background(geom, cfg):
    """Pixbuf to show, or None for the drawn decoy. Call BEFORE covering that monitor."""
    if cfg["mode"] == "decoy":
        img = cfg.get("decoy_image")
        if img and os.path.isfile(img):
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(img, geom.width, geom.height, False)
            except GLib.Error:
                pass
        return None
    return blurred_snapshot(geom, cfg["strength"])


class Covers:
    """Keeps one Cover per connector; set() shows exactly the wanted ones."""

    def __init__(self):
        self.windows = {}

    def set(self, wanted, cfg):
        geoms = {name: g for name, g, _ in monitors()}
        for name in list(self.windows):
            w = self.windows[name]
            g = geoms.get(name)
            moved = g is not None and (g.x, g.y, g.width, g.height) != w.rect
            if name not in wanted or g is None or moved:
                self.windows.pop(name).destroy()
        new = [n for n in wanted if n in geoms and n not in self.windows]
        bgs = {n: make_background(geoms[n], cfg) for n in new}  # snapshot all before showing any
        created = False
        for n in new:
            w = Cover(geoms[n], cfg, bgs[n])
            w.show_all()
            self.windows[n] = w
            created = True
        return created

    def clear(self):
        self.set(set(), None)

    def active(self):
        return set(self.windows)
