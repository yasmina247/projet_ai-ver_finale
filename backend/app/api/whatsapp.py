import hashlib
import hmac
import json
import logging
import re

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.customers import _get as get_customer
from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.models import WaConversation, WaMessage
from app.services.insights_service import get_recommendations
from app.services.whatsapp_bot import process_incoming
from app.services.whatsapp_client import send_text

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/whatsapp", tags=["WhatsApp"])
AUTH = [Depends(get_current_user)]


# ---------- Webhook Meta (public, protégé par signature) ----------
@router.get("/webhook")
def verify(mode: str | None = Query(None, alias="hub.mode"),
           token: str | None = Query(None, alias="hub.verify_token"),
           challenge: str | None = Query(None, alias="hub.challenge")):
    expected = settings.WHATSAPP_VERIFY_TOKEN
    if mode == "subscribe" and expected and hmac.compare_digest(token or "", expected):
        return PlainTextResponse(challenge or "")
    raise HTTPException(403, "Vérification refusée.")


def _signature_ok(raw: bytes, header: str | None) -> bool:
    secret = settings.WHATSAPP_APP_SECRET
    if not secret:
        return settings.APP_ENV != "production"
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header or "")


def _run(wa_id: str, body: str, mid: str, name: str | None, is_text: bool) -> None:
    db = SessionLocal()
    try:
        process_incoming(db, wa_id, body, mid, name, is_text)
    except Exception:
        log.exception("Erreur traitement WhatsApp")
    finally:
        db.close()


@router.post("/webhook")
async def webhook(request: Request, bg: BackgroundTasks):
    raw = await request.body()
    if not _signature_ok(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(403, "Signature invalide.")
    try:
        payload = json.loads(raw)
    except ValueError:
        return {"ok": True}
    for entry in payload.get("entry", []):
        for ch in entry.get("changes", []):
            v = ch.get("value", {})
            name = (v.get("contacts") or [{}])[0].get("profile", {}).get("name")
            for m in v.get("messages", []):
                is_text = m.get("type") == "text"
                body = m["text"]["body"] if is_text else "[Contenu non textuel]"
                bg.add_task(_run, m["from"], body, m["id"], name, is_text)
    return {"ok": True}      # toujours 200 rapidement, sinon Meta renvoie les messages


# ---------- Dashboard ----------
@router.get("/conversations", dependencies=AUTH)
def conversations(search: str = "", db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT c.id, c.phone, c.state, c.last_message_at,
               COALESCE(NULLIF(CONCAT_WS(' ', cu.first_name, cu.last_name), ''), c.profile_name, c.phone) AS name,
               (SELECT body FROM wa_messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_body
        FROM wa_conversations c LEFT JOIN customers cu ON cu.id = c.customer_id
        WHERE :s = '' OR CONCAT_WS(' ', cu.first_name, cu.last_name, c.profile_name, c.phone) ILIKE '%' || :s || '%'
        ORDER BY c.last_message_at DESC LIMIT 100"""), {"s": search.strip()}).mappings().all()
    return [dict(r) for r in rows]


def _conv(db: Session, cid: int) -> WaConversation:
    c = db.get(WaConversation, cid)
    if not c:
        raise HTTPException(404, "Conversation introuvable.")
    return c


@router.get("/conversations/{cid}/messages", dependencies=AUTH)
def messages(cid: int, db: Session = Depends(get_db)):
    _conv(db, cid)
    rows = db.execute(select(WaMessage).where(WaMessage.conversation_id == cid)
                      .order_by(WaMessage.id.desc()).limit(200)).scalars().all()
    return [{"id": m.id, "direction": m.direction, "sender": m.sender, "body": m.body,
             "created_at": m.created_at} for m in reversed(rows)]


@router.get("/conversations/{cid}/customer", dependencies=AUTH)
def fiche(cid: int, db: Session = Depends(get_db)):
    conv = _conv(db, cid)
    if not conv.customer_id:
        return {"registered": False, "name": conv.profile_name or conv.phone, "phone": conv.phone}
    c = get_customer(db, conv.customer_id)
    since = db.scalar(text("SELECT created_at FROM customers WHERE id = :i"), {"i": conv.customer_id})
    pref = db.scalar(text("""SELECT p.category FROM order_items oi JOIN products p ON p.id = oi.product_id
                             WHERE oi.user_id = :c AND oi.status <> 'Cancelled'
                             GROUP BY p.category ORDER BY COUNT(*) DESC LIMIT 1"""), {"c": conv.customer_id})
    last = db.scalar(text("""SELECT product_id FROM order_items WHERE user_id = :c AND status <> 'Cancelled'
                             ORDER BY created_at DESC LIMIT 1"""), {"c": conv.customer_id})
    suggestion = None
    if last:
        try:
            recs = get_recommendations(db, int(last), 1)["recommendations"]
            suggestion = recs[0]["product_name"] if recs else None
        except Exception:
            log.exception("Suggestion indisponible")
    return {"registered": True, "name": c["full_name"], "phone": c["phone"], "email": c["email"],
            "since": since, "segment": c["segment"], "total_spent": c["total_spent"],
            "orders_count": c["orders_count"], "preference": pref, "suggestion": suggestion}


class SendIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/conversations/{cid}/send", dependencies=AUTH)
def send_as_agent(cid: int, data: SendIn, db: Session = Depends(get_db)):
    conv = _conv(db, cid)
    try:
        wid = send_text(conv.wa_id, data.text)
    except RuntimeError as e:
        raise HTTPException(502, f"{e} (fenêtre de 24 h dépassée ou token invalide ?)")
    db.add(WaMessage(conversation_id=cid, direction="out", sender="agent", body=data.text, wa_message_id=wid))
    conv.last_message_at = func.now()
    db.commit()
    return {"ok": True}


class SimIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    text: str = Field(min_length=1, max_length=2000)
    name: str | None = None


@router.post("/simulate", dependencies=AUTH)
def simulate(data: SimIn, db: Session = Depends(get_db)):
    """Simule un message client entrant, sans rien envoyer à Meta."""
    process_incoming(db, re.sub(r"\D", "", data.phone), data.text, None, data.name, True, send=False)
    return {"ok": True}

@router.get("/status", dependencies=AUTH)
def status():
    return {"connected": bool(settings.WHATSAPP_TOKEN and settings.WHATSAPP_PHONE_ID),
            "gemini": bool(settings.GEMINI_API_KEY)}
@router.delete("/conversations/{cid}", dependencies=AUTH)
def delete_conversation(cid: int, also_customer: bool = False, db: Session = Depends(get_db)):
    conv = _conv(db, cid)
    customer_deleted = False
    if also_customer and conv.customer_id:
        has_orders = db.scalar(text("SELECT 1 FROM orders WHERE user_id = :i LIMIT 1"), {"i": conv.customer_id})
        if not has_orders:
            r = db.execute(text("""DELETE FROM customers WHERE id = :i AND traffic_source = 'WhatsApp'
                                   RETURNING id"""), {"i": conv.customer_id}).first()
            customer_deleted = r is not None
    db.delete(conv)        # les messages partent en cascade
    db.commit()
    return {"ok": True, "customer_deleted": customer_deleted}