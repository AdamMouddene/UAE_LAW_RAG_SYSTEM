"""Score search on the gold questions.

Usage: python -m eval.retrieval          tuning questions (dev), lists the misses
       python -m eval.retrieval --test   final numbers, never used for tuning
"""
import argparse
import json
import sys
from pathlib import Path

from src.metrics import ci95, hit, recall, rr
from src.search import dense, unique_articles

GOLD = Path("eval/gold.jsonl")
K = 5
DEPTH = 50  # chunks fetched per question


def load_gold(split: str) -> list[dict]:
    rows = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if r["split"] == split and r["gold"]]  # unanswerable: Step 10


def score(questions: list[dict]) -> None:
    for q in questions:
        q["hit"] = hit(q["ranked"], q["gold"], K)
        q["recall"] = recall(q["ranked"], q["gold"], K)
        q["rr"] = rr(q["ranked"], q["gold"])


def report(questions: list[dict]) -> None:
    groups = [("all", questions)]
    for field in ("lang", "type"):
        for value in dict.fromkeys(q[field] for q in questions):
            groups.append((value, [q for q in questions if q[field] == value]))
    print(f"{'':10} {'n':>3} {f'Hit@{K}':>20} {f'Recall@{K}':>20} {'MRR':>20}")
    for name, rows in groups:
        cells = []
        for metric in ("hit", "recall", "rr"):
            values = [r[metric] for r in rows]
            low, high = ci95(values)
            cells.append(f"{sum(values) / len(values):.3f} [{low:.2f}, {high:.2f}]")
        print(f"{name:10} {len(rows):3}", *(f"{c:>20}" for c in cells))


if __name__ == "__main__":
    from src.embed import embed
    from src.index import open_db

    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    split = "test" if parser.parse_args().test else "dev"
    questions = load_gold(split)
    client = open_db()
    for q, v in zip(questions, embed([q["question"] for q in questions])):
        q["ranked"] = [c["key"] for c in unique_articles(dense(client, v, DEPTH))]
    client.close()
    score(questions)
    print(f"dense search, {split} questions")
    report(questions)
    if split == "dev":
        for q in questions:
            if q["recall"] < 1:
                print(f"{q['id']} {q['question']}\n     correct {q['gold']}, found {q['ranked'][:K]}")
