"""Clean text -> articles.jsonl (what users see) and chunks.jsonl (what is searched).

An article is the unit shown and evaluated. Long articles are also cut into smaller
chunks for search, always between clauses, never inside one.

Usage: python -m src.parse
"""
import csv
import json
import re
from pathlib import Path

PROCESSED = Path("data/processed")
SOURCES = Path("data/sources.csv")
ARTICLE_COUNT = {"1541": 74}
MAX_TITLE = 70  # characters; a longer first line is body text
MAX_CHUNK = 1200  # characters

# A heading is alone on its line: "Article (8)", "Article (2 )", "المادة (8)"
HEAD = {
    "en": re.compile(r"^Article\s*\(\s*(\d+)\s*\)$", re.M),
    "ar": re.compile(r"^المادة\s*\(\s*(\d+)\s*\)$", re.M),
}
CLAUSE = re.compile(r"\d{1,2}\s*\.(?!\d)")
ITEM = re.compile(r"(?:\d{1,2}|[a-z]|[أ-ي])\s*\.(?!\d)")  # clause or lettered point
SIGNATURE = re.compile(r"^(?:President of the United Arab Emirates|رئيس دولة الإمارات)")

# Errors in the source PDFs. Each must match exactly once, so a new PDF version
# that no longer has the error stops the script instead of passing silently.
CORRECTIONS = {
    ("1541", "en"): [
        ("Medical : ", "Medical Authority : "), ("\nAuthority health", "\nhealth"),
        # Article 29: clause 5 is numbered 1 (the Arabic text has 5)
        ("in advance.\n1. The Worker may, upon", "in advance.\n5. The Worker may, upon"),
    ],
    ("1541", "ar"): [
        ("منازعات العمل : كل خلاف بين صاحب عمل والعامل", "منازعات العمل الفردية : كل خلاف بين صاحب عمل والعامل"),
        ("\nالفردية ولائحته", "\nولائحته"),
        ("منازعات العمل : كل خلاف بين صاحب عمل وعماله", "منازعات العمل الجماعية : كل خلاف بين صاحب عمل وعماله"),
        ("\nالجماعية العمال", "\nالعمال"),
    ],
}


def correct(text: str, law_id: str, lang: str) -> str:
    for old, new in CORRECTIONS.get((law_id, lang), []):
        assert text.count(old) == 1, f"correction no longer applies: {old!r}"
        text = text.replace(old, new)
    return text


def is_heading_case(line: str) -> bool:
    """English titles capitalize every long word; sentences do not."""
    words = re.findall(r"[A-Za-z]{5,}", line)
    return bool(words) and all(w[0].isupper() for w in words)


def split_title(lines: list[str]) -> tuple[str, list[str]]:
    """First line is the title, unless it is numbered ("1. ...") or too long.

    A long English title may wrap onto a second line.
    """
    if len(lines) < 2 or CLAUSE.match(lines[0]):
        return "", lines
    if len(lines[0]) > MAX_TITLE:
        if not is_heading_case(lines[0]):
            return "", lines
        if len(lines) > 2 and is_heading_case(lines[1]):
            return f"{lines[0]} {lines[1]}", lines[2:]
    return lines[0], lines[1:]


def join_lines(lines: list[str]) -> list[str]:
    """Undo the PDF's line breaks: one paragraph per clause, lettered point or intro."""
    out: list[str] = []
    for line in lines:
        if out and not ITEM.match(line):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def join_definitions(lines: list[str]) -> list[str]:
    """Definitions table: one paragraph per term, "Term: meaning"."""
    out: list[str] = []
    for i, line in enumerate(lines):
        if line == ":":
            continue
        if line.startswith(": "):  # the term is on the short lines above
            term: list[str] = []
            while len(out) > 1 and len(out[-1]) < 25 and not out[-1].endswith("."):
                term.insert(0, out.pop())
            out.append(f"{' '.join(term).rstrip(':')} : {line[2:]}")
        else:
            out.append(line)
    merged: list[str] = []
    for line in out:
        if m := re.match(r"([^:.]{2,40}?)\s*:? : (.+)", line):
            merged.append(f"{m[1]}: {m[2]}")
        elif merged:
            merged[-1] += " " + line
        else:
            merged.append(line)
    return merged


