"""Offline checks for the Play download gate. No live credentials required."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import download_play
import verify_play


class PlayDownloadTests(unittest.TestCase):
    def test_no_credentials(self):
        with patch.dict(os.environ, {"GAME_ID": "test.game"}, clear=True), \
                patch("download_play.subprocess.run") as run:
            with self.assertRaisesRegex(SystemExit, "Missing"):
                download_play.main()
            run.assert_not_called()

    def check_result(self, message, expected):
        env = {"GAME_ID": "test.game", "PLAY_EMAIL": "test@example.invalid", "AAS_TOKEN": "dummy-value"}
        with patch.dict(os.environ, env, clear=True), patch("download_play.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, stdout=message)
            with self.assertRaisesRegex(SystemExit, expected):
                download_play.main()
            self.assertNotIn("dummy-value", repr(run.call_args.args))
            self.assertNotIn("PLAY_EMAIL", os.environ)
            self.assertNotIn("AAS_TOKEN", os.environ)
            self.assertEqual(run.call_args.kwargs["input"], b"test@example.invalid\ndummy-value\n")

    def test_false_success(self):
        self.check_result(b"test.game downloaded successfully!", "no APK")
        self.check_result(b"Skipping...", "did not complete")
        self.check_result(b"Could not log in", "login failed")
        self.check_result(b"Invalid app response", "did not offer")
        self.check_result(b"--accept-tos", "terms acceptance")
        self.check_result(b"An error has occurred attempting to download test.game. Skipping...", "retries")
        self.check_result(b"thread 'main' panicked at", "crashed")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux runner only")
    def test_terminal_error_capture(self):
        result = download_play.run_apkeep(
            [sys.executable, "-c", "import sys; assert sys.stderr.isatty() and "
             "not sys.stdin.isatty(); sys.stdin.read(); "
             "print('Invalid app response', file=sys.stderr)"],
            b"synthetic-input\n",
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"Invalid app response", result.stdout)
        self.assertNotIn(b"synthetic-input", result.stdout)

    def test_wrong_account(self):
        env = {"GAME_ID": "test.game", "PLAY_EMAIL": "wrong@example.invalid",
               "AAS_TOKEN": "unused", "PLAY_EMAIL_SHA256": "1" * 64}
        with patch.dict(os.environ, env, clear=True), patch("download_play.subprocess.run") as run:
            with self.assertRaisesRegex(SystemExit, "Wrong Google Play account"):
                download_play.main()
            run.assert_not_called()


class PlayManifestTests(unittest.TestCase):
    def check_version(self, name, version):
        cert = "Signer #1 certificate SHA-256 digest: " + "a" * 64
        manifest = f"package: name='{name}' versionCode='100' versionName='{version}'"
        with patch("verify_play.subprocess.check_output", side_effect=[cert, manifest]):
            return verify_play.inspect_apk(Path("dummy.apk"), "test.game", "3.7.2")

    def test_base(self):
        self.assertEqual(self.check_version("test.game", "3.7.2"), ("", "100", "a" * 64))
        with self.assertRaisesRegex(SystemExit, "version differs"):
            self.check_version("test.game", "3.6.0")
        with self.assertRaisesRegex(SystemExit, "Package ID"):
            self.check_version("other.game", "3.7.2")

    def test_split_consistency(self):
        base = ("", "100", "a")
        for split in [("", "100", "a"), ("arm64", "101", "a"), ("arm64", "100", "b"),
                      ("arm64", "100", "a")]:
            with self.subTest(split=split), patch.object(Path, "glob", return_value=[Path(__file__)] * 2), \
                    patch("verify_play.inspect_apk", side_effect=[base, split]):
                if split == ("arm64", "100", "a"):
                    verify_play.main("test.game", "3.7.2")
                else:
                    with self.assertRaises(SystemExit):
                        verify_play.main("test.game", "3.7.2")


if __name__ == "__main__":
    unittest.main()
