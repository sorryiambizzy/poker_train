# Тренажёр покерных комбинаций — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Telegram Mini App: пользователь видит случайную раздачу Texas Hold'em, отмечает комбинации, которые могут собраться у него к риверу, и получает проверку с точными вероятностями.

**Architecture:** Python-бэкенд (FastAPI) с чистым ядром (карты → оценка 7 карт → точный перебор доборов → грейдинг), stateless через HMAC-подписанный deal_token; ванильный фронтенд без сборки; деплой на VDS через nginx + systemd + certbot. Спека: `docs/superpowers/specs/2026-07-02-poker-trainer-design.md`.

**Tech Stack:** Python 3.12, FastAPI, uvicorn, pytest, httpx (тесты); HTML/CSS/JS + telegram-web-app.js; nginx, systemd, certbot, DuckDNS.

## Global Constraints

- Формат карты в API и ядре: строка `<ранг><масть>`, ранги `23456789TJQKA`, масти `hdcs` (пример: `Ah`, `Td`, `2c`).
- Ключи типов комбинаций (ровно эти, в этом порядке слабейшая→сильнейшая): `pair, two_pair, set, straight, flush, full_house, quads, straight_flush, royal_flush`.
- Семантика: тип «присутствует», если из 7 карт можно составить такую комбинацию (не обязательно лучшую). «Старшая карта» в чек-лист не входит.
- Порог попадания в эталон: вероятность ≥ 0.02.
- Число доборов: флоп → C(47,2)=1081, тёрн → 46, ривер → 1 (пустой добор).
- Env-переменные: `BOT_TOKEN`, `DEAL_SECRET`, `LOG_LEVEL` (default INFO), `DEV_MODE` (=1 отключает проверку initData для локальной отладки).
- Логи: key=value в stdout, `request_id` в каждом запросе и в заголовке `X-Request-Id`.
- UI на русском. Тексты объяснений — из `grading.py`, шаблоны из этого плана.
- Все pytest-команды запускаются из каталога `backend/`: `python3 -m pytest tests/ -v`.
- Каждый коммит завершается трейлером `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Каркас проекта и модуль карт

**Files:**
- Create: `.gitignore`, `backend/requirements.txt`, `backend/app/__init__.py`, `backend/tests/__init__.py`, `backend/app/cards.py`
- Test: `backend/tests/test_cards.py`

**Interfaces:**
- Produces: `RANKS`, `SUITS`, `HAND_TYPES: list[str]`, `STAGES: dict[str,int]`, `full_deck() -> list[str]`, `rank_value(card: str) -> int`, `suit(card: str) -> str`, `Deal(stage: str, hole_cards: list[str], community_cards: list[str])`, `generate_deal(stage: str = "random", rng=None) -> Deal`.

- [x] **Step 1: Создать каркас**

`.gitignore`:
```
__pycache__/
*.pyc
.venv/
.pytest_cache/
```

`backend/requirements.txt`:
```
fastapi>=0.115
uvicorn[standard]>=0.30
pytest>=8
httpx>=0.27
```

`backend/app/__init__.py` и `backend/tests/__init__.py` — пустые файлы.

Установить зависимости: `cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`. Дальше все команды `python3`/`pytest` — через `backend/.venv/bin/`.

- [x] **Step 2: Написать падающий тест**

`backend/tests/test_cards.py`:
```python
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
```

- [x] **Step 3: Убедиться, что тест падает**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cards.py -v`
Expected: FAIL (ModuleNotFoundError: app.cards)

- [x] **Step 4: Реализовать cards.py**

`backend/app/cards.py`:
```python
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
```

- [x] **Step 5: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cards.py -v`
Expected: 8 PASS

- [x] **Step 6: Commit**

```bash
git add .gitignore backend/
git commit -m "feat: project scaffolding and cards module

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: Оценка 7 карт — множество присутствующих типов

**Files:**
- Create: `backend/app/evaluator.py`
- Test: `backend/tests/test_evaluator.py`

**Interfaces:**
- Consumes: `cards.rank_value`, `cards.suit`.
- Produces: `present_hand_types(cards: list[str]) -> set[str]` — принимает 5–7 карт, возвращает подмножество `HAND_TYPES`, которые можно составить из этих карт.

- [x] **Step 1: Написать падающие тесты**

`backend/tests/test_evaluator.py`:
```python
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
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_evaluator.py -v`
Expected: FAIL (ModuleNotFoundError: app.evaluator)

- [x] **Step 3: Реализовать evaluator.py**

Прямые проверки по типам эквивалентны перебору 5-карточных подмножеств, но на порядок быстрее:

`backend/app/evaluator.py`:
```python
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
```

