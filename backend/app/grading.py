from .cards import HAND_TYPES
from .evaluator import present_hand_types
from .probability import THRESHOLD, combo_probabilities, expected_checklist

TYPE_NAMES_RU = {
    "pair": "Пара",
    "two_pair": "Две пары",
    "set": "Сет (трипс)",
    "straight": "Стрит",
    "flush": "Флеш",
    "full_house": "Фулл-хаус",
    "quads": "Каре",
    "straight_flush": "Стрит-флеш",
    "royal_flush": "Роял-флеш",
}


def _reason(hand_type: str, prob: float, already: bool) -> str:
    name = TYPE_NAMES_RU[hand_type]
    if already:
        return f"{name} уже собрана на текущей улице."
    if prob >= THRESHOLD:
        return f"Может собраться к риверу, вероятность {prob:.1%}."
    if prob > 0:
        return (f"Теоретически возможно, но вероятность всего {prob:.2%} — "
                f"ниже порога 2%, на практике не учитывается.")
    return "Невозможно собрать с этими картами."


def grade(selected: list[str], hole_cards: list[str],
          community_cards: list[str]) -> dict:
    probs = combo_probabilities(hole_cards, community_cards)
    expected = expected_checklist(probs)
    current = present_hand_types(list(hole_cards) + list(community_cards))
    sel = set(selected) & set(HAND_TYPES)
    order = HAND_TYPES.index
    return {
        "correct": sorted(sel & expected, key=order),
        "missed": sorted(expected - sel, key=order),
        "wrong": sorted(sel - expected, key=order),
        "explanations": {
            t: {
                "possible": t in expected,
                "probability": round(probs[t], 4),
                "reason": _reason(t, probs[t], t in current),
            }
            for t in HAND_TYPES
        },
    }
