"""Surxondaryo tuman va mahallalari: ro'yxat va matndan qidirish."""
import json
import re
from functools import lru_cache
from pathlib import Path

FAYL = Path(__file__).resolve().parent.parent / "surxondaryo.json"
VILOYAT_KOD = "1722"

_KL = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z",
    "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ь": "", "ы": "i", "э": "e", "ю": "yu", "я": "ya", "ў": "o", "қ": "q", "ғ": "g",
    "ҳ": "h",
}


def norm(s: str) -> str:
    """Solishtirish uchun: kichik harf, o'zbek harflari soddalashtirilgan, faqat harf-raqam."""
    s = s.lower()
    for a, b in (("ҳ", "х"), ("қ", "к"), ("ғ", "г"), ("ў", "у"), ("ъ", ""), ("ь", "")):
        s = s.replace(a, b)
    return re.sub(r"[^a-zа-яё0-9]", "", s)


def _lotin_norm(s: str) -> str:
    s = "".join(_KL.get(ch, ch) for ch in s.lower())
    return re.sub(r"[^a-z0-9]", "", s)


@lru_cache(maxsize=1)
def _data():
    return json.loads(FAYL.read_text(encoding="utf-8"))


def tumanlar() -> list[dict]:
    return [{"kod": t["kod"], "nom": t["nom"]} for t in _data()["tumanlar"]]


def mahallalar(tuman_kod: str) -> dict[str, str]:
    for t in _data()["tumanlar"]:
        if t["kod"] == tuman_kod:
            return dict(t["mahallalar"])
    return {}


def _tuman_kalit(nom: str) -> str:
    return norm(re.sub(r"\s+(тумани|шаҳри)$", "", nom))


def tuman_top(matn: str) -> str | None:
    flat = norm(matn)
    if re.search(r"термизша[хҳ]", matn.lower().replace(" ", "")) or "termizsh" in _lotin_norm(matn):
        return "1722401"
    for t in _data()["tumanlar"]:
        if t["kod"] == "1722401":
            continue
        k = _tuman_kalit(t["nom"])
        if k + "тумани" in flat or k + "туман" in flat:
            return t["kod"]
    return None


def _indeks(tuman_kod: str | None) -> dict[str, str]:
    """normallashgan nom (kirill va lotin) -> mahalla kodi."""
    idx = {}
    tl = [t for t in _data()["tumanlar"] if tuman_kod in (None, t["kod"])]
    for t in tl:
        for kod, nom in t["mahallalar"].items():
            idx.setdefault(norm(nom), kod)
            idx.setdefault(_lotin_norm(nom), kod)
    return idx


def _mos(nom: str, idx: dict[str, str]) -> str | None:
    for k in (norm(nom), _lotin_norm(nom)):
        if k and k in idx:
            return idx[k]
    return None


def mahalla_top(matn: str, tuman_kod: str | None) -> str | None:
    idx = _indeks(tuman_kod)
    for pat in (r'["“”«]([^"“”«»\n]{3,30})["“”»]\s*(?:МФ[ЙИ]|MF[YI]|маҳалла|махалла|mahalla)',):
        for m in re.finditer(pat, matn, re.I):
            kod = _mos(m.group(1), idx)
            if kod:
                return kod
    # Oxirgi chora: matnda uchragan eng uzun nom (sarlavhadagi "Ўзбекистон Республикаси" chiqarib tashlanadi)
    tozalangan = re.sub(r"Ўзбекистон\s+Республикас\w*", " ", matn, flags=re.I)
    flat, flat_l = norm(tozalangan), _lotin_norm(tozalangan)
    best = None
    for k, kod in idx.items():
        if len(k) >= 5 and (k in flat or k in flat_l) and (best is None or len(k) > len(best[0])):
            best = (k, kod)
    return best[1] if best else None
