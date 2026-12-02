import json
import logging
import re

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import WaConversation, WaMessage
from app.services import llm
from app.services.catalog import stocks
from app.services.insights_service import get_recommendations
from app.services.order_service import OrderError, place_order
from app.services.whatsapp_client import send_text

log = logging.getLogger(__name__)

YES = {"oui", "ok", "okay", "yes", "confirme", "confirmer", "je confirme", "daccord", "d'accord",
       "wakha", "iyeh", "نعم", "واخا"}
NO = {"non", "no", "annuler", "annule", "cancel", "la", "لا"}


def norm(s: str) -> str:
    return re.sub(r"[^\w\s']", "", s.lower()).strip()


# ---------- Formulaire d'inscription ----------
def _v_name(s):
    s = " ".join(s.split())
    if not 2 <= len(s) <= 120:
        raise ValueError
    return s


def _v_age(s):
    n = int(re.sub(r"\D", "", s) or "x")
    if not 10 <= n <= 110:
        raise ValueError
    return n


def _v_gender(s):
    s = s.strip().lower()
    if s in {"m", "h", "homme", "male", "man", "ذكر"}:
        return "M"
    if s in {"f", "femme", "female", "woman", "أنثى"}:
        return "F"
    raise ValueError


def _v_email(s):
    s = s.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", s) or len(s) > 255:
        raise ValueError
    return s


def _v_txt(s):
    s = s.strip()
    if not 1 <= len(s) <= 200:
        raise ValueError
    return s


FORM = [
    ("full_name", "Quel est votre nom complet ?", _v_name),
    ("age", "Quel est votre âge ?", _v_age),
    ("gender", "Vous êtes un homme ou une femme ? Répondez M ou F.", _v_gender),
    ("email", "Quelle est votre adresse e-mail ?", _v_email),
    ("country", "Dans quel pays vivez-vous ?", _v_txt),
    ("city", "Dans quelle ville ?", _v_txt),
    ("street_address", "Quelle est votre adresse de livraison ?", _v_txt),
    ("postal_code", "Quel est votre code postal ?", _v_txt),
]


def fmt_phone(wa_id: str) -> str:
    m = re.fullmatch(r"212([5-7]\d{8})", wa_id)
    return f"+212 {m.group(1)}" if m else f"+{wa_id}"


def shop(db: Session) -> dict:
    r = db.execute(text("""SELECT store_name, city, currency, shipping_fee, whatsapp_tone,
                         welcome_message, enable_whatsapp
                        FROM shop_settings LIMIT 1""")).mappings().first()
    return dict(r) if r else {}


def create_customer(db: Session, phone: str, d: dict) -> int:
    first, _, last = d["full_name"].partition(" ")
    return db.scalar(text("""
        INSERT INTO customers (first_name, last_name, email, phone, age, gender, country, city,
                               street_address, postal_code, traffic_source, created_at)
        VALUES (:f, :l, :email, :phone, :age, :gender, :country, :city, :street_address,
                :postal_code, 'WhatsApp', now())
        RETURNING id"""), {**d, "f": first, "l": last, "phone": phone})


def handle_form(db: Session, conv: WaConversation, msg: str) -> list[str]:
    key, question, fn = FORM[conv.form_step]
    try:
        val = fn(msg)
    except ValueError:
        return [f"Réponse invalide. {question}"]
    if key == "email" and db.scalar(text("SELECT 1 FROM customers WHERE lower(email) = :e"), {"e": val}):
        return ["Cet e-mail est déjà utilisé. Indiquez une autre adresse."]
    data = {**(conv.form_data or {}), key: val}     # toujours réassigner un nouveau dict (JSONB)
    step = conv.form_step + 1
    if step < len(FORM):
        conv.form_data, conv.form_step = data, step
        return [f"Merci ! ({step + 1}/{len(FORM)}) {FORM[step][1]}"]
    conv.customer_id = create_customer(db, conv.phone, data)
    conv.form_data, conv.state = data, "active"
    return [f"Merci {data['full_name'].split()[0]}, votre profil est enregistré ✅ Comment puis-je vous aider ?"]


