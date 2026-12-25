from src.parse import chunk, join_definitions, parse_articles, split_title

EN = """Law on Examples
Preamble that belongs to no article.
Article (1)
Definitions
Worker: a person who works.
Article (2 )
Leave
1. Thirty days a year.
2. See
Article (1) of this law.
Article (3)
1. A fine of 100 AED.
"""

AR = """المادة (1)
التعريفات
العامل: كل شخص يعمل.
المادة (2)
1. ثلاثون يوما.
"""


def test_title_is_the_first_line():
    assert split_title(["Leave", "1. Thirty days."]) == ("Leave", ["1. Thirty days."])


def test_numbered_first_line_is_not_a_title():
    assert split_title(["1. A fine.", "2. Jail."]) == ("", ["1. A fine.", "2. Jail."])


def test_long_first_line_is_not_a_title():
    lines = ["A fine shall be imposed on any person who " + "x" * 60, "does this."]
    assert split_title(lines) == ("", lines)


def test_only_line_is_not_a_title():
    assert split_title(["Short text."]) == ("", ["Short text."])


def test_finds_every_article_in_order():
    assert [a["article"] for a in parse_articles(EN, "7", "en")] == [1, 2, 3]


def test_record_has_every_field():
    assert parse_articles(EN, "7", "en")[0] == {
        "key": "7:1", "law_id": "7", "article": 1, "lang": "en",
        "title": "Definitions", "text": "Worker: a person who works."}


def test_mention_of_an_article_does_not_start_a_new_one():
    text = parse_articles(EN, "7", "en")[1]["text"]
    assert text == "1. Thirty days a year.\n2. See Article (1) of this law."


def test_arabic_and_english_share_keys():
    ar = parse_articles(AR, "7", "ar")
    assert [(a["key"], a["title"]) for a in ar] == [("7:1", "التعريفات"), ("7:2", "")]


def test_section_title_before_a_heading_goes_to_the_next_article():
    text = "Article (1)\nInspection\nStaff may enter.\nPenalties\nArticle (2)\nOther laws still apply."
    first, second = parse_articles(text, "7", "en")
    assert first["text"] == "Staff may enter."
    assert second["title"] == "Penalties"


def test_definitions_become_one_paragraph_per_term():
    lines = ["These words mean:", "Wage : Money", "for work.", "Warning", "Period:", ": Notice."]
    assert join_definitions(lines) == [
        "These words mean:", "Wage: Money for work.", "Warning Period: Notice."]


def article(text):
    return {"key": "7:1", "law_id": "7", "article": 1, "lang": "en", "title": "Fines", "text": text}


def test_chunks_cut_between_clauses_and_repeat_the_intro():
    text = "A fine applies to anyone who:\n1. " + "a" * 40 + "\na. detail\n2. " + "b" * 40
    first, second = chunk(article(text), "Law", max_chars=90)
    assert first["text"].endswith("a. detail")
    assert second["text"] == "2. " + "b" * 40
    assert second["embed_text"].startswith("Law | Article (1) Fines\nA fine applies to anyone who:")


def test_chunks_lose_no_text():
    text = "Intro:\n" + "\n".join(f"{i}. " + "word " * 30 for i in range(1, 9)).strip()
    assert "\n".join(c["text"] for c in chunk(article(text), "Law", 300)) == text
