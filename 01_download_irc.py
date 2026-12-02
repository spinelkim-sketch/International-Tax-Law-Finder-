"""
Step 1: Download the Internal Revenue Code (US Code Title 26) as XML.

Source: Office of the Law Revision Counsel (uscode.house.gov), which is a US
government source and free to reuse.

What this script does:
  1. Opens the Law Revision Counsel's download page.
  2. Finds the link to the newest Title 26 XML file.
  3. Downloads and unzips it into data/raw/irc/.
  4. Writes a small "receipt" (source link + date) so every result can later
     say when the law text was retrieved.

Run it from the project's main folder:
    python scripts/01_download_irc.py

Uses only Python's built-in tools: nothing extra to install.
"""

import json
import re
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

DOWNLOAD_PAGE = "https://uscode.house.gov/download/download.shtml"
BASE = "https://uscode.house.gov/download/"
OUT_DIR = Path("data/raw/irc")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "intl-tax-law-finder/0.1"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def find_title26_zip_url() -> str:
    """Look on the download page for the Title 26 XML zip link."""
    html = fetch(DOWNLOAD_PAGE).decode("utf-8", errors="replace")
    match = re.search(r'(releasepoints/[^"\']*?xml_usc26@[^"\']+?\.zip)', html)
    if not match:
        raise RuntimeError(
            "Could not find the Title 26 XML link on the download page. "
            "The site layout may have changed. See the 'Manual fallback' "
            "section in the README."
        )
    return BASE + match.group(1)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Looking for the newest Title 26 file...")
    zip_url = find_title26_zip_url()
    print(f"Found: {zip_url}")

    print("Downloading (this can take a minute)...")
    zip_path = OUT_DIR / "usc26.zip"
    zip_path.write_bytes(fetch(zip_url))

    print("Unzipping...")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(OUT_DIR)
    zip_path.unlink()  # keep only the XML

    receipt = {
        "layer": "Internal Revenue Code (Title 26)",
        "source_page": DOWNLOAD_PAGE,
        "source_file": zip_url,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (OUT_DIR / "retrieval_receipt.json").write_text(json.dumps(receipt, indent=2))

    xml_files = [p.name for p in OUT_DIR.glob("*.xml")]
    print(f"Done. Files in {OUT_DIR}: {xml_files}")
    print("Receipt saved: retrieval_receipt.json")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # show a plain-English message instead of a long error
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
