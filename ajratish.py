"""PDF ma'lumotnomalardan Excel ro'yxat yasaydi (OCR bilan).

Ishga tushirish:  .venv/bin/python ajratish.py "/yo'l/Kobo.pdf"
Natija: royxat.xlsx (tekshirib, kerak bo'lsa tuzatasiz) va data/rasmlar/<pdf>-NN.jpg
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).parent
RASMLAR = ROOT / "data" / "rasmlar"
MAHALLALAR = json.loads((ROOT / "termiz_mahallalar.json").read_text(encoding="utf-8"))  # kod -> nom

USTUNLAR = [
    "kiritilsin", "sahifa", "rasm", "stir", "nomi", "mahalla", "sabab", "q31",
    "faol_toxtagan", "hujjat_turi", "hujjat_raqam", "hujjat_sana",
    "manba", "manba_fio", "manba_tel", "izoh", "holat",
]

# Sukut bo'yicha qiymatlar (Excel'da har bir qatorda o'zgartirsa bo'ladi)
SUKUT = {
    "q31": "faol_emas",
    "faol_toxtagan": "2025-07-01",
    "hujjat_turi": "Malumotnoma",
    "hujjat_raqam": "",
    "hujjat_sana": "2026-12-14",
    "manba": "mahalla_raisi",
    "manba_tel": "",
}

KIRILL_LOTIN = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Е": "E", "Ё": "Yo", "Ж": "J", "З": "Z",
    "И": "I", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N", "О": "O", "П": "P", "Р": "R",
    "С": "S", "Т": "T", "У": "U", "Ф": "F", "Х": "X", "Ц": "Ts", "Ч": "Ch", "Ш": "Sh", "Щ": "Sh",
    "Ъ": "", "Ь": "", "Ы": "I", "Э": "E", "Ю": "Yu", "Я": "Ya", "Ў": "O'", "Қ": "Q", "Ғ": "G'",
    "Ҳ": "H",
}


# OCR lotin harflarini kirillga o'xshatib o'qiganda (ТНЕ -> THE)
HOMOGLIF = str.maketrans("АВЕКМНОРСТХУЯЕ", "ABEKMHOPCTXYRE")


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


def norm(s: str) -> str:
    s = s.lower().replace("ъ", "").replace("ь", "")
    for a, b in (("ҳ", "х"), ("қ", "к"), ("ғ", "г"), ("ў", "у"), ("‘", ""), ("'", ""), ("`", "")):
        s = s.replace(a, b)
    return re.sub(r"[^a-zа-яё0-9]", "", s)


MAH_NORM = {norm(v): k for k, v in MAHALLALAR.items()}
MAH_NORM.update({norm(lotinga(v)): k for k, v in MAHALLALAR.items()})


def mahalla_top(matn: str) -> str:
    """Matndan mahalla nomini topadi; ro'yxatdagi nom qaytariladi."""
    flat = norm(matn)
    # avval imzo qismidagi "<nom> МФЙ раиси"
    m = re.search(r'["“”«]?([^"“”«»\n]{3,25})["“”»]?\s*МФ[ЙИ]\s*раиси', matn)
    if m and norm(m.group(1)) in MAH_NORM:
        return MAHALLALAR[MAH_NORM[norm(m.group(1))]]
    m = re.search(r'ша[хҳ]ар\W{0,4}([^"“”«»\n]{3,25})["“”»]?\s*ма[хҳ]алла', matn, re.I)
    if m and norm(m.group(1)) in MAH_NORM:
        return MAHALLALAR[MAH_NORM[norm(m.group(1))]]
    # "Ўзбекистон Республикаси" sarlavhasi bilan adashmaslik uchun
    flat = flat.replace(norm("Ўзбекистон Республикаси"), "")
    best = None
    for k, kod in MAH_NORM.items():
        if len(k) >= 4 and k in flat and (best is None or len(k) > len(best)):
            best = k
    return MAHALLALAR[MAH_NORM[best]] if best else ""


def sabab_top(matn: str) -> str:
    t = matn.lower()
    if "вафот" in t:
        return "04"
    if re.search(r"хориж|чет эл", t):
        return "06"
    if re.search(r"қамо|камо|жазони ижро|жиноий", t):
        return "06"
    if re.search(r"яшамаслиг", t):
        return "06"  # foydalanuvchi namunasida shunday tanlangan
    return ""


def ocr(rasm: Path) -> str:
    r = subprocess.run(["tesseract", str(rasm), "-", "-l", "uzb_cyrl+rus+eng"],
                       capture_output=True, text=True)
    return r.stdout