- [x] **Step 4: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_evaluator.py -v`
Expected: 8 PASS

- [x] **Step 5: Commit**

```bash
git add backend/app/evaluator.py backend/tests/test_evaluator.py
git commit -m "feat: 7-card evaluator returning set of present hand types

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Движок вероятностей — точный перебор

**Files:**
- Create: `backend/app/probability.py`
- Test: `backend/tests/test_probability.py`

**Interfaces:**
- Consumes: `cards.full_deck`, `cards.HAND_TYPES`, `evaluator.present_hand_types`.
- Produces: `THRESHOLD = 0.02`, `combo_probabilities(hole_cards: list[str], community_cards: list[str]) -> dict[str, float]` (ключи — все 9 типов), `expected_checklist(probs: dict[str, float]) -> set[str]`.

- [x] **Step 1: Написать падающие тесты**

Эталонные значения — классика покерной математики, вычислены точно:
флеш-дро на флопе = 378/1081 ≈ 0.3497; гатшот = 178/1081 ≈ 0.1647.

`backend/tests/test_probability.py`:
```python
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
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_probability.py -v`
Expected: FAIL (ModuleNotFoundError: app.probability)

- [x] **Step 3: Реализовать probability.py**

`backend/app/probability.py`:
```python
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
```

- [x] **Step 4: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_probability.py -v`
Expected: 5 PASS (флоп-тесты перебирают 1081 доску — суммарно < 2 с)

- [x] **Step 5: Commit**

```bash
git add backend/app/probability.py backend/tests/test_probability.py
git commit -m "feat: exact enumeration probability engine with 2% threshold

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Грейдинг ответа и объяснения

**Files:**
- Create: `backend/app/grading.py`
- Test: `backend/tests/test_grading.py`

**Interfaces:**
- Consumes: `probability.combo_probabilities`, `probability.expected_checklist`, `probability.THRESHOLD`, `evaluator.present_hand_types`, `cards.HAND_TYPES`.
- Produces: `TYPE_NAMES_RU: dict[str, str]`, `grade(selected: list[str], hole_cards: list[str], community_cards: list[str]) -> dict` с ключами `correct`, `missed`, `wrong` (списки, отсортированы по силе комбинации) и `explanations` (по всем 9 типам: `{possible: bool, probability: float, reason: str}`).

- [x] **Step 1: Написать падающие тесты**

`backend/tests/test_grading.py`:
```python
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
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_grading.py -v`
Expected: FAIL (ModuleNotFoundError: app.grading)

- [x] **Step 3: Реализовать grading.py**

`backend/app/grading.py`:
```python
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
```

- [x] **Step 4: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_grading.py -v`
Expected: 4 PASS

- [x] **Step 5: Commit**

```bash
git add backend/app/grading.py backend/tests/test_grading.py
git commit -m "feat: answer grading with Russian explanations

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: HMAC-токен раздачи (stateless)

**Files:**
- Create: `backend/app/deal_token.py`, `backend/tests/conftest.py`
- Test: `backend/tests/test_deal_token.py`

**Interfaces:**
- Consumes: `cards.Deal`.
- Produces: `TokenError(ValueError)`, `issue(deal: Deal) -> str`, `verify(token: str) -> dict` (payload с ключами `h` — hole_cards, `c` — community_cards, `s` — stage, `t` — unix-время выпуска). Секрет — env `DEAL_SECRET`. TTL 6 часов.

- [x] **Step 1: conftest с тестовым окружением**

`backend/tests/conftest.py` (env выставляется до импорта приложения — нужен и задачам 6–7):
```python
import os

os.environ.setdefault("BOT_TOKEN", "123456:TEST-TOKEN")
os.environ.setdefault("DEAL_SECRET", "test-deal-secret")
os.environ.setdefault("DEV_MODE", "0")
```

- [x] **Step 2: Написать падающие тесты**

`backend/tests/test_deal_token.py`:
```python
import time

import pytest

from app.cards import Deal
from app.deal_token import TokenError, issue, verify


def _deal():
    return Deal(stage="flop", hole_cards=["Ah", "Kh"],
                community_cards=["7h", "2h", "Qs"])


def test_roundtrip():
    payload = verify(issue(_deal()))
    assert payload["h"] == ["Ah", "Kh"]
    assert payload["c"] == ["7h", "2h", "Qs"]
    assert payload["s"] == "flop"
    assert abs(payload["t"] - time.time()) < 5


def test_tampered_token_rejected():
    token = issue(_deal())
    bad = ("A" if token[0] != "A" else "B") + token[1:]
    with pytest.raises(TokenError):
        verify(bad)


def test_malformed_token_rejected():
    with pytest.raises(TokenError):
        verify("not-a-token")


def test_expired_token_rejected(monkeypatch):
    token = issue(_deal())
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 7 * 3600)
    with pytest.raises(TokenError):
        verify(token)
```

