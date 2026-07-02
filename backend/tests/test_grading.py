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
