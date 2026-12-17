import unittest

from plan_game import choose


class GamePlanTests(unittest.TestCase):
    def plan(self, play, mirror, *tags):
        return choose("test.game", play, mirror, ["game-v3.6.0", "app-v9.0", *tags])

    def test_play_ahead_no_old_fallback(self):
        result = self.plan("3.7.2", "3.6.0")
        self.assertEqual(result["source"], "google_play")
        self.assertEqual(result["xapk_url"], "")

    def test_equal_version_allows_fallback(self):
        result = self.plan("3.7.2", "3.7.2")
        self.assertEqual(result["source"], "google_play")
        self.assertTrue(result["xapk_url"].startswith("https://d.apkpure.com/"))

    def test_promotion_then_next_release(self):
        self.assertEqual(self.plan("3.7.2", "3.7.2", "game-v3.7.2")["source"], "none")
        self.assertEqual(self.plan("3.7.3", "3.7.2", "game-v3.7.2")["source"], "google_play")
        self.assertEqual(self.plan("3.7.2", "3.7.1", "game-v3.7.3")["source"], "none")

    def test_numeric_and_manual_tags(self):
        self.assertEqual(self.plan("3.9.2", "3.10.0", "game-v3.10.0-test")["source"], "apkpure")
        self.assertEqual(self.plan("3.9.2", "3.10.0", "game-v3.10")["source"], "none")

    def test_source_unavailable(self):
        self.assertEqual(self.plan("", "3.7.2")["source"], "apkpure")
        self.assertEqual(self.plan("3.7.2", "")["source"], "google_play")
        with self.assertRaises(RuntimeError):
            self.plan("", "")
