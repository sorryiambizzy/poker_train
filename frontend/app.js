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
let resultShown = false;

function shuffled(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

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
  const pointerId = e.pointerId;
  e.preventDefault();
  if (inTelegram && tg.disableVerticalSwipes) tg.disableVerticalSwipes();
  li.classList.add("dragging");
  let lastY = e.clientY;
  let offset = 0;
  const step = (sib) => sib.getBoundingClientRect().height + 6;

  function onMove(ev) {
    if (ev.pointerId !== pointerId) return;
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

  function onUp(ev) {
    if (ev.pointerId !== pointerId) return;
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    window.removeEventListener("pointercancel", onUp);
    li.classList.remove("dragging");
    li.style.transform = "";
    if (inTelegram && tg.enableVerticalSwipes) tg.enableVerticalSwipes();
  }

  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
  window.addEventListener("pointercancel", onUp);
});

function rankedFromList() {
  const ranked = [];
  for (const child of el("checklist").children) {
    if (child.id === "divider") break;
    ranked.push(child.dataset.type);
  }
  return ranked;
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
    li.insertAdjacentHTML(
      "beforeend",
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
