# Ранжирование drag-and-drop — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Заменить чекбоксы на единый DnD-список с разделителем: возможные комбинации перетаскиваются наверх в порядке убывания вероятности; бэкенд оценивает и обнаружение, и порядок.

**Architecture:** Спека: `docs/superpowers/specs/2026-07-04-ranking-dnd-design.md`. Бэкенд: `grading.grade` получает флаг `ranked` и считает попарные ошибки порядка с допуском-ничьей; API принимает `ranked` (новый) или `selected` (fallback). Фронтенд: свой DnD на Pointer Events, перетаскивание за ручку ≡, разделитель — обычный элемент списка.

**Tech Stack:** существующий (FastAPI + ванильный JS), новых зависимостей нет.

## Global Constraints

- Порог ничьей порядка: `ORDER_TIE_EPS = 0.02` (2 п.п.); пары с `|ΔP| < 0.02` верны в любом порядке.
- Порог возможности прежний: `THRESHOLD = 0.02` (`expected_checklist` не меняется).
- Новые поля ответа `/api/answer`: `order_errors: [{above, below}]`, `true_order: [{type, probability}]`, `order_pairs: {correct, total}` — всегда присутствуют.
- `ranked` и `selected` в запросе оба optional; оба отсутствуют → 400; оба присланы → используется `ranked`.
- Ошибки порядка считаются только среди комбинаций, верно поставленных над чертой (пересечение с эталоном).
- Ручка ≡ — единственная зона перетаскивания; `touch-action: none` только на ней.
- Cache-busting: `?v=2` у style.css и app.js.
- Тесты: `cd backend && .venv/bin/python -m pytest tests/ -q`.
- Коммиты с трейлером `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Оценка порядка в grading.py

**Files:**
- Modify: `backend/app/grading.py`
- Test: `backend/tests/test_grading.py` (дописать)

**Interfaces:**
- Produces: `ORDER_TIE_EPS = 0.02`; `grade(selected: list[str], hole_cards, community_cards, ranked: bool = False) -> dict` — при `ranked=True` параметр `selected` трактуется как упорядоченный список (сверху вниз); в ответе всегда есть `order_errors`, `true_order`, `order_pairs`.

- [x] **Step 1: Дописать падающие тесты в test_grading.py**

Эталонные вероятности для флопа `Ah Kh / 7h 2h Qs` (движок точный):
пара 633/1081 ≈ 0.5856, флеш 378/1081 ≈ 0.3497, две пары 90/1081 ≈ 0.0833 —
только эти три ≥ 2%.

```python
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
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_grading.py -q`
Expected: FAIL (KeyError: 'true_order' / TypeError: unexpected keyword 'ranked')

- [x] **Step 3: Реализовать в grading.py**

Заменить функцию `grade` (шапка файла, `TYPE_NAMES_RU`, `_reason` не меняются), добавить константу:

```python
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
```

- [x] **Step 4: Прогнать тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/test_grading.py -q`
Expected: 9 PASS (4 старых + 5 новых)

- [x] **Step 5: Commit**

```bash
git add backend/app/grading.py backend/tests/test_grading.py
git commit -m "feat: pairwise order grading with tie tolerance

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: API — поле ranked в /api/answer

**Files:**
- Modify: `backend/app/main.py` (класс `AnswerRequest`, функция `api_answer`)
- Test: `backend/tests/test_api.py` (обновить roundtrip + добавить)

**Interfaces:**
- Consumes: `grading.grade(selected, h, c, ranked=...)` из Task 1.
- Produces: `POST /api/answer` `{deal_token, ranked?: [...], selected?: [...]}`; оба отсутствуют → 400 `{"error": "no_answer"}`.

- [x] **Step 1: Обновить и дописать тесты**

В `test_deal_and_answer_roundtrip` заменить запрос и проверку ключей:

```python
    resp2 = client.post(
        "/api/answer",
        json={"deal_token": deal["deal_token"], "ranked": ["pair"]},
        headers=_headers())
    assert resp2.status_code == 200
    result = resp2.json()
    assert set(result) == {"correct", "missed", "wrong", "explanations",
                           "order_errors", "true_order", "order_pairs"}
    assert set(result["explanations"]) == set(HAND_TYPES)