def parse_articles(text: str, law_id: str, lang: str) -> list[dict]:
    heads = list(HEAD[lang].finditer(text))
    out: list[dict] = []
    next_title = ""
    for i, head in enumerate(heads):
        last = i + 1 == len(heads)
        body = text[head.end():None if last else heads[i + 1].start()]
        lines = [s for line in body.splitlines() if (s := line.strip())]
        if last:  # drop "<name> / President of the ... / dates"
            cut = next((j for j, line in enumerate(lines) if SIGNATURE.match(line)), None)
            lines = lines[:cut - 1] if cut else lines
        title, lines = split_title(lines)
        title, next_title = title or next_title, ""
        # A section title printed above the next heading ends up last here
        if not last and len(lines) > 1 and lines[-2].endswith(".") \
                and len(lines[-1]) <= 30 and not lines[-1].endswith("."):
            next_title = lines.pop()
        table = sum(" : " in line or line.startswith(": ") for line in lines) >= 5
        n = int(head[1])
        out.append({"key": f"{law_id}:{n}", "law_id": law_id, "article": n, "lang": lang,
                    "title": title,
                    "text": "\n".join((join_definitions if table else join_lines)(lines))})
    return out


def chunk(article: dict, law_title: str, max_chars: int = MAX_CHUNK) -> list[dict]:
    """Group whole clauses up to max_chars. A clause is never cut."""
    paragraphs = article["text"].split("\n")
    numbered = any(CLAUSE.match(p) for p in paragraphs)
    clauses: list[str] = []
    for p in paragraphs:  # lettered points stay with their clause
        if clauses and numbered and not CLAUSE.match(p) and CLAUSE.match(clauses[-1]):
            clauses[-1] += "\n" + p
        else:
            clauses.append(p)
    parts: list[str] = []
    for c in clauses:
        if parts and len(parts[-1]) + len(c) < max_chars:
            parts[-1] += "\n" + c
        else:
            parts.append(c)
    # "A fine shall be imposed on any person who:" must follow every part of its list
    intro = clauses[0] if len(clauses) > 1 and clauses[0].endswith(":") else ""
    label = {"en": "Article", "ar": "المادة"}[article["lang"]]
    header = f"{law_title} | {label} ({article['article']}) {article['title']}".strip()
    return [{**article, "chunk_id": f"{article['key']}:{article['lang']}:{i}", "text": p,
             "embed_text": "\n".join(filter(None, [header, intro if i else "", p]))}
            for i, p in enumerate(parts)]


def clause_numbers(article: dict) -> list[int]:
    return [int(m[1]) for m in re.finditer(r"(?m)^(\d{1,2})\s*\.(?!\d)", article["text"])]


def check(articles: list[dict], expected: int) -> None:
    got = [a["article"] for a in articles]
    assert got == list(range(1, expected + 1)), f"wrong article numbers: {got}"
    empty = [a["article"] for a in articles if not a["text"]]
    assert not empty, f"articles without text: {empty}"


def write_jsonl(name: str, rows: list[dict]) -> None:
    lines = (json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    (PROCESSED / name).write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    articles, chunks = [], []
    for law in csv.DictReader(SOURCES.open(encoding="utf-8")):
        law_id, by_lang = law["law_id"], {}
        for lang in ("en", "ar"):
            text = (PROCESSED / f"{law_id}_{lang}.txt").read_text(encoding="utf-8")
            by_lang[lang] = parse_articles(correct(text, law_id, lang), law_id, lang)
            check(by_lang[lang], ARTICLE_COUNT[law_id])
            title = law["title_ar" if lang == "ar" else "title"]
            new = [c for a in by_lang[lang] for c in chunk(a, title)]
            articles += by_lang[lang]
            chunks += new
            print(f"{law_id} {lang}: {len(by_lang[lang])} articles, {len(new)} chunks, longest "
                  f"{max(len(c['text']) for c in new)}, without title: "
                  f"{[a['article'] for a in by_lang[lang] if not a['title']]}")
        differ = [en["article"] for en, ar in zip(by_lang["en"], by_lang["ar"])
                  if clause_numbers(en) != clause_numbers(ar)]
        assert not differ, f"clause numbers differ between languages in articles {differ}"
        print(f"{law_id}: clause numbers match between Arabic and English")
    write_jsonl("articles.jsonl", articles)
    write_jsonl("chunks.jsonl", chunks)
