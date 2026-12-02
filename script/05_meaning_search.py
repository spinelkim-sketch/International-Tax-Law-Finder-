"""
Step 5b: Meaning-based search over the three layers of law.

Unlike keyword search (Step 4), this finds law by what it is ABOUT, so
different wording can still match: for example "global minimum tax" can reach
"GloBE" rules, and "GILTI" can reach "net CFC tested income".

It needs the fingerprints built by 05_build_embeddings.py.

Run it from the project's main folder:
    python3 scripts/05_meaning_search.py                    (interactive)
    python3 scripts/05_meaning_search.py "global minimum tax"
    python3 scripts/05_meaning_search.py "GILTI" --layer irc --top 5

Options:
    --layer irc | regs | oecd     search only one layer (default: all three)
    --top N                       how many results to show (default: 8)

How to read the scores: they run from about 0 to 1 and show how close in
meaning a piece is to your question. They are NOT probabilities, and a high
score can still be the wrong rule. This kind of search can return text that
sounds relevant but is not. Always open the link and verify against the
current official text.
"""

import argparse
import json
import sys
from pathlib import Path

CHUNKS_FILE = Path("data/processed/chunks.jsonl")
EMB_DIR = Path("data/processed/embeddings")
META_FILE = EMB_DIR / "meta.json"
LAYERS = {
    "irc": "Internal Revenue Code",
    "regs": "Treasury Regulations",
    "oecd": "OECD Pillar Two",
}
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def load_everything():
    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("The meaning-search tool is not installed. Install it with:")
        print("    python3 -m pip install sentence-transformers")
        sys.exit(1)

    if not META_FILE.exists():
        print("No fingerprints found. Run: python3 scripts/05_build_embeddings.py")
        sys.exit(1)
    meta = json.loads(META_FILE.read_text())
    total, block = meta["count"], meta["block"]

    with CHUNKS_FILE.open(encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]
    if len(chunks) != total:
        print("The pieces file changed since the fingerprints were built.")
        print("Delete the folder data/processed/embeddings and run 05_build_embeddings.py again.")
        sys.exit(1)

    blocks = (total + block - 1) // block
    parts = []
    for b in range(blocks):
        path = EMB_DIR / f"block_{b:04d}.npy"
        if not path.exists():
            print(f"Fingerprints are incomplete (block {b + 1} of {blocks} is missing).")
            print("Run python3 scripts/05_build_embeddings.py again to finish; it continues where it stopped.")
            sys.exit(1)
        parts.append(np.load(path))
    matrix = np.vstack(parts)

    print(f"Loading the language model ({meta['model']})...")
    model = SentenceTransformer(meta["model"])
    prefix = BGE_QUERY_PREFIX if "bge" in meta["model"].lower() else ""
    layer_names = np.array([c["layer"] for c in chunks])
    return np, model, prefix, chunks, matrix, layer_names


def search(np, model, prefix, chunks, matrix, layer_names, query, layer, top):
    q = model.encode([prefix + query], normalize_embeddings=True, show_progress_bar=False)[0]
    sims = matrix @ q
    if layer:
        sims = np.where(layer_names == layer, sims, -1.0)
    results, seen = [], set()
    for i in np.argsort(-sims)[:2000]:
        if sims[i] < 0:
            break
        citation = chunks[i]["citation"]
        if citation in seen:   # each section/page once (its best piece)
            continue
        seen.add(citation)
        results.append((float(sims[i]), chunks[i]))
        if len(results) >= top:
            break
    return results


def excerpt(text: str, words: int = 45) -> str:
    parts = text.split()
    return " ".join(parts[:words]) + (" ..." if len(parts) > words else "")


def show(results):
    if not results:
        print("  No results.")
        return
    for rank, (score, c) in enumerate(results, start=1):
        print(f"\n{rank}. {c['citation']}   [{c['layer']}]   similarity {score:.2f}")
        if c.get("heading"):
            print(f"   {c['heading']}")
        print(f"   Version: {c['version']}")
        if c.get("source_url"):
            print(f"   Link: {c['source_url']}")
        print(f"   {excerpt(c['text'])}")
    print("\nMeaning-based results can sound right and still be wrong. Verify against the current official text.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Meaning-based search over tax law.")
    parser.add_argument("query", nargs="*", help="what to search for (omit for interactive mode)")
    parser.add_argument("--layer", choices=LAYERS.keys(), help="irc, regs, or oecd")
    parser.add_argument("--top", type=int, default=8, help="number of results (default 8)")
    args = parser.parse_args()
    layer = LAYERS[args.layer] if args.layer else None

    state = load_everything()
    if args.query:
        show(search(*state, " ".join(args.query), layer, args.top))
        return 0

    where = layer if layer else "all three layers"
    print(f"\nSearching {where} by meaning. Ask in your own words; press Enter on an empty line to quit.")
    while True:
        try:
            query = input("\nSearch: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not query:
            break
        show(search(*state, query, layer, args.top))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
