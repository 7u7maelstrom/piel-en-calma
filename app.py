"""Piel en Calma: sitio educativo y solicitud de citas con checkout alojado.

Los datos de tarjeta se capturan únicamente en Mercado Pago Checkout Pro.
Este servidor no recibe ni almacena números de tarjeta ni códigos CVV.
"""
from __future__ import annotations

import os
import re
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "bookings.sqlite3")))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
try:
    APP_TIMEZONE = ZoneInfo(os.environ.get("APP_TIMEZONE", "America/Mexico_City"))
except Exception:
    APP_TIMEZONE = ZoneInfo("America/Mexico_City")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "").strip() or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=(
        os.environ.get("COOKIE_SECURE", "false").strip().lower() == "true"
        or os.environ.get("MP_MODE", "test").strip().lower() == "production"
    ),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
    JSON_AS_ASCII=False,
    MAX_CONTENT_LENGTH=24 * 1024,
)

SKIN_TYPES = {"normal", "seca", "grasa", "mixta", "sensible"}
GOALS = {"equilibrio", "hidratacion", "textura", "marcas"}
APPOINTMENT_SERVICE = "Orientación y cuidado de la piel"
APPOINTMENT_DURATION_MINUTES = 30
DEFAULT_TIME_SLOTS = ["09:00", "10:00", "11:00", "12:00", "13:00", "15:00", "16:00", "17:00"]


def appointment_price() -> Decimal | None:
    raw = os.environ.get("CITA_PRECIO_MXN", "350.00").strip() or "350.00"
    try:
        value = Decimal(raw).quantize(Decimal("0.01"))
        return value if value > 0 else None
    except (InvalidOperation, ValueError):
        return None


def configured_time_slots() -> list[str]:
    raw = os.environ.get("CITA_HORARIOS", "")
    slots = [part.strip() for part in raw.split(",") if part.strip()] if raw else DEFAULT_TIME_SLOTS
    valid: list[str] = []
    for slot in slots:
        try:
            datetime.strptime(slot, "%H:%M")
            if slot not in valid:
                valid.append(slot)
        except ValueError:
            continue
    return sorted(valid)


def payment_configuration() -> tuple[str, bool]:
    """Habilita checkout solo con credenciales correctas, HTTPS, privacidad y DB persistente."""
    mode = os.environ.get("MP_MODE", "test").strip().lower()
    token = os.environ.get("MP_ACCESS_TOKEN", "").strip()
    webhook_secret = os.environ.get("MP_WEBHOOK_SECRET", "").strip()
    base_url = os.environ.get("PUBLIC_BASE_URL", "").strip()
    parsed = urlparse(base_url) if base_url else None
    valid_base = bool(
        parsed
        and parsed.scheme == "https"
        and parsed.hostname
        and not parsed.username
        and not parsed.password
    )
    # Mercado Pago usa el prefijo APP_USR también para Access Tokens de prueba.
    # El entorno se selecciona explícitamente con MP_MODE y con la credencial
    # correspondiente copiada desde la pestaña Prueba o Producción.
    valid_mode = mode in {"test", "production"}
    valid_token = token.startswith("APP_USR") and valid_mode

    # Acepta el nombre usado en versiones anteriores y el nombre del .env.example.
    privacy_published = (
        os.environ.get("PRIVACY_NOTICE_READY", "false").strip().lower() == "true"
        or os.environ.get("AVISO_PRIVACIDAD_PUBLICADO", "false").strip().lower() == "true"
    )
    secret_ready = len(os.environ.get("SECRET_KEY", "").strip()) >= 32
    db_url = os.environ.get("DATABASE_URL", "").strip()
    db_scheme = urlparse(db_url).scheme.lower() if db_url else ""
    persistent_postgres = db_scheme in {"postgres", "postgresql"}
    storage_confirmed = os.environ.get("PERSISTENT_STORAGE_CONFIRMED", "false").strip().lower() == "true"

    ready = bool(
        valid_token
        and webhook_secret
        and appointment_price()
        and valid_base
        and privacy_published
        and secret_ready
        and persistent_postgres
        and storage_confirmed
    )
    return mode, ready


def get_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


class PostgresConnectionAdapter:
    """Adapta los placeholders ? del código compartido a %s de psycopg."""
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql: str, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)