# ---------- Produits : recherche + modèle de recommandation ----------
def find_products(db: Session, query: str) -> list[dict]:
    terms = re.findall(r"[a-z0-9]{3,}", (query or "").lower())[:5]
    if not terms:
        return []
    hay = "CONCAT_WS(' ', p.name, p.category, p.brand, p.department)"
    score = " + ".join(f"(CASE WHEN {hay} ILIKE :t{i} THEN 1 ELSE 0 END)" for i in range(len(terms)))
    params = {f"t{i}": f"%{t}%" for i, t in enumerate(terms)}
    seed = db.execute(text(f"""
        SELECT p.id, p.name, p.retail_price, ({score}) AS sc FROM products p
        WHERE ({score}) > 0
          AND EXISTS (SELECT 1 FROM inventory_items i WHERE i.product_id = p.id AND i.sold_at IS NULL)
        ORDER BY sc DESC, p.id LIMIT 1"""), params).mappings().first()
    if not seed:
        return []
    picks = [{"id": seed["id"], "name": seed["name"], "price": float(seed["retail_price"] or 0)}]
    try:
        recs = get_recommendations(db, int(seed["id"]), 8)["recommendations"]
    except Exception:
        log.exception("Recommandation indisponible")
        recs = []
    st = stocks(db, [r["product_id"] for r in recs])
    for r in recs:
        if st.get(r["product_id"], 0) > 0 and len(picks) < 4:
            picks.append({"id": r["product_id"], "name": r["product_name"], "price": float(r["price"])})
    return picks


# ---------- Conversation active (LLM) ----------
def build_system(db: Session, conv: WaConversation) -> str:
    s = shop(db)
    first = db.scalar(text("SELECT first_name FROM customers WHERE id = :i"), {"i": conv.customer_id}) or "client"
    return f"""Tu es l'assistant WhatsApp de la boutique « {s.get('store_name', 'notre boutique')} » ({s.get('city') or 'Maroc'}).
Ton : {s.get('whatsapp_tone', 'chaleureux')}. Devise : {s.get('currency', 'EURO')}. Client : {first}.
Règles :
- Réponds dans la langue du client (français, arabe, darija, anglais), en 1 à 3 phrases courtes, sans markdown.
- Le catalogue est en anglais. Si le client cherche un article ou demande une suggestion : intent="recommend" et product_query = 2 à 4 mots-clés EN ANGLAIS (type, couleur, genre). Ex : "red dress women". reply = courte phrase d'introduction ; la liste des produits est ajoutée automatiquement, ne l'écris pas.
- Si le client veut acheter un produit de la liste « Produits proposés » : intent="order_request" avec product_id et quantity. reply = courte phrase ; le récapitulatif est ajouté automatiquement. Si le produit ou la quantité est ambigu : intent="chat" et pose UNE question.
- Si le client renonce à acheter : intent="order_cancel".
- Sinon intent="chat" : réponds logiquement (salutations, livraison, questions générales). N'invente jamais de produit, prix, stock ou délai. Si tu ne sais pas, dis que la boutique reviendra vers lui.
- Taille et couleur ne sont pas des champs du catalogue : n'affirme jamais qu'une taille est disponible.
Produits proposés récemment : {json.dumps(conv.last_products or [], ensure_ascii=False)}"""


def history(db: Session, conv_id: int, n: int = 10) -> list[tuple[str, str]]:
    rows = db.execute(select(WaMessage.direction, WaMessage.body)
                      .where(WaMessage.conversation_id == conv_id)
                      .order_by(WaMessage.id.desc()).limit(n)).all()
    return [("user" if d == "in" else "model", b) for d, b in reversed(rows)]


