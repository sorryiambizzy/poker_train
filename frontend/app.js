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
