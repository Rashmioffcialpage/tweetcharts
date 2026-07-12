# Design Doc: tweetcharts

## Goal

Reproduce the original's actual flow — tweet URL in, per-image
markdown/table output out — end to end, verified with real network calls
against a real tweet, without requiring a paid API key to test any of it.

## The core tradeoff: local OCR instead of LlamaParse

The original's entire value proposition is LlamaParse: a hosted
vision-language-model-backed service that actually *understands* chart
images (bar charts, line graphs, dashboards) well enough to describe them
and extract structured data, not just read text off them. That needs a
LlamaCloud account and API key (`llx-...`) — a real, ongoing external
dependency this build can't verify without one.

`chart_parser.py` here does classical OCR (`tesseract`) plus a geometric
heuristic (cluster word x-positions into column bins shared across
multiple lines) to reconstruct tables. This is a genuinely different,
weaker capability:

- **What it can do, verified**: read text off an image accurately, and
  reconstruct a table's structure when the source is text laid out in
  actual rows/columns (a spreadsheet screenshot, a data table screenshot)
  — see the exact-match synthetic-image test in the README.
- **What it cannot do**: understand a bar chart, line graph, or pie chart
  as *data*. Given a bar chart image, this pipeline will OCR whatever text
  labels/legend/axis numbers are visible, but has no model reasoning
  about "this bar's height represents 43" — there's no vision model here,
  just pixel-to-text recognition. LlamaParse, backed by a real VLM, can
  do exactly that. This is the actual, honest scope of "chart-heavy
  tweet image" the original's name promises that this implementation
  does not fully deliver on for genuine charts (as opposed to tables
  rendered as text/screenshots).

This tradeoff was explicit, not accidental — the original's design
requires bringing your own paid API key; this repo trades real
chart-understanding capability for being fully testable and runnable by
anyone with zero external accounts, which was the point of building it.

## A real bug this testing caught

First version of `chart_parser.py`'s column-clustering worked at the
*word* level: it clustered every OCR'd word's x-position into column
bins directly. Tested against the synthetic ground-truth table
(`Q1 2025` as one cell's contents), the output split `"Q1 2025"` into
two separate table columns (`Q1` and `2025`), because tesseract reports
"Q1" and "2025" as two separate *words* with a gap between them — a gap
the column-clustering heuristic couldn't distinguish from an actual
column boundary.

Fixed by merging words on the same line into "cell tokens" first
(`_merge_into_cells`, using a smaller intra-cell gap threshold than the
inter-column tolerance) *before* clustering on cell positions instead of
raw word positions. Retested against the same synthetic image afterward:
exact match to ground truth. Caught because the test used an image with
known, exact expected output — a fuzzier/real-world test image wouldn't
have made this bug obvious.

## Verification methodology

Two independent tests, deliberately covering different failure modes:

1. **Real tweet, real network calls, no ground truth on the image
   content** — verifies the *plumbing* (URL parsing, the 3-tier fallback
   extraction chain, the Flask API, error handling for both valid and
   invalid URLs) against Twitter's actual public infrastructure.
2. **Synthetic image, no network calls, exact known ground truth** —
   verifies the *OCR/table-reconstruction logic* precisely, which a real
   tweet photo can't do (you don't control what's in someone else's
   photo, and can't assert exact expected output against it).

Both were necessary; neither alone would have caught what the other did.

## What was cut

- **No frontend framework / Next.js.** The original splits into a
  FastAPI backend + Next.js frontend, deployed as two separate services
  (Vercel + Render). This repo is a single Flask app serving a static
  page — simpler to run and fully testable in one process, at the cost
  of not matching the original's production deployment story.
- **No official X API integration.** The original tries an authenticated
  X API call first (if given a bearer token) before falling back to the
  same public endpoints this repo uses exclusively. Since testing without
  any API key was the whole point, only the no-key fallback path was
  built.
