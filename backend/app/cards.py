import random
from dataclasses import dataclass

RANKS = "23456789TJQKA"
SUITS = "hdcs"
STAGES = {"flop": 3, "turn": 4, "river": 5}
HAND_TYPES = ["pair", "two_pair", "set", "straight", "flush",
              "full_house", "quads", "straight_flush", "royal_flush"]


def full_deck() -> list[str]:
    return [r + s for r in RANKS for s in SUITS]


def rank_value(card: str) -> int:
    return RANKS.index(card[0]) + 2


def suit(card: str) -> str:
    return card[1]


@dataclass
class Deal:
    stage: str
    hole_cards: list[str]
    community_cards: list[str]


def generate_deal(stage: str = "random", rng=None) -> Deal:
    rng = rng or random
    if stage == "random":
        stage = rng.choice(sorted(STAGES))
    if stage not in STAGES:
        raise ValueError(f"unknown stage: {stage}")
    deck = full_deck()
    rng.shuffle(deck)
    n = STAGES[stage]
    return Deal(stage=stage, hole_cards=deck[:2], community_cards=deck[2:2 + n])
