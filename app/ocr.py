"""Fayl (PDF/JPG/PNG/HEIC) -> sahifa rasmlari -> OCR matni -> forma maydonlari."""
import re
import shutil
from pathlib import Path

import pymupdf as fitz
import pytesseract
from PIL import Image, ImageOps

from app.hudud import mahalla_top, tuman_top

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:  # HEIC ixtiyoriy
    pass

MAX_TOMON = 2000
TIL = "uzb_cyrl+rus+eng"
_WIN_TESS = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if not shutil.which("tesseract") and _WIN_TESS.exists():
    pytesseract.pytesseract.tesseract_cmd = str(_WIN_TESS)

KIRILL_LOTIN = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Е": "E", "Ё": "Yo", "Ж": "J", "З": "Z",
    "И": "I", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N", "О": "O", "П": "P", "Р": "R",
    "С": "S", "Т": "T", "У": "U", "Ф": "F", "Х": "X", "Ц": "Ts", "Ч": "Ch", "Ш": "Sh", "Щ": "Sh",
    "Ъ": "", "Ь": "", "Ы": "I", "Э": "E", "Ю": "Yu", "Я": "Ya", "Ў": "O'", "Қ": "Q", "Ғ": "G'",
    "Ҳ": "H",
}
# OCR lotin bosh harflarni kirillga o'xshatib o'qiganda (ТНЕ -> THE)
HOMOGLIF = str.maketrans("АВЕКМНОРСТХУ", "ABEKMHOPCTXY")


def lotinga(s: str) -> str:
    out = []
    for ch in s:
        up = ch.upper()
        if up in KIRILL_LOTIN:
            t = KIRILL_LOTIN[up]
            out.append(t if ch == up else t.lower())
        else:
            out.append(ch)
    return "".join(out)


def _saqla(im: Image.Image, yol: Path) -> Path:
    im = im.convert("RGB")
    im.thumbnail((MAX_TOMON, MAX_TOMON))
    im.save(yol, "JPEG", quality=85)
    return yol


def sahifalar(fayl: Path, chiqish_papka: Path) -> list[Path]:
    """Har bir sahifa/rasm uchun to'g'ri burilgan JPG yasaydi."""
    chiqish_papka.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"\W+", "_", fayl.stem)
    if fayl.suffix.lower() == ".pdf":
        out = []
        with fitz.open(fayl) as doc:
            for i, page in enumerate(doc, 1):
                pix = page.get_pixmap(dpi=150)
                im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                out.append(_saqla(im, chiqish_papka / f"{stem}-{i:03d}.jpg"))
        return out
    with Image.open(fayl) as im:
        return [_saqla(ImageOps.exif_transpose(im), chiqish_papka / f"{stem}.jpg")]


def matn_ol(rasm: Path) -> str:
    with Image.open(rasm) as im:
        return pytesseract.image_to_string(im.convert("L"), lang=TIL)


def _sabab(t: str) -> str:
    t = t.lower()
    if "вафот" in t:
        return "04"
    if re.search(r"хориж|чет эл|[қк]амо[қк]|жазони ижро|жиноий|яшамаслиг", t):
        return "06"
    return ""


def maydonlar(matn: str) -> dict:
    flat = re.sub(r"\s+", " ", matn)
    stir = re.search(r"(?<!\d)(\d{9})(?!\d)", flat)
    if not stir:  # OCR raqam orasiga bo'sh joy qo'ygan bo'lsa: "(СТИР 31 1450566)"
        m = re.search(r"\(\s*[A-ZА-Я]{2,5}\s*([\d ]{9,13})\)", flat)
        if m and len(m.group(1).replace(" ", "")) == 9:
            stir = re.match(r"(.*)", m.group(1).replace(" ", ""))
    nom = re.search(r'ётган\s*["“”]([^"“”]{2,60})["“”]', flat) \
        or re.search(r'["“”]([A-Z0-9][A-Z0-9\'`‘ .&\-]{1,60})["“”]', flat)
    rais = re.search(r"раиси\W{0,5}(?:\S{0,6}\s)?([А-ЯЁЎҚҒҲ]\.\s?[А-ЯЁЎҚҒҲ][а-яёўқғҳ]+)", flat) \
        or re.search(r"раиси\W{0,5}([A-Z]\.\s?[A-Z][a-z']+)", flat)
    tuman = tuman_top(matn) or ""
    return {
        "stir": stir.group(1) if stir else "",
        "nomi": nom.group(1).strip().translate(HOMOGLIF) if nom else "",
        "tuman_kod": tuman,
        "mahalla_kod": (mahalla_top(matn, tuman or None) or "") if matn.strip() else "",
        "sabab": _sabab(flat),
        "manba_fio": lotinga(rais.group(1)).replace(" ", "") if rais else "",
    }
