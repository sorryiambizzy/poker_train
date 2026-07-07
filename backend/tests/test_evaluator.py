from app.evaluator import present_hand_types


def test_royal_flush_hand():
    types = present_hand_types(["Ah", "Kh", "Qh", "Jh", "Th", "2c", "3d"])
    assert types == {"straight", "flush", "straight_flush", "royal_flush"}


def test_wheel_straight():
    types = present_hand_types(["Ah", "2d", "3c", "4s", "5h", "8d", "9c"])
    assert "straight" in types
    assert "straight_flush" not in types
    assert "pair" not in types


def test_flush_from_one_hole_card():
    types = present_hand_types(["Ah", "2c", "Kh", "Qh", "7h", "3h", "9d"])
    assert "flush" in types
    assert "straight" not in types


def test_two_pair_without_full_house():
    types = present_hand_types(["As", "Ad", "Ks", "Kd", "Qs", "Qd", "2c"])
    assert types == {"pair", "two_pair"}


def test_quads_without_second_pair():
    types = present_hand_types(["As", "Ad", "Ac", "Ah", "Kd", "2c", "3s"])
    assert types == {"pair", "set", "quads"}


def test_full_house():
    types = present_hand_types(["As", "Ad", "Ac", "Kd", "Kc"])
    assert types == {"pair", "two_pair", "set", "full_house"}


def test_straight_flush_not_royal():
    types = present_hand_types(["9h", "8h", "7h", "6h", "5h", "Ac", "Ad"])
    assert "straight_flush" in types
    assert "royal_flush" not in types
    assert "pair" in types


def test_no_combinations():
    types = present_hand_types(["Ah", "Kd", "9c", "7s", "2h"])
    assert types == set()
