
from flask import (
    Flask,
    render_template,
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


# =====================================================
# CARTELLE E CONFIGURAZIONE
# =====================================================

# VOLUME PERSISTENTE RAILWAY
UPLOAD_FOLDER = os.environ.get(
    "RAILWAY_VOLUME_MOUNT_PATH",
    "/app/data"
)

WEATHER_FILE = os.path.join(
    UPLOAD_FOLDER,
    "weather.json"
)

IMAGE_FILE = os.path.join(
    UPLOAD_FOLDER,
    "latest.jpg"
)

# CARTELLA DELLE SCIOLINE JSON
SCIOLINE_FOLDER = os.path.join(
    app.static_folder,
    "scioline"
)

API_KEY = os.environ.get(
    "API_KEY",
    "PistaAbeti2026"
)

# DATABASE VISITATORI E STORICO TEMPERATURE
DATA_FOLDER = os.environ.get(
    "RAILWAY_VOLUME_MOUNT_PATH",
    UPLOAD_FOLDER
)

DB_FILE = os.path.join(
    DATA_FOLDER,
    "visitors.db"
)

COOKIE_NAME = "pista_visitor"

ROME = ZoneInfo("Europe/Rome")

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)

os.makedirs(
    DATA_FOLDER,
    exist_ok=True
)


# =====================================================
# DATA E ORA
# =====================================================

def ora_italiana():
    return datetime.now(ROME)


def oggi():
    return ora_italiana().strftime("%Y-%m-%d")


# =====================================================
# DATABASE
# =====================================================

def connessione_db():

    conn = sqlite3.connect(
        DB_FILE,
        timeout=10
    )

    # CONTATORE VISITATORI GIORNALIERI
    conn.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            day TEXT NOT NULL,
            visitor_id TEXT NOT NULL,
            PRIMARY KEY (day, visitor_id)
        )
    """)

    # STORICO TEMPERATURE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS temperature_history (
            photo_id INTEGER PRIMARY KEY,
            recorded_at TEXT NOT NULL,
            day TEXT NOT NULL,
            temperature REAL NOT NULL,
            humidity REAL NOT NULL
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_temperature_day
        ON temperature_history (day, recorded_at)
    """)

    # VISUALIZZAZIONI GIORNALIERE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_page_views (
            day TEXT PRIMARY KEY,
            total INTEGER NOT NULL DEFAULT 0
        )
    """)

    return conn


# =====================================================
# VISITATORI GIORNALIERI
# =====================================================

def registra_visita(visitor_id):

    with connessione_db() as conn:

        conn.execute(
            """
            INSERT OR IGNORE INTO visits (day, visitor_id)
            VALUES (?, ?)
            """,
            (
                oggi(),
                visitor_id
            )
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


# =====================================================
# VISUALIZZAZIONI GIORNALIERE
# =====================================================

def registra_visualizzazione():

    with connessione_db() as conn:

        conn.execute(
            """
            INSERT INTO daily_page_views (day, total)
            VALUES (?, 1)
            ON CONFLICT(day)
            DO UPDATE SET total = total + 1
            """,
            (oggi(),)
        )


def conta_visualizzazioni():

    with connessione_db() as conn:

        risultato = conn.execute(
            """
            SELECT total
            FROM daily_page_views
            WHERE day = ?
            """,
            (oggi(),)
        ).fetchone()

    return risultato[0] if risultato else 0


# =====================================================
# STORICO VISUALIZZAZIONI ULTIMI 30 GIORNI
# =====================================================

def storico_visualizzazioni():

    from datetime import timedelta

    data_oggi = ora_italiana().date()
    data_inizio = data_oggi - timedelta(days=29)

    with connessione_db() as conn:

        righe = conn.execute(
            """
            SELECT day, total
            FROM daily_page_views
            WHERE day BETWEEN ? AND ?
            ORDER BY day ASC
            """,
            (
                data_inizio.isoformat(),
                data_oggi.isoformat()
            )
        ).fetchall()

    conteggi = {
        giorno: totale
        for giorno, totale in righe
    }

    dati = []

    for i in range(30):

        giorno = data_inizio + timedelta(days=i)
        chiave = giorno.isoformat()

        dati.append({
            "giorno": giorno.strftime("%d/%m"),
            "visualizzazioni": conteggi.get(chiave, 0)
        })

    return dati


# =====================================================
# STORICO TEMPERATURE
# =====================================================

def registra_temperatura(
    photo_id,
    temperature,
    humidity
):

    adesso = ora_italiana()

    with connessione_db() as conn:

        conn.execute(
            """
            INSERT OR IGNORE INTO temperature_history
                (
                    photo_id,
                    recorded_at,
                    day,
                    temperature,
                    humidity
                )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                photo_id,
                adesso.isoformat(),
                adesso.strftime("%Y-%m-%d"),
                temperature,
                humidity
            )
        )


