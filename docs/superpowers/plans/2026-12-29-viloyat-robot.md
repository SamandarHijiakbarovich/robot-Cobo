# Viloyat 4a-SHAKL robot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Windows xodim kompyuterida ishlaydigan lokal veb-ilova: ma'lumotnomalar yuklanadi, OCR qilinadi, xodim tekshiradi, robot 4a-SHAKL ga topshiradi.

**Architecture:** Flask `127.0.0.1:8765` da; SQLite yozuvlar bazasi; fon oqimi navbatdan yozuvlarni olib Playwright (Edge/Chrome) bilan formani to'ldiradi. Mavjud `ajratish.py`/`robot.py` mantiqi `app/ocr.py` va `app/forma.py` ga ko'chiriladi.

**Tech Stack:** Python 3.10+, Flask, Playwright, PyMuPDF, Pillow, pillow-heif, pytesseract, openpyxl, pytest.

**Spec:** `docs/superpowers/specs/2026-12-29-viloyat-robot-design.md`

## Global Constraints
- Forma: `https://ee4.stat.uz/x/fdXtoGwp`, maydon prefiksi `/aaWqzQfhegmbxzSSVKXjvk/`, viloyat kodi `1722`.
- Hududlar faqat `surxondaryo.json` dan (15 tuman, 778 mahalla).
- Telefon, hujjat raqami, hujjat sanasi, faoliyat to'xtagan sana, q31 — hech qachon sukut qiymat bilan to'ldirilmaydi.
- Parol diskka, logga, skrinshot JSON'iga yozilmaydi.
- Ma'lumotlar papkasi: Windows `%LOCALAPPDATA%\KoboRobot`, boshqa OS `~/.kobo-robot`; `KOBO_DATA` env bilan almashtiriladi (testlar uchun).
- UI matni o'zbekcha (lotin).
- Brauzer: avval `channel="msedge"`, bo'lmasa `channel="chrome"`.

## Review Focus
- iPhone'dan HEIC surat yuklansa — oddiy JPG kabi o'qilishi kerak (Task 2 testi).
- Yon tomonga burilgan telefon surati (EXIF orientation) — to'g'ri burilib OCR qilinishi kerak (Task 2 testi).
- Oldin topshirilgan STIR qayta yuklansa — qator "takror" deb belgilanadi, navbatga qo'yib bo'lmaydi (Task 3 testi).
- Topshirish paytida internet uzilsa va javob noma'lum bo'lsa — yozuv "noma'lum" holatga o'tadi, avtomatik qayta topshirilmaydi (Task 5 testi).
- Dastur qayta ishga tushirilganda navbatda qolganlar — parol xotirada yo'q, ular "navbatda" holatida kutadi, xodim qayta kirgach davom etadi (Task 5 testi).

---

### Task 1: Hududlar (`app/hudud.py`)

**Files:** Create `app/__init__.py`, `app/hudud.py`, `tests/test_hudud.py`

**Interfaces:**
- Produces: `tumanlar() -> list[dict]` (`{"kod","nom"}`); `mahallalar(tuman_kod: str) -> dict[str, str]` (kod→nom); `tuman_top(matn: str) -> str | None` (kod); `mahalla_top(matn: str, tuman_kod: str | None) -> str | None` (kod); `norm(s: str) -> str`.

- [ ] **Step 1: Failing tests**
```python
def test_tuman_termiz_shahar():   assert tuman_top('бўлган Термиз шаҳар "Жайхун" маҳалла') == "1722401"
def test_tuman_denov():           assert tuman_top("Денов тумани ... маҳалла") == "1722210"
def test_mahalla_kirill():        assert mahalla_top('Термиз шахар "Марифат" маҳалла', "1722401") == "202767264"
def test_mahalla_lotin():         assert mahalla_top('"Alisher Navoiy" МФЙ раиси', "1722401") == "202777711"
def test_header_not_mahalla():    assert mahalla_top("Ўзбекистон Республикаси Президентининг", "1722401") is None
def test_mahallalar_count():      assert len(mahallalar("1722401")) == 37
```

- [ ] **Step 2:** `pytest tests/test_hudud.py -v` → FAIL (import error)
- [ ] **Step 3:** Implement. `norm`: kichik harf, ҳ→х қ→к ғ→г ў→у, ъ/ь/apostroflar olib tashlanadi, faqat harf-raqam. Kirill va lotin (transliteratsiya) shakllari indekslanadi. Mahalla qidirish tartibi: `"<nom>" МФЙ раиси` → `шаҳар/тумани "<nom>" маҳалла` → eng uzun mos kelgan nom (“Ўзбекистон Республикаси” iborasi oldin olib tashlanadi). `tuman_top`: "Термиз шаҳар" → 1722401, "Термиз тумани" → Термиз тумани kodi, aks holda `<nom> тумани`.
- [ ] **Step 4:** `pytest tests/test_hudud.py -v` → PASS
- [ ] **Step 5:** `git commit -m "hudud: Surxondaryo tuman/mahalla qidirish"`

