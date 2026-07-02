from collections import Counter
from itertools import combinations

from .cards import HAND_TYPES, full_deck
from .evaluator import present_hand_types

THRESHOLD = 0.02


def combo_probabilities(hole_cards: list[str],
                        community_cards: list[str]) -> dict[str, float]:
    known = set(hole_cards) | set(community_cards)
    remaining = [c for c in full_deck() if c not in known]
    need = 5 - len(community_cards)
    completions = list(combinations(remaining, need)) if need else [()]
    counts: Counter = Counter()
    base = list(hole_cards) + list(community_cards)
    for extra in completions:
        for t in present_hand_types(base + list(extra)):
            counts[t] += 1
    total = len(completions)
    return {t: counts[t] / total for t in HAND_TYPES}


def expected_checklist(probs: dict[str, float]) -> set[str]:
    return {t for t, p in probs.items() if p >= THRESHOLD}
