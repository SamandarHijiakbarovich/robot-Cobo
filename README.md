# Kobo robot — 4a-SHAKL ma'lumotnomalarini kiritish

PDF'dagi ma'lumotnomalarni o'qib, ee4.stat.uz dagi 4a-SHAKL formasiga brauzer orqali birma-bir kiritadi.

## Bir martalik sozlash
```bash
cp .env.example .env      # KOBO_LOGIN va KOBO_PAROL ni o'zingiz yozing
```

## Ish tartibi
1. **PDF -> Excel:** `.venv/bin/python ajratish.py "/yo'l/Kobo.pdf"`
   `royxat.xlsx` hosil bo'ladi. Sariq qatorlarni tekshiring, bo'sh ustunlarni to'ldiring
   (`hujjat_raqam`, `manba_tel` majburiy). `kiritilsin` = `yo'q` bo'lsa qator o'tkaziladi.
2. **Sinov:** `./robot.sh` — har bir qatorni to'ldiradi, lekin topshirmaydi. Brauzerda ko'rib, Enter bosasiz.
3. **Topshirish:** `./robot.sh --live` (yoki `./robot.sh --live --faqat 3,4`).
   Natija `royxat.xlsx` ning `holat` ustuniga yoziladi; topshirilganlar qayta topshirilmaydi.

Skrinshotlar: `data/skrinshotlar/`, jurnal: `data/robot.log`.

## Doimiy qiymatlar (robot.py)
Viloyat: Surxondaryo, tuman: Termiz sh., GPS: 37.244323, 67.316799, ikkala rasm joyiga ma'lumotnoma sahifasi.
