"""Run the pinned apkeep binary without putting credentials in argv or logs."""
import errno
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread


def run_apkeep(command: list[str], credentials: bytes) -> subprocess.CompletedProcess:
    # indicatif hides MultiProgress.println errors on pipes. Only stderr needs
    # a terminal. Keep stdin separate so the terminal cannot echo the secrets.
    if not sys.platform.startswith("linux"):
        return subprocess.run(command, input=credentials, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=780, check=False)
    master, slave = os.openpty()
    tail = bytearray()

    def drain() -> None:
        while True:
            try:
                block = os.read(master, 8192)
            except OSError as exc:
                if exc.errno == errno.EIO:  # Linux: last slave closed
                    return
                raise
            if not block:
                return
            tail.extend(block)
            del tail[:-16384]

    reader = Thread(target=drain, daemon=True)
    reader.start()
    try:
        result = subprocess.run(command, input=credentials, stdout=subprocess.PIPE,
                                stderr=slave, env={**os.environ, "TERM": "xterm"},
                                timeout=780, check=False)
    finally:
        os.close(slave)
        reader.join(timeout=3)
        os.close(master)
    result.stdout += b"\n" + bytes(tail)
    return result


def main() -> None:
    package = os.environ["GAME_ID"]
    email = os.environ.pop("PLAY_EMAIL", "").strip()
    token = os.environ.pop("AAS_TOKEN", "").strip()
    if not email or not token or any(c in email + token for c in "\r\n"):
        sys.exit("Missing or invalid PLAY_EMAIL / AAS_TOKEN in the GitHub environment.")
    expected = os.environ.get("PLAY_EMAIL_SHA256", "")
    if not expected and os.environ.get("GITHUB_ACTIONS") == "true":
        sys.exit("Expected Play account has not been configured for this branch.")
    if expected and hashlib.sha256(email.encode()).hexdigest() != expected:
        sys.exit("Wrong Google Play account configured. No login attempted.")
    if Path(package).exists() or Path(f"{package}.apk").exists():
        sys.exit("Refusing to use an existing download.")

    # apkeep 1.1.0 prompts for email and token on stdin when these are omitted.
    # A failed lookup can return exit code 0. Require explicit success and files.
    device = os.environ.get("PLAY_DEVICE", "px_9a")
    if device not in {"px_9a", "sm_s25u"}:
        sys.exit("Unsupported Play device profile.")
    print(f"Checking Google Play delivery for {device}.", flush=True)
    result = run_apkeep(
        ["./apkeep", "-a", package, "-d", "google-play", "-o",
         f"device={device},locale=ja_JP,timezone=Asia/Tokyo,split_apk=true", "."],
        f"{email}\n{token}\n".encode(),
    )
    output = result.stdout
    # Emit only fixed status labels, never raw output or server responses.
    if f"Downloading {package} from Google Play".encode() in output:
        print("apkeep passed Google Play login and started package lookup.", flush=True)
    if b"--accept-tos" in output:
        sys.exit("Google Play requires terms acceptance. Review them in Play with the download account.")
    if b"Could not log in" in output:
        sys.exit("Google Play login failed. Check the account and its token.")
    if b"Invalid app response" in output:
        sys.exit("Google Play did not offer a usable package to this account/device (InvalidApp).")
    if b"Permission denied" in output:
        sys.exit("apkeep could not write the downloaded APKs.")
    if b"An error has occurred attempting to download" in output and b"Skipping..." in output:
        sys.exit("Google Play lookup or delivery failed after apkeep retries.")
    if b"panicked at" in output:
        sys.exit("apkeep crashed during the Google Play request.")
    if result.returncode or f"{package} downloaded successfully!".encode() not in output:
        sys.exit(f"Google Play download did not complete (apkeep exit {result.returncode}).")
    if not (Path(f"{package}.apk").is_file() or any(Path(package).glob("*.apk"))):
        sys.exit("Google Play returned no APK files.")
    print("Google Play download succeeded. Package verification follows.")


if __name__ == "__main__":
    main()
