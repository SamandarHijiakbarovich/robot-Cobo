import pytest

from app.db import Baza, tekshir


@pytest.fixture
def b(tmp_path):
    return Baza(tmp_path / "t.db")


def toliq(**o):
    y = dict(stir="312672108", nomi="BARAKA", tuman_kod="1722401", mahalla_kod="203607612",
             sabab="06", q31="faol_emas", faol_toxtagan="2025-07-01", hujjat_turi="Ma'lumotnoma",
             hujjat_raqam="5", hujjat_sana="2026-12-14", manba="mahalla_raisi",
             manba_fio="J.Xudoyberdiev", manba_tel="986543536", rasm="x.jpg")
    y.update(o)
    return y


def test_bosh_maydonlar(b):
    xato = set(tekshir({"stir": "123"}, b))
    assert xato >= {"STIR 9 ta raqam bo'lishi kerak", "Telefon kiritilmagan", "Hujjat raqami kiritilmagan",
                    "Hujjat sanasi kiritilmagan", "Faoliyat to'xtagan sana kiritilmagan", "3.1 tanlanmagan"}


def test_tel_format(b):
    assert "Telefon noto'g'ri" in tekshir(toliq(manba_tel="12345"), b)


def test_tel_998(b):
    assert tekshir(toliq(manba_tel="+998986543536"), b) == []


def test_tayyor(b):
    assert tekshir(toliq(), b) == []


def test_takror_stir(b):
    i = b.qosh(toliq())
    b.yangila(i, holat="topshirildi")
    assert "Bu STIR avval topshirilgan" in tekshir(toliq(), b)


def test_ozi_takror_emas(b):
    i = b.qosh(toliq())
    assert tekshir(b.ol(i), b) == []


def test_fio_lotin(b):
    assert "F.I.Sh. lotin harflarida bo'lsin" in tekshir(toliq(manba_fio="Ж.Худойбердиев"), b)


def test_sana_format(b):
    assert "Hujjat sanasi noto'g'ri (kk.oo.yyyy)" in tekshir(toliq(hujjat_sana="14/12"), b)


def test_qosh_ol_yangila(b):
    i = b.qosh(toliq())
    assert b.ol(i)["holat"] == "yangi" and b.ol(i)["hujjat_turi"] == "Ma'lumotnoma"
    b.yangila(i, holat="navbatda")
    assert [y["id"] for y in b.royxat("navbatda")] == [i]


def test_royxatda_takror(b):
    a = b.qosh(toliq())
    c = b.qosh(toliq())
    assert f"STIR ro'yxatda takrorlangan (#{a})" in tekshir(b.ol(c), b)
    assert tekshir(b.ol(a), b) == []
