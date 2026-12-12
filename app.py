from flask import (
    Flask,
    render_template,
    send_from_directory,
    request
)

from datetime import datetime
from zoneinfo import ZoneInfo

import os


app = Flask(__name__)

UPLOAD_FOLDER = "uploads"

API_KEY = "PistaAbeti2026"

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)


@app.route("/")
def index():

    image_file = os.path.join(
        UPLOAD_FOLDER,
        "latest.jpg"
    )

    image_exists = os.path.exists(
        image_file
    )

    if image_exists:

        last_update = datetime.fromtimestamp(
            os.path.getmtime(image_file),
            tz=ZoneInfo("Europe/Rome")
        ).strftime(
            "%d/%m/%Y %H:%M"
        )

    else:

        last_update = (
            "Foto non disponibile"
        )

    return render_template(
        "webcam.html",
        image_exists=image_exists,
        last_update=last_update
    )


@app.route(
    "/uploads/latest.jpg"
)
def image():

    return send_from_directory(
        UPLOAD_FOLDER,
        "latest.jpg"
    )


@app.route(
    "/upload",
    methods=["POST"]
)
def upload():

    key = request.headers.get(
        "X-API-KEY"
    )

    if key != API_KEY:

        return {
            "status": "error",
            "message": "unauthorized"
        }, 401

    file = request.files.get(
        "image"
    )

    if not file:

        return {
            "status": "error",
            "message": "missing image"
        }, 400

    file.save(
        os.path.join(
            UPLOAD_FOLDER,
            "latest.jpg"
        )
    )

    return {
        "status": "ok"
    }


@app.route("/health")
def health():

    return {
        "status": "ok"
    }


if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000
    )