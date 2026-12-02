# International Tax Law Finder

A search tool that helps a lawyer find the relevant rule across three layers of
international tax law, and always shows the actual law text with a citation, a
version and a link to the official source.

| Layer | Source |
|---|---|
| US Internal Revenue Code (Title 26) | Office of the Law Revision Counsel (uscode.house.gov) |
| Treasury Regulations (26 CFR Part 1) | eCFR (ecfr.gov) |
| OECD Pillar Two (GloBE Model Rules, Commentary, Administrative Guidance, Side-by-Side Package) | OECD (oecd.org) |

> **Not legal advice.** The tool does not write legal answers or conclusions. It
> retrieves law text, and a search can miss the right rule or return one that only
> sounds relevant. Law changes: always verify against the current official text
> and check the version shown. Do not enter confidential client information.

## Why this exists

This project grew out of my MSCS2201 (Artificial Intelligence) midterm, which
compared two ways of using language technology to find relevant law:

- **Keyword search (BM25):** precise, easy to explain, good for exact citations
  such as "951A", but it misses law that uses different wording (for example,
  GILTI vs. "net CFC tested income").
- **Meaning-based search (a language model):** finds law by meaning (for example,
  "global minimum tax" can reach "GloBE" rules), but it is harder to explain and
  can return text that sounds relevant but is wrong.

The midterm concluded that the best setup combines both, with a lawyer verifying
each result. This repository builds that setup and tests it.

## What it does

1. Downloads the law from official sources and records the version and date.
2. Splits it into labeled pieces (citation, heading, text, source link, version).
3. Searches by keyword, by meaning, or both combined (hybrid).
4. Scores each method against an answer key of test questions.
5. Offers a simple web page that runs on your own computer.

## Quick start

