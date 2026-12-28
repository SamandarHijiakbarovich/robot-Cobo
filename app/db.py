"""SQLite yozuvlar bazasi va topshirishdan oldingi tekshiruv."""
import re
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

MAYDONLAR = [
    "fayl", "rasm", "stir", "nomi", "tuman_kod", "mahalla_kod", "sabab", "q31", "faol_toxtagan",
    "hujjat_turi", "hujjat_raqam", "hujjat_sana", "manba", "manba_fio", "manba_tel",
    "holat", "natija", "yaratilgan", "topshirilgan",
]
HOLATLAR = ("yangi", "ocr", "navbatda", "ishlanmoqda", "topshirildi", "xato", "nomalum")
SUKUT = {"hujjat_turi": "Ma'lumotnoma", "manba": "mahalla_raisi", "holat": "yangi"}


class Baza:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._c = sqlite3.connect(str(path), check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        cols = ", ".join(f"{m} TEXT DEFAULT ''" for m in MAYDONLAR)
        with self._lock:
            self._c.execute(f"CREATE TABLE IF NOT EXISTS yozuv (id INTEGER PRIMARY KEY AUTOINCREMENT, {cols})")
            self._c.commit()

    def qosh(self, yozuv: dict) -> int:
        y = {**SUKUT, "yaratilgan": datetime.now().isoformat(timespec="seconds"), **yozuv}
        y = {k: ("" if v is None else str(v)) for k, v in y.items() if k in MAYDONLAR}
        with self._lock:
            cur = self._c.execute(
                f"INSERT INTO yozuv ({', '.join(y)}) VALUES ({', '.join('?' * len(y))})", list(y.values()))
            self._c.commit()
            return cur.lastrowid

    def ol(self, id: int) -> dict | None:
        with self._lock:
            r = self._c.execute("SELECT * FROM yozuv WHERE id=?", (id,)).fetchone()
        return dict(r) if r else None

    def yangila(self, id: int, **maydonlar):
        m = {k: ("" if v is None else str(v)) for k, v in maydonlar.items() if k in MAYDONLAR}
        if not m:
            return
        with self._lock:
            self._c.execute(f"UPDATE yozuv SET {', '.join(f'{k}=?' for k in m)} WHERE id=?", [*m.values(), id])
            self._c.commit()

    def ochir(self, id: int):
        with self._lock:
            self._c.execute("DELETE FROM yozuv WHERE id=?", (id,))
            self._c.commit()

    def royxat(self, holat: str | None = None) -> list[dict]:
        with self._lock:
            if holat:
                rows = self._c.execute("SELECT * FROM yozuv WHERE holat=? ORDER BY id", (holat,)).fetchall()
            else:
                rows = self._c.execute("SELECT * FROM yozuv ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def birinchi_takror(self, stir: str, id: int | None) -> int | None:
        """Ro'yxatda shu STIR bilan undan oldin qo'shilgan (va o'chirilmagan) yozuv id si."""
        with self._lock:
            r = self._c.execute("SELECT id FROM yozuv WHERE stir=? AND id < ? AND holat != 'xato' ORDER BY id LIMIT 1",
                                (stir, id if id is not None else 1 << 62)).fetchone()
        return r[0] if r else None

    def topshirilgan_stir(self, stir: str, bundan_tashqari: int | None = None) -> bool:
        with self._lock:
            r = self._c.execute(
                "SELECT 1 FROM yozuv WHERE stir=? AND holat IN ('topshirildi','nomalum','navbatda','ishlanmoqda') "
                "AND id IS NOT ?", (stir, bundan_tashqari)).fetchone()
        return r is not None


_SANA = re.compile(r"^(\d{4}-\d{2}-\d{2}|\d{2}\.\d{2}\.\d{4})$")


def tekshir(yozuv: dict, baza: Baza) -> list[str]:
    """Topshirishga tayyorlik. Bo'sh ro'yxat = tayyor."""
    g = lambda k: str(yozuv.get(k) or "").strip()  # noqa: E731
    x = []
    if not re.fullmatch(r"\d{9}", g("stir")):
        x.append("STIR 9 ta raqam bo'lishi kerak")
    elif baza.topshirilgan_stir(g("stir"), yozuv.get("id")):
        x.append("Bu STIR avval topshirilgan")
    elif (t := baza.birinchi_takror(g("stir"), yozuv.get("id"))) is not None:
        x.append(f"STIR ro'yxatda takrorlangan (#{t})")
    if not g("nomi"):
        x.append("Tashkilot nomi kiritilmagan")
    if not g("tuman_kod"):
        x.append("Tuman tanlanmagan")
    if not g("mahalla_kod"):
        x.append("Mahalla tanlanmagan")
    if not g("sabab"):
        x.append("Sabab tanlanmagan")
    if not g("q31"):
        x.append("3.1 tanlanmagan")
    for k, nom in (("faol_toxtagan", "Faoliyat to'xtagan sana"), ("hujjat_sana", "Hujjat sanasi")):
        if not g(k):
            x.append(f"{nom} kiritilmagan")
        elif not _SANA.match(g(k)):
            x.append(f"{nom} noto'g'ri (kk.oo.yyyy)")
    if not g("hujjat_turi"):
        x.append("Hujjat turi kiritilmagan")
    if not g("hujjat_raqam"):
        x.append("Hujjat raqami kiritilmagan")
    if not g("manba"):
        x.append("Ma'lumot manbai tanlanmagan")
    if not g("manba_fio"):
        x.append("F.I.Sh. kiritilmagan")
    elif re.search(r"[А-Яа-яЁёЎўҚқҒғҲҳ]", g("manba_fio")):
        x.append("F.I.Sh. lotin harflarida bo'lsin")
    tel = g("manba_tel").replace(" ", "")
    if not tel:
        x.append("Telefon kiritilmagan")
    elif not re.fullmatch(r"(\+998)?\d{9}", tel):
        x.append("Telefon noto'g'ri")
    if not g("rasm"):
        x.append("Rasm yo'q")
    return x
