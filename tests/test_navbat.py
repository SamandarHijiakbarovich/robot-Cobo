import contextlib
import time

import pytest

from app.db import Baza
from app.navbat import Navbat
from tests.test_db import toliq


@contextlib.contextmanager
def soxta_sessiya():
    yield "PAGE"


class Soxta:
    def __init__(self, *natijalar):
        self.natijalar = list(natijalar)
        self.chaqiruvlar = []

    def __call__(self, page, yozuv, login, parol, gps, live, skrin_papka):
        self.chaqiruvlar.append((yozuv["id"], login, live))
        return self.natijalar.pop(0) if self.natijalar else ("topshirildi", "HTTP 201")


@pytest.fixture
def b(tmp_path):
    return Baza(tmp_path / "t.db")


def nav(b, tmp_path, fn):
    return Navbat(b, gps_fn=lambda: (37.2, 67.3), papka=tmp_path, sessiya_fn=soxta_sessiya, topshir_fn=fn)


def uchta(b):
    return [b.qosh(toliq(stir=s)) for s in ("111111111", "222222222", "333333333")]


def test_ketma_ket(b, tmp_path):
    fn = Soxta()
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    ids = uchta(b)
    assert n.qosh(ids)["qabul"] == ids
    while n.bir_sikl():
        pass
    assert [b.ol(i)["holat"] for i in ids] == ["topshirildi"] * 3 and len(fn.chaqiruvlar) == 3
    assert b.ol(ids[0])["topshirilgan"]


def test_nomalum_qayta_yuborilmaydi(b, tmp_path):
    fn = Soxta(("nomalum", "timeout"))
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    i = b.qosh(toliq())
    n.qosh([i])
    n.bir_sikl()
    assert b.ol(i)["holat"] == "nomalum"
    assert n.bir_sikl() is False and len(fn.chaqiruvlar) == 1


def test_parolsiz_kutadi(b, tmp_path):
    fn = Soxta()
    n = nav(b, tmp_path, fn)
    i = b.qosh(toliq())
    n.qosh([i])
    assert n.bir_sikl() is False
    assert b.ol(i)["holat"] == "navbatda" and fn.chaqiruvlar == []


def test_xato_keyingisiga_otadi(b, tmp_path):
    fn = Soxta(("xato", "forma xatosi"), ("topshirildi", "HTTP 201"))
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    ids = uchta(b)[:2]
    n.qosh(ids)
    while n.bir_sikl():
        pass
    assert [b.ol(i)["holat"] for i in ids] == ["xato", "topshirildi"]
    assert b.ol(ids[0])["natija"] == "forma xatosi"


def test_tayyor_emas_rad(b, tmp_path):
    n = nav(b, tmp_path, Soxta())
    i = b.qosh(toliq(manba_tel=""))
    r = n.qosh([i])
    assert r["qabul"] == [] and r["rad"][0]["id"] == i and "Telefon kiritilmagan" in r["rad"][0]["xatolar"]
    assert b.ol(i)["holat"] == "yangi"


def test_sinov_rejimi(b, tmp_path):
    fn = Soxta(("yangi", "sinov: to'ldirildi"))
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    i = b.qosh(toliq())
    n.qosh([i], live=False)
    n.bir_sikl()
    assert fn.chaqiruvlar[0][2] is False and b.ol(i)["holat"] == "yangi"


def test_qayta_ishga_tushganda_ishlanmoqda_nomalum(b, tmp_path):
    i = b.qosh(toliq())
    b.yangila(i, holat="ishlanmoqda")
    nav(b, tmp_path, Soxta())
    assert b.ol(i)["holat"] == "nomalum"


def test_fon_oqimi(b, tmp_path):
    fn = Soxta()
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    i = b.qosh(toliq())
    n.qosh([i])
    n.ishga_tushir()
    for _ in range(50):
        if b.ol(i)["holat"] == "topshirildi":
            break
        time.sleep(0.05)
    n.toxtat()
    assert b.ol(i)["holat"] == "topshirildi"


def test_chiqish_parolni_unutadi(b, tmp_path):
    n = nav(b, tmp_path, Soxta())
    n.kirish("172", "sir")
    n.chiqish()
    assert not n.kirgan and n.holat()["login"] == ""


def test_nomalum_qayta_navbatga_qoyilmaydi(b, tmp_path):
    n = nav(b, tmp_path, Soxta())
    i = b.qosh(toliq())
    b.yangila(i, holat="nomalum")
    assert n.qosh([i])["qabul"] == [] and n.qosh([i], live=False)["qabul"] == []
    assert b.ol(i)["holat"] == "nomalum"


def test_sinov_keyin_live_yoqolmaydi(b, tmp_path):
    fn = Soxta()
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    i = b.qosh(toliq())
    n.qosh([i], live=False)
    n.qosh([i], live=True)
    while n.bir_sikl():
        pass
    assert b.ol(i)["holat"] == "topshirildi" and [c[2] for c in fn.chaqiruvlar] == [True]


def test_live_oldidan_qayta_tekshiradi(b, tmp_path):
    fn = Soxta()
    n = nav(b, tmp_path, fn)
    n.kirish("172", "sir")
    i = b.qosh(toliq())
    n.qosh([i])
    b.yangila(i, manba_tel="")        # navbatga qo'yilgandan keyin buzilgan
    n.bir_sikl()
    assert fn.chaqiruvlar == [] and b.ol(i)["holat"] == "xato"