- [x] **Step 3: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_deal_token.py -v`
Expected: FAIL (ModuleNotFoundError: app.deal_token)

- [x] **Step 4: Реализовать deal_token.py**

`backend/app/deal_token.py`:
```python
import base64
import hashlib
import hmac
import json
import os
import time

from .cards import Deal

TTL_SECONDS = 6 * 3600


class TokenError(ValueError):
    pass


def _secret() -> bytes:
    secret = os.environ.get("DEAL_SECRET")
    if not secret:
        raise RuntimeError("DEAL_SECRET is not set")
    return secret.encode()


def issue(deal: Deal) -> str:
    payload = {"h": deal.hole_cards, "c": deal.community_cards,
               "s": deal.stage, "t": int(time.time())}
    raw = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()).decode()
    sig = hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify(token: str) -> dict:
    if "." not in token:
        raise TokenError("malformed")
    raw, sig = token.rsplit(".", 1)
    expected = hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise TokenError("bad_signature")
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw))
    except (ValueError, UnicodeDecodeError) as exc:
        raise TokenError("malformed") from exc
    if time.time() - payload.get("t", 0) > TTL_SECONDS:
        raise TokenError("expired")
    return payload
```

- [x] **Step 5: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_deal_token.py -v`
Expected: 4 PASS

- [x] **Step 6: Commit**

```bash
git add backend/app/deal_token.py backend/tests/test_deal_token.py backend/tests/conftest.py
git commit -m "feat: HMAC-signed stateless deal token

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Валидация Telegram initData

**Files:**
- Create: `backend/app/auth.py`
- Test: `backend/tests/test_auth.py`

**Interfaces:**
- Produces: `AuthError(ValueError)` с атрибутом `reason` (`missing` / `missing_hash` / `bad_hash` / `expired`), `validate_init_data(init_data: str, bot_token: str) -> dict` (возвращает объект user из initData). Окно валидности `auth_date` — 24 часа.

- [x] **Step 1: Написать падающие тесты**

`backend/tests/test_auth.py`:
```python
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from app.auth import AuthError, validate_init_data

BOT_TOKEN = "123456:TEST-TOKEN"


def make_init_data(bot_token: str, user_id: int = 42,
                   auth_date: int | None = None) -> str:
    pairs = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAHtest",
        "user": json.dumps({"id": user_id, "first_name": "Test"},
                           separators=(",", ":")),
    }
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(),
                      hashlib.sha256).digest()
    h = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs) + "&hash=" + h


def test_valid_init_data():
    user = validate_init_data(make_init_data(BOT_TOKEN, user_id=42), BOT_TOKEN)
    assert user["id"] == 42


def test_missing_init_data():
    with pytest.raises(AuthError) as e:
        validate_init_data("", BOT_TOKEN)
    assert e.value.reason == "missing"


def test_wrong_signature():
    data = make_init_data("999999:OTHER-TOKEN")
    with pytest.raises(AuthError) as e:
        validate_init_data(data, BOT_TOKEN)
    assert e.value.reason == "bad_hash"


def test_expired_auth_date():
    data = make_init_data(BOT_TOKEN, auth_date=int(time.time()) - 25 * 3600)
    with pytest.raises(AuthError) as e:
        validate_init_data(data, BOT_TOKEN)
    assert e.value.reason == "expired"
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_auth.py -v`
Expected: FAIL (ModuleNotFoundError: app.auth)

- [x] **Step 3: Реализовать auth.py**

Алгоритм из документации Telegram Mini Apps: secret = HMAC-SHA256(key="WebAppData", msg=bot_token); hash = HMAC-SHA256(key=secret, msg=data_check_string), где data_check_string — отсортированные пары `key=value` (кроме hash) через `\n`.

`backend/app/auth.py`:
```python
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

MAX_AGE_SECONDS = 24 * 3600


