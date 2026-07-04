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
        json={"deal_token": deal["deal_token"], "ranked": ["pair"]},
        headers=_headers())
    assert resp2.status_code == 200
    result = resp2.json()
    assert set(result) == {"correct", "missed", "wrong", "explanations",
                           "order_errors", "true_order", "order_pairs"}
    assert set(result["explanations"]) == set(HAND_TYPES)


def test_bad_stage():
    resp = client.post("/api/deal", json={"stage": "preflop"},
                       headers=_headers())
    assert resp.status_code == 400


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


def test_bad_deal_token():
    resp = client.post("/api/answer",
                       json={"deal_token": "garbage.sig", "selected": []},
                       headers=_headers())
    assert resp.status_code == 400
