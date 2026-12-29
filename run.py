"""Kobo Robot: lokal serverni ishga tushiradi va brauzerda ochadi."""
import threading
import webbrowser

from app.server import create_app

MANZIL = "http://127.0.0.1:8765"

if __name__ == "__main__":
    app = create_app()
    threading.Timer(1.5, lambda: webbrowser.open(MANZIL)).start()
    print(f"Kobo Robot ishlayapti: {MANZIL}  (to'xtatish uchun bu oynani yoping)")
    app.run(host="127.0.0.1", port=8765, threaded=True)
