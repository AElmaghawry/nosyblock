import json
import os
import sys
import tempfile
import unittest

from nosyblock import core


class ConfigTest(unittest.TestCase):
    def test_missing_file_gives_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = core.load_config(os.path.join(d, "nope.json"))
        self.assertEqual(cfg, core.DEFAULTS)
        self.assertIsNot(cfg, core.DEFAULTS)

    def test_round_trip_and_unknown_keys_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sub", "config.json")
            cfg = dict(core.DEFAULTS, message="hi", strength=30)
            core.save_config(cfg, p)
            with open(p) as f:
                raw = json.load(f)
            raw["junk"] = 1
            with open(p, "w") as f:
                json.dump(raw, f)
            got = core.load_config(p)
        self.assertEqual(got["message"], "hi")
        self.assertEqual(got["strength"], 30)
        self.assertNotIn("junk", got)

    def test_corrupt_file_gives_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.json")
            with open(p, "w") as f:
                f.write("{not json")
            self.assertEqual(core.load_config(p), core.DEFAULTS)

    def test_wrong_types_fall_back_to_default(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.json")
            with open(p, "w") as f:
                json.dump({"strength": "lots", "networks": "Office"}, f)
            got = core.load_config(p)
        self.assertEqual(got["strength"], core.DEFAULTS["strength"])
        self.assertEqual(got["networks"], [])

    def test_picture_setting(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.json")
            for raw, picture in (({"emoji": "👿"}, ""), ({"picture": "/x/dog.gif"}, "/x/dog.gif"), ({"picture": 5}, "")):
                with open(p, "w") as f:
                    json.dump(raw, f)
                got = core.load_config(p)
                self.assertEqual(got["picture"], picture)
                self.assertEqual(got["emoji"], raw.get("emoji", ""))  # saved emoji are kept

    def test_out_of_range_and_bad_mode_fall_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.json")
            with open(p, "w") as f:
                f.write('{"strength": NaN, "font_size": 1e9, "tint": -5, "mode": "x"}')
            got = core.load_config(p)
        for k in ("strength", "font_size", "tint", "mode"):
            self.assertEqual(got[k], core.DEFAULTS[k])


class PlatformTest(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "Linux values")
    def test_linux_defaults_unchanged(self):
        home = os.path.expanduser("~")
        self.assertEqual(core.CONFIG_PATH, home + "/.config/nosyblock/config.json")
        self.assertEqual(core.STATS_PATH, home + "/.local/share/nosyblock/stats.json")
        self.assertEqual(core.DEFAULTS["shortcut"], "<Super>b")

    @unittest.skipUnless(sys.platform == "win32", "Windows values")
    def test_windows_defaults(self):
        self.assertEqual(core.CONFIG_PATH, os.path.join(os.environ["APPDATA"], "nosyblock", "config.json"))
        self.assertEqual(core.DEFAULTS["shortcut"], "<Control><Alt>b")

    def test_emoji_config_is_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.json")
            cfg = dict(core.DEFAULTS, emoji="👿")
            core.save_config(cfg, p)
            with open(p, "rb") as f:
                self.assertIn("👿".encode("utf-8"), f.read())
            self.assertEqual(core.load_config(p), cfg)


class WifiTest(unittest.TestCase):
    def test_empty_list_allows_everywhere(self):
        self.assertTrue(core.wifi_allowed(None, []))
        self.assertTrue(core.wifi_allowed("Cafe", []))

    def test_listed_network_only(self):
        self.assertTrue(core.wifi_allowed("Office-WiFi", ["Office-WiFi"]))
        self.assertFalse(core.wifi_allowed("Cafe", ["Office-WiFi"]))
        self.assertFalse(core.wifi_allowed(None, ["Office-WiFi"]))


class ScreensTest(unittest.TestCase):
    MONS = ["eDP-1", "DP-2-3"]

    def test_manual_blurs_all_selected(self):
        self.assertEqual(core.screens_to_blur(self.MONS, ["DP-2-3"], "DP-2-3", True, True), {"DP-2-3"})
        self.assertEqual(core.screens_to_blur(self.MONS, "all", "eDP-1", False, True), set(self.MONS))

    def test_nothing_when_off(self):
        self.assertEqual(core.screens_to_blur(self.MONS, "all", "eDP-1", False, False), set())

    def test_mouse_follow_skips_pointer_screen(self):
        self.assertEqual(core.screens_to_blur(self.MONS, ["DP-2-3"], "eDP-1", True, False), {"DP-2-3"})
        self.assertEqual(core.screens_to_blur(self.MONS, ["DP-2-3"], "DP-2-3", True, False), set())
        self.assertEqual(core.screens_to_blur(self.MONS, "all", "eDP-1", True, False), {"DP-2-3"})

    def test_selected_screens(self):
        self.assertEqual(core.selected_screens(self.MONS, "eDP-1", "secondary"), {"DP-2-3"})
        self.assertEqual(core.selected_screens(["eDP-1"], "eDP-1", "secondary"), {"eDP-1"})
        self.assertEqual(core.selected_screens(self.MONS, "eDP-1", "all"), set(self.MONS))
        self.assertEqual(core.selected_screens(self.MONS, "eDP-1", ["eDP-1", "HDMI-1"]), {"eDP-1"})

    def test_unplugged_screen_ignored(self):
        self.assertEqual(core.screens_to_blur(["eDP-1"], ["DP-2-3"], "eDP-1", False, True), set())


class CropTest(unittest.TestCase):
    def test_same_scale(self):
        self.assertEqual(core.crop_rect((1600, 0, 1920, 1080), (0, 0, 3520, 1080), (3520, 1080)),
                         (1600, 0, 1920, 1080))

    def test_scaled_picture_and_offset_origin(self):
        self.assertEqual(core.crop_rect((0, 0, 800, 600), (-800, 0, 1600, 600), (3200, 1200)),
                         (1600, 0, 1600, 1200))

    def test_never_leaves_picture(self):
        x, y, w, h = core.crop_rect((1600, 0, 1920, 1080), (0, 0, 3520, 1080), (3519, 1079))
        self.assertLessEqual(x + w, 3519)
        self.assertLessEqual(y + h, 1079)


class KeybindingTest(unittest.TestCase):
    P = core.KEYBINDING_PATH

    def test_merge_keeps_existing(self):
        self.assertEqual(core.add_keybinding_path(["/a/"], self.P), ["/a/", self.P])
        self.assertEqual(core.add_keybinding_path(["/a/", self.P], self.P), ["/a/", self.P])

    def test_remove_keeps_others(self):
        self.assertEqual(core.remove_keybinding_path(["/a/", self.P], self.P), ["/a/"])

    def test_clash_detection_normalises(self):
        taken = {"switch-monitor": ["<Super>p", "XF86Display"], "close": ["<Primary>q"]}
        self.assertEqual(core.find_clash("<Super>P", taken), "switch-monitor")
        self.assertEqual(core.find_clash("<Control>q", taken), "close")
        self.assertEqual(core.find_clash("<Ctrl>Q", taken), "close")
        self.assertIsNone(core.find_clash("<Super>b", taken))


class StatsTest(unittest.TestCase):
    def test_bump_same_day(self):
        s = core.bump_stats({"date": "2026-12-10", "today": 2, "total": 9}, "2026-12-10")
        self.assertEqual(s, {"date": "2026-12-10", "today": 3, "total": 10})

    def test_new_day_resets_today(self):
        s = core.bump_stats({"date": "2026-12-09", "today": 5, "total": 9}, "2026-12-10")
        self.assertEqual(s, {"date": "2026-12-10", "today": 1, "total": 10})

    def test_malformed_stats_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "stats.json")
            with open(p, "w") as f:
                json.dump({"date": 5, "today": "x", "total": -3}, f)
            self.assertEqual(core.load_stats(p), {"date": "", "today": 0, "total": 0})

    def test_view_rolls_over_without_bump(self):
        self.assertEqual(core.today_count({"date": "2026-12-09", "today": 5, "total": 9}, "2026-12-10"), 0)


class QuotesTest(unittest.TestCase):
    def test_quotes_load(self):
        qs = core.load_quotes()
        self.assertGreaterEqual(len(qs), 10)
        for q in qs:
            self.assertTrue(q["text"])
            self.assertIn("author", q)


if __name__ == "__main__":
    unittest.main()
