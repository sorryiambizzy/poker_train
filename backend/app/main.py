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
    ranked: list[str] | None = None
    selected: list[str] | None = None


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


_frontend_dir = os.path.join(
    os.path.dirname(__file__), "..", "..", "frontend")
if os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True),
              name="static")
