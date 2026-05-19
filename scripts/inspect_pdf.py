"""
Inspect PDFs in data/raw/exams and produce a quality report.

Usage:
    python scripts/inspect_pdf.py

Outputs:
    data/eval/pdf_inspection.xlsx
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import fitz  # pymupdf
import pandas as pd
from tqdm import tqdm

RAW_EXAMS_DIR = Path("data/raw/exams")
EVAL_DIR = Path("data/eval")
OUTPUT_XLSX = EVAL_DIR / "pdf_inspection.xlsx"


def inspect_pdf(path: Path) -> dict[str, Any]:
    doc = fitz.open(path)
    page_count = len(doc)

    total_chars = 0
    total_words = 0
    previews: list[str] = []

    for page_num in range(min(page_count, 3)):
        page = doc[page_num]
        text = page.get_text()
        total_chars += len(text)
        # Simple word count: split on whitespace
        total_words += len(text.split())
        # Preview: first 500 chars, cleaned
        preview = text.replace("\n", " ")[:500].strip()
        preview = re.sub(r"\s+", " ", preview)
        previews.append(preview)

    # For pages beyond first 3, still accumulate counts
    for page_num in range(3, page_count):
        page = doc[page_num]
        text = page.get_text()
        total_chars += len(text)
        total_words += len(text.split())

    doc.close()

    return {
        "file_name": path.name,
        "page_count": page_count,
        "total_chars": total_chars,
        "total_words": total_words,
        "preview_page_1": previews[0] if len(previews) > 0 else "",
        "preview_page_2": previews[1] if len(previews) > 1 else "",
        "preview_page_3": previews[2] if len(previews) > 2 else "",
    }


def main() -> None:
    if not RAW_EXAMS_DIR.exists():
        print(f"Directory not found: {RAW_EXAMS_DIR}")
        print("Create it and place PDF files inside.")
        return

    pdf_paths = sorted(RAW_EXAMS_DIR.glob("*.pdf"))
    if not pdf_paths:
        print(f"No PDF files found in {RAW_EXAMS_DIR}")
        return

    print(f"Found {len(pdf_paths)} PDF(s). Inspecting...")

    rows: list[dict[str, Any]] = []
    for path in tqdm(pdf_paths, desc="Inspecting PDFs"):
        try:
            rows.append(inspect_pdf(path))
        except Exception as exc:
            print(f"Error reading {path.name}: {exc}")
            rows.append(
                {
                    "file_name": path.name,
                    "page_count": 0,
                    "total_chars": 0,
                    "total_words": 0,
                    "preview_page_1": f"ERROR: {exc}",
                    "preview_page_2": "",
                    "preview_page_3": "",
                }
            )

    df = pd.DataFrame(rows)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    df.to_excel(OUTPUT_XLSX, index=False)
    print(f"Inspection report saved to {OUTPUT_XLSX}")
    print(f"Total PDFs: {len(df)}")
    print(f"Total pages: {df['page_count'].sum()}")
    print(f"Total words: {df['total_words'].sum()}")


if __name__ == "__main__":
    main()
