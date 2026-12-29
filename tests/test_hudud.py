from app.hudud import mahalla_top, mahallalar, tuman_top, tumanlar


def test_tuman_termiz_shahar():
    assert tuman_top('бўлган Термиз шаҳар "Жайхун" маҳалла') == "1722401"


def test_tuman_denov():
    assert tuman_top("Денов тумани ... маҳалла") == "1722210"


def test_tuman_topilmasa():
    assert tuman_top("hech narsa yo'q") is None


def test_mahalla_kirill():
    assert mahalla_top('Термиз шахар "Марифат" маҳалла', "1722401") == "202767264"


def test_mahalla_lotin():
    assert mahalla_top('"Alisher Navoiy" МФЙ раиси', "1722401") == "202777711"


def test_header_not_mahalla():
    assert mahalla_top("Ўзбекистон Республикаси Президентининг", "1722401") is None


def test_mahallalar_count():
    assert len(mahallalar("1722401")) == 37


def test_tumanlar_15():
    assert len(tumanlar()) == 15