@contextmanager
def get_db():
    """Usa PostgreSQL si DATABASE_URL está configurada; SQLite queda para desarrollo local."""
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Instala psycopg[binary] para usar PostgreSQL.") from exc

        if database_url.startswith("postgres://"):
            database_url = "postgresql://" + database_url[len("postgres://"):]
        parsed = urlparse(database_url)
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query.setdefault("sslmode", "require")
        database_url = urlunparse(parsed._replace(query=urlencode(query)))
        conn = psycopg.connect(database_url, row_factory=dict_row, connect_timeout=12)
        try:
            yield PostgresConnectionAdapter(conn)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    using_postgres = bool(os.environ.get("DATABASE_URL", "").strip())
    with get_db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS appointments (
                id TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                service TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                appointment_time TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL DEFAULT 30,
                price_mxn TEXT NOT NULL,
                status TEXT NOT NULL,
                mp_order_id TEXT UNIQUE,
                mp_order_status TEXT,
                created_at TEXT NOT NULL
            )"""
        )
        if using_postgres:
            columns = {
                row["column_name"]
                for row in conn.execute(
                    """SELECT column_name FROM information_schema.columns
                       WHERE table_schema = current_schema() AND table_name = 'appointments'"""
                ).fetchall()
            }
            if "duration_minutes" not in columns:
                conn.execute(
                    "ALTER TABLE appointments ADD COLUMN IF NOT EXISTS duration_minutes INTEGER NOT NULL DEFAULT 30"
                )
        else:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(appointments)").fetchall()}
            if "duration_minutes" not in columns:
                conn.execute("ALTER TABLE appointments ADD COLUMN duration_minutes INTEGER NOT NULL DEFAULT 30")
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking_per_slot
               ON appointments(appointment_date, appointment_time)
               WHERE status IN ('pending_payment', 'paid')"""
        )


def expire_old_pending(conn: sqlite3.Connection) -> None:
    cutoff = (datetime.now(APP_TIMEZONE) - timedelta(minutes=30)).isoformat(timespec="seconds")
    conn.execute(
        "UPDATE appointments SET status='expired' WHERE status='pending_payment' AND created_at < ?",
        (cutoff,),
    )


def get_order_from_mercadopago(order_id: str) -> dict:
    token = os.environ.get("MP_ACCESS_TOKEN", "").strip()
    if not token:
        raise RuntimeError("No está configurado el Access Token de Mercado Pago.")
    response = requests.get(
        f"https://api.mercadopago.com/v1/orders/{order_id}",
        headers={"Authorization": f"Bearer {token}", "accept": "application/json"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def apply_verified_order_status(order: dict) -> None:
    """Actualiza una cita solo si referencia, moneda e importe coinciden con la API."""
    order_id = str(order.get("id", ""))
    if not order_id:
        return

    with get_db() as conn:
        booking = conn.execute(
            "SELECT id, price_mxn, status FROM appointments WHERE mp_order_id=?",
            (order_id,),
        ).fetchone()
        if not booking:
            app.logger.warning("Orden verificada sin cita asociada: %s", order_id)
            return

        try:
            expected_total = Decimal(str(booking["price_mxn"])).quantize(Decimal("0.01"))
            order_total = Decimal(str(order.get("total_amount", "0"))).quantize(Decimal("0.01"))
            amount_paid = Decimal(str(order.get("total_paid_amount", "0"))).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError, ValueError):
            app.logger.warning("Importes inválidos en la orden %s", order_id)
            return

        if (
            str(order.get("external_reference", "")) != booking["id"]
            or str(order.get("currency", "")).upper() != "MXN"
            or order_total != expected_total
        ):
            app.logger.error("No coincide la referencia, moneda o importe de la orden %s", order_id)
            return

        order_status = str(order.get("status", "")).lower()
        detail = str(order.get("status_detail", "")).lower()
        if order_status == "processed" and detail == "accredited" and amount_paid >= expected_total:
            conn.execute(
                """UPDATE appointments SET status='paid', mp_order_status=?
                   WHERE mp_order_id=? AND status='pending_payment'""",
                (order_status, order_id),
            )
        elif order_status in {"canceled", "cancelled", "expired", "failed"}:
            conn.execute(
                """UPDATE appointments SET status='payment_failed', mp_order_status=?
                   WHERE mp_order_id=? AND status='pending_payment'""",
                (order_status, order_id),
            )
        elif order_status == "refunded":
            conn.execute(
                "UPDATE appointments SET status='refunded', mp_order_status=? WHERE mp_order_id=?",
                (order_status, order_id),
            )


def booking_public_state(booking: sqlite3.Row | None) -> tuple[str, str]:
    if not booking:
        return "unknown", "No encontramos la referencia de esta cita."
    state = str(booking["status"])
    if state == "paid":
        return state, "El pago aparece acreditado. Tu solicitud quedó registrada; la persona responsable del servicio deberá confirmar los detalles del horario."
    if state in {"payment_failed", "payment_error", "expired", "refunded"}:
        return state, "El pago no quedó confirmado. No consideres la cita reservada; puedes revisar otro horario con la persona responsable del servicio."
    return state, "Estamos esperando la confirmación segura del pago. La cita no se considera confirmada hasta que el proveedor informe que el importe fue acreditado."


@app.before_request
def protect_appointment_creation():
    if request.method == "POST" and request.path == "/api/citas/crear":
        expected = session.get("csrf_token", "")
        received = request.headers.get("X-CSRF-Token", "")
        if not expected or not received or not secrets.compare_digest(expected, received):
            return jsonify({"error": "La sesión del formulario venció. Recarga la página e inténtalo otra vez."}), 400


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; "
        "script-src 'self'; connect-src 'self'; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'none'"
    )
    if request.path.startswith(("/api/citas", "/pago/", "/webhooks/")):
        response.headers["Cache-Control"] = "private, no-store, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


