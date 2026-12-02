"""
Step 3: Split the law into small, labeled pieces ("chunks").

Reads what Steps 1 and 2 downloaded:
  - data/raw/irc/usc26.xml                 Internal Revenue Code
  - data/raw/ecfr/title-26-part-*.xml      Treasury Regulations
  - data/raw/oecd/*.pdf                    OECD Pillar Two documents

and writes ONE file, data/processed/chunks.jsonl, with one piece per line.
Each piece carries:
  layer       which of the three layers it came from
  citation    e.g. "26 U.S.C. § 951A", "26 CFR § 1.951A-1", "OECD ..., p. 12"
  heading     the section title (when there is one)
  text        the actual law text (never rewritten)
  source_url  a link to the official source (when available)
  version     which version of the law this came from (release point, as-of
              date, or download date)

Long sections are cut into pieces of about 250 words (with a little overlap),
and every piece keeps the full citation, so nothing loses its label.

Run it from the project's main folder:
    python3 scripts/03_build_chunks.py

The OECD PDFs need one extra tool to read them. Install it once with:
    python3 -m pip install pypdf
(Without it, the script still processes the other two layers and tells you.)
"""

import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

RAW = Path("data/raw")
OUT_FILE = Path("data/processed/chunks.jsonl")
OECD_SOURCES = Path("sources/oecd_sources.json")

MAX_WORDS = 250   # target size of one piece
OVERLAP = 40      # words repeated between neighbouring pieces of one section
MIN_WORDS = 5     # skip near-empty entries such as "[Repealed]"

# Parts of the Code's XML that are not statute text.
IRC_SKIP_ANYWHERE = {"notes", "note", "sourceCredit", "toc"}
IRC_SKIP_TOP = {"num", "heading"}  # the section's own number/title (kept separately)


# ---------- small helpers ----------

def local(tag) -> str:
    """Tag name without the XML namespace."""
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def clean(text: str) -> str:
    text = " ".join(text.split())
    text = re.sub(r"\s+([,.;:)\]])", r"\1", text)
    text = re.sub(r"([(\[])\s+", r"\1", text)
    return text


def collect_text(elem, skip) -> str:
    """All text inside an element, leaving out any sub-elements named in `skip`."""
    parts = []

    def walk(e):
        if e.text:
            parts.append(e.text)
        for child in e:
            if local(child.tag) not in skip:
                walk(child)
            if child.tail:
                parts.append(child.tail)

    walk(elem)
    return clean(" ".join(parts))


def split_words(text: str, max_words: int = MAX_WORDS, overlap: int = OVERLAP):
    words = text.split()
    if not words:
        return []
    if len(words) <= max_words:
        return [" ".join(words)]
    step = max_words - overlap
    pieces = []
    for start in range(0, len(words), step):
        pieces.append(" ".join(words[start:start + max_words]))
        if start + max_words >= len(words):
            break
    return pieces


def read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def make_chunks(prefix, layer, citation, heading, text, source_url, source_file, version, page=None):
    pieces = split_words(text)
    for i, piece in enumerate(pieces):
        yield {
            "id": f"{prefix}-{i}",
            "layer": layer,
            "citation": citation,
            "heading": heading,
            "text": piece,
            "source_url": source_url,
            "source_file": source_file,
            "version": version,
            "page": page,
            "piece": i + 1,
            "pieces_in_section": len(pieces),
        }


# ---------- layer 1: Internal Revenue Code ----------

def build_irc():
    path = RAW / "irc" / "usc26.xml"
    if not path.exists():
        print("  (skipped: data/raw/irc/usc26.xml not found. Run Step 1.)")
        return
    receipt = read_json(RAW / "irc" / "retrieval_receipt.json")
    version = f"US Code release point {receipt.get('release_point', 'unknown')}"
    prefix_id = "/us/usc/t26/s"

    for _, elem in ET.iterparse(str(path), events=("end",)):
        if local(elem.tag) != "section":
            continue
        ident = elem.attrib.get("identifier", "")
        if not ident.startswith(prefix_id):
            continue  # e.g. a quoted section inside a note

        number = ident[len(prefix_id):]
        heading = ""
        body_parts = []
        for child in elem:
            name = local(child.tag)
            if name == "heading":
                heading = collect_text(child, set())
            elif name in IRC_SKIP_TOP or name in IRC_SKIP_ANYWHERE:
                pass
            else:
                body_parts.append(collect_text(child, IRC_SKIP_ANYWHERE))
        text = clean(" ".join(body_parts))
        elem.clear()
        if len(text.split()) < MIN_WORDS:
            continue

        yield from make_chunks(
            prefix=f"irc-{number}",
            layer="Internal Revenue Code",
            citation=f"26 U.S.C. § {number}",
            heading=heading,
            text=text,
            source_url=(
                "https://uscode.house.gov/view.xhtml?req=granuleid:"
                f"USC-prelim-title26-section{number}&num=0&edition=prelim"
            ),
            source_file="data/raw/irc/usc26.xml",
            version=version,
        )


