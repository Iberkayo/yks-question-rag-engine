"""
Extract individual questions from exam PDFs.

Usage:
    python scripts/extract_questions.py

Reads all PDF files under data/raw/exams/.
Ignores the first 2 pages of each PDF (assumed cover/copyright).
Detects question boundaries by line-leading numbers like "1. ", "2. ", etc.
Detects lesson/subject from page headers (TÜRKÇE TESTİ, TYT/TÜR, etc.).

Outputs:
    data/processed/questions_raw.jsonl
    data/eval/question_extraction_audit.xlsx
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import fitz  # pymupdf
import pandas as pd
from tqdm import tqdm

RAW_EXAMS_DIR = Path("data/raw/exams")
PROCESSED_DIR = Path("data/processed")
EVAL_DIR = Path("data/eval")
OUTPUT_JSONL = PROCESSED_DIR / "questions_raw.jsonl"
OUTPUT_AUDIT = EVAL_DIR / "question_extraction_audit.xlsx"

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SKIP_FIRST_N_PAGES = 2

# Question start: line begins with digits + dot + space + non-whitespace
QUESTION_START_RE = re.compile(r"^\s*(\d+)\s*\.\s+\S")

# Orphan number line (e.g. question number on its own line)
ORPHAN_NUMBER_RE = re.compile(r"^\s*\d+\s*\.\s*$")

LESSON_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Page header codes (most reliable — appear at the top of every page)
    (re.compile(r"TYT/TÜR", re.IGNORECASE), "Türkçe"),
    (re.compile(r"TYT/SOS", re.IGNORECASE), "Sosyal Bilimler"),
    (re.compile(r"TYT/TEM", re.IGNORECASE), "Temel Matematik"),
    (re.compile(r"TYT/FEN", re.IGNORECASE), "Fen Bilimleri"),
    # Full test names (may appear in transition pages / answer keys)
    (re.compile(r"TÜRKÇE\s*TESTİ", re.IGNORECASE), "Türkçe"),
    (re.compile(r"SOSYAL\s*BİLİMLER\s*TESTİ", re.IGNORECASE), "Sosyal Bilimler"),
    (re.compile(r"TEMEL\s*MATEMATİK\s*TESTİ", re.IGNORECASE), "Temel Matematik"),
    (re.compile(r"FEN\s*BİLİMLERİ\s*TESTİ", re.IGNORECASE), "Fen Bilimleri"),
]


def get_page_lines(page: fitz.Page) -> list[str]:
    """Return page text as a list of lines.

    Uses get_text(sort=True) so that hidden question-number blocks are
    included, then splits two-column lines (e.g. '1. ...    3. ...') into
    separate rows.
    """
    text = page.get_text(sort=True)
    lines = text.splitlines()

    result: list[str] = []
    for line in lines:
        line = line.rstrip()
        if not line:
            continue
        # Two-column pages: split when a second question number appears
        # after a substantial gap of whitespace.
        parts = re.split(r"\s{8,}(?=\d+\.\s+\S)", line)
        for part in parts:
            part = part.strip()
            if part:
                result.append(part)

    return result


def detect_lesson(page_lines: list[str]) -> str | None:
    """Look for a lesson header in the first 10 lines of the page."""
    sample = "\n".join(page_lines[:10])
    for pat, name in LESSON_PATTERNS:
        if pat.search(sample):
            return name
    return None


def is_question_start(line: str) -> tuple[bool, int | None]:
    """Check whether a line starts a new question. Returns (is_start, number)."""
    m = QUESTION_START_RE.match(line)
    if m:
        return True, int(m.group(1))
    return False, None


def looks_like_instruction(line: str) -> bool:
    """True for instruction lines that should NOT start a new question."""
    lower = line.lower()
    return (
        "bu testte" in lower
        or "cevaplarınızı" in lower
        or "cevap kâğıdının" in lower
        or "işaretleyiniz" in lower
    )


def extract_questions_from_pdf(pdf_path: Path) -> list[dict[str, Any]]:
    """Parse a single PDF and return a list of question records."""
    doc = fitz.open(pdf_path)
    source_name = pdf_path.name
    source_stem = pdf_path.stem

    # Accumulate lines with page numbers and detect lessons
    lines_with_page: list[tuple[str, int]] = []
    current_lesson: str | None = None
    page_lessons: list[str | None] = []

    for page_idx in range(len(doc)):
        page_num = page_idx + 1  # 1-based
        if page_idx < SKIP_FIRST_N_PAGES:
            page_lessons.append(None)
            continue

        page = doc[page_idx]
        page_lines = get_page_lines(page)

        # Detect lesson for this page (prefer header codes in first 10 lines)
        detected = detect_lesson(page_lines)
        if detected:
            current_lesson = detected
        page_lessons.append(current_lesson)

        for line in page_lines:
            lines_with_page.append((line, page_num))

    doc.close()

    # Segment questions
    questions: list[dict[str, Any]] = []
    current_q: dict[str, Any] | None = None

    for line, page_num in lines_with_page:
        is_q_start, q_num = is_question_start(line)
        if is_q_start and q_num is not None:
            # Skip instruction lines (do not start a new question)
            if looks_like_instruction(line):
                if current_q is not None:
                    current_q["_lines"].append(line)
                    current_q["_last_page"] = page_num
                continue

            # Flush previous question
            if current_q is not None:
                raw_text = "\n".join(current_q["_lines"]).strip()
                if raw_text:
                    current_q["raw_text"] = raw_text
                    current_q["char_count"] = len(raw_text)
                    current_q["word_count"] = len(raw_text.split())
                    current_q["page_end"] = current_q.get("_last_page", current_q["page_start"])
                    del current_q["_lines"]
                    del current_q["_last_page"]
                    questions.append(current_q)

            # Start new question
            lesson_at_page = (
                page_lessons[page_num - 1]
                if page_num - 1 < len(page_lessons)
                else None
            )
            current_q = {
                "question_id": f"{source_stem}_q{q_num:03d}",
                "source_pdf": source_name,
                "question_number": q_num,
                "page_start": page_num,
                "detected_lesson": lesson_at_page,
                "_lines": [line],
                "_last_page": page_num,
            }
        else:
            if current_q is not None:
                current_q["_lines"].append(line)
                current_q["_last_page"] = page_num

    # Flush last question
    if current_q is not None:
        raw_text = "\n".join(current_q["_lines"]).strip()
        if raw_text:
            current_q["raw_text"] = raw_text
            current_q["char_count"] = len(raw_text)
            current_q["word_count"] = len(raw_text.split())
            current_q["page_end"] = current_q.get("_last_page", current_q["page_start"])
            del current_q["_lines"]
            del current_q["_last_page"]
            questions.append(current_q)

    # Post-filter: drop very short fragments (answer keys, page numbers, etc.)
    filtered: list[dict[str, Any]] = []
    for q in questions:
        if q["word_count"] < 5:
            continue
        filtered.append(q)

    # Deduplicate by text hash
    seen_hashes: set[str] = set()
    unique_questions: list[dict[str, Any]] = []
    for q in filtered:
        text_hash = hashlib.md5(q["raw_text"].encode("utf-8")).hexdigest()[:16]
        if text_hash in seen_hashes:
            continue
        seen_hashes.add(text_hash)
        q["text_hash"] = text_hash
        unique_questions.append(q)

    return unique_questions


def build_audit_df(questions: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for q in questions:
        preview = q["raw_text"].replace("\n", " ")[:300].strip()
        preview = re.sub(r"\s+", " ", preview)
        rows.append(
            {
                "question_id": q["question_id"],
                "source_pdf": q["source_pdf"],
                "question_number": q["question_number"],
                "detected_lesson": q.get("detected_lesson") or "",
                "page_start": q["page_start"],
                "page_end": q["page_end"],
                "word_count": q["word_count"],
                "char_count": q["char_count"],
                "preview": preview,
            }
        )
    return pd.DataFrame(rows)


def print_summary(questions: list[dict[str, Any]]) -> None:
    if not questions:
        print("No questions extracted.")
        return

    total = len(questions)
    wcs = [q["word_count"] for q in questions]
    lesson_counts: dict[str, int] = {}
    for q in questions:
        lesson = q.get("detected_lesson") or "Bilinmiyor"
        lesson_counts[lesson] = lesson_counts.get(lesson, 0) + 1

    print("\n" + "=" * 60)
    print("QUESTION EXTRACTION SUMMARY")
    print("=" * 60)
    print(f"Total questions   : {total}")
    print(f"Min words         : {min(wcs)}")
    print(f"Max words         : {max(wcs)}")
    print(f"Avg words         : {sum(wcs) / len(wcs):.0f}")
    print("-" * 60)
    print("By lesson:")
    for lesson in sorted(lesson_counts):
        print(f"  {lesson}: {lesson_counts[lesson]}")
    print("=" * 60 + "\n")


def main() -> None:
    if not RAW_EXAMS_DIR.exists():
        print(f"Directory not found: {RAW_EXAMS_DIR}")
        return

    pdf_paths = sorted(RAW_EXAMS_DIR.glob("*.pdf"))
    if not pdf_paths:
        print(f"No PDF files found in {RAW_EXAMS_DIR}")
        return

    print(f"Found {len(pdf_paths)} PDF(s). Extracting questions...")

    all_questions: list[dict[str, Any]] = []
    for path in tqdm(pdf_paths, desc="Processing PDFs"):
        try:
            qs = extract_questions_from_pdf(path)
            all_questions.extend(qs)
        except Exception as exc:
            print(f"Error processing {path.name}: {exc}")

    # Persist JSONL
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSONL, "w", encoding="utf-8") as f:
        for q in all_questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

    # Persist audit Excel
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    audit_df = build_audit_df(all_questions)
    audit_df.to_excel(OUTPUT_AUDIT, index=False)

    print_summary(all_questions)
    print(f"Saved {len(all_questions)} questions to {OUTPUT_JSONL}")
    print(f"Saved audit to {OUTPUT_AUDIT}")


if __name__ == "__main__":
    main()