```

Добавить:

```python
def test_answer_selected_fallback():
    deal = client.post("/api/deal", json={"stage": "flop"},
                       headers=_headers()).json()
    resp = client.post(
        "/api/answer",
        json={"deal_token": deal["deal_token"], "selected": ["pair"]},
        headers=_headers())
    assert resp.status_code == 200
    assert resp.json()["order_pairs"] == {"correct": 0, "total": 0}


def test_answer_requires_ranked_or_selected():
    deal = client.post("/api/deal", json={"stage": "flop"},
                       headers=_headers()).json()
    resp = client.post("/api/answer",
                       json={"deal_token": deal["deal_token"]},
                       headers=_headers())
    assert resp.status_code == 400
```

- [x] **Step 2: Убедиться, что тесты падают**

Run: `cd backend && .venv/bin/python -m pytest tests/test_api.py -q`
Expected: FAIL (422 вместо 200: поле `selected` обязательное в старой модели)

- [x] **Step 3: Реализовать в main.py**

```python
class AnswerRequest(BaseModel):
    deal_token: str
    ranked: list[str] | None = None
    selected: list[str] | None = None
```

В `api_answer` после проверки токена:

```python
    if body.ranked is None and body.selected is None:
        raise HTTPException(400, {"error": "no_answer"})
    answer = body.ranked if body.ranked is not None else body.selected
    result = grading.grade(answer, payload["h"], payload["c"],
                           ranked=body.ranked is not None)
    log.info("rid=%s graded ranked=%s answer=%s correct=%s missed=%s "
             "wrong=%s order=%s/%s",
             request.state.rid, body.ranked is not None, ",".join(answer),
             ",".join(result["correct"]), ",".join(result["missed"]),
             ",".join(result["wrong"]), result["order_pairs"]["correct"],
             result["order_pairs"]["total"])
    return result
```

(старый `log.info("rid=%s graded selected=...")` удаляется.)

- [x] **Step 4: Прогнать все тесты**

Run: `cd backend && .venv/bin/python -m pytest tests/ -q`
Expected: 45 passed (38 было + 5 grading + 2 api)

- [x] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/test_api.py
git commit -m "feat: accept ranked answer in /api/answer

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Фронтенд — DnD-список, разделитель, разбор порядка

**Files:**
- Modify: `frontend/index.html`, `frontend/style.css`, `frontend/app.js`

**Interfaces:**
- Consumes: API из Task 2.
- Produces: UI по спеке; `ranked` собирается из элементов списка выше `#divider`.

- [x] **Step 1: index.html**

Заменить `<ul id="checklist"></ul>` и строку подписи, добавить блок правильного порядка, поднять версии:

```html
<p class="label" id="task-label">Перетащите возможные комбинации наверх — от самой вероятной к самой редкой</p>
<ul id="checklist"></ul>
<div id="true-order" class="hidden"></div>
```

`style.css?v=1` → `style.css?v=2`, `app.js?v=1` → `app.js?v=2`.

- [x] **Step 2: style.css**

Удалить блоки `#checklist label`, `#checklist input`; заменить `.verdict` и низ списка; добавить DnD-стили:

```css
.screen { max-width: 420px; margin: 0 auto; padding: 16px 16px 84px; }
#checklist { list-style: none; padding: 0; margin: 8px 0; }
#checklist li.combo { background: var(--card-bg); color: #18181b; border-radius: 8px;
  margin-bottom: 6px; padding: 10px 12px; }
#checklist li.combo .row { display: flex; align-items: center; gap: 8px; font-size: 15px; }
.name { margin-right: auto; }
.verdict { font-size: 12px; font-weight: 700; }
.order-mark { color: #ea580c; font-size: 12px; font-weight: 700; }
.handle { touch-action: none; cursor: grab; user-select: none; -webkit-user-select: none;
  color: var(--hint); font-size: 20px; line-height: 1; padding: 2px 4px 2px 10px; }
li.dragging { position: relative; z-index: 10; box-shadow: 0 4px 14px rgba(0,0,0,.3); }
li.divider { border: 1px dashed var(--hint); border-radius: 8px; color: var(--hint);
  text-align: center; font-size: 12px; padding: 6px; margin-bottom: 6px; }
#true-order { font-size: 13px; margin-top: 8px; background: var(--card-bg);
  color: #18181b; border-radius: 8px; padding: 10px 12px; }
```

