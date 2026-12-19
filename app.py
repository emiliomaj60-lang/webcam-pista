
from flask import (
    Flask,
    render_template,
    render_template_string,
    send_from_directory,
    request,
    make_response
)

from datetime import datetime
from zoneinfo import ZoneInfo

import os
import json
import math
import sqlite3
import secrets


app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
WEATHER_FILE = os.path.join(UPLOAD_FOLDER, "weather.json")
IMAGE_FILE = os.path.join(UPLOAD_FOLDER, "latest.jpg")

API_KEY = os.environ.get("API_KEY", "PistaAbeti2026")

# DATABASE VISITATORI
DATA_FOLDER = os.environ.get(
    "RAILWAY_VOLUME_MOUNT_PATH",
    UPLOAD_FOLDER
)

DB_FILE = os.path.join(DATA_FOLDER, "visitors.db")

COOKIE_NAME = "pista_visitor"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DATA_FOLDER, exist_ok=True)


def oggi():
    return datetime.now(
        ZoneInfo("Europe/Rome")
    ).strftime("%Y-%m-%d")


def connessione_db():
    conn = sqlite3.connect(DB_FILE, timeout=10)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            day TEXT NOT NULL,
            visitor_id TEXT NOT NULL,
            PRIMARY KEY (day, visitor_id)
        )
    """)

    return conn


def registra_visita(visitor_id):
    with connessione_db() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO visits (day, visitor_id)
            VALUES (?, ?)
            """,
            (oggi(), visitor_id)
        )


def visitatori_oggi():
    with connessione_db() as conn:
        risultato = conn.execute(
            """
            SELECT COUNT(*)
            FROM visits
            WHERE day = ?
            """,
            (oggi(),)
        ).fetchone()

    return risultato[0]


# PAGINA PRINCIPALE

@app.route("/")
def index():

    image_exists = os.path.isfile(IMAGE_FILE)
    last_update = "Foto non disponibile"

    temperature = None
    humidity = None
    photo_id = None

    if image_exists:

        photo_id = os.stat(IMAGE_FILE).st_mtime_ns

        last_update = datetime.fromtimestamp(
            os.path.getmtime(IMAGE_FILE),
            tz=ZoneInfo("Europe/Rome")
        ).strftime("%d/%m/%Y %H:%M")

    # LETTURA METEO ASSOCIATO ALLA FOTO

    if image_exists and os.path.isfile(WEATHER_FILE):

        try:
            with open(
                WEATHER_FILE,
                "r",
                encoding="utf-8"
            ) as f:
                weather = json.load(f)

            if weather.get("photo_id") == photo_id:
                temperature = weather.get("temperature")
                humidity = weather.get("humidity")

        except (OSError, ValueError, TypeError, AttributeError):
            temperature = None
            humidity = None

    # IDENTIFICAZIONE ANONIMA DEL BROWSER
    visitor_id = request.cookies.get(COOKIE_NAME)

    nuovo_visitatore = not (
        visitor_id
        and len(visitor_id) == 64
        and all(c in "0123456789abcdef" for c in visitor_id)
    )

    if nuovo_visitatore:
        visitor_id = secrets.token_hex(32)

    # Il contatore non deve bloccare la webcam
    try:
        registra_visita(visitor_id)
    except sqlite3.Error:
        app.logger.exception("Errore contatore visitatori")

    risposta = make_response(
        render_template(
            "webcam.html",
            image_exists=image_exists,
            last_update=last_update,
            temperature=temperature,
            humidity=humidity
        )
    )

    if nuovo_visitatore:
        risposta.set_cookie(
            COOKIE_NAME,
            visitor_id,
            max_age=365 * 24 * 60 * 60,
            secure=True,
            httponly=True,
            samesite="Lax"
        )

    return risposta


# PAGINA STATISTICHE

@app.route("/statistiche")
def statistiche():

    try:
        totale = visitatori_oggi()

    except sqlite3.Error:
        app.logger.exception("Errore lettura statistiche")
        return "Statistiche temporaneamente non disponibili", 503

    return render_template(
        "statistiche.html",
        totale=totale,
        data_oggi=datetime.now(
            ZoneInfo("Europe/Rome")
        ).strftime("%d/%m/%Y")
    )

# VISUALIZZAZIONE FOTO

@app.route("/uploads/latest.jpg")
def image():

    return send_from_directory(
        UPLOAD_FOLDER,
        "latest.jpg"
    )


# RICEZIONE FOTO DAL RASPBERRY

@app.route("/upload", methods=["POST"])
def upload():

    key = request.headers.get("X-API-KEY")

    if key != API_KEY:
        return {
            "status": "error",
            "message": "unauthorized"
        }, 401

    file = request.files.get("image")

    if not file:
        return {
            "status": "error",
            "message": "missing image"
        }, 400

    file.save(IMAGE_FILE)

    return {"status": "ok"}


# RICEZIONE TEMPERATURA E UMIDITA

@app.route("/upload_weather", methods=["POST"])
def upload_weather():

    key = request.headers.get("X-API-KEY")

    if key != API_KEY:
        return {
            "status": "error",
            "message": "unauthorized"
        }, 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {
            "status": "error",
            "message": "invalid JSON"
        }, 400

    try:
        temperature = float(data["temperature"])
        humidity = float(data["humidity"])

    except (KeyError, ValueError, TypeError):
        return {
            "status": "error",
            "message": "invalid weather values"
        }, 400

    if (
        not math.isfinite(temperature)
        or not math.isfinite(humidity)
        or not (-60 <= temperature <= 60)
        or not (0 <= humidity <= 100)
    ):
        return {
            "status": "error",
            "message": "weather values out of range"
        }, 400

    if not os.path.isfile(IMAGE_FILE):
        return {
            "status": "error",
            "message": "missing photo"
        }, 409

    photo_id = os.stat(IMAGE_FILE).st_mtime_ns

    weather = {
        "temperature": round(temperature, 1),
        "humidity": round(humidity),
        "photo_id": photo_id
    }

    temp_file = WEATHER_FILE + ".tmp"

    try:
        with open(
            temp_file,
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(weather, f)

        os.replace(temp_file, WEATHER_FILE)

    except OSError:
        return {
            "status": "error",
            "message": "weather save failed"
        }, 500

    return {"status": "ok"}


# CONTROLLO SERVIZIO

@app.route("/health")
def health():

    return {"status": "ok"}


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )