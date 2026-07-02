from app.cards import HAND_TYPES
from app.probability import THRESHOLD, combo_probabilities, expected_checklist


def test_flush_draw_on_flop():
    probs = combo_probabilities(["Ah", "Kh"], ["7h", "2h", "Qs"])
    assert set(probs) == set(HAND_TYPES)
    assert abs(probs["flush"] - 378 / 1081) < 1e-9
    # стрит только раннер-раннер JT: 16/1081 — ниже порога
    assert abs(probs["straight"] - 16 / 1081) < 1e-9
    assert probs["quads"] == 0.0


def test_gutshot_on_flop():
    probs = combo_probabilities(["9h", "8d"], ["6c", "5s", "Kd"])
    assert abs(probs["straight"] - 178 / 1081) < 1e-9


def test_river_is_deterministic():
    probs = combo_probabilities(["As", "Ad"], ["Ac", "Kd", "Kc", "2h", "7s"])
    assert probs["pair"] == 1.0
    assert probs["two_pair"] == 1.0
    assert probs["set"] == 1.0
    assert probs["full_house"] == 1.0
    assert probs["flush"] == 0.0
    assert probs["straight"] == 0.0
    assert probs["quads"] == 0.0


def test_turn_has_46_outcomes():
    # каре на тёрне при сете: ровно 1 аут из 46
    probs = combo_probabilities(["As", "Ad"], ["Ac", "Kd", "7s", "2h"])
    assert abs(probs["quads"] - 1 / 46) < 1e-9


def test_expected_checklist_threshold():
    probs = combo_probabilities(["Ah", "Kh"], ["7h", "2h", "Qs"])
    checklist = expected_checklist(probs)
    assert "flush" in checklist
    assert "pair" in checklist
    assert "straight" not in checklist  # 16/1081 ≈ 1.5% < 2%
    assert "quads" not in checklist
    assert THRESHOLD == 0.02
