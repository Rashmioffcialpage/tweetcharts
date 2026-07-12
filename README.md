# tweetcharts

Paste an X/Twitter post URL, pull its image attachments, and parse each
one into markdown/table output — a re-implementation of
[jerryjliu/twitter_chart_parser](https://github.com/jerryjliu/twitter_chart_parser),
with local OCR (`tesseract`) instead of LlamaParse (a paid LlamaCloud API).
See [DESIGN.md](DESIGN.md) for exactly what that tradeoff costs and why it
was made this way — including real, honest examples of what local OCR
*can't* do that a vision-language model can.

## Setup

```bash
brew install tesseract   # the actual OCR engine (pytesseract is just a wrapper)
pip install -r requirements.txt
python3 app.py
```

Open `http://127.0.0.1:5200`, paste a tweet URL, click **Parse Tweet**.
No API key required — image extraction uses free, unauthenticated public
endpoints (the same ones Twitter's own embedded-tweet widgets use), and
parsing runs entirely locally.

## Screenshots

The app running for real, driven end-to-end with Playwright (not mockups):

**Parsing a real tweet** (Ellen DeGeneres's Oscars selfie — a photo, correctly
detected as having no table):

![tweetcharts parsing a real tweet, showing the extracted photo and "text only" result](examples/screenshot_photo.png)

**Table detection and reconstruction** (fed the synthetic ground-truth
image from the verification section below through the same rendering
path):

![tweetcharts showing table detection and markdown table reconstruction](examples/screenshot_table.png)

## What's here

- `tweet_urls.py` — parses/validates a tweet URL into a numeric tweet ID.
- `tweet_media.py` — extracts photo URLs from a tweet via 3 fallback
  strategies, in order: the syndication endpoint
  (`cdn.syndication.twimg.com`), the fxtwitter public API, then raw HTML
  meta-tag scraping. No Twitter/X API key needed for any of them.
- `chart_parser.py` — downloads an image, runs OCR
  (`pytesseract`/`tesseract`), and reconstructs a markdown table if the
  text lines up into consistent columns across rows; otherwise returns
  plain OCR text.
- `app.py` + `static/index.html` — Flask web UI mirroring the original's
  "paste URL, click Parse, see per-image results" flow.

## Verified: real tweet, real extraction

Used a real, historically stable public tweet (Ellen DeGeneres's 2014
Oscars selfie — one of the most-retweeted tweets ever, effectively
guaranteed to stay up) to test the full pipeline through the actual HTTP
API, not a mocked one:

```bash
$ curl -X POST http://127.0.0.1:5200/api/parse -H "Content-Type: application/json" \
    -d '{"tweet_url": "https://x.com/TheEllenShow/status/440322224407314432"}'

{
  "tweet_id": "440322224407314432",
  "source": "fxtwitter",
  "warnings": ["syndication returned no photo media"],
  "results": [{
    "image_url": "https://pbs.twimg.com/media/BhxWutnCEAAtEQ6.jpg?name=orig",
    "is_table": false,
    "markdown": "",
    "raw_text": ""
  }]
}
```

Correctly extracted the real photo URL (the syndication endpoint returned
nothing for this tweet, so it fell back to fxtwitter — the fallback chain
working exactly as designed), and correctly OCR'd it as having no text
(it's a photo of people, not a chart) rather than crashing or hallucinating
table structure that isn't there.

## Verified: table reconstruction against known ground truth

Real chart-tweets aren't guaranteed to stay live, so the table-parsing
logic was verified against a synthetic image with **known, exact ground
truth** — a rendered table image with 4 rows / 3 columns of text:

![the synthetic ground-truth table image used for testing](examples/synthetic_table.png)

```
$ python3 -c "from PIL import Image; from chart_parser import parse_image, to_markdown; print(to_markdown(parse_image(Image.open('examples/synthetic_table.png'))))"

| Quarter | Revenue | Growth |
| --- | --- | --- |
| Q1 2025 | 120M | 5% |
| Q2 2025 | 135M | 12% |
| Q3 2025 | 150M | 11% |
```

Exact match to the source image. This wasn't right on the first try — see
[DESIGN.md](DESIGN.md#a-real-bug-this-testing-caught) for the actual bug
this test caught and how it was fixed.

## Design

See [DESIGN.md](DESIGN.md) for the LlamaParse-vs-local-OCR tradeoff in
detail, with real examples of what OCR-based table reconstruction can and
can't do compared to a vision-language model actually understanding a
chart.