class AuthError(ValueError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def validate_init_data(init_data: str, bot_token: str) -> dict:
    if not init_data:
        raise AuthError("missing")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise AuthError("missing_hash")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(),
                      hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(),
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise AuthError("bad_hash")
    if time.time() - int(pairs.get("auth_date", "0")) > MAX_AGE_SECONDS:
        raise AuthError("expired")
    return json.loads(pairs.get("user", "{}"))
```

- [x] **Step 4: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_auth.py -v`
Expected: 4 PASS

- [x] **Step 5: Commit**

```bash
git add backend/app/auth.py backend/tests/test_auth.py
git commit -m "feat: Telegram initData validation

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 7: FastAPI-приложение: эндпоинты, логирование, ошибки

**Files:**
- Create: `backend/app/main.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: всё из задач 1–6 (`generate_deal`, `HAND_TYPES`, `issue`, `verify`, `TokenError`, `grade`, `validate_init_data`, `AuthError`).
- Produces: ASGI-приложение `app.main:app`; `GET /api/health` → `{"status":"ok"}`; `POST /api/deal` `{stage?}` → `{deal_token, stage, hole_cards, community_cards, checklist}`; `POST /api/answer` `{deal_token, selected}` → результат `grade()`. Заголовок авторизации: `X-Telegram-Init-Data`. `DEV_MODE=1` отключает авторизацию (user id 0).

- [x] **Step 1: Написать падающие тесты**

`backend/tests/test_api.py`:
```python
from fastapi.testclient import TestClient

from app.cards import HAND_TYPES
from app.main import app
from tests.test_auth import BOT_TOKEN, make_init_data

client = TestClient(app, raise_server_exceptions=False)


def _headers():
    return {"X-Telegram-Init-Data": make_init_data(BOT_TOKEN)}


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_deal_requires_auth():
    resp = client.post("/api/deal", json={})
    assert resp.status_code == 401


def test_deal_and_answer_roundtrip():
    resp = client.post("/api/deal", json={"stage": "flop"},
                       headers=_headers())
    assert resp.status_code == 200
    assert "X-Request-Id" in resp.headers
    deal = resp.json()
    assert deal["stage"] == "flop"
    assert len(deal["hole_cards"]) == 2
    assert len(deal["community_cards"]) == 3
    assert deal["checklist"] == HAND_TYPES

    resp2 = client.post(
        "/api/answer",
        json={"deal_token": deal["deal_token"], "selected": ["pair"]},
        headers=_headers())
    assert resp2.status_code == 200
    result = resp2.json()
    assert set(result) == {"correct", "missed", "wrong", "explanations"}
    assert set(result["explanations"]) == set(HAND_TYPES)


def test_bad_stage():
    resp = client.post("/api/deal", json={"stage": "preflop"},
                       headers=_headers())
    assert resp.status_code == 400


def test_bad_deal_token():
    resp = client.post("/api/answer",
                       json={"deal_token": "garbage.sig", "selected": []},
                       headers=_headers())
    assert resp.status_code == 400
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_api.py -v`
Expected: FAIL (ModuleNotFoundError: app.main)

- [x] **Step 3: Реализовать main.py**

`backend/app/main.py`:
```python
import logging
import os
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import auth, cards, deal_token, grading

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("poker")

app = FastAPI(docs_url=None, redoc_url=None)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = uuid.uuid4().hex[:12]
    request.state.rid = rid
    start = time.monotonic()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("rid=%s unhandled exception", rid)
        response = JSONResponse(
            {"error": "internal_error", "request_id": rid}, status_code=500)
    dur_ms = int((time.monotonic() - start) * 1000)
    log.info("rid=%s method=%s path=%s status=%s dur_ms=%s user=%s",
             rid, request.method, request.url.path, response.status_code,
             dur_ms, getattr(request.state, "tg_user_id", "-"))
    response.headers["X-Request-Id"] = rid
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _authorize(request: Request) -> dict:
    if os.environ.get("DEV_MODE") == "1":
        request.state.tg_user_id = 0
        return {"id": 0}
    try:
        user = auth.validate_init_data(
            request.headers.get("X-Telegram-Init-Data", ""),
            os.environ["BOT_TOKEN"])
    except auth.AuthError as exc:
        log.warning("rid=%s auth_failed reason=%s",
                    request.state.rid, exc.reason)
        raise HTTPException(
            401, {"error": "unauthorized", "reason": exc.reason})
    request.state.tg_user_id = user.get("id")
    return user


class DealRequest(BaseModel):
    stage: str = "random"


class AnswerRequest(BaseModel):
    deal_token: str
    selected: list[str]


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/deal")
def api_deal(body: DealRequest, request: Request):
    _authorize(request)
    try:
        deal = cards.generate_deal(body.stage)
    except ValueError:
        raise HTTPException(400, {"error": "bad_stage"})
    log.info("rid=%s deal stage=%s hole=%s community=%s",
             request.state.rid, deal.stage,
             ",".join(deal.hole_cards), ",".join(deal.community_cards))
    return {
        "deal_token": deal_token.issue(deal),
        "stage": deal.stage,
        "hole_cards": deal.hole_cards,
        "community_cards": deal.community_cards,
        "checklist": cards.HAND_TYPES,
    }


@app.post("/api/answer")
def api_answer(body: AnswerRequest, request: Request):
    _authorize(request)
    try:
        payload = deal_token.verify(body.deal_token)
    except deal_token.TokenError as exc:
        log.warning("rid=%s bad_deal_token reason=%s",
                    request.state.rid, exc)
        raise HTTPException(400, {"error": "bad_deal_token"})
    result = grading.grade(body.selected, payload["h"], payload["c"])
    log.info("rid=%s graded selected=%s correct=%s missed=%s wrong=%s",
             request.state.rid, ",".join(body.selected),
             ",".join(result["correct"]), ",".join(result["missed"]),
             ",".join(result["wrong"]))
    return result


_frontend_dir = os.path.join(
    os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True),
              name="static")
```

- [x] **Step 4: Прогнать все тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/ -v`
Expected: все тесты задач 1–7 PASS (38 шт.)

- [x] **Step 5: Ручная проверка API**

```bash
cd backend && DEV_MODE=1 DEAL_SECRET=dev BOT_TOKEN=dev \
  .venv/bin/uvicorn app.main:app --port 8001 &
sleep 2
curl -s localhost:8001/api/health
curl -s -X POST localhost:8001/api/deal -H 'Content-Type: application/json' -d '{"stage":"flop"}'
kill %1
```
Expected: `{"status":"ok"}` и JSON раздачи с deal_token.

- [x] **Step 6: Commit**

```bash
git add backend/app/main.py backend/tests/test_api.py
git commit -m "feat: FastAPI app with deal/answer endpoints, auth, logging

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 8: Фронтенд Mini App

**Files:**
- Create: `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

**Interfaces:**
- Consumes: `POST /api/deal`, `POST /api/answer` (форматы из Task 7), `window.Telegram.WebApp` (initData, MainButton, themeParams).
- Produces: одностраничное приложение; вне Telegram (нет initData) работает с обычными кнопками — сервер в DEV_MODE=1 пропускает авторизацию.

- [x] **Step 1: index.html**

`frontend/index.html`:
```html
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Покерный тренажёр</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<link rel="stylesheet" href="style.css?v=1">
</head>
<body>
<main id="screen-error" class="screen hidden">
  <p id="error-text"></p>
  <button id="btn-retry" class="btn">Повторить</button>
</main>
<main id="screen-game" class="screen hidden">
  <div class="board">
    <span id="stage-badge" class="badge"></span>
    <div id="community" class="cards"></div>
  </div>
  <p class="label">Ваши карты</p>
  <div id="hole" class="cards big"></div>
  <p class="label" id="task-label">Какие комбинации могут собраться к риверу?</p>
  <ul id="checklist"></ul>
  <button id="btn-submit" class="btn hidden">Проверить</button>
  <button id="btn-next" class="btn hidden">Новая раздача</button>
</main>
<script src="app.js?v=1"></script>
</body>
</html>
```

- [x] **Step 2: style.css**

`frontend/style.css`:
```css
:root {
  --bg: var(--tg-theme-bg-color, #f4f4f5);
  --text: var(--tg-theme-text-color, #18181b);
  --hint: var(--tg-theme-hint-color, #71717a);
  --accent: var(--tg-theme-button-color, #2481cc);
  --accent-text: var(--tg-theme-button-text-color, #ffffff);
  --card-bg: #ffffff;
}
* { box-sizing: border-box; margin: 0; }
body { background: var(--bg); color: var(--text);
  font-family: -apple-system, "Segoe UI", Roboto, sans-serif; }
.screen { max-width: 420px; margin: 0 auto; padding: 16px; }
.hidden { display: none !important; }
.badge { display: inline-block; padding: 2px 10px; border-radius: 10px;
  background: var(--accent); color: var(--accent-text); font-size: 13px; }
.label { color: var(--hint); font-size: 13px; margin: 12px 0 4px; }
.cards { display: flex; gap: 6px; margin: 8px 0; }
.card { width: 44px; height: 62px; border-radius: 6px; background: var(--card-bg);
  color: #18181b; border: 1px solid #d4d4d8; display: flex; flex-direction: column;
  align-items: center; justify-content: center; font-weight: 700; font-size: 17px;
  box-shadow: 0 1px 2px rgba(0,0,0,.12); }
.cards.big .card { width: 56px; height: 78px; font-size: 22px; }
.card .suit { font-size: 1.1em; line-height: 1; }
.card.red { color: #dc2626; }
#checklist { list-style: none; padding: 0; margin: 8px 0 76px; }
#checklist li { background: var(--card-bg); color: #18181b; border-radius: 8px;
  margin-bottom: 6px; padding: 10px 12px; }
#checklist label { display: flex; align-items: center; gap: 10px; font-size: 15px; }
#checklist input { width: 18px; height: 18px; }
#checklist li.correct { background: #dcfce7; }
#checklist li.missed  { background: #fef9c3; }
#checklist li.wrong   { background: #fee2e2; }
.explain { font-size: 13px; color: #52525b; margin-top: 6px; }
.verdict { font-size: 12px; font-weight: 700; margin-left: auto; }
.btn { position: fixed; left: 16px; right: 16px; bottom: 16px; max-width: 388px;
  margin: 0 auto; padding: 14px; border: 0; border-radius: 10px;
  background: var(--accent); color: var(--accent-text); font-size: 16px; }
.btn:disabled { opacity: .6; }
#screen-error { text-align: center; padding-top: 40vh; }
```

- [x] **Step 3: app.js**

`frontend/app.js`:
```javascript
"use strict";
const tg = window.Telegram && window.Telegram.WebApp;
const inTelegram = Boolean(tg && tg.initData);
if (inTelegram) { tg.ready(); tg.expand(); }

const HAND_NAMES = {
  pair: "Пара", two_pair: "Две пары", set: "Сет (трипс)", straight: "Стрит",
  flush: "Флеш", full_house: "Фулл-хаус", quads: "Каре",
  straight_flush: "Стрит-флеш", royal_flush: "Роял-флеш",
};
const STAGE_NAMES = { flop: "Флоп", turn: "Тёрн", river: "Ривер" };
const SUIT_CHARS = { h: "♥", d: "♦", c: "♣", s: "♠" };

const el = (id) => document.getElementById(id);
let deal = null;
let busy = false;

async function fetchJson(path, body) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 10000);
  try {
    const resp = await fetch(path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Telegram-Init-Data": inTelegram ? tg.initData : "",
      },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    });
    if (!resp.ok) {
      const err = new Error("http_" + resp.status);
      err.status = resp.status;
      throw err;
    }
    return await resp.json();
  } finally {
    clearTimeout(timer);
  }
}

function cardHtml(card) {
  const rank = card[0] === "T" ? "10" : card[0];
  const suitChar = SUIT_CHARS[card[1]];
  const red = card[1] === "h" || card[1] === "d" ? " red" : "";
  return `<div class="card${red}"><span>${rank}</span>` +
         `<span class="suit">${suitChar}</span></div>`;
}

function showError(message) {
  el("screen-game").classList.add("hidden");
  el("screen-error").classList.remove("hidden");
  el("error-text").textContent = message;
  setMainButton(null);
}

function setMainButton(mode) {
  // mode: "submit" | "next" | null
  el("btn-submit").classList.add("hidden");
  el("btn-next").classList.add("hidden");
  if (inTelegram) {
    tg.MainButton.offClick(submit);
    tg.MainButton.offClick(newDeal);
    if (!mode) { tg.MainButton.hide(); return; }
    tg.MainButton.setText(mode === "submit" ? "Проверить" : "Новая раздача");
    tg.MainButton.onClick(mode === "submit" ? submit : newDeal);
    tg.MainButton.show();
  } else if (mode) {
    el(mode === "submit" ? "btn-submit" : "btn-next")
      .classList.remove("hidden");
  }
}

function renderDeal() {
  el("screen-error").classList.add("hidden");
  el("screen-game").classList.remove("hidden");
  el("stage-badge").textContent = STAGE_NAMES[deal.stage];
  el("community").innerHTML = deal.community_cards.map(cardHtml).join("");
  el("hole").innerHTML = deal.hole_cards.map(cardHtml).join("");
  el("task-label").textContent = deal.stage === "river"
    ? "Какие комбинации у вас собраны?"
    : "Какие комбинации могут собраться к риверу?";
  el("checklist").innerHTML = deal.checklist.map((t) =>
    `<li data-type="${t}"><label>` +
    `<input type="checkbox" value="${t}"> ${HAND_NAMES[t]}` +
    `</label></li>`).join("");
  setMainButton("submit");
}

function renderResult(result) {
  const verdicts = {};
  result.correct.forEach((t) => (verdicts[t] = ["correct", "верно"]));
  result.missed.forEach((t) => (verdicts[t] = ["missed", "пропущено"]));
  result.wrong.forEach((t) => (verdicts[t] = ["wrong", "лишнее"]));
  document.querySelectorAll("#checklist li").forEach((li) => {
    const t = li.dataset.type;
    li.querySelector("input").disabled = true;
    const expl = result.explanations[t];
    const verdict = verdicts[t];
    if (verdict) {
      li.classList.add(verdict[0]);
      li.querySelector("label").insertAdjacentHTML(
        "beforeend", `<span class="verdict">${verdict[1]}</span>`);
    }
    const pct = (expl.probability * 100).toFixed(1);
    li.insertAdjacentHTML(
      "beforeend",
      `<div class="explain">${pct}% — ${expl.reason}</div>`);
  });
  setMainButton("next");
}

async function newDeal() {
  if (busy) return;
  busy = true;
  try {
    deal = await fetchJson("/api/deal", { stage: "random" });
    renderDeal();
  } catch (err) {
    handleError(err, newDeal);
  } finally {
    busy = false;
  }
}

async function submit() {
  if (busy || !deal) return;
  busy = true;
  if (inTelegram) tg.MainButton.showProgress();
  const selected = Array.from(
    document.querySelectorAll("#checklist input:checked"),
    (i) => i.value);
  try {
    const result = await fetchJson("/api/answer",
      { deal_token: deal.deal_token, selected });
    renderResult(result);
  } catch (err) {
    if (err.status === 400) {
      showError("Раздача устарела — начнём новую.");
      setTimeout(newDeal, 1500);
    } else {
      handleError(err, submit);
    }
  } finally {
    if (inTelegram) tg.MainButton.hideProgress();
    busy = false;
  }
}

function handleError(err, retryFn) {
  if (err.status === 401) {
    showError("Откройте приложение через Telegram.");
    return;
  }
  showError(err.name === "AbortError"
    ? "Сервер не отвечает. Проверьте связь и повторите."
    : "Сервер недоступен. Попробуйте ещё раз.");
  el("btn-retry").onclick = retryFn;
  el("btn-retry").classList.remove("hidden");
}

el("btn-submit").addEventListener("click", submit);
el("btn-next").addEventListener("click", newDeal);
newDeal();
```

- [x] **Step 4: Ручная проверка в браузере**

```bash
cd backend && DEV_MODE=1 DEAL_SECRET=dev BOT_TOKEN=dev \
  .venv/bin/uvicorn app.main:app --port 8001
```
Открыть `http://localhost:8001/`. Проверить: раздача отображается (карты стола + свои), 9 чекбоксов, «Проверить» → раскраска зелёный/жёлтый/красный + проценты и объяснения, «Новая раздача» → новый расклад. Остановить сервер, нажать «Новая раздача» → экран «Сервер недоступен» с кнопкой «Повторить»; поднять сервер, «Повторить» → работает.

- [x] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat: Mini App frontend (deal, checklist, feedback)

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 9: Файлы деплоя и инструкция

**Files:**
- Create: `deploy/poker-teacher.service`, `deploy/nginx-poker.conf`, `deploy/DEPLOY.md`

**Interfaces:**
- Consumes: uvicorn-приложение `app.main:app` (порт 8001), статика `frontend/`.
- Produces: конфиги с плейсхолдером `POKER_DOMAIN`, который заменяется на реальный домен при деплое (Task 10).

- [x] **Step 1: systemd-юнит**

`deploy/poker-teacher.service`:
```ini
[Unit]
Description=Poker Teacher backend (FastAPI)
After=network.target

[Service]
User=poker
Group=poker
WorkingDirectory=/opt/poker-teacher/backend
EnvironmentFile=/etc/poker-teacher.env
ExecStart=/opt/poker-teacher/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
```

- [x] **Step 2: nginx-конфиг**

`deploy/nginx-poker.conf`:
```nginx
server {
    listen 80;
    server_name POKER_DOMAIN;
    location /.well-known/acme-challenge/ { root /var/www/certbot; }
    location / { return 301 https://$host$request_uri; }
}

server {
    listen 443 ssl;
    http2 on;
    server_name POKER_DOMAIN;

    ssl_certificate /etc/letsencrypt/live/POKER_DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/POKER_DOMAIN/privkey.pem;

    root /opt/poker-teacher/frontend;
    index index.html;

    access_log /var/log/nginx/poker.access.log poker;

    location /api/ {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Request-Id $request_id;
        proxy_read_timeout 15s;
        proxy_connect_timeout 5s;
    }
}
```

- [x] **Step 3: DEPLOY.md**

`deploy/DEPLOY.md`:
```markdown
# Деплой на VDS

Плейсхолдер `POKER_DOMAIN` во всех командах и конфигах замените на реальный
домен (например `mypoker.duckdns.org`).

## 1. Домен (DuckDNS)
1. Зайти на https://www.duckdns.org (вход через Google/GitHub).
2. Создать поддомен, вписать IP VDS в поле ip → save.
3. Проверить: `dig +short POKER_DOMAIN` возвращает IP сервера.

## 2. Копирование кода
На VDS (Ubuntu/Debian, root или sudo):
    apt update && apt install -y nginx certbot python3-venv rsync
    useradd -r -m -d /opt/poker-teacher poker || true
С локальной машины:
    rsync -a --exclude .venv --exclude __pycache__ --exclude .git \
        ./ root@POKER_DOMAIN:/opt/poker-teacher/
На VDS:
    cd /opt/poker-teacher/backend
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    chown -R poker:poker /opt/poker-teacher

## 3. Секреты
    cat > /etc/poker-teacher.env <<EOF
    BOT_TOKEN=<токен от BotFather>
    DEAL_SECRET=$(openssl rand -hex 32)
    LOG_LEVEL=INFO
    EOF
    chmod 600 /etc/poker-teacher.env

## 4. systemd
    cp /opt/poker-teacher/deploy/poker-teacher.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable --now poker-teacher
    curl -s localhost:8001/api/health   # {"status":"ok"}
Логи: journalctl -u poker-teacher -f

## 5. nginx + HTTPS
    # сквозная корреляция логов: время запроса + request id
    cat > /etc/nginx/conf.d/poker-logformat.conf <<'EOF'
    log_format poker '$remote_addr [$time_local] "$request" $status '
                     'rt=$request_time rid=$request_id';
    EOF
    mkdir -p /var/www/certbot
    sed s/POKER_DOMAIN/<домен>/g /opt/poker-teacher/deploy/nginx-poker.conf \
        > /etc/nginx/sites-available/poker
    # временно закомментировать ssl-блок (server 443), т.к. сертификата ещё нет
    ln -sf /etc/nginx/sites-available/poker /etc/nginx/sites-enabled/
    nginx -t && systemctl reload nginx
    certbot certonly --webroot -w /var/www/certbot -d POKER_DOMAIN \
        --agree-tos -m <email> --no-eff-email
    # вернуть ssl-блок, перезагрузить nginx
    nginx -t && systemctl reload nginx
    curl -s https://POKER_DOMAIN/api/health
Автопродление: `systemctl list-timers | grep certbot` (ставится пакетом).

## 6. Подключение Mini App к боту
В @BotFather: /mybots → выбрать бота → Bot Settings → Menu Button →
Configure Menu Button → URL: https://POKER_DOMAIN/ → название кнопки:
«Тренажёр». Открыть чат с ботом → кнопка меню → приложение открывается.

## 7. Обновление версии
    rsync -a --exclude .venv --exclude __pycache__ --exclude .git \
        ./ root@POKER_DOMAIN:/opt/poker-teacher/
    ssh root@POKER_DOMAIN systemctl restart poker-teacher
При изменении фронтенда поднять ?v=N у style.css/app.js в index.html.
```

- [x] **Step 4: Commit**

```bash
git add deploy/
git commit -m "feat: deploy configs and VDS instructions

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 10: Деплой на VDS и проверка в Telegram (интерактивно)

**Files:** нет новых (используется `deploy/DEPLOY.md`).

**Interfaces:**
- Consumes: все артефакты задач 1–9.
- Produces: работающее Mini App в реальном Telegram.

Задача интерактивная — выполняется в основной сессии с пользователем, не субагентом.

- [x] **Step 1:** Запросить у пользователя: SSH-доступ к VDS (host, пользователь, способ аутентификации), токен бота (передать безопасно — например положить в файл на сервере самостоятельно), желаемое имя DuckDNS-поддомена (и создать его — шаг 1 DEPLOY.md делает пользователь, т.к. нужен его аккаунт).
- [x] **Step 2:** Выполнить шаги DEPLOY.md 2–5 по SSH, проверяя каждый шаг (`systemctl status`, `curl /api/health` локально и через HTTPS).
- [x] **Step 3:** Пользователь настраивает Menu Button в BotFather (шаг 6 DEPLOY.md) — подсказать точную последовательность.
- [x] **Step 4:** Совместная проверка в Telegram: открыть Mini App, пройти цикл раздача → ответ → результат → новая раздача; проверить логи `journalctl -u poker-teacher` (request_id, тайминги,грады).
- [x] **Step 5:** Зафиксировать фактический домен/особенности сервера в DEPLOY.md, если отличались, и закоммитить правки.

---

## Проверка плана по спеке (самопроверка выполнена)

- Семантика «присутствует в 7 картах» → evaluator (Task 2), прямые проверки эквивалентны перебору подмножеств.
- Точный перебор 1081/46/1 и порог 2% → Task 3.
- Грейдинг correct/missed/wrong + объяснения с процентами → Task 4.
- Stateless deal_token с HMAC и TTL → Task 5.
- Авторизация initData, окно 24 ч, коды причин → Task 6.
- Логирование request_id/пользователь/тайминги/раздачи/грейды, глобальный обработчик исключений, Cache-Control: no-store → Task 7.
- Фронтенд: три состояния, MainButton, таймаут 10 с, обработка 401/400/сетевых ошибок, тема Telegram, cache-busting → Task 8.
- nginx ($request_id проксируется), systemd Restart=always, certbot, DuckDNS, BotFather Menu Button → Task 9–10.