def handle_active(db: Session, conv: WaConversation, msg: str) -> list[str]:
    s = shop(db)
    cur = s.get("currency") or "EURO"
    fee = float(s.get("shipping_fee") or 0)

    po = conv.pending_order
    if po:
        n = norm(msg)
        if n in YES:
            conv.pending_order = None
            try:
                oid, total = place_order(db, conv.customer_id, po["product_id"], po["qty"])
            except OrderError as e:
                return [str(e)]
            return [f"Commande #SS-{oid} confirmée ✅ Total : {total:.0f} {cur} (+ livraison {fee:.0f} {cur}). "
                    "Nous vous tiendrons informé(e) de son suivi."]
        if n in NO:
            conv.pending_order = None
            return ["Commande annulée. Puis-je vous aider pour autre chose ?"]

    try:
        out = llm.ask(build_system(db, conv), history(db, conv.id))
    except Exception:
        log.exception("Erreur Gemini")
        return ["Désolé, petit souci technique. Pouvez-vous réessayer dans un instant ?"]

    if out.intent == "recommend":
        items = find_products(db, out.product_query or "")
        if not items:
            return ["Je n'ai pas trouvé d'article correspondant en stock. Pouvez-vous préciser votre recherche ?"]
        conv.last_products = items
        lines = [f"{i}. {p['name']} — {p['price']:.0f} {cur} (réf. {p['id']})" for i, p in enumerate(items, 1)]
        return [f"{out.reply}\n\n" + "\n".join(lines) + "\n\nDites-moi lequel vous intéresse et la quantité."]

    if out.intent == "order_request":
        known = {p["id"]: p for p in (conv.last_products or [])}
        p = known.get(out.product_id)
        if not p:
            return [out.reply or "Quel produit souhaitez-vous commander ?"]
        have = stocks(db, [p["id"]]).get(p["id"], 0)
        if have < out.quantity:
            return [f"Désolé, il ne reste que {have} unité(s) de « {p['name']} »."]
        conv.pending_order = {"product_id": p["id"], "qty": out.quantity}
        total = p["price"] * out.quantity
        return [f"Récapitulatif : {out.quantity} × {p['name']} = {total:.0f} {cur} "
                f"(+ livraison {fee:.0f} {cur}).\nRépondez OUI pour confirmer ou NON pour annuler."]

    if out.intent == "order_cancel":
        conv.pending_order = None
    return [out.reply or "Je vous écoute."]


# ---------- Point d'entrée ----------
def reply(db: Session, conv: WaConversation, body: str, send: bool = True, sender: str = "ai") -> None:
    wid = None
    if send:
        try:
            wid = send_text(conv.wa_id, body)
        except Exception:
            log.exception("Envoi WhatsApp échoué (fenêtre 24 h ? token expiré ?)")
    db.add(WaMessage(conversation_id=conv.id, direction="out", sender=sender, body=body, wa_message_id=wid))
    conv.last_message_at = func.now()
    db.commit()


def process_incoming(db: Session, wa_id: str, body: str, wa_msg_id: str | None = None,
                     profile_name: str | None = None, is_text: bool = True, send: bool = True) -> None:
    conv = db.scalar(select(WaConversation).where(WaConversation.wa_id == wa_id))
    is_new = conv is None
    if is_new:
        phone = fmt_phone(wa_id)
        cid = db.scalar(text("SELECT id FROM customers WHERE phone = :p LIMIT 1"), {"p": phone})
        conv = WaConversation(wa_id=wa_id, phone=phone, profile_name=profile_name, customer_id=cid,
                              state="active" if cid else "form", form_step=0, form_data={})
        db.add(conv)
        db.flush()
    try:
        db.add(WaMessage(conversation_id=conv.id, direction="in", sender="customer", body=body,
                         wa_message_id=wa_msg_id))
        conv.last_message_at = func.now()
        db.commit()
    except IntegrityError:        # message déjà reçu (Meta renvoie en cas de retard)
        db.rollback()
        return
    if not shop(db).get("enable_whatsapp", True):
        return    # message enregistré, pas de réponse automatique
    if not is_text:
        replies = ["Je ne peux lire que les messages texte pour le moment."]
    elif conv.state == "form":
        if is_new:
            welcome = shop(db).get("welcome_message") or "Bonjour ! Bienvenue dans notre boutique."
            replies = [f"{welcome}\n\nPour créer votre profil client, j'ai besoin de quelques informations "
                       f"obligatoires ({len(FORM)} questions rapides).\n{FORM[0][1]}"]
        else:
            replies = handle_form(db, conv, body)
    else:
        replies = handle_active(db, conv, body)
    db.commit()
    for r in replies:
        reply(db, conv, r, send=send)