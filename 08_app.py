"""
Step 8: A simple web page for searching (runs on YOUR computer only).

It puts the hybrid search (Step 6) behind a search box. Your searches are not
sent anywhere: the law text and the language model are on your own computer.
(The language model is downloaded once, the first time Step 5 runs.)

Install the tool once:
    python3 -m pip install streamlit

Start it from the project's main folder (not from inside scripts/):
    python3 -m streamlit run scripts/08_app.py

Your browser opens the page (usually http://localhost:8501). The first load
takes a minute or two. Stop it with Control+C in Terminal.

On first launch Streamlit may ask for an email address. Press Enter to skip.

Needs Steps 3 to 6 finished. Results are a starting point, not legal advice.
Always verify against the current official text using the link shown.
"""

import importlib.util
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent


def load_module(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hs = load_module("06_hybrid_search.py", "hybrid_search")
kw, ms = hs.kw, hs.ms

HYBRID = "Hybrid (recommended)"
KEYWORD = "Keyword only"
MEANING = "Meaning only"
ALL_LAYERS = "All three layers"


def safe(text: str) -> str:
    """Stop the page from treating dollar signs in law text as formulas."""
    return (text or "").replace("$", "\\$")


@st.cache_resource(show_spinner="Loading the law and the language model (a minute or two the first time)...")
def load_engine():
    if not kw.CHUNKS_FILE.exists():
        raise RuntimeError("data/processed/chunks.jsonl not found. Run Step 3 first, and start this page "
                           "from the project's main folder.")
    if not ms.META_FILE.exists():
        raise RuntimeError("No meaning fingerprints found. Run Step 5 (05_build_embeddings.py) first.")
    try:
        state = ms.load_everything()
    except SystemExit:
        raise RuntimeError("The meaning-search files are incomplete or out of date. Re-run Step 5 "
                           "(05_build_embeddings.py); the Terminal window says what is wrong.")
    index = kw.Index(state[3])
    versions = {}
    for chunk in state[3]:
        versions.setdefault(chunk["layer"], set()).add(chunk["version"])
    return state, index, {k: sorted(v) for k, v in versions.items()}


def run_search(index, state, query, method, layer, top):
    """Returns a list of dicts: chunk, found_by, excerpt."""
    np, model, prefix, chunks, matrix, layer_names = state
    out = []
    if method == KEYWORD:
        terms, res = index.search(query, layer, top)
        for rank, (score, chunk) in enumerate(res, start=1):
            found = ["exact citation match"] if score >= kw.EXACT_CITATION_BONUS else []
            found.append(f"keyword search #{rank}")
            out.append({"chunk": chunk, "found_by": ", ".join(found),
                        "excerpt": kw.best_excerpt(chunk["text"], terms)})
    elif method == MEANING:
        res = ms.search(np, model, prefix, chunks, matrix, layer_names, query, layer, top)
        for rank, (sim, chunk) in enumerate(res, start=1):
            out.append({"chunk": chunk, "found_by": f"meaning search #{rank} (similarity {sim:.2f})",
                        "excerpt": ms.excerpt(chunk["text"])})
    else:
        terms, res = hs.hybrid(index, state, query, layer, top, 50)
        for e in res:
            chunk = e["kw_chunk"] or e["ms_chunk"]
            found = []
            if e["exact"]:
                found.append("exact citation match")
            if e["kw_rank"]:
                found.append(f"keyword #{e['kw_rank']}")
            if e["ms_rank"]:
                found.append(f"meaning #{e['ms_rank']} (similarity {e['sim']:.2f})")
            excerpt = (kw.best_excerpt(e["kw_chunk"]["text"], terms) if e["kw_chunk"]
                       else ms.excerpt(e["ms_chunk"]["text"]))
            out.append({"chunk": chunk, "found_by": "Found by: " + ", ".join(found), "excerpt": excerpt})
    return out


def show_results(results, key_prefix):
    if not results:
        st.write("No results. Try other words.")
        return
    for n, r in enumerate(results, start=1):
        chunk = r["chunk"]
        st.markdown(f"**{n}. {safe(chunk['citation'])}**  ·  `{chunk['layer']}`")
        if chunk.get("heading"):
            st.markdown(f"*{safe(chunk['heading'])}*")
        st.caption(f"{r['found_by']}  ·  Version: {chunk['version']}")
        st.markdown(safe(r["excerpt"]))
        if chunk.get("source_url"):
            st.markdown(f"[Open the official source]({chunk['source_url']})")
        with st.expander("Show the full text of this piece"):
            st.text(chunk["text"])
        st.divider()


def main():
    st.set_page_config(page_title="International Tax Law Finder", layout="wide")
    st.title("International Tax Law Finder")
    st.caption("Internal Revenue Code · Treasury Regulations · OECD Pillar Two (GloBE)")
    st.warning("Not legal advice. Results show the actual law text, but a search can miss the right rule or "
               "return one that only sounds relevant. Always verify against the current official text, "
               "and check that the version shown is current. Avoid typing confidential client facts.")

    try:
        state, index, versions = load_engine()
    except RuntimeError as err:
        st.error(str(err))
        st.stop()

    with st.sidebar:
        st.header("Options")
        method = st.radio("Search method", [HYBRID, KEYWORD, MEANING],
                          help="Hybrid combines keyword search (exact terms and citations) with "
                               "meaning search (different wording).")
        layer_choice = st.selectbox("Layer", [ALL_LAYERS] + list(kw.LAYERS.values()))
        by_layer = st.checkbox("Show the best results from each layer",
                               help="Useful when a question spans the Code, the Regulations and Pillar Two.")
        top = st.slider("Results" + (" per layer" if by_layer else ""), 3, 20, 3 if by_layer else 8)
        st.divider()
        st.subheader("Law versions loaded")
        for layer_name, vs in versions.items():
            st.markdown(f"**{layer_name}**")
            for v in vs[:4]:
                st.caption(v)
            if len(vs) > 4:
                st.caption(f"... and {len(vs) - 4} more")

    with st.form("search"):
        query = st.text_input("Search", placeholder="e.g. 951A, GILTI, global minimum tax, qualified domestic minimum top-up tax")
        submitted = st.form_submit_button("Search")
    st.caption("Tip: type an exact section number (like 951A or 1.951A-1) to put that section first.")

    if submitted and query.strip():
        layer = None if layer_choice == ALL_LAYERS else layer_choice
        with st.spinner("Searching..."):
            if by_layer:
                for layer_name in kw.LAYERS.values():
                    st.subheader(layer_name)
                    show_results(run_search(index, state, query, method, layer_name, top), layer_name)
            else:
                show_results(run_search(index, state, query, method, layer, top), "all")
    elif submitted:
        st.info("Type something to search for.")


if __name__ == "__main__":
    main()
