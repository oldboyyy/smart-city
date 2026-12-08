"""FastAPI entry point for the Smart City demonstration."""
import csv
import hashlib
import hmac
import io
import json
import os
import re
from contextlib import asynccontextmanager

from dotenv import dotenv_values
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from plotly.offline import get_plotlyjs
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from smartcity import storage
from smartcity.domain import CATEGORIES, CONFIDENCE_THRESHOLD, DISTRICTS, PRIORITIES, PRIORITY_REASONS, STATUSES, priority_decision
from smartcity.model import ROOT, classify, fit_model
from smartcity.photos import MAX_PHOTO, clean_photo, describe_photo, photo_settings

WEB = ROOT / "web"
MOCKUP = ROOT / "docs" / "mockup"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
RENDER_HOST = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip().lower()
CODE = re.compile(r"[0-9a-f]{16}")


@asynccontextmanager
async def lifespan(instance):
    config = dotenv_values(ROOT / ".env")
    if os.getenv("RENDER") == "true" and not RENDER_HOST:
        raise RuntimeError("RENDER_EXTERNAL_HOSTNAME must be set on Render.")
    if RENDER_HOST:
        if not re.fullmatch(r"[a-z0-9-]+\.onrender\.com", RENDER_HOST):
            raise RuntimeError("RENDER_EXTERNAL_HOSTNAME must be the service's onrender.com hostname.")
        operator_token = os.getenv("SMARTCITY_OPERATOR_TOKEN", "").strip()
        if len(operator_token) < 32:
            raise RuntimeError("Set SMARTCITY_OPERATOR_TOKEN to a random code of at least 32 characters on Render.")
    else:
        operator_token = config.get("SMARTCITY_OPERATOR_TOKEN") or ""

    storage.initialize()
    instance.state.model, _, _ = fit_model()
    instance.state.photo_config = photo_settings(config)
    instance.state.operator_token = operator_token
    yield


