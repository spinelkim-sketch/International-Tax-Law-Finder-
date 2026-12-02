"""
Step 2a: Download the Treasury Regulations (26 CFR) from the eCFR.

Source: the Electronic Code of Federal Regulations (ecfr.gov), run by the US
Government Publishing Office and the National Archives. US government text is
free to reuse.

Title 26 of the Code of Federal Regulations is the Treasury Regulations. It is
very large, so this script downloads one "Part" at a time. Part 1 holds the
income tax regulations (for example, the rules issued under section 951A).

What this script does:
  1. Asks the eCFR which date Title 26 is up to date as of.
  2. Downloads the chosen Part(s) as XML into data/raw/ecfr/.
  3. Writes a "receipt" (source link, as-of date, retrieval date).

Run it from the project's main folder:
    python3 scripts/02_download_ecfr.py                 (downloads Part 1)
    python3 scripts/02_download_ecfr.py --parts 1 301   (Parts 1 and 301)
    python3 scripts/02_download_ecfr.py --date 2026-11-25

Part 1 is big, so the download can take a few minutes.
Uses only Python's built-in tools: nothing extra to install.
"""

import argparse
import gzip
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.ecfr.gov/api/versioner/v1"
TITLE = 26
OUT_DIR = Path("data/raw/ecfr")


def decode_body(raw: bytes, encoding: str) -> bytes:
    """The eCFR only answers requests that accept compression, so we ask for
    gzip and unpack it here."""
    if encoding and encoding.lower() == "gzip":
        return gzip.decompress(raw)
    return raw


def fetch(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "intl-tax-law-finder/0.1",
            "Accept-Encoding": "gzip",
        },
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return decode_body(resp.read(), resp.headers.get("Content-Encoding", ""))


def pick_title_date(titles_json: dict, title_number: int):
    """From the eCFR 'titles' summary, return the as-of date for one title."""
    for t in titles_json.get("titles", []):
        if t.get("number") == title_number:
            return t.get("up_to_date_as_of") or t.get("latest_issue_date")
    return None


def latest_date() -> str:
    data = json.loads(fetch(f"{API}/titles.json").decode("utf-8"))
    date = pick_title_date(data, TITLE)
    if not date:
        raise RuntimeError(
            "Could not read the as-of date from the eCFR. "
            "Pass one yourself, for example: --date 2026-11-25"
        )
    return date


def part_url(date: str, part: str) -> str:
    return f"{API}/full/{date}/title-{TITLE}.xml?part={part}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Download 26 CFR parts from the eCFR.")
    parser.add_argument("--parts", nargs="+", default=["1"], help="Part numbers (default: 1)")
    parser.add_argument("--date", help="As-of date YYYY-MM-DD (default: newest available)")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    date = args.date or latest_date()
    print(f"Treasury Regulations (26 CFR), up to date as of {date}")

    receipts = []
    for part in args.parts:
        url = part_url(date, part)
        print(f"\nDownloading Part {part}...\n  {url}")
        try:
            data = fetch(url)
        except urllib.error.HTTPError as err:
            print(f"  Could not download Part {part} (HTTP error {err.code}). Skipping.")
            try:
                detail = err.read().decode("utf-8", errors="replace")[:300]
                print(f"  Server said: {detail}")
            except Exception:
                pass
            continue
        out_file = OUT_DIR / f"title-{TITLE}-part-{part}.xml"
        out_file.write_bytes(data)
        print(f"  Saved {out_file} ({len(data) / 1_000_000:.1f} MB)")
        receipts.append({"part": part, "source_file": url, "file": out_file.name})

    if not receipts:
        print(
            "\nNothing was downloaded. See the README, 'Manual fallback' for Step 2, "
            "or paste the messages above into Claude."
        )
        return 1

    receipt = {
        "layer": "Treasury Regulations (26 CFR)",
        "as_of_date": date,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parts": receipts,
    }
    (OUT_DIR / "retrieval_receipt.json").write_text(json.dumps(receipt, indent=2))
    print("\nDone. Receipt saved: retrieval_receipt.json")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # plain-English message instead of a long error
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
