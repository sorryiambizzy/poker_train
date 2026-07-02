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
