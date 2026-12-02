"""
Step 1: Download the Internal Revenue Code (US Code Title 26) as XML.

Source: Office of the Law Revision Counsel (uscode.house.gov), a US government
source that is free to reuse.

What this script does:
  1. Builds the download link for Title 26 at a chosen "release point"
     (a release point is one dated version of the US Code).
  2. Downloads and unzips it into data/raw/irc/.
  3. Writes a small "receipt" (source link, release point, date retrieved) so
     every later search result can say which version of the law it came from.

Run it from the project's main folder:
    python3 scripts/01_download_irc.py

To use a different (newer) release point:
    python3 scripts/01_download_irc.py 119-110

How to find the newest release point: open
https://uscode.house.gov/download/priorreleasepoints.htm
The top entry is the newest, e.g. "Public Law 119-102 (07/12/2026), except
119-101" corresponds to the release point "119-102not101".

Uses only Python's built-in tools: nothing extra to install.
"""

import json
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

# Newest release point known when this script was written (Public Law 119-102,
# 07/12/2026, except 119-101). Update it, or pass a different one on the
# command line, when a newer release point is published.
DEFAULT_RELEASE_POINT = "119-102not101"

BASE = "https://uscode.house.gov/download/releasepoints/us/pl/"
OUT_DIR = Path("data/raw/irc")


def build_urls(release_point: str):
    """'119-102not101' -> congress '119', path '119/102not101'."""
    congress, rest = release_point.split("-", 1)
    folder = f"{BASE}{congress}/{rest}/"
    zip_url = f"{folder}xml_usc26@{release_point}.zip"
    page_url = f"{folder}usc-rp@{release_point}.htm"
    return zip_url, page_url


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "intl-tax-law-finder/0.1"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def main() -> int:
    release_point = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_RELEASE_POINT
    zip_url, page_url = build_urls(release_point)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Release point: {release_point}")
    print(f"Downloading: {zip_url}")
    print("(this can take a minute)")
    try:
        data = fetch(zip_url)
    except urllib.error.HTTPError as err:
        if err.code == 404:
            print(
                "\nThe file was not found (404). That release point may not exist.\n"
                "Check https://uscode.house.gov/download/priorreleasepoints.htm for\n"
                "the newest one and run again, for example:\n"
                "    python3 scripts/01_download_irc.py 119-110\n"
                "Or download Title 26 by hand (see the README, 'Manual fallback')."
            )
            return 1
        raise

    zip_path = OUT_DIR / "usc26.zip"
    zip_path.write_bytes(data)

    print("Unzipping...")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(OUT_DIR)
    zip_path.unlink()  # keep only the XML

    receipt = {
        "layer": "Internal Revenue Code (Title 26)",
        "release_point": release_point,
        "release_point_page": page_url,
        "source_file": zip_url,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (OUT_DIR / "retrieval_receipt.json").write_text(json.dumps(receipt, indent=2))

    xml_files = [p.name for p in OUT_DIR.glob("*.xml")]
    print(f"\nDone. Files in {OUT_DIR}: {xml_files}")
    print("Receipt saved: retrieval_receipt.json")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # plain-English message instead of a long error
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
