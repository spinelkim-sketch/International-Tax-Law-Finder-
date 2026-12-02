"""
Step 4: Keyword search (BM25) over the three layers of law.

BM25 is the classic keyword-ranking method from your midterm: it scores each
piece of law by how often your search words appear in it, giving more weight
to rare words (such as "951A") than to common ones (such as "tax").

It reads data/processed/chunks.jsonl (built in Step 3) and shows, for each
result, the citation, section title, which version of the law it came from, a
link to the official source, and a short excerpt around your words.

Run it from the project's main folder:
    python3 scripts/04_keyword_search.py                   (interactive)
    python3 scripts/04_keyword_search.py "951A"            (one search)
    python3 scripts/04_keyword_search.py "qualified domestic minimum top-up tax" --layer oecd
    python3 scripts/04_keyword_search.py "foreign tax credit" --layer regs --top 5

Options:
    --layer irc | regs | oecd     search only one layer (default: all three)
    --top N                       how many results to show (default: 8)

Uses only Python's built-in tools: nothing extra to install.

Results are a starting point, not legal advice. Always verify against the
current official text using the link shown.
"""

import argparse
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

CHUNKS_FILE = Path("data/processed/chunks.jsonl")
LAYERS = {
    "irc": "Internal Revenue Code",
    "regs": "Treasury Regulations",
    "oecd": "OECD Pillar Two",
}

K1 = 1.5   # how quickly repeated words stop adding score
B = 0.75   # how much to favour shorter pieces

STOPWORDS = {
    "a", "an", "the", "of", "and", "or", "to", "in", "for", "on", "by", "with",
    "is", "are", "be", "as", "at", "that", "this", "any", "such", "which", "from",
    "it", "its", "shall", "not", "no",
}
TOKEN = re.compile(r"[a-z0-9]+")
NUMBER = re.compile(r"\d+[a-z]?(?:[.\-]\d+[a-z]?)*")   # 951a, 1.951a-1, 250
EXACT_CITATION_BONUS = 100.0


def stem(word: str) -> str:
    """Very light plural trimming, so 'shareholders' matches 'shareholder'."""
    if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str):
    return [stem(t) for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


class Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.postings = {}          # word -> list of (piece number, count)
        self.lengths = []
        for i, c in enumerate(chunks):
            # Citation and title count double, so searching "951A" or a
            # section title finds the right section first.
            indexed = f"{c['citation']} {c['citation']} {c['heading']} {c['heading']} {c['text']}"
            tokens = tokenize(indexed)
            self.lengths.append(len(tokens))
            for word, count in Counter(tokens).items():
                self.postings.setdefault(word, []).append((i, count))
        self.n = len(chunks)
        self.avg_len = sum(self.lengths) / max(self.n, 1)

        # Exact-citation lookup: "951A" -> the pieces of 26 U.S.C. § 951A.
        self.by_number = {}
        for i, c in enumerate(chunks):
            if "§" in c["citation"]:
                number = c["citation"].split("§", 1)[1].strip().lower()
                self.by_number.setdefault(number, []).append(i)

    def search(self, query: str, layer: str = None, top: int = 8):
        terms = list(dict.fromkeys(tokenize(query)))  # unique, keep order
        scores = {}
        for term in terms:
            plist = self.postings.get(term)
            if not plist:
                continue
            idf = math.log(1 + (self.n - len(plist) + 0.5) / (len(plist) + 0.5))
            for i, tf in plist:
                if layer and self.chunks[i]["layer"] != layer:
                    continue
                norm = tf * (K1 + 1) / (tf + K1 * (1 - B + B * self.lengths[i] / self.avg_len))
                scores[i] = scores.get(i, 0.0) + idf * norm

        # If you typed a section number exactly (e.g. 951A or 1.951A-1), put the
        # section with that exact citation first.
        for number in NUMBER.findall(query.lower()):
            for i in self.by_number.get(number, []):
                if layer and self.chunks[i]["layer"] != layer:
                    continue
                scores[i] = scores.get(i, 0.0) + EXACT_CITATION_BONUS

        results, seen = [], set()
        for i, score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True):
            citation = self.chunks[i]["citation"]
            if citation in seen:   # show each section/page once (its best piece)
                continue
            seen.add(citation)
            results.append((score, self.chunks[i]))
            if len(results) >= top:
                break
        return terms, results


def best_excerpt(text: str, terms, window: int = 40) -> str:
    words = text.split()
    if len(words) <= window:
        return text
    stemmed = [stem(re.sub(r"[^a-z0-9]", "", w.lower())) for w in words]
    wanted = set(terms)
    best_start, best_hits = 0, -1
    for start in range(0, len(words) - window + 1, 5):
        hits = sum(1 for w in stemmed[start:start + window] if w in wanted)
        if hits > best_hits:
            best_start, best_hits = start, hits
    excerpt = " ".join(words[best_start:best_start + window])
    prefix = "... " if best_start > 0 else ""
    suffix = " ..." if best_start + window < len(words) else ""
    return prefix + excerpt + suffix


def show(terms, results):
    if not results:
        print("  No results. Try other words, or a different spelling.")
        print("  (Keyword search only finds the words you type. Different wording")
        print("  for the same idea will not match. This is the limit your midterm describes.)")
        return
    for rank, (score, c) in enumerate(results, start=1):
        print(f"\n{rank}. {c['citation']}   [{c['layer']}]   score {score:.1f}")
        if c.get("heading"):
            print(f"   {c['heading']}")
        print(f"   Version: {c['version']}")
        if c.get("source_url"):
            print(f"   Link: {c['source_url']}")
        print(f"   {best_excerpt(c['text'], terms)}")
    print("\nVerify against the current official text before relying on any result.")


def load_index() -> Index:
    if not CHUNKS_FILE.exists():
        print("data/processed/chunks.jsonl not found. Run Step 3 first.")
        sys.exit(1)
    start = time.time()
    with CHUNKS_FILE.open(encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]
    print(f"Loaded {len(chunks):,} pieces. Building the search index...")
    index = Index(chunks)
    print(f"Ready in {time.time() - start:.0f} seconds.")
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description="BM25 keyword search over tax law.")
    parser.add_argument("query", nargs="*", help="what to search for (omit for interactive mode)")
    parser.add_argument("--layer", choices=LAYERS.keys(), help="irc, regs, or oecd")
    parser.add_argument("--top", type=int, default=8, help="number of results (default 8)")
    args = parser.parse_args()

    layer = LAYERS[args.layer] if args.layer else None
    index = load_index()

    if args.query:
        terms, results = index.search(" ".join(args.query), layer, args.top)
        show(terms, results)
        return 0

    where = layer if layer else "all three layers"
    print(f"\nSearching {where}. Type words to search for; press Enter on an empty line to quit.")
    while True:
        try:
            query = input("\nSearch: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not query:
            break
        terms, results = index.search(query, layer, args.top)
        show(terms, results)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