(строка `.screen` заменяет существующую; `#checklist li.correct/.missed/.wrong`, `.explain`, `.btn` остаются.)

- [x] **Step 3: app.js — рендер раздачи, DnD, отправка, разбор**

Заменить `renderDeal`, `renderResult`, `submit` и добавить DnD-блок и `shuffled`/`rankedFromList` (остальное — `fetchJson`, `cardHtml`, `showError`, `setMainButton`, `newDeal`, `handleError`, обработчики кнопок — без изменений):

```javascript
let resultShown = false;

function shuffled(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function renderDeal() {
  resultShown = false;
  el("screen-error").classList.add("hidden");
  el("screen-game").classList.remove("hidden");
  el("stage-badge").textContent = STAGE_NAMES[deal.stage];
  el("community").innerHTML = deal.community_cards.map(cardHtml).join("");
  el("hole").innerHTML = deal.hole_cards.map(cardHtml).join("");
  el("task-label").textContent = deal.stage === "river"
    ? "Перетащите собранные комбинации наверх"
    : "Перетащите возможные комбинации наверх — от самой вероятной к самой редкой";
  el("checklist").innerHTML =
    '<li id="divider" class="divider">— ниже не соберётся —</li>' +
    shuffled(deal.checklist).map((t) =>
      `<li data-type="${t}" class="combo"><div class="row">` +
      `<span class="name">${HAND_NAMES[t]}</span>` +
      `<span class="order-mark"></span><span class="verdict"></span>` +
      `<span class="handle">≡</span></div></li>`).join("");
  el("true-order").classList.add("hidden");
  el("true-order").innerHTML = "";
  setMainButton("submit");
}

el("checklist").addEventListener("pointerdown", (e) => {
  if (resultShown || busy) return;
  const handle = e.target.closest(".handle");
  if (!handle) return;
  const li = handle.closest("li.combo");
  const list = el("checklist");
  e.preventDefault();
  handle.setPointerCapture(e.pointerId);
  if (inTelegram && tg.disableVerticalSwipes) tg.disableVerticalSwipes();
  li.classList.add("dragging");
  let lastY = e.clientY;
  let offset = 0;
  const step = (sib) => sib.getBoundingClientRect().height + 6;

  function onMove(ev) {
    offset += ev.clientY - lastY;
    lastY = ev.clientY;
    let next = li.nextElementSibling;
    while (next && offset > step(next) / 2) {
      offset -= step(next);
      list.insertBefore(next, li);
      next = li.nextElementSibling;
    }
    let prev = li.previousElementSibling;
    while (prev && offset < -step(prev) / 2) {
      offset += step(prev);
      list.insertBefore(li, prev);
      prev = li.previousElementSibling;
    }
    li.style.transform = `translateY(${offset}px)`;
  }

  function onUp() {
    handle.removeEventListener("pointermove", onMove);
    handle.removeEventListener("pointerup", onUp);
    handle.removeEventListener("pointercancel", onUp);
    li.classList.remove("dragging");
    li.style.transform = "";
    if (inTelegram && tg.enableVerticalSwipes) tg.enableVerticalSwipes();
  }

  handle.addEventListener("pointermove", onMove);
  handle.addEventListener("pointerup", onUp);
  handle.addEventListener("pointercancel", onUp);
});

function rankedFromList() {
  const ranked = [];
  for (const child of el("checklist").children) {
    if (child.id === "divider") break;
    ranked.push(child.dataset.type);
  }
  return ranked;
}

async function submit() {
  if (busy || !deal) return;
  busy = true;
  if (inTelegram) tg.MainButton.showProgress();
  try {
    const result = await fetchJson("/api/answer",
      { deal_token: deal.deal_token, ranked: rankedFromList() });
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

function renderResult(result) {
  resultShown = true;
  const verdicts = {};
  result.correct.forEach((t) => (verdicts[t] = ["correct", "верно"]));
  result.missed.forEach((t) => (verdicts[t] = ["missed", "пропущено"]));
  result.wrong.forEach((t) => (verdicts[t] = ["wrong", "лишнее"]));
  const up = new Set(result.order_errors.map((e) => e.above));
  const down = new Set(result.order_errors.map((e) => e.below));
  document.querySelectorAll("#checklist li.combo").forEach((li) => {
    const t = li.dataset.type;
    const expl = result.explanations[t];
    const verdict = verdicts[t];
    if (verdict) {
      li.classList.add(verdict[0]);
      li.querySelector(".verdict").textContent = verdict[1];
    }
    if (up.has(t)) li.querySelector(".order-mark").textContent = "↑ выше";
    else if (down.has(t)) li.querySelector(".order-mark").textContent = "↓ ниже";
    li.querySelector(".handle").textContent = "";
    const pct = (expl.probability * 100).toFixed(1);
    li.insertAdjacentHTML("beforeend",
      `<div class="explain">${pct}% — ${expl.reason}</div>`);
  });
  if (result.true_order.length) {
    el("true-order").innerHTML = "<b>Правильный порядок:</b> " +
      result.true_order.map((o, i) =>
        `${i + 1}. ${HAND_NAMES[o.type]} ${(o.probability * 100).toFixed(0)}%`)
        .join(" · ");
    el("true-order").classList.remove("hidden");
  }
  setMainButton("next");
}
```