@app.get("/")
def home():
    mode, payment_ready = payment_configuration()
    price = appointment_price()
    session.permanent = True
    return render_template(
        "index.html",
        booking_enabled=payment_ready,
        booking_price=f"${price:,.2f} MXN" if price else None,
        booking_service=APPOINTMENT_SERVICE,
        booking_duration=APPOINTMENT_DURATION_MINUTES,
        payment_mode=mode,
        csrf_token=get_csrf_token(),
    )


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/api/rutina")
def generate_routine():
    data = request.get_json(silent=True) or {}
    skin_type = str(data.get("tipo", "normal")).strip().lower()
    goal = str(data.get("objetivo", "equilibrio")).strip().lower()
    if skin_type not in SKIN_TYPES or goal not in GOALS:
        return jsonify({"error": "Selecciona una opción válida para crear tu guía."}), 400

    cleanser = {
        "normal": "Limpia con un producto suave, sin tallar.",
        "seca": "Elige un limpiador suave y evita que la piel quede tirante.",
        "grasa": "Usa un limpiador suave; lavar más veces no elimina mejor la grasa.",
        "mixta": "Limpia suavemente todo el rostro, sin frotar las zonas brillantes.",
        "sensible": "Prioriza un limpiador sin fragancia y prueba cualquier producto nuevo poco a poco.",
    }[skin_type]
    moisturizer = {
        "seca": "Prefiere una crema hidratante sencilla y sin fragancia.",
        "grasa": "Prueba una hidratante ligera; la piel grasa también necesita hidratación.",
        "mixta": "Usa una hidratante ligera y ajusta la cantidad según cómo se sienta tu piel.",
        "sensible": "Busca una fórmula sencilla, sin fragancia, y suspende si causa irritación.",
        "normal": "Mantén una hidratante que resulte cómoda y no irrite.",
    }[skin_type]
    focus = {
        "equilibrio": "Mantén pocos pasos constantes antes de añadir otros productos.",
        "hidratacion": "Aplica la hidratante después de limpiar, cuando la piel aún se siente ligeramente húmeda.",
        "textura": "Evita tallar o exfoliar de más. Si quieres probar un exfoliante, introduce solo uno y sigue su etiqueta.",
        "marcas": "El protector solar ayuda a evitar que algunas manchas se oscurezcan; las cicatrices y estrías no suelen desaparecer por completo con cremas.",
    }[goal]
    return jsonify({
        "tipo": skin_type.capitalize(),
        "objetivo": goal.replace("hidratacion", "hidratación").capitalize(),
        "manana": [cleanser, moisturizer, "Termina con protector solar de amplio espectro SPF 30 o superior; reaplica según la etiqueta y la exposición."],
        "noche": ["Retira suavemente el sudor, la suciedad y el protector solar.", moisturizer, focus],
        "nota": "Guía educativa general, no un diagnóstico. Si hay dolor, irritación persistente, cicatrices elevadas o una preocupación que te afecta, consulta a un profesional de salud o dermatología.",
    })


@app.get("/api/citas/config")
def appointment_config():
    mode, ready = payment_configuration()
    price = appointment_price()
    return jsonify({
        "payment_ready": ready,
        "price": str(price) if price else None,
        "currency": "MXN",
        "payment_mode": mode,
        "service": APPOINTMENT_SERVICE,
        "duration_minutes": APPOINTMENT_DURATION_MINUTES,
    })


