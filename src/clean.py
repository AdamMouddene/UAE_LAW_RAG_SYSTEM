"""PDF -> clean text, one .txt per PDF in data/processed/.

Arabic is rebuilt from character positions instead of using the PDF's text order:
1. Letters drawn as one shape (lam-alef, lam-meem) share one x position and are
   stored reversed, so each such group is flipped: املادة -> المادة.
2. Characters are sorted right to left on each line; numbers read left to right.
3. Stored spaces are ignored (some are missing, some are extra). A space is added
   where the physical gap is wide: mostly under 0.3 pt inside words, 2+ between them.
4. Justified lines stretch words with flat strokes stored as alef (صااااحب). A real
   alef is 7+ pt tall and a stroke about 1 pt, so height tells them apart.

Usage: python -m src.clean
"""
import ctypes
import re
from collections import Counter
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

RAW, OUT = Path("data/raw"), Path("data/processed")
MARKS = re.compile(r"[\u064B-\u0652\u0670]")  # diacritics
STRETCH = "\u0640"  # tatweel: keeps its width while finding gaps, then removed
MIN_ALEF_HEIGHT = 3  # points
LONE_YEH = re.compile(r" (يء|[يىئ])(?!\w)")  # never a word: "مض ي" -> "مضي"
NUMBER = re.compile(r"\d[\d.,/]*\d")
MIRROR = str.maketrans("()[]", ")(][")
LINE_GAP = 4  # points; characters closer than this vertically are on one line
WORD_GAP = 0.68  # points; a wider horizontal gap is a space
OVERHANG_GAP = 0.3  # same, after shapes whose tail reaches under the next word
OVERHANG = "رز()"
WAW_ALEF_GAP = 1.7  # same, for the loose pair in "ضوابط" (but not after "أو", "or")

Char = tuple[str, float, float, float]  # character, left x, y, right x


def page_chars(page: pdfium.PdfPage) -> list[Char]:
    text = page.get_textpage()
    x, y = ctypes.c_double(), ctypes.c_double()
    out = []
    for i in range(text.count_chars()):
        if pdfium_c.FPDFText_IsGenerated(text, i) == 1:
            continue  # line breaks and spaces the tool guessed
        pdfium_c.FPDFText_GetCharOrigin(text, i, x, y)
        ch = chr(pdfium_c.FPDFText_GetUnicode(text, i))
        right = text.get_charbox(i, loose=True)[2]
        _, bottom, _, top = text.get_charbox(i)
        if ch == "ا" and top - bottom < MIN_ALEF_HEIGHT:
            ch = STRETCH
        out.append((ch, x.value, y.value, right))
    return out


def group_lines(chars: list[Char]) -> list[list[Char]]:
    """Split characters into visual lines, top to bottom.

    sorted() is stable, so letters of one shape (same y) keep their stored order.
    """
    lines: list[list[Char]] = []
    for c in sorted(chars, key=lambda c: -c[2]):
        if lines and abs(lines[-1][0][2] - c[2]) < LINE_GAP:
            lines[-1].append(c)
        else:
            lines.append([c])
    return lines


def gap_limit(before: str, after: str) -> float:
    if before[-1] in OVERHANG:
        return OVERHANG_GAP
    if before[-1] == "و" and after[0] == "ا" and not before.endswith("أو"):
        return WAW_ALEF_GAP
    return WORD_GAP


def rebuild_line(chars: list[Char]) -> str:
    """Characters of one visual line, in stored order -> readable Arabic."""
    shapes: dict[float, tuple[str, float]] = {}
    for ch, left, _, right in chars:
        if ch.isspace():
            continue
        stored = shapes.get(round(left, 1), ("", right))[0]
        shapes[round(left, 1)] = (ch + stored, right)  # same x = one shape: flip it
    text, previous_left = "", None
    for left, (letters, right) in sorted(shapes.items(), reverse=True):
        if previous_left is not None and letters != STRETCH:
            if previous_left - right > gap_limit(text, letters):
                text += " "
        text += letters
        previous_left = left
    text = LONE_YEH.sub(r"\1", text.replace(STRETCH, ""))
    return NUMBER.sub(lambda m: m.group()[::-1], text.translate(MIRROR))


def extract_ar(pdf: pdfium.PdfDocument) -> list[list[str]]:
    pages = []
    for page in pdf:
        chars = [c for c in page_chars(page) if not MARKS.match(c[0])]
        pages.append([t for line in group_lines(chars) if (t := rebuild_line(line))])
    return pages


def extract_en(pdf: pdfium.PdfDocument) -> list[list[str]]:
    pages = []
    for page in pdf:
        text = page.get_textpage().get_text_range()
        text = text.replace("\ufffe", "")  # hyphen that split a word across lines
        pages.append([s for line in text.splitlines() if (s := line.strip())])
    return pages


def drop_running_lines(pages: list[list[str]]) -> str:
    """Remove lines repeated on most pages (law title) and bare page numbers."""
    def key(line: str) -> str:
        return re.sub(r"^\d+\s+|\s+\d+$", "", line)

    seen = Counter(k for page in pages for k in {key(line) for line in page})
    limit = max(2, len(pages) / 2)
    return "\n".join(line for page in pages for line in page
                     if seen[key(line)] <= limit and not re.fullmatch(r"\d+", line))


def clean(path: Path) -> str:
    pdf = pdfium.PdfDocument(path)
    return drop_running_lines(extract_ar(pdf) if path.stem.endswith("_ar") else extract_en(pdf))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for path in sorted(RAW.glob("*.pdf")):
        text = clean(path)
        (OUT / f"{path.stem}.txt").write_text(text, encoding="utf-8")
        print(f"{path.stem}: {len(text)} characters")