def ajrat(pdf: Path):
    RASMLAR.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"\W+", "_", pdf.stem)
    subprocess.run(["pdftoppm", "-r", "110", "-jpeg", "-jpegopt", "quality=85",
                    str(pdf), str(RASMLAR / stem)], check=True)
    qatorlar, korilgan = [], {}
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-r", "150", "-gray", str(pdf), f"{td}/p"], check=True)
        sahifalar = sorted(Path(td).glob("p-*.pgm"))
        for i, pg in enumerate(sahifalar, 1):
            matn = ocr(pg)
            flat = re.sub(r"\s+", " ", matn)
            stirlar = re.findall(r"(?<!\d)(\d{9})(?!\d)", flat)
            stir = stirlar[0] if stirlar else ""
            nom = re.search(r'ётган\s*["“”]([^"“”]{2,50})["“”]', flat) \
                or re.search(r'["“”]([A-Z0-9][A-Z0-9\'`‘ .&\-]{1,50})["“”]', flat)
            rais = re.search(r"раиси\W{0,5}(?:\S{0,6}\s)?([А-ЯЁЎҚҒҲ]\.\s?[А-ЯЁЎҚҒҲ][а-яёўқғҳ]+)", flat) \
                or re.search(r"([А-ЯЁЎҚҒҲ]\.\s?[А-ЯЁЎҚҒҲ][а-яёўқғҳ]+)\s+\S*\s*МФ[ЙИ]\s*раиси", flat)
            rasm = sorted(RASMLAR.glob(f"{stem}-*{i:02d}.jpg"))[-1]
            q = dict(SUKUT)
            q.update({
                "kiritilsin": "ha",
                "sahifa": i,
                "rasm": str(rasm.relative_to(ROOT)),
                "stir": stir,
                "nomi": nom.group(1).strip().translate(HOMOGLIF) if nom else "",
                "mahalla": mahalla_top(matn),
                "sabab": sabab_top(matn),
                "manba_fio": lotinga(rais.group(1)).replace(" ", "") if rais else "",
                "izoh": "", "holat": "",
            })
            muammo = [n for n in ("stir", "mahalla", "sabab", "manba_fio") if not q[n]]
            if stir in korilgan:
                q["kiritilsin"] = "yo'q"
                muammo.append(f"STIR {korilgan[stir]}-sahifada ham bor")
            elif stir:
                korilgan[stir] = i
            q["izoh"] = "; ".join(f"{m} topilmadi" if " " not in m else m for m in muammo)
            qatorlar.append(q)
            print(f"{i:2}. {stir:9} {q['mahalla']:14} sabab={q['sabab']:2} {q['manba_fio']:16} {q['nomi']} {q['izoh']}")
    return qatorlar


def saqlash(qatorlar, chiqish: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = "royxat"
    ws.append(USTUNLAR)
    for c in ws[1]:
        c.font = Font(bold=True)
    sariq = PatternFill("solid", fgColor="FFF2CC")
    for q in qatorlar:
        ws.append([q.get(u, "") for u in USTUNLAR])
        if q["izoh"]:
            for c in ws[ws.max_row]:
                c.fill = sariq
    for col, w in zip("ABCDEFGHIJKLMNOPQ", (9, 7, 28, 11, 28, 14, 7, 10, 13, 13, 12, 12, 14, 18, 13, 30, 20)):
        ws.column_dimensions[col].width = w
    # Tushuntirish varag'i
    h = wb.create_sheet("tushuntirish")
    for r in [
        ("kiritilsin", "ha / yo'q — 'yo'q' bo'lsa robot o'tkazib yuboradi"),
        ("sabab", "04 vafot, 06 qamalgan/chet elga ketgan, 01,02,03,05,07 — formadagi ro'yxat"),
        ("q31", "faol / faol_emas / boshqa_sub / turarjoy / kirish_yoq"),
        ("manba", "rahbar, hisobchi, mahalla_raisi, inspektor, hokim_yord, faol, bino_egasi, qoshni, oyla_ozasi, boshqa"),
        ("sanalar", "YYYY-MM-DD ko'rinishida, masalan 2026-12-14"),
        ("manba_tel", "majburiy: 901234567 ko'rinishida"),
        ("hujjat_raqam", "majburiy"),
        ("holat", "robot o'zi yozadi: topshirildi / xato"),
    ]:
        h.append(r)
    h.column_dimensions["A"].width = 16
    h.column_dimensions["B"].width = 90
    wb.save(chiqish)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('Foydalanish: .venv/bin/python ajratish.py "/yo\'l/fayl.pdf" [royxat.xlsx]')
    pdf = Path(sys.argv[1])
    chiqish = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "royxat.xlsx"
    saqlash(ajrat(pdf), chiqish)
    print(f"\nSaqlandi: {chiqish}")
