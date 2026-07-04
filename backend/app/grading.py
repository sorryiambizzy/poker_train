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
        return f"{name} — уже есть на текущей улице."
    if prob >= THRESHOLD:
        return f"Может собраться к риверу, вероятность {prob:.1%}."
    if prob > 0:
        return (f"Теоретически возможно, но вероятность всего {prob:.2%} — "
                f"ниже порога 2%, на практике не учитывается.")
    return "Невозможно собрать с этими картами."


ORDER_TIE_EPS = 0.02


def grade(selected: list[str], hole_cards: list[str],
          community_cards: list[str], ranked: bool = False) -> dict:
    probs = combo_probabilities(hole_cards, community_cards)
    expected = expected_checklist(probs)
    current = present_hand_types(list(hole_cards) + list(community_cards))
    seen: set[str] = set()
    sel_list = [t for t in selected
                if t in set(HAND_TYPES) and not (t in seen or seen.add(t))]
    sel = set(sel_list)
    order = HAND_TYPES.index
    true_order = sorted(expected, key=lambda t: (-probs[t], order(t)))
    order_errors: list[dict] = []
    correct_pairs = total_pairs = 0
    if ranked:
        hits = [t for t in sel_list if t in expected]
        for i in range(len(hits)):
            for j in range(i + 1, len(hits)):
                upper, lower = hits[i], hits[j]
                diff = probs[upper] - probs[lower]
                if abs(diff) < ORDER_TIE_EPS:
                    continue
                total_pairs += 1
                if diff > 0:
                    correct_pairs += 1
                else:
                    order_errors.append({"above": lower, "below": upper})
    return {
        "correct": sorted(sel & expected, key=order),
        "missed": sorted(expected - sel, key=order),
        "wrong": sorted(sel - expected, key=order),
        "order_errors": order_errors,
        "true_order": [{"type": t, "probability": round(probs[t], 4)}
                       for t in true_order],
        "order_pairs": {"correct": correct_pairs, "total": total_pairs},
        "explanations": {
            t: {
                "possible": t in expected,
                "probability": round(probs[t], 4),
                "reason": _reason(t, probs[t], t in current),
            }
            for t in HAND_TYPES
        },
    }
