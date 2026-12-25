"""Fixed-size chunks against clause-based chunks: how often is a sentence cut?

Usage: python -m eval.chunk_comparison [article]    (prints one article's cuts)
"""
import json
import re
import sys
from pathlib import Path

SIZE = 500
EXCEPTION = re.compile(r"\b(?:unless|except|provided that)\b|ما لم|باستثناء|على ألا|بشرط")


def rows(name: str) -> list[dict]:
    lines = Path(f"data/processed/{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def separated(paragraph: str, start: int, cuts: list[int]) -> bool:
    """Does a cut fall between the start of a clause and its exception?"""
    return any(start < cut <= start + m.start()
               for m in EXCEPTION.finditer(paragraph) for cut in cuts)


if __name__ == "__main__":
    articles, chunks = rows("articles"), rows("chunks")
    for lang in ("en", "ar"):
        pieces = cut_inside = 0
        rules: set[int] = set()
        for a in (a for a in articles if a["lang"] == lang):
            text = a["text"]
            cuts = list(range(SIZE, len(text), SIZE))
            pieces += len(cuts) + 1
            cut_inside += sum(text[c - 1] != "\n" and text[c] != "\n" for c in cuts)
            start = 0
            for p in text.split("\n"):
                if separated(p, start, cuts):
                    rules.add(a["article"])
                start += len(p) + 1
        print(f"{lang} fixed {SIZE}: {pieces} chunks, {cut_inside} cuts inside a clause, "
              f"rule split from its exception in articles {sorted(rules)}")
        ours = [c for c in chunks if c["lang"] == lang]
        whole = {(a["key"]): a["text"] for a in articles if a["lang"] == lang}
        for key, text in whole.items():
            assert "\n".join(c["text"] for c in ours if c["key"] == key) == text
        print(f"{lang} by clause: {len(ours)} chunks, 0 cuts inside a clause (checked)")
    if len(sys.argv) > 1:
        a = next(a for a in articles if a["lang"] == "en" and a["article"] == int(sys.argv[1]))
        print(*(a["text"][i:i + SIZE] for i in range(0, len(a["text"]), SIZE)), sep="\n---CUT---\n")