def temperature_oggi():

    with connessione_db() as conn:

        righe = conn.execute(
            """
            SELECT recorded_at, temperature
            FROM temperature_history
            WHERE day = ?
            ORDER BY recorded_at ASC
            """,
            (oggi(),)
        ).fetchall()

    dati = []

    for data_ora, temperatura in righe:

        momento = datetime.fromisoformat(
            data_ora
        )

        dati.append({
            "ora": momento.strftime("%H:%M"),
            "minuti": momento.hour * 60 + momento.minute,
            "temperatura": temperatura
        })

    return dati


# =====================================================
# PAGINA PRINCIPALE WEBCAM
# =====================================================

@app.route("/")
def index():

    image_exists = os.path.isfile(
        IMAGE_FILE
    )

    last_update = "Foto non disponibile"

    temperature = None
    humidity = None
    photo_id = None

    if image_exists:

        photo_id = os.stat(
            IMAGE_FILE
        ).st_mtime_ns

        last_update = datetime.fromtimestamp(
            os.path.getmtime(IMAGE_FILE),
            tz=ROME
        ).strftime("%d/%m/%Y %H:%M")

    # LETTURA METEO ASSOCIATO ALLA FOTO
    if (
        image_exists
        and os.path.isfile(WEATHER_FILE)
    ):

        try:

            with open(
                WEATHER_FILE,
                "r",
                encoding="utf-8"
            ) as f:

                weather = json.load(f)

            if weather.get("photo_id") == photo_id:

                temperature = weather.get(
                    "temperature"
                )

                humidity = weather.get(
                    "humidity"
                )

        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError
        ):

            temperature = None
            humidity = None

    # STORICO TEMPERATURE DELLA GIORNATA
    dati_grafico = []

    try:

        dati_grafico = temperature_oggi()

    except sqlite3.Error:

        app.logger.exception(
            "Errore lettura storico temperature"
        )

    # IDENTIFICAZIONE ANONIMA DEL BROWSER
    visitor_id = request.cookies.get(
        COOKIE_NAME
    )

    nuovo_visitatore = not (
        visitor_id
        and len(visitor_id) == 64
        and all(
            c in "0123456789abcdef"
            for c in visitor_id
        )
    )

    if nuovo_visitatore:

        visitor_id = secrets.token_hex(32)

    # REGISTRA VISITATORE GIORNALIERO
    try:

        registra_visita(visitor_id)

    except sqlite3.Error:

        app.logger.exception(
            "Errore contatore visitatori"
        )

    # REGISTRA VISUALIZZAZIONE GIORNALIERA
    try:

        registra_visualizzazione()

    except sqlite3.Error:

        app.logger.exception(
            "Errore contatore visualizzazioni"
        )

    # VISUALIZZAZIONE PAGINA
    risposta = make_response(
        render_template(
            "webcam.html",
            image_exists=image_exists,
            last_update=last_update,
            temperature=temperature,
            humidity=humidity,
            dati_grafico=dati_grafico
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


# =====================================================
# PAGINA STATISTICHE
# =====================================================

@app.route("/statistiche")
def statistiche():

    try:
        totale = visitatori_oggi()

        visualizzazioni_totali = conta_visualizzazioni()

        dati_visualizzazioni = storico_visualizzazioni()

    except sqlite3.Error:
        app.logger.exception(
            "Errore lettura statistiche"
        )

        return (
            "Statistiche temporaneamente non disponibili",
            503
        )

    return render_template(
        "statistiche.html",
        totale=totale,
        visualizzazioni_totali=visualizzazioni_totali,
        dati_visualizzazioni=dati_visualizzazioni,
        data_oggi=ora_italiana().strftime("%d/%m/%Y")
    )


# =====================================================
# CARICAMENTO AUTOMATICO MARCHE SCIOLINE
# =====================================================

def carica_scioline():

    marche = {}

    if not os.path.isdir(SCIOLINE_FOLDER):
        return marche

    for nome_file in sorted(
        os.listdir(SCIOLINE_FOLDER)
    ):

        if not nome_file.lower().endswith(".json"):
            continue

        percorso = os.path.join(
            SCIOLINE_FOLDER,
            nome_file
        )

        if not os.path.isfile(percorso):
            continue

        try:

            with open(
                percorso,
                "r",
                encoding="utf-8"
            ) as f:

                dati = json.load(f)

            if not isinstance(dati, dict):
                continue

            marca = dati.get("marca")
            prodotti = dati.get("prodotti")

            if (
                not isinstance(marca, str)
                or not marca.strip()
                or not isinstance(prodotti, list)
            ):
                continue

            prodotti_validi = []

            for prodotto in prodotti:

                if not isinstance(prodotto, dict):
                    continue

                try:

                    temperatura_min = float(
                        prodotto["temperatura_min"]
                    )

                    temperatura_max = float(
                        prodotto["temperatura_max"]
                    )

                    tecnica = prodotto["tecnica"]
                    neve = prodotto["neve"]
                    sciolina = prodotto["sciolina"]

                except (
                    KeyError,
                    TypeError,
                    ValueError
                ):
                    continue

                if (
                    not math.isfinite(temperatura_min)
                    or not math.isfinite(temperatura_max)
                    or temperatura_min > temperatura_max
                    or tecnica not in (
                        "classica",
                        "skating"
                    )
                    or not isinstance(neve, str)
                    or not neve.strip()
                    or not isinstance(sciolina, str)
                    or not sciolina.strip()
                ):
                    continue

                prodotti_validi.append({
                    "tecnica": tecnica,
                    "neve": neve,
                    "temperatura_min": temperatura_min,
                    "temperatura_max": temperatura_max,
                    "sciolina": sciolina
                })

            if prodotti_validi:

                marche[
                    marca.strip()
                ] = prodotti_validi

        except (
            OSError,
            ValueError,
            TypeError
        ):

            app.logger.exception(
                "Errore caricamento scioline: %s",
                nome_file
            )

    return marche


# =====================================================
# PAGINA SCIOLINATURA
# =====================================================

@app.route("/sciolinatura")
def sciolinatura():

    temperature = None
    humidity = None

    # LETTURA METEO ASSOCIATO ALL'ULTIMA FOTO
    if (
        os.path.isfile(IMAGE_FILE)
        and os.path.isfile(WEATHER_FILE)
    ):

        try:

            photo_id = os.stat(
                IMAGE_FILE
            ).st_mtime_ns

            with open(
                WEATHER_FILE,
                "r",
                encoding="utf-8"
            ) as f:

                weather = json.load(f)

            if weather.get("photo_id") == photo_id:

                temperature = weather.get(
                    "temperature"
                )

                humidity = weather.get(
                    "humidity"
                )

        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError
        ):

            app.logger.exception(
                "Errore lettura meteo sciolinatura"
            )

    return render_template(
        "sciolinatura.html",
        temperature=temperature,
        humidity=humidity,
        marche_scioline=carica_scioline()
    )


# =====================================================
# VISUALIZZAZIONE FOTO
# =====================================================

@app.route("/uploads/latest.jpg")
def image():

    return send_from_directory(
        UPLOAD_FOLDER,
        "latest.jpg"
    )


# =====================================================
# RICEZIONE FOTO DAL RASPBERRY
# =====================================================

@app.route("/upload", methods=["POST"])
def upload():

    key = request.headers.get(
        "X-API-KEY"
    )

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


# =====================================================
# RICEZIONE TEMPERATURA E UMIDITA
# =====================================================

@app.route("/upload_weather", methods=["POST"])
def upload_weather():

    key = request.headers.get(
        "X-API-KEY"
    )

    if key != API_KEY:

        return {
            "status": "error",
            "message": "unauthorized"
        }, 401

    data = request.get_json(
        silent=True
    )

    if not isinstance(data, dict):

        return {
            "status": "error",
            "message": "invalid JSON"
        }, 400

    try:

        temperature = float(
            data["temperature"]
        )

        humidity = float(
            data["humidity"]
        )

    except (
        KeyError,
        ValueError,
        TypeError
    ):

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

    photo_id = os.stat(
        IMAGE_FILE
    ).st_mtime_ns

    weather = {
        "temperature": round(temperature, 1),
        "humidity": round(humidity),
        "photo_id": photo_id
    }

    temp_file = WEATHER_FILE + ".tmp"

    # SALVATAGGIO METEO ORIGINALE
    try:

        with open(
            temp_file,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(weather, f)

        os.replace(
            temp_file,
            WEATHER_FILE
        )

    except OSError:

        app.logger.exception(
            "Errore salvataggio meteo"
        )

        return {
            "status": "error",
            "message": "weather save failed"
        }, 500

    # REGISTRAZIONE STORICO TEMPERATURE
    # Un errore non blocca il meteo corrente.
    try:

        registra_temperatura(
            photo_id,
            weather["temperature"],
            weather["humidity"]
        )

    except sqlite3.Error:

        app.logger.exception(
            "Errore storico temperature"
        )

    return {"status": "ok"}


# =====================================================
# CONTROLLO SERVIZIO
# =====================================================

@app.route("/health")
def health():

    return {"status": "ok"}


# =====================================================
# AVVIO APPLICAZIONE
# =====================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )