"""Compare every cleaned Arabic article with the official web page, word for word.

The page's text is not stored here (law text is not published). official_ar_1541.txt
holds one fingerprint per article, taken in a browser on 2026-12-25 from
https://uaelegislation.gov.ae/ar/legislations/1541: FNV-1a (last 24 bits) of the
article's Arabic words joined by spaces, without diacritics, digits or punctuation.

Usage: python -m eval.official_check
"""
import re
from pathlib import Path

TEXT = Path("data/processed/1541_ar.txt")
OFFICIAL = Path("eval/official_ar_1541.txt")

# Reviewed by hand on 2026-12-25
EXPLAINED = {
    **dict.fromkeys((8, 54, 60), "page adds a 'previous texts' button"),
    **dict.fromkeys((57, 58, 64, 65), "section title falls before/after the article"),
    35: "page repeats the title",
    74: "PDF adds the signature block",
    30: "wording differs: استنفادها (PDF) / استنفاذها (page)",
    51: "wording differs: page has an extra 'عن عمل'",
    71: "wording differs: 'بشأن بما' (PDF) / 'بشأن ما' (page)",
    1: "wrapped terms in the definitions table, corrected later in src/parse.py",
}


def fingerprint(words: list[str]) -> str:
    v = 2166136261
    for c in " ".join(words):
        v = ((v ^ ord(c)) * 16777619) & 0xFFFFFFFF
    return f"{v & 0xFFFFFF:06x}"


if __name__ == "__main__":
    text = TEXT.read_text(encoding="utf-8")
    official = OFFICIAL.read_text().split()
    heads = list(re.finditer(r"(?m)^المادة \((\d+)\)$", text))
    assert [int(h[1]) for h in heads] == list(range(1, len(official) + 1)), "missing articles"
    different = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else None
        if fingerprint(re.findall(r"[\u0621-\u064A]+", text[h.end():end])) != official[i]:
            different.append(i + 1)
    print(f"identical: {len(official) - len(different)} of {len(official)}")
    for n in different:
        print(f"  article {n}: {EXPLAINED.get(n, 'NOT EXPLAINED')}")