You need Python 3.9 or newer (https://www.python.org/downloads/). On a Mac, check
with `python3 --version`. Run every command from the project's main folder.

```
python3 -m pip install -r requirements.txt            # one time; large download

python3 scripts/01_download_irc.py                     # Internal Revenue Code
python3 scripts/02_download_ecfr.py                    # Treasury Regulations, Part 1
python3 scripts/02b_download_oecd.py                   # OECD PDFs it can reach
#   Download the OECD Model Rules and Consolidated Commentary by hand (see below)
python3 scripts/03_build_chunks.py                     # split into labeled pieces
python3 scripts/05_build_embeddings.py                 # slow, once: 10 to 40 minutes

python3 -m streamlit run scripts/08_app.py             # the web page
```

The command line versions of the search are `04_keyword_search.py`,
`05_meaning_search.py` and `06_hybrid_search.py`.

## Folder layout

```
scripts/     the numbered scripts, one per step
sources/     oecd_sources.json: links to the OECD documents (links only)
tests/       test_questions.csv (answer key), results.csv (last scoring run)
data/        created by the scripts; NOT stored in this repository
```

## The steps

### Step 1: Internal Revenue Code
`scripts/01_download_irc.py` downloads Title 26 as XML for a specific dated
"release point" of the US Code and saves a receipt (release point, link, date).
To use a newer release point, find it at
https://uscode.house.gov/download/priorreleasepoints.htm and run, for example,
`python3 scripts/01_download_irc.py 119-110`.

### Step 2: Treasury Regulations and OECD materials
- `scripts/02_download_ecfr.py` downloads 26 CFR Part 1 from the eCFR (the income
  tax regulations). Other parts: `--parts 1 301`. A different as-of date:
  `--date 2026-11-25`.
- `scripts/02b_download_oecd.py` downloads the OECD documents listed in
  `sources/oecd_sources.json` that it can reach. The OECD site blocks automatic
  downloads of some files, so also download by hand from
  https://oecd.org/en/topics/sub-issues/global-minimum-tax/global-anti-base-erosion-model-rules-pillar-two.html
  the **GloBE Model Rules** and the **Consolidated Commentary (2026)**. Save them in
  `data/raw/oecd/` with clear names such as `global_model_rules_2026.pdf` and
  `consolidated_commentary_2026.pdf`. File names become the labels in citations.

### Step 3: Labeled pieces
`scripts/03_build_chunks.py` writes `data/processed/chunks.jsonl`, one piece per
line. The Code and Regulations are split by section (e.g. 26 U.S.C. § 951A,
26 CFR § 1.951A-1); sections over about 250 words are cut into overlapping pieces
that each keep the full citation. OECD PDFs are split by page. Splitting by Article
is a possible future improvement.

### Step 4: Keyword search
`scripts/04_keyword_search.py` ranks pieces with BM25. Typing an exact section
number (e.g. `951A`, `1.951A-1`) puts that section first. Options: `--layer irc|regs|oecd`,
`--top N`.

### Step 5: Meaning-based search
`scripts/05_build_embeddings.py` builds a "meaning fingerprint" for every piece
(safe to stop with Control+C and restart). `scripts/05_meaning_search.py` searches
with them. The default model is a general-purpose search model
(`BAAI/bge-small-en-v1.5`). LEGAL-BERT is not used because it was not trained for
retrieval. To try another model, delete `data/processed/embeddings` and run
`05_build_embeddings.py --model <model name>`. Similarity scores are not
probabilities.

### Step 6: Hybrid search
`scripts/06_hybrid_search.py` merges the keyword and meaning rankings (Reciprocal
Rank Fusion) and shows, for each result, which method found it and at what rank.
`--by-layer` shows the best few results from each of the three layers, which helps
when the large Regulations layer would otherwise crowd the others out.

### Step 7: Test set and scoring
`tests/test_questions.csv` is the answer key (see `tests/README.md`). Run
`python3 scripts/07_evaluate.py` to score keyword, meaning and hybrid search. It
reports hit@1, hit@5, hit@10 and MRR, hit@5 by question type, and the questions
the hybrid search missed. Per-question ranks are saved to `tests/results.csv`.

### Step 8: Web page
`python3 -m streamlit run scripts/08_app.py` opens a search page in your browser.
It runs on your own computer; searches are not sent anywhere. Choose the search
method and layer, optionally show the best results from each layer, and expand any
result for its full text. On first launch Streamlit may ask for an email: press
Enter to skip.

## First test results

First scoring run (2 December 2026) on 30 questions: 5 exact citations, 12
plain-language questions about the Code, 7 about the Regulations, 5 about Pillar
Two, 1 across layers. "In top 5" means a correct provision appeared among the five
best results.

| Method | Right answer first | In top 5 | In top 10 | MRR |
|---|---|---|---|---|
| Keyword (BM25) | 63% (19/30) | 73% (22/30) | 83% (25/30) | 0.68 |
| Meaning | 50% (15/30) | 73% (22/30) | 83% (25/30) | 0.59 |
| Hybrid | 53% (16/30) | 83% (25/30) | 90% (27/30) | 0.64 |

In top 5, by question type:

| Type | n | Keyword | Meaning | Hybrid |
|---|---|---|---|---|
| Exact citation | 5 | 100% | 80% | 100% |
| Different wording | 12 | 42% | 67% | 67% |
| Regulations | 7 | 86% | 71% | 100% |
| Pillar Two | 5 | 100% | 80% | 80% |
| Cross-layer | 1 | 100% | 100% | 100% |

What this suggests (it does not prove it):

- Keyword search did worst on plain-language questions (42%), as the midterm
  predicted, and meaning search narrowed the gap (67%).
- The hybrid found the correct provision somewhere in its top 5 most often, but
  keyword search more often ranked it first.
- Misses included the right topic but the wrong section (for example, regulations
  under sections 901 and 245 instead of 904 and 245A) and a Pillar Two question
  whose top results were all US regulations.
- Even the best method missed about one question in six in its top 5, which is why
  every result must be verified.

Limits of this test: 30 questions is a small sample, and each question moves a
percentage by about 3 points, so differences of one to three questions are not
conclusive. The answer key was drafted by the project author with AI assistance
and has not been independently reviewed. Two questions (#7 and #14) have answers
that could reasonably be wider than the key. Exact-citation questions favor
keyword search because typed section numbers get a built-in boost. Pillar Two
answers were matched at document level, not by page. If the key is revised after
this first run, report that openly.

## Limitations

- **Coverage:** the Internal Revenue Code and 26 CFR Part 1 only. No other CFR
  parts, Treasury Decisions, IRS guidance, tax treaties, case law, or any country's
  own legislation implementing Pillar Two. Pillar Two coverage is the four OECD
  documents listed above.
- **Currency:** the tool shows the version it holds, not the latest law. Re-run the
  download steps to refresh, and check the version shown with each result.
- **Granularity:** OECD results are by page, not by Article. Very long sections are
  cut into pieces, and results show a section's best piece.
- **Model:** the meaning search uses a general-purpose model that has not been
  tuned for tax law. It can return plausible but wrong text.
- **Not validated for practice:** this is a research prototype. No result should be
  relied on without reading the official text.

## About the law text and copyright

Downloaded law text is not stored in this repository; the scripts re-create it in
`data/`, which is excluded by `.gitignore`. US federal law is public domain. OECD
documents are copyrighted, so this repository contains links only
(`sources/oecd_sources.json`), and the PDFs stay on your own computer.

## Troubleshooting

- **"command not found" or "No such file or directory":** Terminal must be inside
  the project's main folder (type `cd `, drag the folder into the window, press
  Enter), and the folder name in the command must match the real folder name.
- **Typing a search at the Terminal prompt gives "command not found":** that
  prompt takes commands, not searches. Start a search script first and wait for
  its `Search:` prompt, or put the search in quotes on the command line.
- **HTTP error 404 from the Code download:** that release point does not exist;
  check the Prior Release Points page and pass a valid one.
- **HTTP error 406 from the eCFR:** the eCFR only answers requests that accept
  compressed data; the script already does this. Make sure you have the latest copy.
- **"invalid value encountered in matmul" warning:** on some Macs this is harmless
  noise from the math library. You can confirm the fingerprints are fine by
  checking they contain no invalid numbers.
- **The web page says files are missing:** start it from the project's main folder
  with `python3 -m streamlit run scripts/08_app.py`, and finish Steps 3 and 5 first.

## Sources

- US Code, Title 26: https://uscode.house.gov/download/download.shtml
- eCFR: https://www.ecfr.gov/ (API documentation: https://www.ecfr.gov/developers/documentation/api/v1)
- OECD GloBE Model Rules page: https://oecd.org/en/topics/sub-issues/global-minimum-tax/global-anti-base-erosion-model-rules-pillar-two.html
- Related work discussed in the midterm: LEGAL-BERT (https://huggingface.co/jhu-clsp/LegalBert),
  TaxBERT (https://ssrn.com/abstract=5146523), BlueJ (https://www.bluej.com/)

## Acknowledgements

Built with assistance from Claude (Anthropic) for code and documentation. The
legal design, the choice of sources and the evaluation questions are the author's
responsibility.

## License

To be chosen. MIT is a common, permissive choice for code. It would not cover the
law text or the OECD documents, which are not included in this repository.
