"""Run the pinned apkeep binary without putting credentials in argv or logs."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys


def main() -> None:
    package = os.environ["GAME_ID"]
    email = os.environ.pop("PLAY_EMAIL", "").strip()
    token = os.environ.pop("AAS_TOKEN", "").strip()
    if not email or not token or any(c in email + token for c in "\r\n"):
        sys.exit("Missing or invalid PLAY_EMAIL / AAS_TOKEN in the GitHub environment.")
    expected = os.environ.get("PLAY_EMAIL_SHA256", "")
    if not expected and os.environ.get("GITHUB_REF") == "refs/heads/agent/google-play-download":
        sys.exit("Expected Play account has not been configured for this branch.")
    if expected and hashlib.sha256(email.encode()).hexdigest() != expected:
        sys.exit("Wrong Google Play account configured. No login attempted.")
    if Path(package).exists() or Path(f"{package}.apk").exists():
        sys.exit("Refusing to use an existing download.")

    # apkeep 1.1.0 prompts for email and token on stdin when these are omitted.
    # A failed lookup can return exit code 0. Require explicit success and files.
    result = subprocess.run(
        ["./apkeep", "-a", package, "-d", "google-play", "-o",
         "locale=ja_JP,timezone=Asia/Tokyo,split_apk=true", "."],
        input=f"{email}\n{token}\n".encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=780,
        check=False,
    )
    output = result.stdout
    if b"--accept-tos" in output:
        sys.exit("Google Play requires terms acceptance. Review them in Play with the download account.")
    if b"Could not log in" in output:
        sys.exit("Google Play login failed. Check the account and its token.")
    if b"Invalid app response" in output:
        sys.exit("Google Play did not offer this game to the account/device. Check availability.")
    if result.returncode or f"{package} downloaded successfully!".encode() not in output:
        sys.exit("Google Play download did not complete. Raw downloader logs suppressed.")
    if not (Path(f"{package}.apk").is_file() or any(Path(package).glob("*.apk"))):
        sys.exit("Google Play returned no APK files.")
    print("Google Play download succeeded. Package verification follows.")


if __name__ == "__main__":
    main()
