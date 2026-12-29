"""Fon oqimi: navbatdagi yozuvlarni birma-bir formaga topshiradi."""
import contextlib
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable

from app import forma
from app.db import Baza, tekshir


def haqiqiy_sessiya(papka: Path):
    @contextlib.contextmanager
    def _s():
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            ctx = forma.brauzer_och(p, papka / "brauzer")
            try:
                yield ctx.pages[0] if ctx.pages else ctx.new_page()
            finally:
                ctx.close()
    return _s


class Navbat:
    def __init__(self, baza: Baza, gps_fn: Callable[[], tuple], papka: Path,
                 sessiya_fn=None, topshir_fn=forma.topshir):
        self.baza, self.gps_fn, self.papka = baza, gps_fn, papka
        self.sessiya_fn = sessiya_fn or haqiqiy_sessiya(papka)
        self.topshir_fn = topshir_fn
        self._login = self._parol = ""
        self._sinov: list[int] = []          # sinov navbati faqat xotirada
        self._joriy = None
        self._stack = contextlib.ExitStack()
        self._page = None
        self._toxta = threading.Event()
        self._oqim = None
        # Oldingi ishga tushirishda topshirish o'rtasida uzilganlar: natijasi noma'lum
        for y in baza.royxat("ishlanmoqda"):
            baza.yangila(y["id"], holat="nomalum", natija="Dastur topshirish paytida yopilgan. Kobo'da tekshiring.")

    # --- kirish ---
    def kirish(self, login: str, parol: str):
        self._login, self._parol = login.strip(), parol

    def chiqish(self):
        self._login = self._parol = ""

    @property
    def kirgan(self) -> bool:
        return bool(self._login and self._parol)

    # --- navbat ---
    def qosh(self, ids: list[int], live: bool = True) -> dict:
        qabul, rad = [], []
        for i in ids:
            y = self.baza.ol(i)
            if not y:
                continue
            xato = tekshir(y, self.baza) if live else [x for x in tekshir(y, self.baza) if "avval topshirilgan" not in x]
            if y["holat"] in ("navbatda", "ishlanmoqda", "topshirildi", "nomalum", "ocr"):
                xato = [f"Holati: {y['holat']}"]
            if xato:
                rad.append({"id": i, "xatolar": xato})
                continue
            if live:
                if i in self._sinov:
                    self._sinov.remove(i)
                self.baza.yangila(i, holat="navbatda", natija="")
            elif i not in self._sinov:
                self._sinov.append(i)
            qabul.append(i)
        return {"qabul": qabul, "rad": rad}

    def _keyingi(self):
        if self._sinov:
            return self._sinov.pop(0), False
        n = self.baza.royxat("navbatda")
        return (n[0]["id"], True) if n else (None, None)

    def bir_sikl(self) -> bool:
        """Bitta yozuvni ishlaydi. Ish bo'lmasa (yoki kirilmagan bo'lsa) False."""
        if not self.kirgan:
            return False
        i, live = self._keyingi()
        if i is None:
            return False
        y = self.baza.ol(i)
        if y is None:
            return True
        if live and (xato := tekshir(y, self.baza)):   # navbatga qo'yilgandan keyin o'zgargan bo'lishi mumkin
            self.baza.yangila(i, holat="xato", natija="; ".join(xato))
            return True
        self._joriy = i
        if live:
            self.baza.yangila(i, holat="ishlanmoqda")
        try:
            if self._page is None:
                self._page = self._stack.enter_context(self.sessiya_fn())
            holat, natija = self.topshir_fn(self._page, y, self._login, self._parol, self.gps_fn(),
                                            live, self.papka / "skrinshotlar")
        except Exception as e:  # brauzer yopilib qolgan va h.k.
            holat, natija = ("nomalum" if live else "yangi"), f"Brauzer xatosi: {str(e)[:200]}"
            self._yop_sessiya()
        upd = {"holat": holat, "natija": natija}
        if not live and self.baza.ol(i)["holat"] not in ("yangi", "xato"):
            upd = {"natija": natija}          # sinov natijasi haqiqiy holatni buzmasin
        if holat == "topshirildi":
            upd["topshirilgan"] = datetime.now().isoformat(timespec="seconds")
        self.baza.yangila(i, **upd)
        self._joriy = None
        return True

    def _yop_sessiya(self):
        try:
            self._stack.close()
        except Exception:
            pass
        self._stack = contextlib.ExitStack()
        self._page = None

    # --- fon oqimi ---
    def _ish(self):
        while not self._toxta.is_set():
            if not self.bir_sikl():
                self._toxta.wait(1)
        self._yop_sessiya()

    def ishga_tushir(self):
        if self._oqim and self._oqim.is_alive():
            return
        self._toxta.clear()
        self._oqim = threading.Thread(target=self._ish, daemon=True)
        self._oqim.start()

    def toxtat(self):
        self._toxta.set()
        if self._oqim:
            self._oqim.join(timeout=10)

    def holat(self) -> dict:
        return {
            "ishlayapti": bool(self._oqim and self._oqim.is_alive()),
            "joriy_id": self._joriy,
            "navbatda_soni": len(self.baza.royxat("navbatda")) + len(self._sinov),
            "login": self._login,
        }
