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
