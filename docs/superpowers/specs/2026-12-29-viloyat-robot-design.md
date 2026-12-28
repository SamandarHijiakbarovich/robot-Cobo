# Viloyat bo'yicha 4a-SHAKL robot — dizayn

## Maqsad
Surxondaryo viloyati statistika xodimlari (oddiy foydalanuvchilar) yopilgan/faoliyatsiz tashkilotlar
ma'lumotnomalarini istalgan ko'rinishda (PDF, JPG, PNG, telefon surati) yuklaydi; dastur ularni o'qiydi,
xodim tekshiradi, robot ee4.stat.uz dagi 4a-SHAKL formasiga brauzer orqali birma-bir topshiradi.

## Maqsad emas
- Boshqa viloyatlar, boshqa formalar.
- Markaziy server (har bir xodim kompyuteriga o'rnatiladi — foydalanuvchi tanlovi: 2-variant).

## Anti-maqsad (texnik ishlasa ham muvaffaqiyatsizlik)
- Dastur o'zi qiymat to'qib qo'ysa (telefon, hujjat raqami, sanalar). Bular xodim tomonidan kiritiladi.
- Xodim tekshirmagan yozuv topshirilsa.
- Bitta STIR ikki marta topshirilsa.
- Login/parol diskda ochiq saqlansa yoki boshqa joyga yuborilsa.

## Cheklovlar
- Xodim kompyuterlari Windows; texnik bilim yo'q → bitta `Ornatish.bat`, bitta `Robot.bat`.
- Brauzer: Windows'da doim bor Microsoft Edge (Playwright `channel="msedge"`), Chrome bo'lsa u ham.
- OCR: Tesseract (uzb_cyrl+rus+eng). PDF/rasm o'qish: PyMuPDF + Pillow (poppler kerak emas).
- Har bir anketada forma ichida login/parol so'raladi → xodim o'z logini bilan kiradi; parol faqat xotirada.

## Yondashuvlar
1. **Lokal veb-ilova (tanlandi):** Flask server `127.0.0.1` da, `Robot.bat` brauzerda sahifani ochadi.
   Fon oqimida Playwright robot. Oddiy, tanish (brauzer), Windows'da qulay.
2. Tkinter desktop GUI — rasm ko'rsatish va jadval tahrirlash noqulay, ko'rinishi eskicha.
3. Markaziy server — foydalanuvchi rad etdi.

## Xodim ko'radigan oqim
1. **Kirish:** login + parol (faqat shu seans uchun xotirada).
2. **Sozlamalar (bir marta):** tuman tanlash, GPS koordinata (lat, lon). `sozlamalar.json` da saqlanadi.
3. **Yuklash:** fayllarni sudrab tashlash. Ko'p sahifali PDF → har sahifa alohida ma'lumotnoma.
4. **Tekshirish jadvali:** har qator = bitta ma'lumotnoma, yonida rasm (bosilsa kattalashadi).
   OCR to'ldiradi: STIR, nom, tuman, mahalla (tanlov ro'yxati), sabab (01–07), manba F.I.Sh. (lotin).
   Xodim kiritadi: telefon, hujjat raqami, hujjat sanasi, faoliyat to'xtagan sana, 3.1 holat.
   "Hammasiga qo'llash" faqat xodim yozgan qiymatni boshqa qatorlarga nusxalaydi (masalan bir kunda kelgan hujjatlar sanasi).
   Bo'sh majburiy maydon yoki noto'g'ri STIR (9 raqam) → qator qizil, topshirib bo'lmaydi.
   Avval topshirilgan STIR → ogohlantirish, belgilanmaydi.
5. **Topshirish:** belgilangan qatorlar navbatga; robot fonda birma-bir topshiradi; jadvalda holat jonli
   yangilanadi: navbatda / to'ldirilmoqda / topshirildi (HTTP 201) / xato (sababi + skrinshot).
6. **Tarix:** topshirilganlar ro'yxati (SQLite), Excel'ga eksport.

## Texnik tuzilma
```
kobo-robot/
  app/
    server.py        Flask: sahifalar va JSON API
    ocr.py           fayl -> sahifa rasmlari -> matn -> maydonlar (ajratish.py dan)
    forma.py         Playwright: bitta yozuvni to'ldirish/topshirish (robot.py dan)
    navbat.py        fon oqimi, holatlar
    db.py            SQLite: yozuvlar, holat, topshirilgan STIRlar
    hudud.py         surxondaryo.json: tuman/mahalla qidirish
    templates/, static/
  surxondaryo.json   15 tuman, 778 mahalla (formadan olingan)
  Ornatish.bat, Robot.bat, ornatish.ps1
  tests/             OCR maydon ajratish, hudud qidirish, validatsiya testlari
```
Ma'lumotlar `%LOCALAPPDATA%\KoboRobot` (Linux'da `~/.kobo-robot`) da: yuklangan fayllar, rasmlar, db, log, skrinshotlar.

## Quruvchiga qoldirilganlar
UI dizayn tafsilotlari, xato matnlari, OCR regexlarini yaxshilash, o'rnatish skriptining aniq qadamlari.
