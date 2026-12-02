# Test questions

`test_questions.csv` is your answer key. Open it in Excel, Numbers or Google
Sheets (save as CSV, keeping the same column names). One row per question.

| Column | What to put |
|---|---|
| `id` | 1, 2, 3 ... |
| `type` | A short label so results can be grouped. Suggested: `exact` (you cite a section number), `different wording` (plain-language question), `regulations`, `pillar two`, `cross-layer` |
| `question` | A realistic question or fact pattern, in the words a lawyer would use. |
| `expected` | The provision(s) that correctly answer it. Separate several acceptable answers with a semicolon. |
| `notes` | Anything you want to remember. Not used by the scoring. |

## Writing `expected` so it matches

Use the exact citation style the tool prints:

- Code: `26 U.S.C. § 951A`
- Regulations: `26 CFR § 1.951A-1` (add `*` at the end to accept a whole family,
  e.g. `26 CFR § 1.951A-*`)
- OECD (cited by page): `OECD, Global Model Rules 2026, p. 12`

To find the right answer for an OECD question, open the PDF and note the page
number of the PDF reader (the same page count the tool uses).

## Tips for a fair test

- 20 to 30 questions, with a mix of types, is a good size.
- Mark ONLY provisions you are confident are correct. Decide the answers before
  you look at the tool's results, so the test is not shaped by them.
- For the "different wording" type, avoid typing section numbers or the exact
  terms the law uses. That is the case where keyword search should struggle.
- A question that contains a section number counts as an `exact` question:
  keyword search gives exact citations a large boost.
