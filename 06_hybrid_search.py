"""
Step 6: Hybrid search = keyword search (Step 4) + meaning search (Step 5).

This is the combination your midterm recommends. Each method ranks the law its
own way, and the two rankings are merged with a standard method called
Reciprocal Rank Fusion: a section scores higher the nearer the top it appears
in EITHER list, and highest when both methods rank it well.

  - Keyword search is precise and explainable (exact citations, exact terms).
  - Meaning search catches different wording (GILTI vs. net CFC tested income).
  - If you type an exact section number such as 951A or 1.951A-1, that section
    is placed first.

Every result says WHY it appeared (which method found it, at what rank, and
which of your words matched), so you can judge it.

It needs Steps 3, 4 and 5 done (it uses their scripts and saved files).

Run it from the project's main folder:
    python3 scripts/06_hybrid_search.py                       (interactive)
    python3 scripts/06_hybrid_search.py "global minimum tax"
    python3 scripts/06_hybrid_search.py "GILTI deduction" --by-layer

Options:
    --by-layer                    show the best few results from EACH of the
                                  three layers (Code, Regulations, OECD)
    --layer irc | regs | oecd     search only one layer
    --top N                       results to show (default 8; 3 per layer
                                  with --by-layer)

Results are a starting point, not legal advice. Verify every result against
the current official text using the link shown.
"""

import argparse
import importlib.util
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RRF_K = 60  # standard smoothing constant for Reciprocal Rank Fusion


def load_module(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kw = load_module("04_keyword_search.py", "keyword_search")
ms = load_module("05_meaning_search.py", "meaning_search")


def hybrid(index, state, query, layer, top, candidates=50):
    np, model, prefix, chunks, matrix, layer_names = state
    terms, kw_results = index.search(query, layer, candidates)
    ms_results = ms.search(np, model, prefix, chunks, matrix, layer_names, query, layer, candidates)

    entries = {}

    def entry(citation):
        return entries.setdefault(
            citation,
            {"kw_rank": None, "ms_rank": None, "kw_chunk": None, "ms_chunk": None,
             "sim": None, "exact": False},
        )

    for rank, (score, chunk) in enumerate(kw_results, start=1):
        e = entry(chunk["citation"])
        e.update(kw_rank=rank, kw_chunk=chunk, exact=score >= kw.EXACT_CITATION_BONUS)
    for rank, (sim, chunk) in enumerate(ms_results, start=1):
        e = entry(chunk["citation"])
        e.update(ms_rank=rank, ms_chunk=chunk, sim=sim)

    for e in entries.values():
        e["rrf"] = sum(1.0 / (RRF_K + r) for r in (e["kw_rank"], e["ms_rank"]) if r)

    ordered = sorted(entries.values(), key=lambda e: (e["exact"], e["rrf"]), reverse=True)
    return terms, ordered[:top]


def show(terms, results, number_from=1):
    if not results:
        print("  No results.")
        return
    for n, e in enumerate(results, start=number_from):
        chunk = e["kw_chunk"] or e["ms_chunk"]
        found = []
        if e["exact"]:
            found.append("exact citation match")
        if e["kw_rank"]:
            found.append(f"keyword search #{e['kw_rank']}")
        if e["ms_rank"]:
            found.append(f"meaning search #{e['ms_rank']} (similarity {e['sim']:.2f})")
        text_words = set(kw.tokenize(f"{chunk['citation']} {chunk['heading']} {chunk['text']}"))
        matched = [t for t in terms if t in text_words]

        print(f"\n{n}. {chunk['citation']}   [{chunk['layer']}]")
        if chunk.get("heading"):
            print(f"   {chunk['heading']}")
        print(f"   Found by: {', '.join(found)}")
        if matched:
            print(f"   Your words in the text: {', '.join(matched[:8])}")
        print(f"   Version: {chunk['version']}")
        if chunk.get("source_url"):
            print(f"   Link: {chunk['source_url']}")
        if e["kw_chunk"]:
            print(f"   {kw.best_excerpt(e['kw_chunk']['text'], terms)}")
        else:
            print(f"   {ms.excerpt(e['ms_chunk']['text'])}")


def run_query(index, state, query, layer, top, by_layer, candidates):
    if by_layer:
        for layer_name in kw.LAYERS.values():
            print(f"\n=== {layer_name} ===")
            terms, results = hybrid(index, state, query, layer_name, top, candidates)
            show(terms, results)
    else:
        terms, results = hybrid(index, state, query, layer, top, candidates)
        show(terms, results)
    print("\nVerify every result against the current official text before relying on it.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Hybrid (keyword + meaning) search over tax law.")
    parser.add_argument("query", nargs="*", help="what to search for (omit for interactive mode)")
    parser.add_argument("--layer", choices=kw.LAYERS.keys(), help="irc, regs, or oecd")
    parser.add_argument("--by-layer", action="store_true", help="show top results from each layer")
    parser.add_argument("--top", type=int, help="results to show (default 8, or 3 per layer)")
    parser.add_argument("--candidates", type=int, default=50, help="candidates taken from each method")
    args = parser.parse_args()

    layer = kw.LAYERS[args.layer] if args.layer else None
    top = args.top or (3 if args.by_layer else 8)

    start = time.time()
    state = ms.load_everything()          # pieces, fingerprints, language model
    print("Building the keyword index...")
    index = kw.Index(state[3])
    print(f"Ready in {time.time() - start:.0f} seconds.")

    if args.query:
        run_query(index, state, " ".join(args.query), layer, top, args.by_layer, args.candidates)
        return 0

    print("\nHybrid search. Ask in your own words or type citations; press Enter on an empty line to quit.")
    while True:
        try:
            query = input("\nSearch: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not query:
            break
        run_query(index, state, query, layer, top, args.by_layer, args.candidates)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
