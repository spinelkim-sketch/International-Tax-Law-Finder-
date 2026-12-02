"""
Step 2b: Download OECD Pillar Two (GloBE) documents for your own use.

The list of documents lives in sources/oecd_sources.json. OECD documents are
copyrighted, so the files are saved only on your own computer
(data/raw/oecd/), which is excluded from GitHub by .gitignore.

Some OECD pages block automatic downloads, and the main Model Rules and
Commentary PDFs have no direct link in the list. For those, this script tells
you which page to open so you can download the PDF by hand into data/raw/oecd/.

Run it from the project's main folder:
    python3 scripts/02b_download_oecd.py

Uses only Python's built-in tools: nothing extra to install.
"""

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SOURCES = Path("sources/oecd_sources.json")
OUT_DIR = Path("data/raw/oecd")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (intl-tax-law-finder research tool)"}
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def main() -> int:
    docs = json.loads(SOURCES.read_text())["documents"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    receipts, manual = [], []
    for doc in docs:
        url = doc.get("pdf_url")
        if not url:
            manual.append(doc)
            continue
        print(f"Downloading: {doc['title']}")
        try:
            data = fetch(url)
        except urllib.error.HTTPError as err:
            print(f"  Blocked or not found (HTTP {err.code}).")
            manual.append(doc)
            continue
        out_file = OUT_DIR / doc["file_name"]
        out_file.write_bytes(data)
        print(f"  Saved {out_file} ({len(data) / 1_000_000:.1f} MB)")
        receipts.append(
            {
                "id": doc["id"],
                "title": doc["title"],
                "source_file": url,
                "file": out_file.name,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )

    if receipts:
        (OUT_DIR / "retrieval_receipt.json").write_text(json.dumps(receipts, indent=2))
        print("\nReceipt saved: retrieval_receipt.json")

    if manual:
        print("\nPlease download these by hand and save the PDFs in data/raw/oecd/:")
        for doc in manual:
            print(f"  - {doc['title']}")
            print(f"    Page: {doc['page_url']}")
            if doc.get("manual_note"):
                print(f"    Note: {doc['manual_note']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
