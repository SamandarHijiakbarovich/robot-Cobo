"""Lokal veb-ilova: yuklash, tekshirish jadvali, topshirish."""
import io
import secrets
import threading
import uuid
from functools import wraps
from pathlib import Path

from flask import Flask, abort, jsonify, make_response, redirect, render_template, request, send_file, url_for
from openpyxl import Workbook

from app import hudud, ocr, sozlama
from app.db import Baza, tekshir

RUXSAT_KENGAYTMA = {".pdf", ".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff"}
TAHRIRLANADI = {"stir", "nomi", "tuman_kod", "mahalla_kod", "sabab", "q31", "faol_toxtagan", "hujjat_turi",
                "hujjat_raqam", "hujjat_sana", "manba", "manba_fio", "manba_tel"}
HAMMASIGA = {"hujjat_sana", "faol_toxtagan", "manba_tel", "q31", "sabab", "hujjat_turi", "manba"}
QULFLANGAN = {"navbatda", "ishlanmoqda", "topshirildi", "nomalum", "ocr"}
RUXSAT_HOST = {"127.0.0.1", "localhost"}
COOKIE = "kobo_robot"
EKSPORT = ["id", "stir", "nomi", "tuman", "mahalla", "sabab", "hujjat_raqam", "hujjat_sana", "manba_fio",
           "manba_tel", "holat", "natija", "topshirilgan"]


def _ocr_standart(rasm: Path) -> dict:
    return ocr.maydonlar(ocr.matn_ol(rasm))


