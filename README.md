# International Tax Law Finder

A search tool that helps a lawyer find the relevant rule across three layers of
international tax law:

| Layer | Source |
|---|---|
| US Internal Revenue Code (Title 26) | Office of the Law Revision Counsel |
| Treasury Regulations | eCFR / GovInfo |
| OECD Pillar Two (GloBE Model Rules, 15% minimum tax) | OECD |

It grew out of my MSCS2201 (Artificial Intelligence) midterm, which compared two
ways of finding law:

- **Keyword search (BM25):** precise, easy to explain, good for exact citations
  such as "951A", but misses law that uses different wording.
- **Meaning-based search (language models):** finds law by meaning (e.g., "global
  minimum tax" reaches "GloBE"), but is costlier, harder to explain, and can be wrong.

**This project combines both, and always shows the actual law text with a
citation, so a lawyer can verify it. It does not write its own legal answers.**

> **Not legal advice.** Law changes. Always check results against the current
> official text. Do not enter confidential client information.

## Status

Early stage. Roadmap:

- [x] Step 1: Download the Internal Revenue Code
- [x] Step 2: Download Treasury Regulations and OECD GloBE materials
- [x] Step 3: Split the law into labeled pieces (layer, section, source link, date)
- [ ] Step 4: Keyword search (BM25)
- [ ] Step 5: Meaning-based search
- [ ] Step 6: Combine the two rankings
- [ ] Step 7: Test set of real questions with known correct answers
- [ ] Step 8: Simple web page for searching

## How to run Step 1

1. Install Python 3.9 or newer (https://www.python.org/downloads/). On a Mac, check with `python3 --version`.
2. Download this repository (green **Code** button, then **Download ZIP**) and unzip it.
3. Open a terminal in the project folder and run:

   ```
   python3 scripts/01_download_irc.py
   ```

4. The law text is saved in `data/raw/irc/`, along with `retrieval_receipt.json`
   (release point, source link and date retrieved).

The script downloads a specific dated version ("release point") of the US Code.
To use a newer one, find it on the Prior Release Points page and run, for example,
`python3 scripts/01_download_irc.py 119-110`.

### Manual fallback (Step 1)

If the script cannot find the file (the website may change its layout):

1. Go to https://uscode.house.gov/download/priorreleasepoints.htm and open the newest release point.
2. Under "USC in XML", download **Title 26 - Internal Revenue Code**.
3. Unzip it into `data/raw/irc/`.

## How to run Step 2

Run these from the project's main folder, after Step 1.

**Treasury Regulations (26 CFR, Part 1 by default):**

```
python3 scripts/02_download_ecfr.py
```

This saves the XML in `data/raw/ecfr/`. For other parts, add `--parts`, for
example `python3 scripts/02_download_ecfr.py --parts 1 301`.

**OECD Pillar Two (GloBE) documents:**

```
python3 scripts/02b_download_oecd.py
```

This saves what it can in `data/raw/oecd/`. The OECD website sometimes blocks
automatic downloads, and the main Model Rules and Commentary PDFs must be
downloaded by hand. The script prints the page to open. Save those PDFs in
`data/raw/oecd/` too.

The list of OECD documents is in `sources/oecd_sources.json`. It holds links only.

### Manual fallback for Step 2

- **Treasury Regulations:** open https://www.ecfr.gov/current/title-26, choose a Part,
  and download it (XML if offered, otherwise PDF).
- **OECD:** use the links in `sources/oecd_sources.json`.

## How to run Step 3

Splits all three layers into small labeled pieces and saves them in
`data/processed/chunks.jsonl` (one piece per line). Each piece keeps its
citation, heading, source link and version, so every later search result can be
traced back to the exact law text.

1. Install the PDF reader once (needed for the OECD documents):

   ```
   python3 -m pip install pypdf
   ```

2. Run:

   ```
   python3 scripts/03_build_chunks.py
   ```

3. The script prints how many pieces it found in each layer, with a few example
   citations. If a layer shows 0, read the message above the summary.

How the pieces are made:

- **Internal Revenue Code and Treasury Regulations:** one entry per section
  (for example, 26 U.S.C. § 951A; 26 CFR § 1.951A-1). Sections longer than about
  250 words are cut into overlapping pieces, each with the full citation.
- **OECD PDFs:** one entry per page (citation includes the page number),
  with long pages cut the same way. Cutting by Article is a later improvement.

## About the law text

Downloaded law text is not stored in this repository. The scripts re-create it.
US federal law is public domain, but OECD documents are copyrighted, so this
repository links to them rather than copying them.

## License

To be chosen (MIT is a common, permissive choice).
