"""
Step 7: Score keyword, meaning and hybrid search against YOUR answer key.

It reads tests/test_questions.csv, runs every question through the three
methods from Steps 4 to 6, and checks whether a correct provision appears near
the top of each method's results.

What it reports, per method:
  hit@1   share of questions where the correct provision is the #1 result
  hit@5   share where it is anywhere in the top 5
  hit@10  share where it is anywhere in the top 10
  MRR     average of 1/rank of the first correct result (1.0 = always first;
          higher is better; 0 = never found)
...and the same hit@5 grouped by question `type`.

It also saves tests/results.csv, with the rank each method gave each question,
so you can look at the misses one by one. The misses are often the most
interesting part for your analysis.

Run it from the project's main folder (needs Steps 3 to 6 finished):
    python3 scripts/07_evaluate.py

Startup takes a minute or two (loads the language model and builds the index).

With a small number of questions, treat the percentages as indications, not
precise measurements: one question is several percentage points.
"""

import argparse
import csv
import importlib.util
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTIONS = Path("tests/test_questions.csv")
RESULTS = Path("tests/results.csv")
DEPTH = 10  # how deep each method's list is checked


def load_module(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hs = load_module("06_hybrid_search.py", "hybrid_search")
kw, ms = hs.kw, hs.ms


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def matches(patterns, citation: str) -> bool:
    c = norm(citation)
    for p in patterns:
        if p.endswith("*"):
            if c.startswith(p[:-1].rstrip()):
                return True
        elif c == p:
            return True
    return False


def first_rank(patterns, citations):
    for i, citation in enumerate(citations, start=1):
        if matches(patterns, citation):
            return i
    return None


def read_questions():
    if not QUESTIONS.exists():
        print("tests/test_questions.csv not found.")
        sys.exit(1)
    rows, skipped = [], []
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            question = (row.get("question") or "").strip()
            expected = [norm(p) for p in (row.get("expected") or "").split(";") if p.strip()]
            if not question:
                continue
            if not expected:
                skipped.append(row.get("id", "?"))
                continue
            rows.append({
                "id": (row.get("id") or "").strip(),
                "type": (row.get("type") or "other").strip() or "other",
                "question": question,
                "expected_raw": (row.get("expected") or "").strip(),
                "expected": expected,
            })
    return rows, skipped


def pct(count, total):
    return f"{100 * count / total:5.0f}%  ({count}/{total})" if total else "   n/a"


def main() -> int:
    argparse.ArgumentParser(description="Score the three search methods.").parse_args()
    questions, skipped = read_questions()
    if skipped:
        print(f"Skipping questions with an empty 'expected' column (ids: {', '.join(skipped)}).")
    if not questions:
        print("No scorable questions yet. Fill in the 'expected' column in tests/test_questions.csv.")
        return 1

    start = time.time()
    state = ms.load_everything()
    print("Building the keyword index...")
    index = kw.Index(state[3])
    np, model, prefix, chunks, matrix, layer_names = state
    print(f"Ready in {time.time() - start:.0f} seconds. Scoring {len(questions)} questions...\n")

    def run_keyword(q):
        _, res = index.search(q, None, DEPTH)
        return [c["citation"] for _, c in res]

    def run_meaning(q):
        res = ms.search(np, model, prefix, chunks, matrix, layer_names, q, None, DEPTH)
        return [c["citation"] for _, c in res]

    def run_hybrid(q):
        _, res = hs.hybrid(index, state, q, None, DEPTH, 50)
        return [(e["kw_chunk"] or e["ms_chunk"])["citation"] for e in res]

    methods = [("Keyword (BM25)", run_keyword), ("Meaning", run_meaning), ("Hybrid", run_hybrid)]
    ranks = {name: [] for name, _ in methods}
    top3 = []
    notes = []

    for q in questions:
        row_top3 = ""
        for name, fn in methods:
            citations = fn(q["question"])
            ranks[name].append(first_rank(q["expected"], citations))
            if name == "Hybrid":
                row_top3 = " | ".join(citations[:3])
        top3.append(row_top3)
        leaked = [n for n in kw.NUMBER.findall(q["question"].lower()) if n in index.by_number]
        if leaked:
            notes.append(f"  Question {q['id']} contains a section number ({', '.join(leaked)}); "
                         "keyword search gets an exact-citation boost on it.")

    # ---- overall table ----
    n = len(questions)
    print(f"{'Method':<16}{'hit@1':>16}{'hit@5':>16}{'hit@10':>16}{'MRR':>8}")
    for name, _ in methods:
        r = ranks[name]
        h1 = sum(1 for x in r if x and x <= 1)
        h5 = sum(1 for x in r if x and x <= 5)
        h10 = sum(1 for x in r if x and x <= 10)
        mrr = sum(1 / x for x in r if x) / n
        print(f"{name:<16}{pct(h1, n):>16}{pct(h5, n):>16}{pct(h10, n):>16}{mrr:>8.2f}")

    # ---- by type (hit@5) ----
    types = sorted({q["type"] for q in questions})
    print("\nHit@5 by question type")
    print(f"{'Type':<22}{'n':>3}" + "".join(f"{name:>20}" for name, _ in methods))
    for t in types:
        idx = [i for i, q in enumerate(questions) if q["type"] == t]
        cells = []
        for name, _ in methods:
            h = sum(1 for i in idx if ranks[name][i] and ranks[name][i] <= 5)
            cells.append(pct(h, len(idx)))
        print(f"{t:<22}{len(idx):>3}" + "".join(f"{c:>20}" for c in cells))

    # ---- misses ----
    print("\nQuestions the hybrid search did NOT get into its top 5:")
    missed = [i for i, q in enumerate(questions) if not (ranks["Hybrid"][i] and ranks["Hybrid"][i] <= 5)]
    if not missed:
        print("  none")
    for i in missed:
        q = questions[i]
        print(f"  #{q['id']} [{q['type']}] {q['question'][:90]}")
        print(f"      expected: {q['expected_raw']}")
        print(f"      hybrid top 3: {top3[i]}")

    if notes:
        print("\nNotes")
        print("\n".join(notes))

    # ---- save per-question results ----
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "question", "expected",
                    "keyword_rank", "meaning_rank", "hybrid_rank", "hybrid_top3"])
        for i, q in enumerate(questions):
            w.writerow([q["id"], q["type"], q["question"], q["expected_raw"],
                        ranks["Keyword (BM25)"][i] or "not in top 10",
                        ranks["Meaning"][i] or "not in top 10",
                        ranks["Hybrid"][i] or "not in top 10",
                        top3[i]])
    print(f"\nSaved per-question ranks: {RESULTS}")
    print("Small test sets give indications, not precise measurements. Verify results against the official text.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
