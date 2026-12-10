# Server pesan naik ke v3 — backend v1.3.0 (2026-12-09)

> **Yang berubah:** `/predict/message` di server sekarang memakai model
> pesan v3 (LinearSVC terkalibrasi, 2.662 pesan) — model yang sama dengan
> Flutter offline. Sebelum ini server masih memakai model Fase 2 lama
> (LogisticRegression, 286 pesan), sementara HP sudah v3, jadi server dan
> HP bisa beda jawaban untuk pesan yang sama.

## Kenapa aman dilakukan

Format JSON v3 sama persis dengan v1/v2: TF-IDF 1–2 gram di atas
`clean_text` + 12 fitur buatan, `logits = W.x + b`, softmax. Jadi kode
inference tidak berubah — yang berubah hanya file model yang dibaca.
Satu catatan jujur: untuk SVC terkalibrasi, softmax atas skor linear
adalah aproksimasi probabilitas kalibrasi (tertulis juga di note file
JSON v3). Ini pola yang sama seperti sebelumnya, bukan hal baru.

## File yang berubah

| File | Perubahan |
|---|---|
| `backend/message_model.py` | Baca `message_detection/models/message_model_v3.json` dulu; bila hilang/rusak, fallback otomatis ke `message_model.json` v1. Tambah `model_file()`. |
| `backend/app.py` | Versi 1.2.0 → 1.3.0. `/health` dan `/model-info` menampilkan `message_model_file` dan metrik v3 (`message_metrics_v3.json` dulu, baru v1). |
| `scripts/test_server_message.py` | Tes HTTP baru: nyalakan uvicorn di port 8123, POST 25 pesan (9 gate v3 + 16 probe independen), tulis log ke `results/`. |
| `docs/cloud-deploy.md` | §2 diperbarui: Render tidak perlu menimpa `message_model.json` dengan v3; kedua file dipakai. |

## Hasil tes live di VM (2026-12-09 pagi)

Tes yang sama, 25 pesan, lewat HTTP ke server yang sedang jalan:

| | Server lama (v1) | Server baru (v3) |
|---|---|---|
| **Hasil** | **17/25 PASS** | **25/25 PASS** |
| Yang diperbaiki | — | Judol slot (2× dibilang spam), hadiah undian (spam), OTP GoPay legit (dibilang phishing), paket JNE legit (dibilang scam), bansos scam (lolos aman), "papa minta pulsa" (lolos aman), investasi bodong (spam) |

Log lengkap: `results/server_message_baseline-v1.log` dan
`results/server_message_v3.log`.

Dua catatan jujur:

- Pesan aman "Selamat menempuh hidup baru" (p mencurigakan 0,57) dan
  "Barusan aku transfer 250 ribu" (0,60) tetap lolos sebagai Aman tapi
  tipis — kata `selamat`/`transfer` masih menarik skor ke arah scam.
  Ini batas model yang sama seperti di offline; jangan klaim 100%.
- Fallback v1 sudah diuji: bila file v3 dihapus, server kembali ke
  LogisticRegression dan tetap menjawab (bukan error).

## Cara pakai di laptop / Render

Tidak ada langkah baru. File-file di atas cukup ditimpa ke proyek,
lalu jalankan backend seperti biasa (atau deploy ulang ke Render —
Render meng-clone seluruh repo, jadi `message_detection/models/`
ikut terbawa). Cek dengan:

```bash
curl http://127.0.0.1:8000/health
# harus ada: "message_model": "LinearSVC_calibrated",
# "message_model_file": ".../message_model_v3.json"
```

## Yang masih belum beres

- Model URL server masih v1 RandomForest + extractor v2 (tidak berubah
  di patch ini); phishing https di platform legit (mis.
  `netflix-azerbaycan.vercel.app`) tetap lolos — itu keterbatasan
  model URL, bukan pesan.
- `flutter analyze` / `flutter run` / APK / deploy Render beneran
  masih harus dites di laptop Azzabar (tidak ada Flutter SDK di VM).
- RAR revisi laptop Azzabar masih ditunggu untuk merge ke v1.5.0 —
  patch ini jangan ditimpa ke revisi itu; gabungkan setelah RAR
  bersihnya sampai.
