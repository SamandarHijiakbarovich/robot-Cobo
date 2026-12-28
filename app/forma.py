"""ee4.stat.uz 4a-SHAKL formasini brauzer orqali to'ldirish va topshirish."""
import json
import re
from pathlib import Path

FORM_URL = "https://ee4.stat.uz/x/fdXtoGwp"
P = "/aaWqzQfhegmbxzSSVKXjvk/"
VILOYAT = "1722"
JAVOB_KUTISH_S = 30
_SKIP = ("_info", "_note", "tanishtirish", "login_status")


def _sana(v: str) -> str:
    v = str(v).strip()
    m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", v)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else v


def qiymatlar(yozuv: dict, login: str, parol: str, gps: tuple[float, float]) -> dict[str, tuple[str, object]]:
    """Forma maydoni -> (tur, qiymat). Qaysi savol ko'rinsa, robot shu yerdan oladi."""
    rasm = str(yozuv["rasm"])
    return {
        "passport/m00_begin": ("radio", "1"),
        "login_page/login": ("text", login),
        "login_page/password": ("text", parol),
        "bob1/stir": ("text", str(yozuv["stir"])),
        "bob1/org_name_manual": ("text", f'"{yozuv["nomi"]}"'),
        "bob1/province": ("radio", VILOYAT),
        "bob1/tuman": ("radio", str(yozuv["tuman_kod"])),
        "bob1/mahalla": ("radio", str(yozuv["mahalla_kod"])),
        "bob2/q31": ("radio", yozuv["q31"]),
        "bob2/sabab": ("radio", str(yozuv["sabab"]).zfill(2)),
        "bob2/faol_toxtagan": ("date", _sana(yozuv["faol_toxtagan"])),
        "bob2/hujjat_bor": ("radio", "1"),
        "bob2/hujjat_turi": ("text", yozuv["hujjat_turi"]),
        "bob2/hujjat_raqam": ("text", str(yozuv["hujjat_raqam"])),
        "bob2/hujjat_sana": ("date", _sana(yozuv["hujjat_sana"])),
        "bob2/hujjat_rasm": ("file", rasm),
        "g4/manba": ("radio", yozuv["manba"]),
        "g4/manba_fio": ("text", yozuv["manba_fio"]),
        "g4/manba_tel": ("text", str(yozuv["manba_tel"]).replace(" ", "")),
        "g5/gps": ("gps", tuple(gps)),
        "g5/foto_bino": ("file", rasm),
    }


def javob_holati(method: str, url: str, status: int) -> str | None:
    """Faqat yozuvni yuboruvchi POST /submission javobi hisobga olinadi."""
    if method != "POST" or "max-size" in url or not re.search(r"/submission(/[^/?]+)?/?(\?|$)", url):
        return None
    if status in (408, 429) or status >= 500:
        return "nomalum"   # proksi xatosi: server yozuvni saqlagan bo'lishi mumkin
    return "xato" if status >= 400 else "topshirildi"


def skrin_qiymatlari_redakt(d: dict) -> dict:
    return {k: ("***" if "password" in k and v else v) for k, v in d.items()}


def brauzer_och(p, papka: Path):
    """p = sync_playwright() obyekti. Avval Edge, bo'lmasa Chrome."""
    xato = None
    for kanal in ("msedge", "chrome"):
        try:
            return p.chromium.launch_persistent_context(
                str(papka), channel=kanal, headless=False, viewport=None, args=["--start-maximized"])
        except Exception as e:  # kanal o'rnatilmagan
            xato = e
    raise RuntimeError(f"Edge ham, Chrome ham topilmadi: {xato}")


def _korinadigan(page) -> list[str]:
    return [n.replace(P, "") for n in page.evaluate("""() => {
      const seen = new Set();
      for (const el of document.querySelectorAll('form.or [name]')) {
        const q = el.closest('.question, .or-group, fieldset');
        if (!q || !q.offsetParent || el.closest('.disabled, .or-branch.disabled')) continue;
        if (el.closest('.current') || !document.querySelector('form.or.pages')) seen.add(el.getAttribute('name'));
      }
      return [...seen];
    }""")]


def _toldir(page, nom, tur, v):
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
    elif tur == "file":
        page.locator(f"input[type=file]{sel}").set_input_files(v)
    elif tur == "gps":
        q = page.locator(f"input{sel}").locator("xpath=ancestor::*[contains(@class,'question')][1]")
        for n, val in (("lat", v[0]), ("long", v[1])):
            f = q.locator(f'input[name="{n}"]')
            f.fill(str(val))
            f.dispatch_event("change")


def _xatolar(page) -> list[str]:
    return page.evaluate("""() => [...document.querySelectorAll(
        '.invalid-required, .invalid-constraint, .invalid-relevant')]
        .filter(e => e.offsetParent).map(e => (e.querySelector('.question-label.active')||e).innerText.trim().slice(0,80))""")


