import json
from collections import Counter
from pathlib import Path

import pytest

from src.metrics import ci95, hit, recall, rr


def test_hit_needs_only_one_correct_article():
    assert hit(["a", "b", "c"], ["c", "z"], 3) == 1
    assert hit(["a", "b", "c"], ["c", "z"], 2) == 0


def test_recall_counts_all_correct_articles():
    assert recall(["a", "b", "c"], ["c", "z"], 3) == 0.5


def test_mrr_example():
    ranks = [["x"], ["a", "x"], ["a", "b", "c", "x"]]  # ranks 1, 2 and 4
    assert sum(rr(r, ["x"]) for r in ranks) / 3 == pytest.approx(0.583, abs=0.001)
    assert rr(["a"], ["x"]) == 0


def test_confidence_interval_contains_the_mean():
    low, high = ci95([1.0] * 40 + [0.0] * 10)
    assert low < 0.8 < high
    assert ci95([1.0] * 10) == (1.0, 1.0)


def test_gold_set_is_complete():
    rows = [json.loads(x) for x in Path("eval/gold.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len({r["id"] for r in rows}) == len({r["question"] for r in rows}) == 100
    assert Counter(r["split"] for r in rows) == {"dev": 30, "test": 70}
    assert Counter(r["type"] for r in rows) == {
        "direct": 50, "everyday": 15, "multi": 15, "unanswerable": 20}
    for r in rows:
        assert bool(r["gold"]) == (r["type"] != "unanswerable")
        assert all(1 <= int(g.removeprefix("1541:")) <= 74 for g in r["gold"])
        assert r["type"] != "multi" or len(r["gold"]) > 1
