# Kobo Robot — 4a-SHAKL ma'lumotnomalarini topshirish

Surxondaryo viloyati statistika xodimlari uchun. Yopilgan yoki faoliyat yuritmayotgan tashkilotlar
haqidagi ma'lumotnomalarni (PDF, JPG, PNG, telefon surati) yuklaysiz, dastur ularni o'qiydi,
siz tekshirasiz, robot ee4.stat.uz dagi 4a-SHAKL formasiga birma-bir topshiradi.

## O'rnatish (bir marta, Windows)
1. Papkani kompyuterga ko'chiring, masalan `C:\KoboRobot`.
2. `Ornatish.bat` ni ikki marta bosing va "Ha" (administrator) deb javob bering.
   Python, Tesseract OCR va kerakli kutubxonalar o'rnatiladi (internet kerak, 5–10 daqiqa).
3. Ish stolida **Kobo Robot** yorlig'i paydo bo'ladi.

Brauzer sifatida Windows'dagi Microsoft Edge ishlatiladi (bo'lmasa Google Chrome).

## Ishlatish
1. **Kobo Robot** yorlig'ini bosing. Qora oyna ochiladi (uni yopmang) va brauzerda sahifa chiqadi.
2. **Kirish:** Kobo formasidagi login va parolingiz. Parol hech qayerga saqlanmaydi —
   dastur yopilsa, qayta kirasiz.
3. **Sozlamalar** (birinchi marta): tumaningiz va GPS koordinata (buyruqda ko'rsatilgani).
4. **Yuklash:** ma'lumotnomalarni sahifadagi ramkaga sudrab tashlang.
5. **Tekshirish:** har bir ma'lumotnoma jadvalda rasmi bilan chiqadi.
   - STIR, nom, mahalla, sabab, rais F.I.Sh. avtomatik o'qiladi — **rasm bilan solishtiring**.
   - Telefon, hujjat raqami, hujjat sanasi, faoliyat to'xtagan sana va 3.1 ni **o'zingiz kiritasiz**.
     Bir nechta qatorga bir xil qiymat kerak bo'lsa: qatorlarni belgilang, yuqorida maydon va qiymatni
     tanlab "Belgilanganlarga qo'llash" ni bosing.
   - Qizil qatorlar to'liq emas — ostidagi yozuvlar nimani tuzatish kerakligini aytadi.
6. **Sinab ko'rish:** qatorni belgilab "Sinab ko'rish" — robot formani to'ldiradi, lekin topshirmaydi.
7. **Topshirish:** qatorlarni belgilab "Belgilanganlarni topshirish". Holat ustunida natija:
   - *Topshirildi* — server qabul qildi.
   - *Xato* — sababi yozilgan, tuzatib qayta topshirasiz.
   - *Noma'lum* — server javobi kelmadi. Kobo'da tekshiring; robot uni qayta yubormaydi.
8. **Excel:** yuqoridagi "Excel" havolasi barcha yozuvlarni yuklab beradi.

Avval topshirilgan STIR qayta topshirilmaydi. Ma'lumotlar, rasmlar va skrinshotlar
`%LOCALAPPDATA%\KoboRobot` papkasida saqlanadi.

## Dasturchilar uchun
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/pytest -q          # testlar (Linux'da tesseract-ocr, tesseract-ocr-uzb-cyrl kerak)
.venv/bin/python run.py      # http://127.0.0.1:8765
```
Tuzilma: `app/hudud.py` (tuman/mahallalar, `surxondaryo.json`), `app/ocr.py`, `app/db.py`,
`app/forma.py` (Playwright), `app/navbat.py` (fon oqimi), `app/server.py` (Flask).
Dizayn: `docs/superpowers/specs/`, reja: `docs/superpowers/plans/`.
