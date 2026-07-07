from collections import Counter

from .cards import rank_value, suit


def _has_straight(ranks: set[int]) -> bool:
    if 14 in ranks:
        ranks = ranks | {1}  # туз как единица для «колеса» A-2-3-4-5
    return any(all(low + i in ranks for i in range(5)) for low in range(1, 11))


def present_hand_types(cards: list[str]) -> set[str]:
    rank_counts = Counter(rank_value(c) for c in cards)
    suit_counts = Counter(suit(c) for c in cards)
    types: set[str] = set()

    paired = [r for r, n in rank_counts.items() if n >= 2]
    tripled = [r for r, n in rank_counts.items() if n >= 3]

    if paired:
        types.add("pair")
    if len(paired) >= 2:
        types.add("two_pair")
    if tripled:
        types.add("set")
    if any(n >= 4 for n in rank_counts.values()):
        types.add("quads")
    if tripled and len(paired) >= 2:
        types.add("full_house")
    if _has_straight(set(rank_counts)):
        types.add("straight")
    for s, n in suit_counts.items():
        if n < 5:
            continue
        types.add("flush")
        suited_ranks = {rank_value(c) for c in cards if suit(c) == s}
        if _has_straight(suited_ranks):
            types.add("straight_flush")
        if suited_ranks >= {10, 11, 12, 13, 14}:
            types.add("royal_flush")
    return types