def _toldir_hammasi(page, vals):
    toldirilgan = set()
    for _ in range(60):
        while True:  # bir javob yangi savolni ochishi mumkin
            nomlar = _korinadigan(page)
            yangi = [n for n in nomlar if n in vals and n not in toldirilgan]
            if not yangi:
                break
            for nom in yangi:
                _toldir(page, nom, *vals[nom])
                toldirilgan.add(nom)
                page.wait_for_timeout(400)
        page.wait_for_timeout(400)
        if err := _xatolar(page):
            raise RuntimeError(f"Forma xatosi: {err}")
        nxt = page.locator("a.next-page")
        sub = page.locator("#submit-form")
        for _ in range(10):
            if sub.is_visible() or (nxt.count() and nxt.first.is_visible()):
                break
            page.wait_for_timeout(500)
        if nxt.count() and nxt.first.is_visible():
            nxt.first.click()
            page.wait_for_timeout(700)
            if err := _xatolar(page):
                raise RuntimeError(f"Keyingi sahifaga o'tmadi: {err}")
            continue
        if not sub.is_visible():
            bilinmagan = [n for n in nomlar if n not in vals and "/" in n and not n.endswith(_SKIP)]
            raise RuntimeError("Forma to'xtab qoldi (login yoki parol noto'g'ri bo'lishi mumkin)"
                               + (f"; noma'lum savollar: {bilinmagan}" if bilinmagan else ""))
        return toldirilgan
    raise RuntimeError("Forma juda uzun, oxiriga yetmadi")


def topshir(page, yozuv: dict, login: str, parol: str, gps, live: bool, skrin_papka: Path) -> tuple[str, str]:
    """Bitta yozuvni to'ldiradi (live=True bo'lsa topshiradi). (holat, natija) qaytaradi, istisno tashlamaydi."""
    skrin_papka.mkdir(parents=True, exist_ok=True)
    nom = f"{yozuv.get('id', 0)}_{yozuv['stir']}"
    try:
        page.goto(FORM_URL)
        page.wait_for_selector("form.or", timeout=60000)
        page.wait_for_timeout(1500)
        toldirilgan = _toldir_hammasi(page, qiymatlar(yozuv, login, parol, gps))
        page.screenshot(path=str(skrin_papka / f"{nom}.png"), full_page=True)
        qiymat = page.evaluate("""() => { const o = {};
          for (const el of document.querySelectorAll('form.or [name]')) {
            const n = el.getAttribute('name'); if (!n.startsWith('/')) continue;
            if ((el.type === 'radio' || el.type === 'checkbox') && !el.checked) continue;
            const v = el.type === 'file' ? (el.files[0] && el.files[0].name) || '' : el.value;
            if (v) o[n.split('/').slice(2).join('/')] = v; }
          return o; }""")
        (skrin_papka / f"{nom}.json").write_text(
            json.dumps(skrin_qiymatlari_redakt(qiymat), ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:
        try:
            page.screenshot(path=str(skrin_papka / f"{nom}_xato.png"), full_page=True)
        except Exception:
            pass
        return "xato", str(e)[:300]
    if not live:
        return "yangi", f"sinov: {len(toldirilgan)} maydon to'ldirildi, topshirilmadi"

    javob = {}

    def eshit(r):
        h = javob_holati(r.request.method, r.url, r.status)
        if h:
            javob.setdefault("holat", h)
            javob.setdefault("status", r.status)
    page.on("response", eshit)
    try:
        page.locator("#submit-form").click()
        for _ in range(JAVOB_KUTISH_S * 2):
            page.wait_for_timeout(500)
            if javob:
                break
        dlg = page.locator(".vex-dialog-message")
        matn = dlg.first.inner_text().strip()[:150] if dlg.count() and dlg.first.is_visible() else ""
        ok = page.locator(".vex-dialog-button-primary")
        if ok.count() and ok.first.is_visible():
            ok.first.click()
    except Exception as e:
        return "nomalum", f"Topshirish paytida xato, server javobi noma'lum: {str(e)[:200]}"
    finally:
        page.remove_listener("response", eshit)
    st = javob.get("status")
    if st is None:
        return "nomalum", (f"Server javobi kelmadi ({JAVOB_KUTISH_S} s). Forma yozuvni keyinroq o'zi yuborishi "
                           f"mumkin — Kobo'da tekshiring, qayta topshirmang. {matn}").strip()
    if javob["holat"] == "nomalum":
        return "nomalum", f"Server xatosi HTTP {st}: yozuv saqlangan bo'lishi mumkin, Kobo'da tekshiring. {matn}".strip()
    if javob["holat"] == "xato":
        return "xato", f"Server rad etdi: HTTP {st} {matn}".strip()
    return "topshirildi", f"HTTP {st}"
