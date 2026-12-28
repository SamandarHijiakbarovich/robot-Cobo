"""royxat.xlsx dagi har bir qatorni ee4.stat.uz 4a-SHAKL formasiga brauzer orqali kiritadi.

Ishga tushirish:
  .venv/bin/python robot.py            # sinov: to'ldiradi, lekin topshirmaydi (har qatorni ko'rsatadi)
  .venv/bin/python robot.py --live     # haqiqiy topshirish
  .venv/bin/python robot.py --live --faqat 3,4   # faqat shu sahifalar

Login va parol .env faylidan olinadi (KOBO_LOGIN=..., KOBO_PAROL=...).
"""
import argparse
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
DATA = ROOT / "data"
FORM_URL = "https://ee4.stat.uz/x/fdXtoGwp"
P = "/aaWqzQfhegmbxzSSVKXjvk/"
GPS = (37.244323, 67.316799)
VILOYAT = "1722"      # Сурхондарё вилояти
TUMAN = "1722401"     # Термиз шаҳри


def env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    login, parol = os.environ.get("KOBO_LOGIN"), os.environ.get("KOBO_PAROL")
    if not login or not parol:
        sys.exit(".env faylida KOBO_LOGIN va KOBO_PAROL yo'q. README.md ga qarang.")
    return login, parol


