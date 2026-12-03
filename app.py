from flask import Flask, render_template, send_from_directory
import os
from datetime import datetime

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/")
def webcam():

    image_path = os.path.join(
        UPLOAD_FOLDER,
        "latest.jpg"
    )

    if os.path.exists(image_path):

        timestamp = os.path.getmtime(image_path)

        last_update = datetime.fromtimestamp(
            timestamp
        ).strftime("%d/%m/%Y %H:%M")

        image_exists = True

    else:

        last_update = "Nessuna immagine disponibile"
        image_exists = False

    return render_template(
        "webcam.html",
        last_update=last_update,
        image_exists=image_exists
    )


@app.route("/uploads/latest.jpg")
def latest_image():

    return send_from_directory(
        UPLOAD_FOLDER,
        "latest.jpg"
    )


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