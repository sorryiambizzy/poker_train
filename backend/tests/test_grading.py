from app.cards import HAND_TYPES
from app.grading import TYPE_NAMES_RU, grade


def test_grade_on_river():
    # на ривере: pair, two_pair, set, full_house — есть; остального нет
    result = grade(["pair", "flush"],
                   ["As", "Ad"], ["Ac", "Kd", "Kc", "2h", "7s"])
    assert result["correct"] == ["pair"]
    assert result["missed"] == ["two_pair", "set", "full_house"]
    assert result["wrong"] == ["flush"]
    assert set(result["explanations"]) == set(HAND_TYPES)
    assert result["explanations"]["flush"]["possible"] is False
    assert result["explanations"]["flush"]["probability"] == 0.0
    assert result["explanations"]["pair"]["possible"] is True
    assert "уже" in result["explanations"]["pair"]["reason"].lower()


def test_grade_below_threshold_is_wrong():
    # стрит на флопе Ah Kh / 7h 2h Qs = 1.5% — выбор считается ошибкой
    result = grade(["straight"], ["Ah", "Kh"], ["7h", "2h", "Qs"])
    assert "straight" in result["wrong"]
    expl = result["explanations"]["straight"]
    assert expl["possible"] is False
    assert 0 < expl["probability"] < 0.02


def test_grade_ignores_unknown_types():
    result = grade(["nonsense", "pair"],
                   ["As", "Ad"], ["Ac", "Kd", "Kc", "2h", "7s"])
    assert "nonsense" not in result["wrong"]
    assert result["correct"] == ["pair"]


def test_type_names_cover_all():
    assert set(TYPE_NAMES_RU) == set(HAND_TYPES)


def test_true_order_always_present():
    result = grade(["pair"], ["Ah", "Kh"], ["7h", "2h", "Qs"])
    types = [o["type"] for o in result["true_order"]]
    assert types == ["pair", "flush", "two_pair"]
    assert result["order_pairs"] == {"correct": 0, "total": 0}
    assert result["order_errors"] == []


def test_ranked_order_errors_and_pairs():
    # правильный порядок: pair > flush > two_pair; пользователь поставил flush выше pair
    result = grade(["flush", "pair", "two_pair"],
                   ["Ah", "Kh"], ["7h", "2h", "Qs"], ranked=True)
    assert result["order_pairs"] == {"correct": 2, "total": 3}
    assert result["order_errors"] == [{"above": "pair", "below": "flush"}]


def test_ranked_perfect_order():
    result = grade(["pair", "flush", "two_pair"],
                   ["Ah", "Kh"], ["7h", "2h", "Qs"], ranked=True)
    assert result["order_pairs"] == {"correct": 3, "total": 3}
    assert result["order_errors"] == []


def test_ranked_river_all_ties():
    # на ривере все возможные = 1.0 — любой порядок верен, пар нет
    result = grade(["full_house", "pair", "set", "two_pair"],
                   ["As", "Ad"], ["Ac", "Kd", "Kc", "2h", "7s"], ranked=True)
    assert result["order_pairs"] == {"correct": 0, "total": 0}
    assert result["order_errors"] == []
    assert result["correct"] == ["pair", "two_pair", "set", "full_house"]


def test_ranked_ignores_wrong_picks_in_order():
    # straight невозможен — в оценке порядка не участвует, но попадает в wrong
    result = grade(["straight", "pair", "flush", "two_pair"],
                   ["Ah", "Kh"], ["7h", "2h", "Qs"], ranked=True)
    assert "straight" in result["wrong"]
    assert result["order_pairs"] == {"correct": 3, "total": 3}
