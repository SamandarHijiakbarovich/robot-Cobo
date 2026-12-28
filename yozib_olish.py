"""Yozib olish rejimi: Chrome ochiladi, siz formani qo'lda to'ldirib topshirasiz,
skript har bir qadamingizni data/yozuv.jsonl ga yozib boradi. Parol yozilmaydi.

Ishga tushirish:  .venv/bin/python yozib_olish.py
"""
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

FORM_URL = "https://ee4.stat.uz/x/fdXtoGwp"
GPS = {"latitude": 37.244323, "longitude": 67.316799, "accuracy": 5}
DATA = Path(__file__).parent / "data"
LOG = DATA / "yozuv.jsonl"

RECORDER_JS = r"""
(() => {
  if (window.__recInstalled) return; window.__recInstalled = true;
  const send = (o) => { try { window.__rec(Object.assign({t: Date.now()}, o)); } catch (e) {} };
  const short = (n) => (n || '').split('/').slice(-2).join('/');
  const labelOf = (el) => {
    const q = el.closest('.question, label');
    const l = q && q.querySelector('.question-label.active');
    return l ? l.innerText.trim().slice(0, 80) : '';
  };
  const optLabel = (el) => {
    const l = el.closest('label');
    const s = l && l.querySelector('.option-label.active');
    return s ? s.innerText.trim().slice(0, 80) : '';
  };
  const secret = (el) => el.type === 'password' || /password/.test(el.name || '');
  document.addEventListener('change', (e) => {
    const el = e.target; if (!el.name) return;
    let v = el.value;
    if (secret(el)) v = '***';
    if (el.type === 'file') v = [...el.files].map(f => f.name).join(',');
    send({ev: 'change', name: short(el.name), type: el.type || el.tagName, value: v,
          checked: el.checked, option: optLabel(el), question: labelOf(el)});
  }, true);
  document.addEventListener('click', (e) => {
    const b = e.target.closest('button, a.btn, .btn, [role=button]');
    if (b) send({ev: 'click', button: (b.innerText || b.title || b.className).trim().slice(0, 60)});
  }, true);
  const redact = (s) => s.replace(/<(password[a-z_]*)>[^<]*<\/\1>/g, '<$1>***</$1>');
  const _open = XMLHttpRequest.prototype.open, _send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (m, u) { this.__u = u; this.__m = m; return _open.apply(this, arguments); };
  XMLHttpRequest.prototype.send = function (b) {
    try {
      if (b instanceof FormData) {
        const parts = [];
        for (const [k, v] of b.entries()) {
          if (v instanceof Blob) {
            parts.push({k, name: v.name, type: v.type, size: v.size});
            if ((v.type || '').includes('xml')) v.text().then(x => send({ev: 'submission_xml', url: this.__u, xml: redact(x)}));
          }
        }
        send({ev: 'submit', url: this.__u, method: this.__m, parts});
        this.addEventListener('loadend', () => send({ev: 'submit_result', url: this.__u, status: this.status}));
      }
    } catch (e) {}
    return _send.apply(this, arguments);
  };
})();
"""


def main():
    DATA.mkdir(exist_ok=True)
    print(f"Yozuv fayli: {LOG}")
    with sync_playwright() as p, LOG.open("a", encoding="utf-8") as log:
        ctx = p.chromium.launch_persistent_context(
            str(DATA / "brauzer_profili"),
            channel="chrome",
            headless=False,
            geolocation=GPS,
            permissions=["geolocation"],
            viewport=None,
            args=["--start-maximized"],
        )

        def rec(_source, obj):
            log.write(json.dumps(obj, ensure_ascii=False) + "\n")
            log.flush()
            if obj.get("ev") in ("submit", "submit_result"):
                print(">>", obj)

        ctx.expose_binding("__rec", rec)
        ctx.add_init_script(RECORDER_JS)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        rec(None, {"ev": "session_start", "t": int(time.time() * 1000)})
        page.goto(FORM_URL)
        print("Brauzer ochildi. Formani to'ldirib topshiring, so'ng brauzerni yoping.")
        try:
            while ctx.pages:
                ctx.pages[0].wait_for_timeout(1000)
        except Exception:
            pass
        print("Brauzer yopildi, yozuv saqlandi.")


if __name__ == "__main__":
    main()