@app.get("/api/citas/horarios")
def appointment_slots():
    selected_date = request.args.get("fecha", "")
    try:
        parsed_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Selecciona una fecha válida."}), 400

    today = datetime.now(APP_TIMEZONE).date()
    if parsed_date < today or parsed_date > today + timedelta(days=90):
        return jsonify({"horarios": []})

    with get_db() as conn:
        expire_old_pending(conn)
        booked = {
            row["appointment_time"]
            for row in conn.execute(
                """SELECT appointment_time FROM appointments
                   WHERE appointment_date=? AND status IN ('pending_payment','paid')""",
                (selected_date,),
            ).fetchall()
        }

    available = [slot for slot in configured_time_slots() if slot not in booked]
    if parsed_date == today:
        current_time = datetime.now(APP_TIMEZONE).strftime("%H:%M")
        available = [slot for slot in available if slot > current_time]
    return jsonify({"horarios": available})


@app.post("/api/citas/crear")
def create_appointment():
    _, ready = payment_configuration()
    price = appointment_price()
    if not ready or price is None:
        return jsonify({"error": "Los pagos aún no están habilitados. La persona adulta titular del servicio debe completar las credenciales comerciales, HTTPS, el aviso de privacidad y una base PostgreSQL persistente."}), 503

    data = request.get_json(silent=True) or {}
    name = re.sub(r"\s+", " ", str(data.get("name", "")).strip())
    email = str(data.get("email", "")).strip().lower()
    selected_date = str(data.get("date", "")).strip()
    selected_time = str(data.get("time", "")).strip()

    if data.get("adult_confirmation") is not True:
        return jsonify({"error": "La reservación y el pago deben realizarlos una persona adulta o su madre, padre o tutor."}), 400
    if data.get("privacy_confirmation") is not True:
        return jsonify({"error": "Confirma que has leído el aviso de privacidad antes de continuar."}), 400
    if len(name) < 2 or len(name) > 80:
        return jsonify({"error": "Escribe un nombre de 2 a 80 caracteres."}), 400
    if len(email) > 120 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify({"error": "Escribe un correo electrónico válido."}), 400

    try:
        appt_date = datetime.strptime(selected_date, "%Y-%m-%d").date()
        datetime.strptime(selected_time, "%H:%M")
    except ValueError:
        return jsonify({"error": "Selecciona una fecha y horario válidos."}), 400

    now = datetime.now(APP_TIMEZONE)
    if appt_date < now.date() or appt_date > now.date() + timedelta(days=90):
        return jsonify({"error": "La cita debe ser hoy o en los próximos 90 días."}), 400
    if selected_time not in configured_time_slots():
        return jsonify({"error": "Ese horario no está disponible."}), 400
    if appt_date == now.date() and selected_time <= now.strftime("%H:%M"):
        return jsonify({"error": "Elige un horario posterior a la hora actual."}), 400

    booking_id = uuid.uuid4().hex
    created_at = now.isoformat(timespec="seconds")
    try:
        with get_db() as conn:
            expire_old_pending(conn)
            conn.execute(
                """INSERT INTO appointments
                   (id, customer_name, customer_email, service, appointment_date, appointment_time, duration_minutes, price_mxn, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment', ?)""",
                (booking_id, name, email, APPOINTMENT_SERVICE, selected_date, selected_time, APPOINTMENT_DURATION_MINUTES, str(price), created_at),
            )
    except Exception as exc:
        # SQLite y PostgreSQL informan de forma distinta una restricción UNIQUE.
        if isinstance(exc, sqlite3.IntegrityError) or getattr(exc, "sqlstate", None) == "23505":
            return jsonify({"error": "Ese horario acaba de ocuparse. Selecciona otro."}), 409
        raise

    base_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    success_url = f"{base_url}/pago/resultado?booking_id={booking_id}&result=success"
    failure_url = f"{base_url}/pago/resultado?booking_id={booking_id}&result=failed"
    pending_url = f"{base_url}/pago/resultado?booking_id={booking_id}&result=pending"
    order_payload = {
        "type": "online",
        "processing_mode": "manual",
        "expiration_time": "PT30M",
        "total_amount": f"{price:.2f}",
        "external_reference": booking_id,
        "description": f"{APPOINTMENT_SERVICE} ({APPOINTMENT_DURATION_MINUTES} minutos)",
        "payer": {"email": email},
        "items": [{"title": f"{APPOINTMENT_SERVICE} · {APPOINTMENT_DURATION_MINUTES} minutos", "quantity": 1, "unit_price": f"{price:.2f}"}],
        "config": {"online": {
            "success_url": success_url,
            "failure_url": failure_url,
            "pending_url": pending_url,
            "auto_return": "approved",
        }},
    }
    token = os.environ.get("MP_ACCESS_TOKEN", "").strip()
    try:
        response = requests.post(
            "https://api.mercadopago.com/v1/orders",
            json=order_payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-Idempotency-Key": booking_id,
            },
            timeout=20,
        )
        response.raise_for_status()
        order = response.json()
        checkout_url = str(order.get("checkout_url", ""))
        parsed_checkout = urlparse(checkout_url)
        checkout_host = (parsed_checkout.hostname or "").lower()
        trusted_domains = ("mercadopago.com", "mercadopago.com.mx")
        trusted_host = any(
            checkout_host == domain or checkout_host.endswith("." + domain)
            for domain in trusted_domains
        )
        if parsed_checkout.scheme != "https" or not trusted_host:
            raise ValueError("La pasarela devolvió una dirección de pago no válida.")
        order_id = str(order.get("id", ""))
        if not order_id:
            raise ValueError("La pasarela no devolvió el identificador de la orden.")
        with get_db() as conn:
            conn.execute("UPDATE appointments SET mp_order_id=? WHERE id=?", (order_id, booking_id))
        return jsonify({"checkout_url": checkout_url}), 200
    except (requests.RequestException, ValueError, KeyError) as exc:
        app.logger.warning("No se pudo crear checkout para cita %s: %s", booking_id, exc)
        with get_db() as conn:
            conn.execute("UPDATE appointments SET status='payment_error' WHERE id=?", (booking_id,))
        return jsonify({"error": "No fue posible iniciar el pago. No se realizó ningún cobro; inténtalo más tarde."}), 502


