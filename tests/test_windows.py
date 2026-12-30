"""Windows port. Pure tests run anywhere, Qt tests wherever PySide6 is installed, Win32 tests on Windows."""
import copy
import os
import sys
import tempfile
import unittest
from unittest import mock

from nosyblock import core
from nosyblock.windows import winapi

WINDOWS = sys.platform == "win32"
HERE = os.path.dirname(os.path.abspath(__file__))
BLINK, ROTATED = os.path.join(HERE, "blink.gif"), os.path.join(HERE, "rotated.jpg")  # 300×200, 40×20 turned
if not WINDOWS:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
try:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QColor, QKeyEvent, QMovie, QPixmap
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel
except ImportError:
    QApplication = None


class AccelTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(winapi.parse_accel("<Control><Alt>b"), (3, 0x42))
        self.assertEqual(winapi.parse_accel("<Primary><Shift>7"), (6, 0x37))
        self.assertEqual(winapi.parse_accel("F11"), (0, 0x7A))
        self.assertEqual(winapi.parse_accel("<Alt>F1"), (1, 0x70))

    def test_refused(self):
        for bad in ("<Super>b", "b", "<Shift>b", "F12", "F0", "<Control>?", "<Control>", ""):
            with self.assertRaises(ValueError, msg=bad):
                winapi.parse_accel(bad)

    def test_label(self):
        self.assertEqual(winapi.accel_label("<Control><Alt>b"), "Ctrl+Alt+B")


class WifiTest(unittest.TestCase):
    XML = ('<?xml version="1.0"?><WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">'
           "<name>My renamed profile</name><SSIDConfig><SSID><hex>436166C3A9</hex><name>x</name></SSID>"
           "<SSID><name>Office</name></SSID></SSIDConfig></WLANProfile>")

    def test_ssids_not_profile_name(self):
        self.assertEqual(winapi.ssids_from_profile(self.XML), ["Café", "Office"])

    def test_unknown_is_not_left(self):
        with mock.patch.object(winapi, "current_ssid", return_value="Cafe"):
            self.assertIs(winapi.wifi_state(["Office"]), False)
            self.assertIs(winapi.wifi_state(["Cafe"]), True)
        with mock.patch.object(winapi, "current_ssid", side_effect=winapi.WifiUnknown):
            self.assertIsNone(winapi.wifi_state(["Office"]))
            self.assertIs(winapi.wifi_state([]), True)


@unittest.skipUnless(WINDOWS, "Win32")
class Win32Test(unittest.TestCase):
    def test_autostart_round_trip(self):
        import winreg

        def value():
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, winapi.RUN_KEY) as k:
                    return winreg.QueryValueEx(k, winapi.RUN_NAME)[0]
            except FileNotFoundError:  # a fresh Windows has no Run key at all
                return None
        before = value()
        self.addCleanup(lambda: winapi.set_autostart(bool(before)))
        winapi.set_autostart(True)
        self.assertIn("--background", value())
        winapi.set_autostart(False)
        winapi.set_autostart(False)  # twice is fine
        self.assertIsNone(value())

    def test_wifi_calls_survive_any_machine(self):
        self.assertIsInstance(winapi.saved_wifi_networks(), list)
        try:
            winapi.current_ssid()
        except winapi.WifiUnknown:
            pass