### Task 2: OCR (`app/ocr.py`)

**Files:** Create `app/ocr.py`, `tests/test_ocr.py`, `tests/fixtures/p01.txt` … (hozirgi 19 ta OCR matnidan 5 tasi: 01, 02, 03, 17, 19)

**Interfaces:**
- Consumes: `hudud.tuman_top`, `hudud.mahalla_top`.
- Produces: `sahifalar(fayl: Path, chiqish_papka: Path) -> list[Path]` (har sahifa/rasm uchun JPG, EXIF bo'yicha burilgan, uzun tomoni ≤ 2000px); `matn_ol(rasm: Path) -> str` (tesseract `uzb_cyrl+rus+eng`); `maydonlar(matn: str) -> dict` kalitlari `stir, nomi, tuman_kod, mahalla_kod, sabab, manba_fio` (topilmasa `""`); `lotinga(s: str) -> str`.

- [ ] **Step 1: Failing tests**
```python
def test_p01(): m = maydonlar(fx("p01")); assert (m["stir"], m["mahalla_kod"], m["sabab"], m["manba_fio"]) == ("300623079", "203624014", "06", "G.Erkaboeva")
def test_p17_vafot(): assert maydonlar(fx("p17"))["sabab"] == "04"
def test_p02_qamoq_nom(): m = maydonlar(fx("p02")); assert m["sabab"] == "06" and m["stir"] == "311995576"
def test_lotinga(): assert lotinga("Ж.Худойбердиев") == "J.Xudoyberdiev"
def test_pdf_pages(tmp_path): assert len(sahifalar(KOBO_PDF_3SAHIFA, tmp_path)) == 3      # fixture: 3 sahifali kichik PDF
def test_heic(tmp_path): assert sahifalar(HEIC_FIXTURE, tmp_path)[0].suffix == ".jpg"
def test_exif_rotation(tmp_path):   # 90° EXIF bilan saqlangan portret rasm -> natija bo'yi > eni
    out = sahifalar(ROTATED_FIXTURE, tmp_path)[0]; w, h = Image.open(out).size; assert h > w
```
Fixture rasmlarni testning o'zida Pillow bilan yasang (HEIC uchun `pillow_heif.register_heif_opener()`).
- [ ] **Step 2:** `pytest tests/test_ocr.py -v` → FAIL
- [ ] **Step 3:** Implement. PDF → PyMuPDF `page.get_pixmap(dpi=150)`; rasm → Pillow + `ImageOps.exif_transpose`; HEIC → pillow-heif. Regexlar `ajratish.py` dan ko'chiriladi (STIR 9 raqam, nom `ётган "..."` + HOMOGLIF, sabab: вафот→04; хориж/чет эл/қамоқ/жазони ижро/яшамаслиг→06; rais `раиси … X.Фамилия`). `pytesseract.pytesseract.tesseract_cmd` Windows'da `C:\Program Files\Tesseract-OCR\tesseract.exe` mavjud bo'lsa shu.
- [ ] **Step 4:** `pytest tests/test_ocr.py -v` → PASS
- [ ] **Step 5:** `git commit -m "ocr: PDF/JPG/PNG/HEIC dan maydonlar ajratish"`; eski `ajratish.py` o'chiriladi.

### Task 3: Baza va tekshiruv (`app/db.py`)

**Files:** Create `app/db.py`, `tests/test_db.py`

**Interfaces:**
- Produces: `Baza(path: Path)`; `.qosh(yozuv: dict) -> int`; `.ol(id) -> dict`; `.yangila(id, **maydonlar)`; `.royxat(holat: str | None = None) -> list[dict]`; `.topshirilgan_stir(stir) -> bool`; `tekshir(yozuv: dict, baza: Baza) -> list[str]` (xato matnlari, bo'sh = tayyor).
- Jadval `yozuv`: id, fayl, rasm, stir, nomi, tuman_kod, mahalla_kod, sabab, q31, faol_toxtagan, hujjat_turi (default "Ma'lumotnoma"), hujjat_raqam, hujjat_sana, manba (default "mahalla_raisi"), manba_fio, manba_tel, holat (`yangi|navbatda|ishlanmoqda|topshirildi|xato|nomalum`), natija, yaratilgan, topshirilgan.

- [ ] **Step 1: Failing tests**
```python
def test_bosh_maydonlar(b): assert set(tekshir({"stir": "123"}, b)) >= {"STIR 9 ta raqam bo'lishi kerak", "Telefon kiritilmagan", "Hujjat raqami kiritilmagan", "Hujjat sanasi kiritilmagan", "Faoliyat to'xtagan sana kiritilmagan", "3.1 tanlanmagan"}
def test_tel_format(b): assert "Telefon noto'g'ri" in tekshir(toliq(manba_tel="12345"), b)
def test_tayyor(b): assert tekshir(toliq(), b) == []
def test_takror_stir(b): i = b.qosh(toliq()); b.yangila(i, holat="topshirildi"); assert "Bu STIR avval topshirilgan" in tekshir(toliq(), b)
def test_fio_lotin(b): assert "F.I.Sh. lotin harflarida bo'lsin" in tekshir(toliq(manba_fio="Ж.Худойбердиев"), b)
```
(`toliq()` — hamma majburiy maydoni to'g'ri to'ldirilgan dict qaytaradigan test helperi.) Telefon regex formadagidek: `^(\+998)?\d{9}$`.
- [ ] **Step 2:** FAIL → **Step 3:** implement (sqlite3, `check_same_thread=False` + `threading.Lock`) → **Step 4:** PASS
- [ ] **Step 5:** `git commit -m "db: yozuvlar bazasi va tekshiruv"`

### Task 4: Forma to'ldiruvchi (`app/forma.py`)

**Files:** Create `app/forma.py`, `tests/test_forma.py`; delete `robot.py`, `yozib_olish.py`, `robot.sh` after port.

**Interfaces:**
- Consumes: `Baza` yozuv dict.
- Produces: `qiymatlar(yozuv: dict, login: str, parol: str, gps: tuple[float, float]) -> dict[str, tuple[str, object]]`; `brauzer_och(papka: Path) -> BrowserContext`; `topshir(page, yozuv, login, parol, gps, live: bool, skrin_papka: Path) -> tuple[str, str]` — holat (`topshirildi|xato|nomalum`) va natija matni. Istisno tashlamaydi.

- [ ] **Step 1: Failing tests** (faqat sof funksiya; sayt bilan test qo'lda)
```python
def test_qiymatlar_tuman(): v = qiymatlar(toliq(tuman_kod="1722212", mahalla_kod="X"), "l", "p", (1, 2)); assert v["bob1/tuman"] == ("radio", "1722212") and v["bob1/province"] == ("radio", "1722")
def test_sana_format(): assert qiymatlar(toliq(hujjat_sana="14.12.2026"), "l", "p", (1, 2))["bob2/hujjat_sana"] == ("date", "2026-12-14")
def test_parol_jsonda_yoq(): assert "p4r0l" not in json.dumps(skrin_qiymatlari_redakt({"login_page/password": "p4r0l"}))
```
- [ ] **Step 2:** FAIL → **Step 3:** `robot.py` dagi `korinadigan_savollar`, `toldir`, `xatolar`, sahifa sikli (yangi savol chiqmay qolguncha to'ldirish), submit va `submission` javobini ko'chiring. Submit'dan keyin 30 s ichida javob kelmasa → `("nomalum", ...)`. HTTP ≥ 400 → `xato`. `brauzer_och`: `msedge`, bo'lmasa `chrome`, geolokatsiya ruxsati bilan.
- [ ] **Step 4:** PASS. **Qo'lda:** `python -m app.forma --sinov <id>` bitta yozuvni topshirmasdan to'ldirishi.
- [ ] **Step 5:** `git commit -m "forma: robotni modulga ko'chirish"`

### Task 5: Navbat (`app/navbat.py`)

**Files:** Create `app/navbat.py`, `tests/test_navbat.py`

**Interfaces:**
- Consumes: `Baza`, `forma.topshir`.
- Produces: `Navbat(baza, topshir_fn=forma.topshir, brauzer_fn=forma.brauzer_och)`; `.kirish(login, parol)`; `.chiqish()`; `.qosh(ids: list[int])` (faqat `tekshir()==[]` bo'lganlar `navbatda` ga o'tadi, qolganlari ro'yxat bilan qaytariladi); `.ishga_tushir()` / `.toxtat()`; `.holat() -> dict` (`ishlayapti`, `joriy_id`, `navbatda_soni`).

- [ ] **Step 1: Failing tests** (soxta `topshir_fn` bilan)
```python
def test_ketma_ket(): ... 3 ta yozuv -> hammasi "topshirildi", topshir_fn 3 marta chaqirilgan
def test_nomalum_qayta_yuborilmaydi(): topshir_fn ("nomalum","timeout") qaytaradi -> holat "nomalum", ikkinchi sikl uni olmaydi
def test_parolsiz_kutadi(): kirish() chaqirilmagan -> navbatdagilar "navbatda" qoladi, topshir_fn chaqirilmaydi
def test_xato_keyingisiga_otadi(): 1-chi "xato", 2-chi "topshirildi"
```
- [ ] **Step 2:** FAIL → **Step 3:** `threading.Thread(daemon=True)`; parol faqat obyekt atributida; har yozuvdan oldin `holat=ishlanmoqda`. → **Step 4:** PASS
- [ ] **Step 5:** `git commit -m "navbat: fon topshirish oqimi"`

### Task 6: Veb-ilova (`app/server.py`, `app/templates/`, `app/static/`)

**Files:** Create `app/server.py`, `app/sozlama.py`, `app/templates/{base,kirish,asosiy,sozlamalar}.html`, `app/static/app.js`, `app/static/style.css`, `tests/test_server.py`, `run.py`

**Interfaces:**
- Consumes: hamma oldingi modullar.
- Produces (HTTP): `GET /` (kirmagan bo'lsa `/kirish` ga); `POST /kirish` (login, parol → `navbat.kirish`); `GET|POST /sozlamalar` (tuman_kod, lat, lon → `sozlamalar.json`); `POST /api/yuklash` (multipart `fayllar[]` → har sahifa uchun yozuv, OCR fonda, JSON id lar); `GET /api/yozuvlar`; `PATCH /api/yozuv/<id>`; `POST /api/hammasiga` (`maydon`, `qiymat`, `ids`) — faqat ruxsat etilgan maydonlar: `hujjat_sana, faol_toxtagan, manba_tel, q31, sabab`; `POST /api/topshir` (`ids`); `GET /rasm/<id>`; `GET /eksport.xlsx`; `DELETE /api/yozuv/<id>` (faqat `topshirildi` bo'lmaganlar).
- `run.py`: serverni ishga tushiradi va brauzerda `http://127.0.0.1:8765` ochadi.

- [ ] **Step 1: Failing tests** (Flask test client, soxta navbat)
```python
def test_kirmasdan_redirect(c): assert c.get("/").status_code == 302
def test_yuklash_pdf(c): r = c.post("/api/yuklash", data={"fayllar": [(pdf3, "a.pdf")]}); assert len(r.json["ids"]) == 3
def test_hammasiga_taqiqlangan_maydon(c): assert c.post("/api/hammasiga", json={"maydon": "stir", "qiymat": "1", "ids": [1]}).status_code == 400
def test_topshir_tekshiruvsiz_rad(c): r = c.post("/api/topshir", json={"ids": [bosh_id]}); assert r.json["rad"][0]["id"] == bosh_id
def test_eksport(c): assert c.get("/eksport.xlsx").headers["Content-Type"].startswith("application/vnd.openxmlformats")
```
- [ ] **Step 2:** FAIL → **Step 3:** implement. UI: jadval (rasm kichik ko'rinishi, bosilsa modal), har maydon inline input; tuman/mahalla `<select>` (`/api/hududlar`); qatorda xatolar qizil; holat har 2 s da `/api/yozuvlar` so'rovi bilan yangilanadi; "Tanlanganlarni topshirish" tugmasi. JS freymvorksiz.
- [ ] **Step 4:** PASS. **Qo'lda:** `python run.py`, Kobo.pdf yuklab, 1 yozuvni sinov rejimida to'ldirish.
- [ ] **Step 5:** `git commit -m "server: veb-interfeys"`

### Task 7: Windows o'rnatish va hujjat

**Files:** Create `Ornatish.bat`, `ornatish.ps1`, `Robot.bat`, `requirements.txt`; rewrite `README.md` (xodimlar uchun qadamlar, rasmlar o'rniga matn); delete `.env.example`.

- [ ] **Step 1:** `ornatish.ps1`: Python yo'q bo'lsa `winget install -e --id Python.Python.3.12`; Tesseract yo'q bo'lsa `winget install -e --id UB-Mannheim.TesseractOCR`; `uzb_cyrl.traineddata`, `rus.traineddata` ni `https://github.com/tesseract-ocr/tessdata_fast/raw/main/` dan `C:\Program Files\Tesseract-OCR\tessdata` ga yuklash (admin kerak → bat o'zini admin qilib qayta ochadi); `.venv` yaratish va `pip install -r requirements.txt`; ish stolida "Kobo Robot" yorlig'i.
- [ ] **Step 2:** `Robot.bat` → `.venv\Scripts\python run.py`.
- [ ] **Step 3:** Linux'da `pytest -q` → hammasi PASS; `python run.py` → sahifa ochiladi.
- [ ] **Step 4:** `git commit -m "Windows o'rnatish va README"`

### Task 8: GitHub'ga yuklash
- [ ] Foydalanuvchi `kobo-robot` (private) repo yaratadi va token beradi yoki o'zi push qiladi; `git push -u origin main`. Push'dan oldin `git ls-files` da `.env`, `*.xlsx`, `data/` yo'qligini tekshirish.
