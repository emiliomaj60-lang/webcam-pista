import requests

CAMERA_URL = "http://192.168.1.5/cgi-bin/api.cgi?cmd=Snap&channel=0&rs=123&user=admin&password=Clusa123"

UPLOAD_URL = "https://webcam-pista.up.railway.app/upload"

API_KEY = "PistaAbeti2026"

img = requests.get(CAMERA_URL, timeout=30)

print("Foto scaricata:", len(img.content), "byte")

r = requests.post(
    UPLOAD_URL,
    headers={
        "X-API-KEY": API_KEY
    },
    files={
        "image": (
            "latest.jpg",
            img.content,
            "image/jpeg"
        )
    },
    timeout=30
)

print(r.text)