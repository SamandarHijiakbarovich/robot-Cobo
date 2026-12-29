import io

import pymupdf as fitz
import pytest

from app.server import create_app
from tests.test_db import toliq


class SoxtaNavbat:
    def __init__(self):
        self.kirgan = False
        self.qoshildi = []

    def kirish(self, l, p):
        self.kirgan = True

    def chiqish(self):
        self.kirgan = False

    def qosh(self, ids, live=True):
        from app.db import tekshir
        rad = [{"id": i, "xatolar": x} for i in ids if (x := tekshir(self.baza.ol(i), self.baza))]
        self.qoshildi.append((ids, live))
        return {"qabul": [i for i in ids if i not in [r["id"] for r in rad]], "rad": rad}

    def holat(self):
        return {"ishlayapti": True, "joriy_id": None, "navbatda_soni": 0, "login": "172"}

    def ishga_tushir(self):
        pass


@pytest.fixture
def app(tmp_path):
    nv = SoxtaNavbat()
    a = create_app(papka=tmp_path, navbat=nv, ocr_fn=lambda rasm: {"stir": "123456789"}, fon_ocr=False)
    nv.baza = a.config["BAZA"]
    a.config["TESTING"] = True
    return a


@pytest.fixture
def c(app):
    return app.test_client()


@pytest.fixture
def kirgan(c):
    c.post("/kirish", data={"login": "172", "parol": "sir"})
    return c


def pdf3():
    doc = fitz.open()
    for _ in range(3):
        doc.new_page()
    return io.BytesIO(doc.tobytes())


def test_kirmasdan_redirect(c):
    r = c.get("/")
    assert r.status_code == 302 and "/kirish" in r.headers["Location"]


def test_kirgach_asosiy(kirgan):
    assert kirgan.get("/").status_code == 200


def test_yuklash_pdf(kirgan, app):
    r = kirgan.post("/api/yuklash", data={"fayllar": [(pdf3(), "a.pdf")]}, content_type="multipart/form-data")
    ids = r.json["ids"]
    assert len(ids) == 3
    assert app.config["BAZA"].ol(ids[0])["stir"] == "123456789"


def test_yuklash_notogri_fayl(kirgan):
    r = kirgan.post("/api/yuklash", data={"fayllar": [(io.BytesIO(b"x"), "a.docx")]}, content_type="multipart/form-data")
    assert r.json["ids"] == [] and "a.docx" in r.json["xatolar"][0]


def test_hammasiga_taqiqlangan_maydon(kirgan):
    assert kirgan.post("/api/hammasiga", json={"maydon": "stir", "qiymat": "1", "ids": [1]}).status_code == 400


def test_hammasiga_sana(kirgan, app):
    b = app.config["BAZA"]
    ids = [b.qosh(toliq(hujjat_sana="")), b.qosh(toliq(hujjat_sana=""))]
    kirgan.post("/api/hammasiga", json={"maydon": "hujjat_sana", "qiymat": "2026-12-14", "ids": ids})
    assert [b.ol(i)["hujjat_sana"] for i in ids] == ["2026-12-14"] * 2


def test_patch_topshirilganni_ozgartirmaydi(kirgan, app):
    b = app.config["BAZA"]
    i = b.qosh(toliq())
    b.yangila(i, holat="topshirildi")
    assert kirgan.patch(f"/api/yozuv/{i}", json={"stir": "999999999"}).status_code == 409


def test_patch_holatni_ozgartira_olmaydi(kirgan, app):
    b = app.config["BAZA"]
    i = b.qosh(toliq())
    kirgan.patch(f"/api/yozuv/{i}", json={"holat": "topshirildi", "manba_tel": "901234567"})
    assert b.ol(i)["holat"] == "yangi" and b.ol(i)["manba_tel"] == "901234567"


def test_topshir_tekshiruvsiz_rad(kirgan, app):
    i = app.config["BAZA"].qosh(toliq(manba_tel=""))
    r = kirgan.post("/api/topshir", json={"ids": [i]})
    assert r.json["rad"][0]["id"] == i


def test_yozuvlar_xatolar_bilan(kirgan, app):
    app.config["BAZA"].qosh(toliq(manba_tel=""))
    y = kirgan.get("/api/yozuvlar").json["yozuvlar"][0]
    assert "Telefon kiritilmagan" in y["xatolar"]


def test_ochirish(kirgan, app):
    b = app.config["BAZA"]
    i = b.qosh(toliq())
    assert kirgan.delete(f"/api/yozuv/{i}").status_code == 200 and b.ol(i) is None


def test_eksport(kirgan, app):
    app.config["BAZA"].qosh(toliq())
    r = kirgan.get("/eksport.xlsx")
    assert r.headers["Content-Type"].startswith("application/vnd.openxmlformats")


def test_sozlamalar(kirgan, app):
    kirgan.post("/sozlamalar", data={"tuman_kod": "1722210", "lat": "38.27", "lon": "67.89"})
    assert kirgan.get("/api/sozlamalar").json == {"tuman_kod": "1722210", "lat": 38.27, "lon": 67.89}


def test_hududlar(kirgan):
    h = kirgan.get("/api/hududlar").json
    assert len(h["tumanlar"]) == 15 and len(h["mahallalar"]["1722401"]) == 37


def test_nomalum_qulflangan(kirgan, app):
    b = app.config["BAZA"]
    i = b.qosh(toliq())
    b.yangila(i, holat="nomalum")
    assert kirgan.patch(f"/api/yozuv/{i}", json={"manba_tel": "901234567"}).status_code == 409
    assert kirgan.delete(f"/api/yozuv/{i}").status_code == 409


def test_nomalum_qayta_ruxsat(kirgan, app):
    b = app.config["BAZA"]
    i = b.qosh(toliq())
    b.yangila(i, holat="nomalum")
    assert kirgan.post(f"/api/yozuv/{i}/qayta").status_code == 200 and b.ol(i)["holat"] == "yangi"


def test_ocr_qotib_qolgan_tiklanadi(tmp_path):
    from app.db import Baza
    i = Baza(tmp_path / "robot.db").qosh({"holat": "ocr", "rasm": "x"})
    a = create_app(papka=tmp_path, navbat=SoxtaNavbat(), ocr_fn=lambda r: {}, fon_ocr=False)
    assert a.config["BAZA"].ol(i)["holat"] == "yangi"


def test_begona_host_rad(kirgan):
    assert kirgan.get("/api/yozuvlar", headers={"Host": "evil.example:8765"}).status_code == 403


def test_boshqa_brauzer_cookiesiz_kira_olmaydi(kirgan, app):
    begona = app.test_client()
    assert begona.get("/api/yozuvlar").status_code == 401
    assert begona.post("/api/topshir", json={"ids": [1]}).status_code == 401
