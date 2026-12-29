from pathlib import Path

import pymupdf as fitz
import pillow_heif
from PIL import Image

from app.ocr import lotinga, maydonlar, sahifalar

FX = Path(__file__).parent / "fixtures"


def fx(n):
    return (FX / f"{n}.txt").read_text(encoding="utf-8")


def test_p01():
    m = maydonlar(fx("p01"))
    assert (m["stir"], m["tuman_kod"], m["mahalla_kod"], m["sabab"], m["manba_fio"]) == (
        "300623079", "1722401", "203624014", "06", "G.Erkaboeva")


def test_p17_vafot():
    assert maydonlar(fx("p17"))["sabab"] == "04"


def test_p02_qamoq():
    m = maydonlar(fx("p02"))
    assert m["sabab"] == "06" and m["stir"] == "311995576"


def test_p19_nom():
    assert maydonlar(fx("p19"))["nomi"].endswith("KH CENTER")


def test_bosh_matn():
    m = maydonlar("")
    assert m == {"stir": "", "nomi": "", "tuman_kod": "", "mahalla_kod": "", "sabab": "", "manba_fio": ""}


def test_lotinga():
    assert lotinga("Ж.Худойбердиев") == "J.Xudoyberdiev"


def test_pdf_pages(tmp_path):
    doc = fitz.open()
    for _ in range(3):
        doc.new_page()
    pdf = tmp_path / "a.pdf"
    doc.save(pdf)
    out = sahifalar(pdf, tmp_path / "o")
    assert len(out) == 3 and all(p.suffix == ".jpg" for p in out)


def test_heic(tmp_path):
    pillow_heif.register_heif_opener()
    f = tmp_path / "s.heic"
    Image.new("RGB", (40, 60), "white").save(f, format="HEIF")
    assert sahifalar(f, tmp_path / "o")[0].suffix == ".jpg"


def test_exif_rotation(tmp_path):
    im = Image.new("RGB", (80, 40), "white")  # eni katta, lekin EXIF "90° burilgan" deydi
    exif = im.getexif()
    exif[0x0112] = 6
    f = tmp_path / "r.jpg"
    im.save(f, exif=exif)
    w, h = Image.open(sahifalar(f, tmp_path / "o")[0]).size
    assert h > w


def test_katta_rasm_kichraytiriladi(tmp_path):
    f = tmp_path / "k.png"
    Image.new("RGB", (5000, 3000), "white").save(f)
    assert max(Image.open(sahifalar(f, tmp_path / "o")[0]).size) <= 2000


def test_matn_ol_raqam(tmp_path):
    import shutil
    import pytest
    from PIL import ImageDraw, ImageFont
    from app.ocr import matn_ol
    if not shutil.which("tesseract"):
        pytest.skip("tesseract yo'q")
    im = Image.new("L", (900, 120), 255)
    ImageDraw.Draw(im).text((20, 30), "STIR 300623079", fill=0, font=ImageFont.load_default(size=48))
    f = tmp_path / "t.png"
    im.save(f)
    assert "300623079" in matn_ol(f)


def test_stir_bosh_joy_bilan():
    assert maydonlar('"ADIZ SAMIR" oilaviy korxonasi (CTMP 31 1450566) Termiz sh.')["stir"] == "311450566"
