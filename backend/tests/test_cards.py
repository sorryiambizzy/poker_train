import random

import pytest

from app.cards import (HAND_TYPES, STAGES, Deal, full_deck, generate_deal,
                       rank_value, suit)


def test_full_deck_is_52_unique():
    deck = full_deck()
    assert len(deck) == 52
    assert len(set(deck)) == 52
    assert "Ah" in deck and "2c" in deck and "Td" in deck


def test_rank_and_suit():
    assert rank_value("Ah") == 14
    assert rank_value("2c") == 2
    assert rank_value("Td") == 10
    assert suit("Ah") == "h"


def test_hand_types_order():
    assert HAND_TYPES == ["pair", "two_pair", "set", "straight", "flush",
                          "full_house", "quads", "straight_flush", "royal_flush"]


@pytest.mark.parametrize("stage,n", [("flop", 3), ("turn", 4), ("river", 5)])
def test_generate_deal_sizes(stage, n):
    deal = generate_deal(stage, rng=random.Random(1))
    assert deal.stage == stage
    assert len(deal.hole_cards) == 2
    assert len(deal.community_cards) == n
    all_cards = deal.hole_cards + deal.community_cards
    assert len(set(all_cards)) == len(all_cards)
    assert set(all_cards) <= set(full_deck())


def test_generate_deal_random_stage():
    deal = generate_deal("random", rng=random.Random(2))
    assert deal.stage in STAGES


def test_generate_deal_bad_stage():
    with pytest.raises(ValueError):
        generate_deal("preflop")
