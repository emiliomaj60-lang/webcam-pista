from flask import Flask, render_template, send_from_directory
from datetime import datetime
import os

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/")
def index():

    image_file = os.path.join(
        UPLOAD_FOLDER,
        "latest.jpg"
    )

    image_exists = os.path.exists(image_file)

    if image_exists:

        last_update = datetime.fromtimestamp(
            os.path.getmtime(image_file)
        ).strftime("%d/%m/%Y %H:%M")

    else:

        last_update = "Foto non disponibile"

    return render_template(
        "webcam.html",
        image_exists=image_exists,
        last_update=last_update
    )


@app.route("/uploads/latest.jpg")
def image():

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