- [x] **Step 4: Проверка в браузере (verify-навык)**

Запустить `DEV_MODE=1 DEAL_SECRET=dev BOT_TOKEN=dev .venv/bin/uvicorn app.main:app --port 8001`, прогнать в headless Chrome (puppeteer-core): эмуляция перетаскивания мышью за ручку (mouse.down на .handle → mouse.move → mouse.up), перетащить 2–3 комбинации над черту, отправить, проверить метки «↑/↓», блок «Правильный порядок», раскраску; новая раздача сбрасывает всё под черту. Скриншоты.

- [x] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat: drag-and-drop ranking UI with divider

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Деплой обновления и прод-проверка

**Files:** нет новых.

- [x] **Step 1:** Слить ветку в master после зелёных тестов (finishing-a-development-branch).
- [x] **Step 2:** `rsync -a -e "ssh -i ~/.ssh/id_ed25519_poker_vds" --exclude .venv --exclude __pycache__ --exclude .git --exclude .pytest_cache ./ root@144.31.56.163:/opt/poker-teacher/ && ssh ... systemctl restart poker-teacher`
- [x] **Step 3:** Прод-проверки: `curl https://poker-teacher.duckdns.org/api/health`; `/api/answer` c `ranked` через валидный токен вернёт новые поля (проверить через прод-прогон в браузере нельзя без initData — проверить, что index.html содержит `?v=2`, и попросить пользователя открыть Mini App).
- [x] **Step 4:** Обновить `docs/DECISIONS.md` при необходимости, отметить чекбоксы плана, закоммитить.

## Самопроверка плана

- Спека покрыта: разделитель+DnD (Task 3), пары с допуском (Task 1), ranked/fallback/400 (Task 2), order_pairs задел под баллы (Task 1), деплой (Task 4).
- Типы согласованы: `grade(selected, h, c, ranked=False)`; ответ всегда содержит три новых поля; фронт читает `order_errors[].above/below`, `true_order[].type/probability`.
- Проверка чисел: пара на флопе Ah Kh / 7h 2h Qs = 1 − 448/1081 = 633/1081 ✓; две пары = 90/1081 ✓ (обе новые карты парують разные из 5 рангов: C(15,2) − 5·C(3,2) = 105 − 15 = 90).
