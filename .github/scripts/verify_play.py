"""Check Play delivery before merging any split APKs."""
import re
import subprocess
import sys
from pathlib import Path


def inspect_apk(apk: Path, package: str, version: str) -> tuple[str, str, str]:
    certs = subprocess.check_output(
        ["apksigner", "verify", "--print-certs", str(apk)], text=True
    )
    digests = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$", certs, re.M)
    if len(digests) != 1:
        sys.exit("Expected a single verified APK signer.")
    manifest = subprocess.check_output(
        ["aapt2", "dump", "badging", str(apk)], text=True, errors="replace"
    )
    line = next((s for s in manifest.splitlines() if s.startswith("package: ")), "")
    attrs = dict(re.findall(r"(\w+)='([^']*)'", line))
    split = attrs.get("split", "")
    code = attrs.get("versionCode", "")
    if attrs.get("name") != package or not code.isdecimal():
        sys.exit("Package ID or versionCode mismatch.")
    actual = attrs.get("versionName", "")
    if actual != version and (not split or actual):
        sys.exit(f"Downloaded version differs from the Google Play listing ({version}).")
    return split, code, digests[0]


def main(package: str, version: str) -> None:
    single = Path(f"{package}.apk")
    folder = Path(package)
    if single.exists() and folder.exists():
        sys.exit("Ambiguous Google Play package layout.")
    files = [single] if single.is_file() else sorted(folder.glob("*.apk"))
    if not files or any(p.is_symlink() or not p.is_file() for p in files):
        sys.exit("No usable APKs found.")
    entries = [inspect_apk(p, package, version) for p in files]
    splits = {s for s, _, _ in entries}
    if "" not in splits or len(entries) != len(splits):
        sys.exit("Missing base APK or duplicate splits.")
    if len({(code, cert) for _, code, cert in entries}) != 1:
        sys.exit("Play splits differ in signing certificate or versionCode.")
    print(f"Verified {len(files)} Google Play APK(s): {package} {version}, versionCode={entries[0][1]}")
    print(f"Source signing certificate SHA-256: {entries[0][2]}")
    if folder.exists() and len(files) == 1:
        files[0].rename(single)


if __name__ == "__main__":
    main(*sys.argv[1:])