# ---------- layer 2: Treasury Regulations ----------

def build_ecfr():
    folder = RAW / "ecfr"
    files = sorted(folder.glob("title-26-part-*.xml"))
    if not files:
        print("  (skipped: no title-26-part-*.xml in data/raw/ecfr. Run Step 2.)")
        return
    receipt = read_json(folder / "retrieval_receipt.json")
    version = f"eCFR as of {receipt.get('as_of_date', 'unknown date')}"

    for path in files:
        for _, elem in ET.iterparse(str(path), events=("end",)):
            if elem.attrib.get("TYPE") != "SECTION":
                continue
            head = ""
            body_parts = []
            for child in elem:
                name = local(child.tag)
                if name == "HEAD":
                    head = collect_text(child, set())
                elif name == "CITA":
                    pass  # source/amendment credit line
                else:
                    body_parts.append(collect_text(child, set()))
            text = clean(" ".join(body_parts))

            number = clean(elem.attrib.get("N", "")).replace("§", "").strip()
            if not number:
                m = re.search(r"§\s*([\w.\-()]+)", head)
                number = m.group(1) if m else ""
            title_text = re.sub(r"^§\s*[\w.\-()]+\s*", "", head).strip()
            elem.clear()
            if not number or len(text.split()) < MIN_WORDS:
                continue

            yield from make_chunks(
                prefix=f"cfr-{number}",
                layer="Treasury Regulations",
                citation=f"26 CFR § {number}",
                heading=title_text,
                text=text,
                source_url=f"https://www.ecfr.gov/current/title-26/section-{number}",
                source_file=f"data/raw/ecfr/{path.name}",
                version=version,
            )


# ---------- layer 3: OECD Pillar Two (PDFs) ----------

def build_oecd():
    folder = RAW / "oecd"
    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        print("  (skipped: no PDFs in data/raw/oecd. Run Step 2.)")
        return
    try:
        from pypdf import PdfReader
    except ImportError:
        print("  (skipped: reading PDFs needs one extra tool. Install it with:")
        print("      python3 -m pip install pypdf")
        print("   then run this script again.)")
        return

    landing = read_json(OECD_SOURCES).get("documents", [{}])[0].get("page_url", "")

    for pdf in pdfs:
        title = re.sub(r"[-_]+", " ", pdf.stem).strip().title()
        downloaded = datetime.fromtimestamp(pdf.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
        version = f"PDF saved {downloaded}"
        reader = PdfReader(str(pdf))
        pages_used = 0
        for number, page in enumerate(reader.pages, start=1):
            try:
                text = clean(page.extract_text() or "")
            except Exception:
                continue
            if len(text.split()) < MIN_WORDS:
                continue
            pages_used += 1
            yield from make_chunks(
                prefix=f"oecd-{pdf.stem}-p{number}",
                layer="OECD Pillar Two",
                citation=f"OECD, {title}, p. {number}",
                heading=title,
                text=text,
                source_url=landing,
                source_file=f"data/raw/oecd/{pdf.name}",
                version=version,
                page=number,
            )
        if pages_used == 0:
            print(f"  Warning: no readable text in {pdf.name} (it may be a scanned image).")


# ---------- main ----------

def main() -> int:
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    layers = [
        ("Internal Revenue Code", build_irc),
        ("Treasury Regulations", build_ecfr),
        ("OECD Pillar Two", build_oecd),
    ]
    counts, samples = {}, {}
    with OUT_FILE.open("w", encoding="utf-8") as out:
        for name, builder in layers:
            print(f"Reading {name}...")
            n = 0
            for chunk in builder():
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                n += 1
                if n <= 3:
                    samples.setdefault(name, []).append(chunk["citation"])
            counts[name] = n
            print(f"  {n} pieces")

    print("\nSummary")
    for name, n in counts.items():
        flag = "" if n else "   <-- nothing found, see messages above"
        print(f"  {name}: {n} pieces{flag}")
        for citation in samples.get(name, []):
            print(f"      e.g. {citation}")
    print(f"\nSaved: {OUT_FILE}")
    return 0 if all(counts.values()) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