def create_app(papka: Path | None = None, navbat=None, ocr_fn=_ocr_standart, fon_ocr: bool = True) -> Flask:
    papka = Path(papka or sozlama.data_papka())
    papka.mkdir(parents=True, exist_ok=True)
    app = Flask(__name__)
    baza = Baza(papka / "robot.db")
    if navbat is None:
        from app.navbat import Navbat

        def gps():
            s = sozlama.oqish(papka)
            return (s["lat"], s["lon"])
        navbat = Navbat(baza, gps_fn=gps, papka=papka)
        navbat.ishga_tushir()
    app.config.update(BAZA=baza, NAVBAT=navbat, PAPKA=papka, MAX_CONTENT_LENGTH=300 * 1024 * 1024, TOKEN=None)
    # Oldingi safar OCR o'rtasida yopilgan bo'lsa: qo'lda to'ldirish uchun ochib qo'yamiz
    for y in baza.royxat("ocr"):
        baza.yangila(y["id"], holat="yangi", natija="OCR tugamagan — maydonlarni rasmdan to'ldiring")

    @app.before_request
    def faqat_shu_kompyuter():
        # DNS rebinding'dan himoya: faqat 127.0.0.1 / localhost nomi bilan kelgan so'rovlar
        if request.host.split(":")[0] not in RUXSAT_HOST:
            abort(403)

    def token_togri() -> bool:
        t = app.config["TOKEN"]
        return bool(t) and secrets.compare_digest(request.cookies.get(COOKIE, ""), t)

    def kirish_kerak(f):
        @wraps(f)
        def w(*a, **k):
            if not (navbat.kirgan and token_togri()):
                if request.path.startswith("/api/"):
                    return jsonify(xato="Kirish kerak"), 401
                return redirect(url_for("kirish"))
            return f(*a, **k)
        return w

    def ocr_ishla(ids_rasm):
        tuman = sozlama.oqish(papka)["tuman_kod"]
        for i, rasm in ids_rasm:
            try:
                m = {k: v for k, v in ocr_fn(rasm).items() if v}
            except Exception as e:
                baza.yangila(i, holat="yangi", natija=f"OCR xatosi: {str(e)[:150]}")
                continue
            if not m.get("tuman_kod") and tuman:
                m["tuman_kod"] = tuman
            baza.yangila(i, holat="yangi", **m)

    # --- sahifalar ---
    @app.route("/kirish", methods=["GET", "POST"])
    def kirish():
        xato = ""
        if request.method == "POST":
            login, parol = request.form.get("login", "").strip(), request.form.get("parol", "")
            if login and parol:
                navbat.kirish(login, parol)
                app.config["TOKEN"] = secrets.token_urlsafe(24)
                s = sozlama.oqish(papka)
                r = make_response(redirect(url_for("asosiy" if s["lat"] is not None and s["tuman_kod"] else "sozlamalar")))
                r.set_cookie(COOKIE, app.config["TOKEN"], httponly=True, samesite="Strict")
                return r
            xato = "Login va parolni kiriting"
        return render_template("kirish.html", xato=xato)

    @app.route("/chiqish")
    def chiqish():
        if not token_togri():
            return redirect(url_for("kirish"))
        navbat.chiqish()
        app.config["TOKEN"] = None
        return redirect(url_for("kirish"))

    @app.route("/")
    @kirish_kerak
    def asosiy():
        return render_template("asosiy.html", login=navbat.holat().get("login", ""))

    @app.route("/sozlamalar", methods=["GET", "POST"])
    @kirish_kerak
    def sozlamalar():
        xato = ""
        if request.method == "POST":
            try:
                lat, lon = float(request.form["lat"].replace(",", ".")), float(request.form["lon"].replace(",", "."))
                if not (36 < lat < 40 and 65 < lon < 70):
                    raise ValueError
                sozlama.yozish(papka, request.form["tuman_kod"], lat, lon)
                return redirect(url_for("asosiy"))
            except (KeyError, ValueError):
                xato = "Koordinata noto'g'ri. Masalan: 37.244323 va 67.316799"
        return render_template("sozlamalar.html", s=sozlama.oqish(papka), tumanlar=hudud.tumanlar(), xato=xato)

    # --- API ---
    @app.get("/api/sozlamalar")
    @kirish_kerak
    def api_sozlamalar():
        return jsonify(sozlama.oqish(papka))

    @app.get("/api/hududlar")
    @kirish_kerak
    def api_hududlar():
        t = hudud.tumanlar()
        return jsonify(tumanlar=t, mahallalar={x["kod"]: hudud.mahallalar(x["kod"]) for x in t})

    @app.post("/api/yuklash")
    @kirish_kerak
    def api_yuklash():
        ids, xatolar, navbat_ocr = [], [], []
        for f in request.files.getlist("fayllar"):
            ext = Path(f.filename or "").suffix.lower()
            if ext not in RUXSAT_KENGAYTMA:
                xatolar.append(f"{f.filename}: bu turdagi fayl qabul qilinmaydi (PDF, JPG, PNG, HEIC)")
                continue
            kod = uuid.uuid4().hex[:8]
            asl = papka / "yuklangan" / f"{kod}{ext}"
            asl.parent.mkdir(parents=True, exist_ok=True)
            f.save(asl)
            try:
                rasmlar = ocr.sahifalar(asl, papka / "rasmlar" / kod)
            except Exception as e:
                xatolar.append(f"{f.filename}: ochib bo'lmadi ({str(e)[:100]})")
                continue
            for r in rasmlar:
                i = baza.qosh({"fayl": f.filename, "rasm": str(r), "holat": "ocr"})
                ids.append(i)
                navbat_ocr.append((i, r))
        if fon_ocr:
            threading.Thread(target=ocr_ishla, args=(navbat_ocr,), daemon=True).start()
        else:
            ocr_ishla(navbat_ocr)
        return jsonify(ids=ids, xatolar=xatolar)

    @app.get("/api/yozuvlar")
    @kirish_kerak
    def api_yozuvlar():
        out = []
        for y in baza.royxat():
            y["xatolar"] = tekshir(y, baza) if y["holat"] in ("yangi", "xato") else []
            y.pop("rasm", None)
            out.append(y)
        return jsonify(yozuvlar=out, holat=navbat.holat())

    @app.patch("/api/yozuv/<int:i>")
    @kirish_kerak
    def api_patch(i):
        y = baza.ol(i) or abort(404)
        if y["holat"] in QULFLANGAN:
            return jsonify(xato="Bu yozuvni o'zgartirib bo'lmaydi"), 409
        d = {k: str(v).strip() for k, v in (request.json or {}).items() if k in TAHRIRLANADI}
        if "tuman_kod" in d and d["tuman_kod"] != y["tuman_kod"]:
            d.setdefault("mahalla_kod", "")
        baza.yangila(i, **d)
        return jsonify(ok=True)

    @app.post("/api/yozuv/<int:i>/qayta")
    @kirish_kerak
    def api_qayta(i):
        """Xodim Kobo'da yozuv yo'qligini tekshirgach, 'noma'lum'ni qayta topshirishga ochadi."""
        y = baza.ol(i) or abort(404)
        if y["holat"] != "nomalum":
            return jsonify(xato="Faqat 'noma'lum' yozuv uchun"), 409
        baza.yangila(i, holat="yangi", natija="Xodim: Kobo'da topilmadi, qayta topshirishga ochildi")
        return jsonify(ok=True)

    @app.delete("/api/yozuv/<int:i>")
    @kirish_kerak
    def api_ochir(i):
        y = baza.ol(i) or abort(404)
        if y["holat"] in QULFLANGAN:
            return jsonify(xato="Bu yozuvni o'chirib bo'lmaydi"), 409
        baza.ochir(i)
        return jsonify(ok=True)

    @app.post("/api/hammasiga")
    @kirish_kerak
    def api_hammasiga():
        d = request.json or {}
        if d.get("maydon") not in HAMMASIGA:
            return jsonify(xato="Bu maydonni hammasiga qo'llab bo'lmaydi"), 400
        n = 0
        for i in d.get("ids", []):
            y = baza.ol(int(i))
            if y and y["holat"] not in QULFLANGAN:
                baza.yangila(y["id"], **{d["maydon"]: str(d.get("qiymat", "")).strip()})
                n += 1
        return jsonify(ozgardi=n)

    @app.post("/api/topshir")
    @kirish_kerak
    def api_topshir():
        return jsonify(navbat.qosh([int(i) for i in (request.json or {}).get("ids", [])], live=True))

    @app.post("/api/sinov")
    @kirish_kerak
    def api_sinov():
        return jsonify(navbat.qosh([int(i) for i in (request.json or {}).get("ids", [])], live=False))

    @app.get("/rasm/<int:i>")
    @kirish_kerak
    def rasm(i):
        y = baza.ol(i) or abort(404)
        p = Path(y["rasm"]).resolve()
        if papka.resolve() not in p.parents or not p.exists():
            abort(404)
        return send_file(p)

    @app.get("/eksport.xlsx")
    @kirish_kerak
    def eksport():
        wb = Workbook()
        ws = wb.active
        ws.append(EKSPORT)
        tumanlar = {t["kod"]: t["nom"] for t in hudud.tumanlar()}
        for y in baza.royxat():
            mah = hudud.mahallalar(y["tuman_kod"]).get(y["mahalla_kod"], "")
            row = {**y, "tuman": tumanlar.get(y["tuman_kod"], ""), "mahalla": mah}
            ws.append([row.get(k, "") for k in EKSPORT])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return send_file(buf, download_name="kobo_robot.xlsx", as_attachment=True,
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    return app