class LimitAppealBody:
    """Bound multipart request data before Starlette parses it."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or scope["path"] != "/api/appeals":
            await self.app(scope, receive, send)
            return
        data = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            data.extend(message["body"])
            if len(data) > MAX_PHOTO + 32 * 1024:
                response = JSONResponse({"detail": "Фотосурет көлемі 5 МБ-тан аспауы керек."}, status_code=413)
                await response(scope, receive, send)
                return
            if not message.get("more_body"):
                break
        first = True

        async def bounded_receive():
            nonlocal first
            if first:
                first = False
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()

        await self.app(scope, bounded_receive, send)


app = FastAPI(title="Smart City Алматы", lifespan=lifespan)
app.add_middleware(LimitAppealBody)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[RENDER_HOST] if RENDER_HOST else sorted(LOCAL_HOSTS))
app.mount("/assets/fonts", StaticFiles(directory=MOCKUP / "fonts"), name="fonts")
app.mount("/assets/ui", StaticFiles(directory=WEB), name="ui")


class OperatorChange(BaseModel):
    status: str
    category: str | None = None
    priority: str | None = None
    version: int = Field(ge=1)


class TrackingCode(BaseModel):
    code: str = Field(max_length=32)


@app.middleware("http")
async def protect_api(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        # Render terminates TLS and forwards the request to Uvicorn over HTTP.
        expected_origin = f"https://{RENDER_HOST}" if RENDER_HOST else f"{request.url.scheme}://{request.url.netloc}"
        if (origin is not None and origin != expected_origin) or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Сұрауды Smart City бетінен жіберіңіз."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def operator_access(request: Request):
    if not RENDER_HOST and (request.client is None or request.client.host not in LOCAL_HOSTS | {"::1"}):
        raise HTTPException(status_code=403, detail="Оператор панелі тек жергілікті құрылғыда қолжетімді.")
    token = app.state.operator_token
    if token:
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            raise HTTPException(status_code=401, detail="Оператор кодын енгізіңіз.")


operator = APIRouter(prefix="/api/operator", dependencies=[Depends(operator_access)])


def not_found():
    return HTTPException(status_code=404, detail="Өтініш табылмады. Кодты тексеріңіз.")


def resident_result(row):
    category = row["category"]
    review = row["status"] == "review"
    reason = None
    if row["priority"] and row["confidence"] is not None:
        inferred_priority, reason_key = priority_decision(row["description"])
        if row["version"] > 1:
            reason = PRIORITY_REASONS["operator"]
        elif inferred_priority == row["priority"]:
            reason = PRIORITY_REASONS[reason_key]
    actions = {
        "review": "Оператор өтініштің санатын тексеріп, жауапты қызметті белгілейді.",
        "active": "Өтініш қаралып жатыр. Жаңа мәртебені осы кодпен тексере аласыз.",
        "resolved": "Оператор өтінішті орындалды деп белгіледі.",
    }
    return {
        "code": row["code"],
        "number": f'SC-{row["id"]:03d}',
        "district": row["district"],
        "category": category,
        "priority": row["priority"],
        "status": row["status"],
        "confidence": row["confidence"],
        "priority_reason": reason,
        "created_at": row["created_at"],
        "history": [
            {key: event[key] for key in ("kind", "status", "occurred_at")}
            for event in row["history"]
        ],
        "service": CATEGORIES[category][1] if category and not review else None,
        "next_action": actions.get(row["status"]) or (CATEGORIES[category][2] if category else "Оператор өтінішті қарайды."),
    }


@app.get("/", include_in_schema=False)
def homepage():
    return FileResponse(WEB / "index.html")


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/assets/style.css", include_in_schema=False)
def design_styles():
    return FileResponse(MOCKUP / "style.css", media_type="text/css")


@app.get("/assets/plotly.js", include_in_schema=False)
def javascript_chart():
    return Response(get_plotlyjs(), media_type="application/javascript")


@app.get("/api/settings")
def settings():
    photo_config = app.state.photo_config
    return {
        "districts": DISTRICTS,
        "categories": {key: value[0] for key, value in CATEGORIES.items()},
        "statuses": STATUSES,
        "priorities": PRIORITIES,
        "photo_provider": photo_config[0] if photo_config else None,
        "operator_protected": bool(app.state.operator_token),
    }


@app.post("/api/appeals", status_code=201)
async def submit_appeal(
    district: str = Form(),
    address: str = Form(),
    description: str = Form(),
    consent: str = Form(""),
    request_key: str = Form(""),
    photo: UploadFile | None = File(None),
):
    address, description = address.strip(), description.strip()
    if district not in DISTRICTS or not (4 <= len(address) <= 140 and 8 <= len(description) <= 1000):
        raise HTTPException(status_code=422, detail="Ауданды, мекенжайды және толық сипаттаманы енгізіңіз.")
    if request_key and not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", request_key):
        raise HTTPException(status_code=422, detail="Өтінішті жіберу коды жарамсыз.")
    clean = None
    photo_digest = ""
    if photo and photo.filename:
        raw = await photo.read(MAX_PHOTO + 1)
        try:
            clean = await run_in_threadpool(clean_photo, raw)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        photo_digest = hashlib.sha256(raw).hexdigest()
    digest = hashlib.sha256(json.dumps([district, address, description, photo_digest, consent]).encode()).hexdigest()
    label, confidence = await run_in_threadpool(classify, app.state.model, description)
    needs_review = confidence < CONFIDENCE_THRESHOLD
    try:
        row, created = await run_in_threadpool(
            storage.create_appeal, district, address, description,
            None if needs_review else label, None if needs_review else priority_decision(description)[0],
            confidence, "review" if needs_review else "new", request_key or None, digest if request_key else None,
        )
    except storage.RetryConflict as exc:
        raise HTTPException(status_code=409, detail="Бұл жіберу коды басқа өтінішке қолданылған.") from exc

    photo_note = None
    photo_config = app.state.photo_config
    if clean and created:
        if photo_config and consent == photo_config[0]:
            photo_note = await run_in_threadpool(describe_photo, clean, *photo_config)
            photo_note = photo_note or "Фотосуретті талдау қолжетімсіз. Мәтін бойынша өтініш тіркелді."
        else:
            photo_note = "Фотосурет сыртқы қызметке жіберілген жоқ. Өтініш мәтін бойынша талданды."
    return {**resident_result(row), "photo_note": photo_note, "already_received": not created}


def tracked_appeal(code):
    code = code.strip().lower()
    row = storage.find_by_code(code) if CODE.fullmatch(code) else None
    if row is None:
        raise not_found()
    return resident_result(row)


@app.post("/api/appeals/track")
def track_by_code(lookup: TrackingCode):
    return tracked_appeal(lookup.code)


@app.get("/api/appeals/{code}")
def lookup_appeal(code: str):
    return tracked_appeal(code)


def queue_filters(
    district: str = "",
    status: str = "",
    category: str = "",
    priority: str = "",
    query: str = Query("", max_length=100),
    days: int = Query(0, ge=0, le=365),
    sort: str = "queue",
):
    allowed = (
        (district, DISTRICTS), (status, STATUSES), (category, {*CATEGORIES, "unassigned"}),
        (priority, {*PRIORITIES, "unassigned"}), (sort, storage.SORTS),
    )
    if any(value and value not in choices for value, choices in allowed):
        raise HTTPException(status_code=422, detail="Белгісіз сүзгі мәні.")
    return storage.QueueFilter(district, status, category, priority, query.strip(), days, sort or "queue")


@operator.get("/queue")
def operator_queue(filters: storage.QueueFilter = Depends(queue_filters), page: int = Query(1, ge=1)):
    return storage.queue_page(filters, page)


@operator.get("/export.csv")
def export_queue(filters: storage.QueueFilter = Depends(queue_filters)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Өтініш нөмірі", "Аудан", "Санат", "Басымдық", "Мәртебе", "Тіркелген уақыт (UTC)"])
    for row in storage.queue_rows(filters):
        category = CATEGORIES[row["category"]][0] if row["category"] else "Анықталмады"
        writer.writerow([
            f'SC-{row["id"]:03d}', row["district"], category,
            PRIORITIES.get(row["priority"], "Белгіленбеді"), STATUSES[row["status"]], row["created_at"],
        ])
    return Response(
        "\ufeff" + output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smartcity-appeals.csv"'},
    )


@operator.get("/appeals")
def list_appeals():
    return storage.dashboard_rows()


@operator.get("/appeals/{identifier}")
def review_appeal(identifier: int):
    row = storage.operator_details(identifier)
    if row is None:
        raise not_found()
    return row


@operator.patch("/appeals/{identifier}")
def edit_appeal(identifier: int, change: OperatorChange):
    if change.status not in STATUSES:
        raise HTTPException(status_code=422, detail="Мәртебені таңдаңыз.")
    if change.status == "review":
        category, rank = None, None
    elif change.category in CATEGORIES and change.priority in PRIORITIES:
        category, rank = change.category, change.priority
    else:
        raise HTTPException(status_code=422, detail="Оператор санат пен басымдықты таңдауы керек.")
    try:
        version = storage.change_status(identifier, change.status, category, rank, change.version)
    except storage.VersionConflict as exc:
        raise HTTPException(status_code=409, detail="Өтініш басқа терезеде өзгертілді. Соңғы нұсқасын ашыңыз.") from exc
    if version is None:
        raise not_found()
    return {"status": change.status, "version": version}


app.include_router(operator)