@unittest.skipUnless(QApplication, "needs PySide6")
class QtCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp = QApplication.instance() or QApplication([])

    def setUp(self):
        from nosyblock.windows import app, overlay
        self.overlay = overlay
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.clash = getattr(self, "clash", set())  # shortcuts "owned by another app"
        cfg = dict(copy.deepcopy(core.DEFAULTS), screens="all", shortcut="<Control><Alt>F9")
        patches = [mock.patch.object(core, "load_config", lambda: cfg),
                   mock.patch.object(core, "load_stats", dict),
                   mock.patch.object(core, "STATS_PATH", os.path.join(d.name, "s.json")),
                   mock.patch.object(core, "config_exists", lambda: True),
                   mock.patch.object(core, "save_config", mock.Mock()),
                   mock.patch.object(winapi, "set_autostart", mock.Mock()),
                   mock.patch.object(winapi, "saved_wifi_networks", lambda: ["Office"])]
        if not WINDOWS:
            patches += [mock.patch.object(winapi, "keep_on_top", mock.Mock()),
                        mock.patch.object(winapi, "register_hotkey", lambda h, i, a: a not in self.clash),
                        mock.patch.object(winapi, "unregister_hotkey", mock.Mock()),
                        mock.patch.object(winapi, "hotkey_message", lambda a: None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.app = app.App(self.qapp)
        self.addCleanup(self.close)

    def close(self):
        for t in self.app.timers + [self.app.preview_timer]:
            t.stop()
        self.app.covers.clear()
        self.app.tray.hide()
        self.app.hotkey.destroy()  # frees the shortcut

    def covered(self):
        return self.app.covers.active() == {n for n, _, _ in self.overlay.monitors()}


class OverlayTest(QtCase):
    def test_blur_size_and_detail(self):
        """150% screen: more pixels, same logical size, so the same (small) amount of detail survives."""
        for ratio in (1, 1.5):
            pix = QPixmap(int(1920 * ratio), int(1080 * ratio))
            pix.setDevicePixelRatio(ratio)
            pix.fill(Qt.white)
            small = self.overlay.shrink(pix, 1920, 1080, 20)
            self.assertEqual((small.width(), small.height(), small.devicePixelRatio()), (96, 54, 1))

    def test_failed_capture_still_covers(self):
        with mock.patch.object(self.overlay, "snapshot", return_value=QPixmap()):
            self.app.toggle()
        cover = next(iter(self.app.covers.windows.values()))
        cover.cfg = dict(cover.cfg, tint=0)
        self.assertEqual(cover.grab().toImage().pixelColor(2, 2).name(), QColor.fromRgbF(0.08, 0.08, 0.1).name())

    def test_cover_fills_screen_and_decoy_draws(self):
        self.app.cfg["mode"] = "decoy"
        self.app.toggle()
        for name, screen, _ in self.overlay.monitors():
            cover = self.app.covers.windows[name]
            self.assertEqual(cover.geometry(), screen.geometry())
            label = cover.findChild(QLabel)
            self.assertGreaterEqual(label.width(), label.sizeHint().width())  # message not cut off
            img = cover.grab().toImage()
            colours = {img.pixel(x, y) for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}
            self.assertGreater(len(colours), 3)


class PictureTest(QtCase):
    def cover(self, **cfg):
        self.app.cfg.update(cfg)
        self.app.toggle()
        return next(iter(self.app.covers.windows.values()))

    def test_message_and_picture_are_independent(self):
        cover = self.cover(picture=BLINK)
        for message in (True, False):
            for picture in (True, False):
                cover.restyle(dict(cover.cfg, show_message=message, show_picture=picture))
                self.assertEqual(bool(cover.label), message)
                self.assertEqual(bool(cover.card and cover.card.findChildren(QMovie)), picture)
                self.assertEqual(bool(cover.card), message or picture)

    def test_gif_moves_and_stops_when_replaced(self):
        cover = self.cover(picture=BLINK, show_message=False)
        movie = cover.card.findChild(QMovie)
        frames = set()
        movie.frameChanged.connect(frames.add)
        QTest.qWait(800)
        self.assertEqual(frames, {0, 1})
        cover.restyle(dict(cover.cfg, picture=""))
        self.assertEqual(movie.state(), QMovie.NotRunning)
        self.assertIsNone(cover.card)

    def test_sizes(self):
        load = self.overlay.load_picture
        self.assertEqual(load(ROTATED, 500, 500).pixmap().size().toTuple(), (20, 40))  # turned, not enlarged
        self.assertEqual(load(ROTATED, 500, 10).pixmap().size().toTuple(), (5, 10))
        label = load(BLINK, 150, 150)
        self.assertEqual(label.movie().scaledSize().toTuple(), (150, 100))

    def test_missing_or_broken_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            broken = os.path.join(d, "x.gif")
            with open(BLINK, "rb") as src, open(broken, "wb") as f:
                f.write(src.read(20))
            for path in ("", os.path.join(d, "nope.png"), d, broken):
                self.assertIsNone(self.overlay.load_picture(path, 100, 100), path)


class AppTest(QtCase):
    def test_toggle(self):
        self.app.toggle()
        self.assertTrue(self.covered())
        self.assertEqual(self.app.today_count(), 1)
        self.app.toggle()
        self.assertFalse(self.app.covers.active())

    def test_mouse_follow_skips_pointer_screen(self):
        name = self.overlay.monitors()[0][0]
        with mock.patch.object(self.overlay, "pointer_monitor", return_value=name):
            self.app.set_mouse_follow(True)
            self.assertNotIn(name, self.app.covers.active())
        with mock.patch.object(self.overlay, "pointer_monitor", return_value=None):
            self.app._tick_mouse()
            self.assertIn(name, self.app.covers.active())

    def test_wifi_left_unblurs_but_unknown_keeps(self):
        self.app.toggle()
        with mock.patch.object(winapi, "wifi_state", return_value=None), \
                mock.patch.object(self.app.tray, "notify") as notify:
            self.app._tick_wifi()
            self.assertTrue(self.covered())
            notify.assert_called_once()
        with mock.patch.object(winapi, "wifi_state", return_value=False):
            self.app._tick_wifi()
        self.assertFalse(self.app.covers.active())

    def test_wifi_unknown_refuses_new_blur_loudly(self):
        with mock.patch.object(winapi, "wifi_state", return_value=None), \
                mock.patch.object(self.app.tray, "notify") as notify:
            self.app.toggle()
            notify.assert_called_once()
        self.assertFalse(self.app.covers.active())

    def test_wifi_unknown_freezes_mouse_follow_but_user_can_clear(self):
        with mock.patch.object(self.overlay, "pointer_monitor", return_value=None):
            self.app.set_mouse_follow(True)
        with mock.patch.object(winapi, "wifi_state", return_value=None):
            self.app._tick_wifi()
            self.app._tick_mouse()
            self.assertTrue(self.covered())
            self.app.toggle()
        self.assertFalse(self.app.covers.active())

    def test_preview_restores_what_was_there(self):
        self.app.toggle()
        cfg = dict(self.app.cfg, mode="decoy")
        self.app.preview(cfg, 0.2)
        QTest.qWait(600)
        self.assertTrue(self.covered())
        self.assertEqual(self.app.cfg["mode"], "blur")

    def test_mouse_follow_during_preview_does_not_save_preview(self):
        self.app.preview(dict(self.app.cfg, strength=33))
        self.app.set_mouse_follow(True)
        self.assertNotEqual(core.save_config.call_args[0][0]["strength"], 33)

    @unittest.skipIf(WINDOWS, "clash is simulated")
    def test_clash_keeps_old_shortcut(self):
        self.clash.add("<Control>q")
        self.assertFalse(self.app.hotkey.is_free("<Control>q"))
        self.assertFalse(self.app.hotkey.set("<Control>q"))
        self.assertEqual(self.app.hotkey.accel, "<Control><Alt>F9")

    @unittest.skipUnless(WINDOWS, "real clash")
    def test_real_clash_keeps_old_shortcut(self):
        from nosyblock.windows.app import HotkeyWindow
        other = HotkeyWindow(lambda: None)
        self.addCleanup(other.destroy)
        self.assertTrue(other.set("<Control><Alt><Shift>F8"))
        self.assertFalse(self.app.hotkey.is_free("<Control><Alt><Shift>F8"))
        self.assertFalse(self.app.hotkey.set("<Control><Alt><Shift>F8"))
        self.assertEqual(self.app.hotkey.accel, "<Control><Alt>F9")
        self.assertFalse(other.set("<Control><Alt>F9"))  # really still ours


    def test_settings_change_never_uncovers(self):
        self.app.toggle()
        before = dict(self.app.covers.windows)
        with mock.patch.object(self.overlay, "snapshot") as snap:
            self.app.apply_config(dict(self.app.cfg, strength=40, message="new"))
            snap.assert_not_called()  # it would photograph the cover, or need it removed
        self.assertEqual(self.app.covers.windows, before)
        cover = next(iter(before.values()))
        self.assertTrue(cover.isVisible())
        self.assertIn("new", cover.label.text())
        self.assertEqual(cover.bg.width(), cover.width() // 40)

    def test_unknown_monitors_fall_back_to_default(self):
        self.app.cfg["screens"] = ["monitor at another desk"]
        self.app.toggle()
        self.assertTrue(self.app.covers.active())

    def test_wifi_unknown_keeps_frozen_blur_through_save_and_preview(self):
        with mock.patch.object(self.overlay, "pointer_monitor", return_value=None):
            self.app.set_mouse_follow(True)
        with mock.patch.object(winapi, "wifi_state", return_value=None):
            self.app._tick_wifi()
            self.app.apply_config(dict(self.app.cfg, strength=30))
            self.assertTrue(self.covered())
            self.app.toggle()  # user clears it
            self.app.preview(self.app.cfg)
            self.app._end_preview()
            self.assertFalse(self.app.covers.active())  # and a preview does not bring it back

    def test_follow_without_wifi_answer_warns(self):
        with mock.patch.object(winapi, "wifi_state", return_value=None), \
                mock.patch.object(self.app.tray, "notify") as notify:
            self.app.apply_config(dict(self.app.cfg, mouse_follow=True))
            notify.assert_called()

    @unittest.skipIf(WINDOWS, "needs a fake press")
    def test_abandoned_capture_does_not_swallow_the_shortcut(self):
        self.app.open_settings()
        self.app.settings_win._start_capture()
        self.app.settings_win.hide()
        self.app._shortcut_pressed()
        self.assertTrue(self.covered())


@unittest.skipIf(WINDOWS, "clash is simulated")
class NoShortcutTest(QtCase):
    clash = {"<Control><Alt>F9"}

    def test_never_blurs_without_a_way_back(self):
        self.app.toggle()
        self.assertFalse(self.app.covers.active())
        self.assertTrue(self.app.settings_win.isVisible())
        self.app.settings_win.close()


class SettingsTest(QtCase):
    def setUp(self):
        super().setUp()
        self.app.open_settings()
        self.win = self.app.settings_win
        self.addCleanup(self.win.close)

    def press(self, vk, key, mods):
        self.win._start_capture()
        self.win.keyPressEvent(QKeyEvent(QEvent.KeyPress, key, mods, 0, vk, 0))

    def test_unchanged_settings_round_trip(self):
        got = self.win._collect()
        got["screens"] = "all" if self.app.cfg["screens"] == "all" else got["screens"]
        self.assertEqual(got, self.app.cfg)
        self.assertEqual(self.win.quote.count(), len(core.load_quotes()) + 1)

    def test_capture(self):
        self.press(0x4B, Qt.Key_K, Qt.ControlModifier | Qt.AltModifier)
        self.assertEqual(self.win.cfg["shortcut"], "<Control><Alt>k")
        self.press(0x4C, Qt.Key_L, Qt.MetaModifier)  # Windows key: refused, old choice stays
        self.assertEqual(self.win.cfg["shortcut"], "<Control><Alt>k")
        self.assertIn("✗", self.win.accel_status.text())

    def test_save_applies(self):
        self.press(0x4B, Qt.Key_K, Qt.ControlModifier | Qt.AltModifier)
        self.win.mode.setCurrentIndex(1)
        self.win.images["picture"].setText(BLINK)
        self.win._save()
        self.assertEqual(self.app.cfg["picture"], BLINK)
        saved = core.save_config.call_args[0][0]
        self.assertEqual((saved["mode"], saved["shortcut"]), ("decoy", "<Control><Alt>k"))
        self.assertEqual(self.app.hotkey.accel, "<Control><Alt>k")

    def test_wifi_name_read_only_when_ticked(self):
        with mock.patch.object(winapi, "current_ssid", side_effect=winapi.WifiUnknown) as read:
            self.win._show_wifi()
            read.assert_not_called()
            self.win.net_checks["Office"].setChecked(True)
            self.assertIn(winapi.LOCATION_SETTINGS, self.win.wifi_status.text())


del QtCase  # abstract: do not collect it on its own

if __name__ == "__main__":
    unittest.main()
