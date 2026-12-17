"""Select a new game version without allowing a slower mirror to downgrade it."""
import json
import re
import subprocess
import sys
from urllib.error import URLError

import apkpure_latest
import google_play_version


def version_key(value: str) -> tuple[int, ...]:
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", value):
        raise ValueError("Not a numeric game version")
    parts = tuple(map(int, value.split(".")))
    return parts + (0,) * (4 - len(parts))


def choose(package: str, play: str, mirror: str, tags: list[str]) -> dict[str, str]:
    versions = [v for v in (play, mirror) if v]
    if not versions:
        raise RuntimeError("Both version probes failed")
    latest = max(versions, key=version_key)
    released = []
    for tag in tags:
        if tag.startswith("game-v"):
            try:
                released.append(version_key(tag.removeprefix("game-v")))
            except ValueError:
                continue
    source = "google_play" if latest == play else "apkpure"
    if released and max(released) >= version_key(latest):
        source = "none"
    return {
        "source": source, "version": latest,
        "play": play, "apkpure": mirror,
        "xapk_url": apkpure_latest.latest_xapk_url(package) if latest == mirror else "",
    }


def probe(name, callback):
    try:
        version = callback()
        version_key(version)
        return version
    except (RuntimeError, URLError, OSError, ValueError, TypeError):
        print(f"::warning::{name} version check failed", file=sys.stderr)
        return ""


def main(package: str) -> None:
    play = probe("Google Play JP", lambda: google_play_version.get_version(package, "ja"))
    mirror = probe("APKPure", lambda: apkpure_latest.probe_version(apkpure_latest.latest_xapk_url(package)))
    tags = subprocess.check_output(["git", "tag", "--list", "game-v*"], text=True).splitlines()
    print(json.dumps(choose(package, play, mirror, tags)))


if __name__ == "__main__":
    main(sys.argv[1])
