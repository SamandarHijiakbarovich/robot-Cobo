import json

from app.forma import qiymatlar, skrin_qiymatlari_redakt
from tests.test_db import toliq


def test_qiymatlar_tuman():
    v = qiymatlar(toliq(tuman_kod="1722210", mahalla_kod="X"), "l", "p", (1, 2))
    assert v["bob1/tuman"] == ("radio", "1722210") and v["bob1/province"] == ("radio", "1722")
    assert v["bob1/mahalla"] == ("radio", "X")


def test_sana_format():
    v = qiymatlar(toliq(hujjat_sana="14.12.2026"), "l", "p", (1, 2))
    assert v["bob2/hujjat_sana"] == ("date", "2026-12-14")


def test_gps_va_login():
    v = qiymatlar(toliq(), "172", "sir", (37.2, 67.3))
    assert v["g5/gps"] == ("gps", (37.2, 67.3)) and v["login_page/login"] == ("text", "172")


def test_nom_qoshtirnoqda():
    assert qiymatlar(toliq(nomi="BARAKA"), "l", "p", (1, 2))["bob1/org_name_manual"] == ("text", '"BARAKA"')


def test_parol_jsonda_yoq():
    assert "p4r0l" not in json.dumps(skrin_qiymatlari_redakt({"login_page/password": "p4r0l", "x": "1"}))


def test_javob_holati():
    from app.forma import javob_holati
    assert javob_holati("HEAD", "https://x/submission", 204) is None
    assert javob_holati("POST", "https://x/submission/max-size", 200) is None
    assert javob_holati("POST", "https://x/submission", 201) == "topshirildi"
    assert javob_holati("POST", "https://ee4.stat.uz/x/submission/fdXtoGwp", 201) == "topshirildi"
    assert javob_holati("GET", "https://ee4.stat.uz/x/submission/max-size/fdXtoGwp", 200) is None
    assert javob_holati("POST", "https://ee4.stat.uz/x/submission/max-size/fdXtoGwp", 200) is None
    assert javob_holati("POST", "https://x/submission", 400) == "xato"
    assert javob_holati("POST", "https://x/submission", 502) == "nomalum"
    assert javob_holati("POST", "https://x/submission", 408) == "nomalum"
