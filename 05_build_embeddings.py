"""
Step 5a: Turn every piece of law into a "meaning fingerprint" (an embedding).

Meaning-based search works by converting each piece of text, and later your
question, into a list of numbers that captures what the text is ABOUT. Texts
with similar meaning get similar numbers, even when the words differ. That is
how a question about a "global minimum tax" can reach rules that say "GloBE"
or "Pillar Two".

This script does the slow part once: it reads data/processed/chunks.jsonl
(from Step 3) and saves the fingerprints in data/processed/embeddings/.

It is safe to stop and restart: finished blocks are kept, and a re-run
continues where it stopped. (Stop with Control+C.)

Install the tool first (one time, a large download of a few hundred MB):
    python3 -m pip install sentence-transformers

Run it from the project's main folder:
    python3 scripts/05_build_embeddings.py

The first run also downloads the language model (about 130 MB). With about
56,000 pieces, expect roughly 10 to 40 minutes depending on your computer.
Keep the laptop plugged in and awake.

To try a different model later (this rebuilds everything), delete the folder
data/processed/embeddings and run with, for example:
    python3 scripts/05_build_embeddings.py --model sentence-transformers/all-mpnet-base-v2
"""

import argparse
import json
import sys
import time
from pathlib import Path

CHUNKS_FILE = Path("data/processed/chunks.jsonl")
EMB_DIR = Path("data/processed/embeddings")
META_FILE = EMB_DIR / "meta.json"
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
BLOCK = 2000  # pieces per saved block


def passage_text(chunk) -> str:
    """What the model reads for each piece: citation, title, then the law text."""
    return f"{chunk['citation']}. {chunk['heading']}. {chunk['text']}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build meaning fingerprints for all pieces.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"default: {DEFAULT_MODEL}")
    args = parser.parse_args()

    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("The meaning-search tool is not installed yet. Install it with:")
        print("    python3 -m pip install sentence-transformers")
        print("then run this script again. (It is a large download; this is normal.)")
        return 1

    if not CHUNKS_FILE.exists():
        print("data/processed/chunks.jsonl not found. Run Step 3 first.")
        return 1

    EMB_DIR.mkdir(parents=True, exist_ok=True)
    if META_FILE.exists():
        old = json.loads(META_FILE.read_text())
        if old.get("model") != args.model:
            print(f"Saved fingerprints were made with a different model ({old.get('model')}).")
            print("To rebuild with a new model, delete the folder data/processed/embeddings and run again.")
            return 1

    with CHUNKS_FILE.open(encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]
    total = len(chunks)
    META_FILE.write_text(json.dumps({"model": args.model, "count": total, "block": BLOCK}))
    blocks = (total + BLOCK - 1) // BLOCK
    print(f"{total:,} pieces to process in {blocks} blocks.")

    print(f"Loading the language model ({args.model}). The first time, this downloads it...")
    model = SentenceTransformer(args.model)
    model.max_seq_length = 512

    start = time.time()
    done_this_run = 0
    for b in range(blocks):
        path = EMB_DIR / f"block_{b:04d}.npy"
        lo, hi = b * BLOCK, min((b + 1) * BLOCK, total)
        if path.exists() and np.load(path, mmap_mode="r").shape[0] == hi - lo:
            continue  # finished in an earlier run
        texts = [passage_text(c) for c in chunks[lo:hi]]
        vectors = model.encode(
            texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
        )
        np.save(path, np.asarray(vectors, dtype="float32"))
        done_this_run += 1
        elapsed = time.time() - start
        remaining_blocks = sum(
            1 for k in range(b + 1, blocks)
            if not (EMB_DIR / f"block_{k:04d}.npy").exists()
        )
        eta = elapsed / done_this_run * remaining_blocks / 60
        print(f"  Block {b + 1} of {blocks} done. About {eta:.0f} more minutes.")

    print("\nDone. Fingerprints saved in data/processed/embeddings/")
    print("Now try: python3 scripts/05_meaning_search.py")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nStopped. Run the same command again to continue where it left off.")
        sys.exit(130)
    except Exception as exc:
        print(f"\nSomething went wrong: {exc}")
        sys.exit(1)
