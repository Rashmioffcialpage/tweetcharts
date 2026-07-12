"""
Local, free replacement for the original's LlamaParse call: OCR the image
(pytesseract/tesseract) and, if the text layout looks tabular (words
line up into consistent column positions across multiple rows), reconstruct
it as a markdown table. Otherwise falls back to plain OCR text.

This does real optical character recognition and geometric table
reconstruction -- it does NOT do chart understanding the way a
vision-language model (what LlamaParse actually uses) does. A bar chart's
axis/legend text will OCR fine; the chart's actual data values won't be
extracted, because there's no vision model here reading the bars. See
DESIGN.md for what this can and can't do, with real examples of both.
"""

import io
from collections import defaultdict

import pytesseract
import requests
from PIL import Image
from pytesseract import Output

COLUMN_TOLERANCE_PX = 25
MIN_CONFIDENCE = 40
INTRA_CELL_GAP_PX = 15  # words closer than this, on the same line, are one cell


def download_image(url, timeout=20):
    resp = requests.get(url, timeout=timeout, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    return Image.open(io.BytesIO(resp.content)).convert("RGB")


def _ocr_words(image):
    data = pytesseract.image_to_data(image, output_type=Output.DICT)
    words = []
    for i in range(len(data["text"])):
        text = data["text"][i].strip()
        conf = int(float(data["conf"][i])) if data["conf"][i] not in ("", "-1") else -1
        if text and conf >= MIN_CONFIDENCE:
            words.append(
                {
                    "text": text,
                    "left": data["left"][i],
                    "right": data["left"][i] + data["width"][i],
                    "top": data["top"][i],
                    "line_key": (data["block_num"][i], data["par_num"][i], data["line_num"][i]),
                }
            )
    return words


def _merge_into_cells(line_words):
    """Merge words on the same line that are close together into one cell
    token, so e.g. "Q1" + "2025" (a single table cell's contents, OCR'd as
    two words) don't get split into two different table columns."""
    ordered = sorted(line_words, key=lambda w: w["left"])
    cells = []
    for w in ordered:
        if cells and w["left"] - cells[-1]["right"] <= INTRA_CELL_GAP_PX:
            cells[-1]["text"] += " " + w["text"]
            cells[-1]["right"] = w["right"]
        else:
            cells.append({"text": w["text"], "left": w["left"], "right": w["right"]})
    return cells


def _cluster_columns(cells):
    """Cluster cell left-x positions into column bins shared across lines."""
    xs = sorted(c["left"] for c in cells)
    bins = []
    for x in xs:
        if bins and x - bins[-1][-1] <= COLUMN_TOLERANCE_PX:
            bins[-1].append(x)
        else:
            bins.append([x])
    centers = [sum(b) / len(b) for b in bins]
    return centers


def _assign_column(x, centers):
    return min(range(len(centers)), key=lambda i: abs(centers[i] - x))


def parse_image(image, table_min_rows=3, table_min_cols=2):
    """Returns {'text': str, 'is_table': bool, 'table_rows': list[list[str]] or None}."""
    words = _ocr_words(image)
    if not words:
        return {"text": "", "is_table": False, "table_rows": None}

    lines = defaultdict(list)
    for w in words:
        lines[w["line_key"]].append(w)
    ordered_line_keys = sorted(lines.keys())

    line_cells = {key: _merge_into_cells(lines[key]) for key in ordered_line_keys}

    plain_text = "\n".join(
        " ".join(c["text"] for c in line_cells[key]) for key in ordered_line_keys
    )

    all_cells = [c for cells in line_cells.values() for c in cells]
    centers = _cluster_columns(all_cells)
    row_cells = []
    for key in ordered_line_keys:
        row = [""] * len(centers)
        for c in line_cells[key]:
            col = _assign_column(c["left"], centers)
            row[col] = (row[col] + " " + c["text"]).strip()
        row_cells.append(row)

    populated_cols_per_row = [sum(1 for cell in row if cell) for row in row_cells]
    tabular_rows = [row for row, n in zip(row_cells, populated_cols_per_row) if n >= table_min_cols]

    is_table = len(tabular_rows) >= table_min_rows and len(centers) >= table_min_cols

    return {
        "text": plain_text,
        "is_table": is_table,
        "table_rows": tabular_rows if is_table else None,
    }


def to_markdown(parsed):
    if not parsed["is_table"]:
        return parsed["text"]

    rows = parsed["table_rows"]
    header, *body = rows
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * len(header)) + " |"]
    for row in body:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def parse_image_url(url):
    image = download_image(url)
    parsed = parse_image(image)
    return {
        "image_url": url,
        "markdown": to_markdown(parsed),
        "is_table": parsed["is_table"],
        "raw_text": parsed["text"],
    }
