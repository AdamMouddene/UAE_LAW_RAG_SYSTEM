"""Scores for one question. ranked: article keys, best first. gold: the correct ones."""
import random


def hit(ranked: list[str], gold: list[str], k: int) -> float:
    """1 if at least one correct article is in the top k."""
    return float(any(r in gold for r in ranked[:k]))


def recall(ranked: list[str], gold: list[str], k: int) -> float:
    """Share of all correct articles found in the top k."""
    return len(set(ranked[:k]) & set(gold)) / len(gold)


def rr(ranked: list[str], gold: list[str]) -> float:
    """1 / rank of the first correct article. The mean over questions is MRR."""
    return next((1 / i for i, r in enumerate(ranked, 1) if r in gold), 0.0)


def ci95(scores: list[float], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Bootstrap: resample questions with replacement, take the middle 95% of means."""
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(scores, k=len(scores))) / len(scores) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]
