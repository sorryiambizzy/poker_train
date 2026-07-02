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