def log(msg):
    line = f"{datetime.now():%H:%M:%S} {msg}"
    print(line, flush=True)
    with (DATA / "robot.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def mahalla_kodi(nom):
    import json
    m = json.loads((ROOT / "termiz_mahallalar.json").read_text(encoding="utf-8"))
    for k, v in m.items():
        if v == nom:
            return k
    raise ValueError(f"Mahalla ro'yxatda yo'q: {nom}")


def sana(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d")
    v = str(v).strip()
    m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", v)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else v


def qiymatlar(q, login, parol):
    """Forma maydoni -> (tur, qiymat). Robot qaysi savol chiqsa, shu yerdan oladi."""
    rasm = str(ROOT / q["rasm"])
    return {
        "passport/m00_begin": ("radio", "1"),
        "login_page/login": ("text", login),
        "login_page/password": ("text", parol),
        "bob1/stir": ("text", str(q["stir"])),
        "bob1/org_name_manual": ("text", f'"{q["nomi"]}"'),
        "bob1/province": ("radio", VILOYAT),
        "bob1/tuman": ("radio", TUMAN),
        "bob1/mahalla": ("radio", mahalla_kodi(q["mahalla"])),
        "bob2/q31": ("radio", q["q31"]),
        "bob2/q32": ("radio", "yoq"),
        "bob2/sabab": ("radio", str(q["sabab"]).zfill(2)),
        "bob2/faol_toxtagan": ("date", sana(q["faol_toxtagan"])),
        "bob2/hujjat_bor": ("radio", "1"),
        "bob2/hujjat_turi": ("text", q["hujjat_turi"]),
        "bob2/hujjat_raqam": ("text", str(q["hujjat_raqam"])),
        "bob2/hujjat_sana": ("date", sana(q["hujjat_sana"])),
        "bob2/hujjat_rasm": ("file", rasm),
        "g4/manba": ("radio", q["manba"]),
        "g4/manba_fio": ("text", q["manba_fio"]),
        "g4/manba_tel": ("text", str(q["manba_tel"])),
        "g5/gps": ("gps", GPS),
        "g5/foto_bino": ("file", rasm),
    }


def korinadigan_savollar(page):
    """Hozirgi sahifadagi ko'rinib turgan maydon nomlari."""
    return page.evaluate("""() => {
      const seen = new Set();
      for (const el of document.querySelectorAll('form.or [name]')) {
        const q = el.closest('.question, .or-group, fieldset');
        if (!q || !q.offsetParent || el.closest('.disabled, .or-branch.disabled')) continue;
        if (el.closest('.current') || !document.querySelector('form.or.pages')) seen.add(el.getAttribute('name'));
      }
      return [...seen];
    }""")


def toldir(page, nom, tur, v):
    sel = f'[name="{P}{nom}"]'
    if tur == "radio":
        page.locator(f'input[type=radio]{sel}[value="{v}"]').check(force=True)
    elif tur == "text":
        el = page.locator(f"input{sel}, textarea{sel}").first
        el.fill(v)
        el.dispatch_event("change")
    elif tur == "date":
        page.evaluate("""([s, v]) => { const el = document.querySelector(s);
            el.value = v; el.dispatchEvent(new Event('change', {bubbles: true})); }""", [f"input{sel}", v])
        page.locator(f"input{sel}").locator("xpath=..").locator("input.ignore").first.fill(v) \
            if page.locator(f"input{sel}").locator("xpath=..").locator("input.ignore").count() else None
    elif tur == "file":
        page.locator(f"input[type=file]{sel}").set_input_files(v)
    elif tur == "gps":
        q = page.locator(f"input{sel}").locator("xpath=ancestor::*[contains(@class,'question')][1]")
        for n, val in (("lat", v[0]), ("long", v[1])):
            f = q.locator(f'input[name="{n}"]')
            f.fill(str(val))
            f.dispatch_event("change")


def xatolar(page):
    return page.evaluate("""() => [...document.querySelectorAll(
        '.invalid-required, .invalid-constraint, .invalid-relevant')]
        .filter(e => e.offsetParent).map(e => (e.querySelector('.question-label.active')||e).innerText.trim().slice(0,80))""")


def bitta_yozuv(page, q, login, parol, live):
    page.goto(FORM_URL)
    page.wait_for_selector("form.or", timeout=60000)
    page.wait_for_timeout(1500)
    vals = qiymatlar(q, login, parol)
    toldirilgan = set()
    for qadam in range(60):
        # Bir javob yangi savolni ochishi mumkin: yangi savol chiqmay qolguncha takrorlaymiz
        while True:
            nomlar = [n.replace(P, "") for n in korinadigan_savollar(page)]
            yangi = [n for n in nomlar if n in vals and n not in toldirilgan]
            if not yangi:
                break
            for nom in yangi:
                tur, v = vals[nom]
                toldir(page, nom, tur, v)
                toldirilgan.add(nom)
                page.wait_for_timeout(400)
        nomalum = [n for n in nomlar if n not in vals and "/" in n and not n.endswith(("_info", "_note", "tanishtirish", "login_status"))]
        page.wait_for_timeout(400)
        err = xatolar(page)
        if err:
            raise RuntimeError(f"Forma xatosi: {err}")
        nxt = page.locator("a.next-page")
        if nxt.count() and nxt.first.is_visible() and nxt.first.is_enabled():
            if nomalum and not any(n in toldirilgan for n in nomlar):
                log(f"  ogohlantirish: robot bilmaydigan savol: {nomalum}")
            nxt.first.click()
            page.wait_for_timeout(700)
            err = xatolar(page)
            if err:
                raise RuntimeError(f"Keyingisiga o'tmadi: {err}")
            continue
        # "Next" yo'q: oxiriga yetdikmi yoki biror savolda to'xtab qoldikmi?
        sub = page.locator("#submit-form")
        for _ in range(10):
            if sub.is_visible() or (nxt.count() and nxt.first.is_visible()):
                break
            page.wait_for_timeout(500)
        if nxt.count() and nxt.first.is_visible():
            continue
        if not sub.is_visible():
            raise RuntimeError(f"Forma to'xtab qoldi (login noto'g'rimi?). Ko'rinayotgan maydonlar: {nomlar}")
        break
    shot = DATA / "skrinshotlar" / f"{q['sahifa']:02d}_{q['stir']}.png"
    shot.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(shot), full_page=True)
    qiymat = page.evaluate("""() => { const o = {};
      for (const el of document.querySelectorAll('form.or [name]')) {
        const n = el.getAttribute('name'); if (!n.startsWith('/')) continue;
        if ((el.type === 'radio' || el.type === 'checkbox') && !el.checked) continue;
        let v = el.type === 'file' ? (el.files[0] && el.files[0].name) || el.dataset.loadedFileName || '' : el.value;
        if (/password/.test(n)) v = v ? '***' : '';
        if (v) o[n.split('/').slice(2).join('/')] = v; }
      return o; }""")
    import json
    (DATA / "skrinshotlar" / f"{q['sahifa']:02d}_{q['stir']}.json").write_text(
        json.dumps(qiymat, ensure_ascii=False, indent=1), encoding="utf-8")
    if not live:
        return f"sinov: to'ldirildi ({len(toldirilgan)} maydon), topshirilmadi"
    javob = {}
    page.on("response", lambda r: javob.setdefault("status", r.status) if "submission" in r.url else None)
    page.locator("#submit-form, button.btn-primary:has-text('Submit'), button:has-text('Отправить')").first.click()
    for _ in range(60):
        page.wait_for_timeout(500)
        dlg = page.locator(".vex-dialog-message, .vex-content")
        if javob or (dlg.count() and dlg.first.is_visible()):
            break
    matn = dlg.first.inner_text().strip()[:120] if dlg.count() and dlg.first.is_visible() else ""
    ok_btn = page.locator(".vex-dialog-button-primary")
    if ok_btn.count() and ok_btn.first.is_visible():
        ok_btn.first.click()
    st = javob.get("status")
    if st and st >= 400:
        raise RuntimeError(f"Server rad etdi: HTTP {st} {matn}")
    return f"topshirildi (HTTP {st or '-'}) {matn}".strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="haqiqatan topshirish")
    ap.add_argument("--faqat", help="faqat shu sahifalar, masalan 3,4,5")
    ap.add_argument("--royxat", default=str(ROOT / "royxat.xlsx"))
    a = ap.parse_args()
    login, parol = env()
    DATA.mkdir(exist_ok=True)

    wb = load_workbook(a.royxat)
    ws = wb["royxat"]
    h = [c.value for c in ws[1]]
    col = {n: i + 1 for i, n in enumerate(h)}
    faqat = {int(x) for x in a.faqat.split(",")} if a.faqat else None

    navbat = []
    for r in range(2, ws.max_row + 1):
        q = {n: ws.cell(r, col[n]).value for n in h}
        if faqat and q["sahifa"] not in faqat:
            continue
        if str(q["kiritilsin"]).strip().lower() not in ("ha", "1", "yes"):
            continue
        if str(q.get("holat") or "").startswith("topshirildi"):
            continue
        yoq = [n for n in ("stir", "mahalla", "sabab", "q31", "faol_toxtagan", "hujjat_turi",
                           "hujjat_raqam", "hujjat_sana", "manba", "manba_fio", "manba_tel") if not q.get(n)]
        if yoq:
            log(f"{q['sahifa']}-sahifa o'tkazildi: bo'sh maydonlar {yoq}")
            ws.cell(r, col["holat"]).value = f"bo'sh: {', '.join(yoq)}"
            continue
        navbat.append((r, q))
    wb.save(a.royxat)
    log(f"{'JONLI' if a.live else 'SINOV'} rejim: {len(navbat)} ta yozuv navbatda")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(DATA / "brauzer_profili"), channel="chrome", headless=False,
            geolocation={"latitude": GPS[0], "longitude": GPS[1], "accuracy": 5},
            permissions=["geolocation"], viewport=None, args=["--start-maximized"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for r, q in navbat:
            log(f"{q['sahifa']}-sahifa: STIR {q['stir']} {q['nomi']} ...")
            try:
                natija = bitta_yozuv(page, q, login, parol, a.live)
            except (RuntimeError, PWTimeout, ValueError) as e:
                natija = f"xato: {e}"
                page.screenshot(path=str(DATA / "skrinshotlar" / f"{q['sahifa']:02d}_xato.png"), full_page=True)
            log(f"   -> {natija}")
            if a.live or natija.startswith("xato"):
                ws.cell(r, col["holat"]).value = natija
                wb.save(a.royxat)
            if not a.live:
                input("   Brauzerda tekshiring. Keyingisiga o'tish uchun Enter bosing...")
            time.sleep(1)
        ctx.close()
    log("Tugadi. Natijalar royxat.xlsx 'holat' ustunida.")


if __name__ == "__main__":
    main()
