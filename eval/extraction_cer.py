"""Character error rate (CER) of Arabic extraction methods.

CER = edits needed to turn the extracted text into the reference / reference length.
Reference: data/raw/reference/ar_<article>.txt, copied from the official web page
(gitignored: it is law text). Diacritics are ignored in both.

Usage: python -m eval.extraction_cer [--ocr]     (--ocr needs easyocr)
"""
import re
import sys
from pathlib import Path

import pypdfium2 as pdfium

from src.clean import MARKS, STRETCH, clean, drop_running_lines

PDF = Path("data/raw/1541_ar.pdf")
REFERENCE = Path("data/raw/reference")
OCR_PAGES = {8: [7], 54: [28, 29]}  # article -> 1-based pages to read
HEADING = re.compile(r"(?m)^\s*(?:المادة|املادة)\s*[()]?\s*(\d+)\s*[()]?\s*$")


def cer(got: str, want: str) -> float:
    row = list(range(len(want) + 1))
    for i, a in enumerate(got, 1):
        new = [i]
        for j, b in enumerate(want, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (a != b)))
        row = new
    return row[-1] / len(want)


def norm(t: str) -> str:
    """Forgive differences that are not extraction errors."""
    t = MARKS.sub("", t).replace(STRETCH, "")
    t = re.sub(r"[()]", "", t)
    t = re.sub(r"(?m)^\s*\.?(\d+)\s*\.?\s*", r"\1 ", t)  # "1." and ".1"
    return re.sub(r"\s+", " ", t).strip()


def article(text: str, n: int) -> str | None:
    heads = list(HEADING.finditer(text))
    for i, h in enumerate(heads):
        if int(h[1]) == n:
            return text[h.end():heads[i + 1].start() if i + 1 < len(heads) else None]
    return None


def raw_text() -> str:
    pages = [p.get_textpage().get_text_range().splitlines() for p in pdfium.PdfDocument(PDF)]
    return drop_running_lines(pages)


def regex_fix(text: str) -> str:
    """First idea: repair swapped letters with a pattern."""
    return re.sub(r"\b([وفبك]?)امل(?=\w{2,})", r"\1الم", MARKS.sub("", text))


def ocr_text(pages: list[int]) -> str:
    import easyocr
    import numpy as np

    reader = easyocr.Reader(["ar"], verbose=False)
    pdf, out = pdfium.PdfDocument(PDF), []
    for n in pages:
        image = pdf[n - 1].render(scale=3).to_pil()
        image = image.crop((0, 0, image.width, int(image.height * 0.92)))  # footer
        boxes = [(min(p[1] for p in b), max(p[1] for p in b), max(p[0] for p in b), t)
                 for b, t, _ in reader.readtext(np.array(image))]
        lines: list[list] = []
        for b in sorted(boxes, key=lambda b: (b[0] + b[1]) / 2):
            mid = (b[0] + b[1]) / 2
            if lines and lines[-1][-1][0] < mid < lines[-1][-1][1]:
                lines[-1].append(b)
            else:
                lines.append([b])
        out += [" ".join(b[3] for b in sorted(line, key=lambda b: -b[2])) for line in lines]
    return "\n".join(out)


if __name__ == "__main__":
    raw = raw_text()
    methods = {"PDF text as stored": raw, "+ regex fix": regex_fix(raw),
               "rebuilt from positions": clean(PDF)}
    for name, get in [*((k, lambda n, t=t: t) for k, t in methods.items()),
                      *([("OCR (easyocr)", lambda n: ocr_text(OCR_PAGES[n]))]
                        if "--ocr" in sys.argv else [])]:
        for n in OCR_PAGES:
            want = norm((REFERENCE / f"ar_{n}.txt").read_text(encoding="utf-8"))
            got = article(get(n), n)
            result = f"{cer(norm(got), want):.1%}" if got else "heading not found"
            print(f"{name:24} article {n:<3} CER {result}")
