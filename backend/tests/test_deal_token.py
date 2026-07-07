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
