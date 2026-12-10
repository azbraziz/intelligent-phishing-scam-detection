# Dataset Pesan Bahasa Indonesia (Fase 2)

File: `messages_id.csv` — 286 baris, kolom `text,label,pattern,source`.

## Sumber (jujur)

**Kurasi/sintetis** — dibuat oleh `build_dataset.py` dari template
pola scam lokal (hadiah undian, OTP/verifikasi palsu, akun diblokir,
pinjaman cepat cair, paket tertahan, investasi bodong, lowongan palsu,
bansos, dll) ditambah pesan normal sehari-hari dan pesan promo.
Setiap baris berasal dari template yang diisi slot (nama, bank,
nominal, tautan, nomor) secara deterministik (seed=42).

Ini **BUKAN korpus SMS asli dan BUKAN dataset publik**. Dataset publik
SMS Spam Collection (UCI, 5.574 pesan) sengaja TIDAK dipakai karena
berbahasa Inggris, sementara pengguna meminta Bahasa Indonesia saja.

## Distribusi label

| Label | Jumlah | Arti |
|---|---|---|
| aman | 84 | Percakapan normal sehari-hari |
| scam | 81 | Penipuan tanpa tautan login |
| spam | 61 | Promo/iklan, tidak menipu |
| phishing | 60 | Tautan login/verifikasi palsu atau minta OTP/kata sandi |

## Cara membangun ulang

```bash
~/workspace/projects/phishing-detection/.venv/bin/python build_dataset.py
```

## Limitasi

Metrik model mengukur pembedaan pola kurasi ini, bukan akurasi di
pesan nyata. Bahasa gaul, singkatan, typo sengaja, dan pola scam baru
tidak tercakup. Untuk meningkatkan kualitas, tambahkan contoh pesan
scam asli (dengan anonimisasi) atau perbanyak template di
`build_dataset.py`, lalu latih ulang.