@app.get("/api/citas/estado/<booking_id>")
def appointment_status(booking_id: str):
    if not re.fullmatch(r"[a-f0-9]{32}", booking_id):
        return jsonify({"error": "Referencia inválida."}), 404
    with get_db() as conn:
        booking = conn.execute("SELECT * FROM appointments WHERE id=?", (booking_id,)).fetchone()
    if booking and booking["mp_order_id"] and booking["status"] == "pending_payment":
        try:
            verified_order = get_order_from_mercadopago(booking["mp_order_id"])
            apply_verified_order_status(verified_order)
        except (requests.RequestException, RuntimeError, ValueError):
            app.logger.info("La verificación de orden %s se completará mediante Webhook.", booking["mp_order_id"])
    with get_db() as conn:
        booking = conn.execute("SELECT * FROM appointments WHERE id=?", (booking_id,)).fetchone()
    state, message = booking_public_state(booking)
    return jsonify({"state": state, "message": message})


@app.get("/pago/resultado")
def payment_result():
    booking_id = request.args.get("booking_id", "")
    if not re.fullmatch(r"[a-f0-9]{32}", booking_id):
        return render_template(
            "payment_result.html",
            state="unknown",
            message="No encontramos la referencia de esta cita.",
            booking_id="",
        ), 404

    with get_db() as conn:
        booking = conn.execute("SELECT * FROM appointments WHERE id=?", (booking_id,)).fetchone()
    if booking and booking["mp_order_id"] and booking["status"] == "pending_payment":
        try:
            verified_order = get_order_from_mercadopago(booking["mp_order_id"])
            apply_verified_order_status(verified_order)
        except (requests.RequestException, RuntimeError, ValueError):
            app.logger.info("La verificación de orden %s se completará mediante Webhook.", booking["mp_order_id"])
    with get_db() as conn:
        booking = conn.execute("SELECT * FROM appointments WHERE id=?", (booking_id,)).fetchone()
    state, message = booking_public_state(booking)
    return render_template(
        "payment_result.html", state=state, message=message, booking_id=booking_id
    )


@app.post("/webhooks/mercadopago")
def mercadopago_webhook():
    secret = os.environ.get("MP_WEBHOOK_SECRET", "").strip()
    if not secret:
        return "Webhook secret not configured", 503

    data_id = request.args.get("data.id")
    x_signature = request.headers.get("x-signature")
    x_request_id = request.headers.get("x-request-id")
    if not data_id:
        return "Missing order id", 400

    try:
        from mercadopago.webhook import WebhookSignatureValidator, InvalidWebhookSignatureError
        WebhookSignatureValidator.validate(x_signature, x_request_id, data_id, secret)
    except ImportError:
        app.logger.error("Falta instalar el SDK de Mercado Pago para validar Webhooks.")
        return "Webhook validator unavailable", 503
    except Exception as exc:
        app.logger.warning("Webhook de Mercado Pago rechazado: %s", exc)
        return "Invalid webhook signature", 401

    try:
        order = get_order_from_mercadopago(data_id)
        apply_verified_order_status(order)
    except (requests.RequestException, RuntimeError, ValueError) as exc:
        app.logger.warning("No se pudo verificar la orden recibida por webhook: %s", exc)
        return "Order verification failed", 503
    return "", 200


init_db()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
