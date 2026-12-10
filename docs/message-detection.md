# Message Detection — Fase 2 (Selesai & Terverifikasi Live)

**Sistem:** Intelligent Phishing & Scam Detection System
**Tanggal selesai:** 2026-12-08
**Bahasa: Indonesia saja** (diputuskan pengguna 2026-12-08 22:41 WIB:
"Ini bahasanya Indonesia doang" — bukan Inggris, bukan bilingual).
**Status:** Selesai, terverifikasi live 6/6 target + regresi URL PASS.

## 1. Arsitektur

```
Android (Flutter) ──POST /predict/message──▶ FastAPI ──▶ TF-IDF + LogisticRegression
   mobile/                                     backend/app.py      message_detection/models/
   - Message Detection (tab Pesan)             - message_model.py  message_model.json (AMAN, JSON)
   - Hasil + kata pemicu + alasan              - tanpa pickle!     message_model.pkl (artefak
   - Riwayat lokal (SharedPreferences)                           training saja, TIDAK di-load)
   - Share Intent dari WA/Telegram
```

Integrasi memakai **cara API server** (bukan TFLite), sama seperti Fase 1.

## 2. Dataset (jujur — baca dulu)

- **Sumber: kurasi/sintetis Indonesia** (`message_detection/data/messages_id.csv`,
  dibuat oleh `message_detection/data/build_dataset.py` dari template
  pola scam lokal). **BUKAN korpus SMS asli dan BUKAN dataset publik.**
  Dataset publik SMS Spam Collection (UCI) sengaja TIDAK dipakai karena
  berbahasa Inggris dan pengguna meminta Indonesia saja.
- **Jumlah: 286 pesan** — aman 84, scam 81, spam 61, phishing 60.
  Split 80/20 stratified, random_state=42 (train 228, test 58).
- **Label (4 kelas):**
  - `aman` — percakapan normal sehari-hari.
  - `spam` — promo/iklan yang mengganggu tapi tidak menipu (tidak meminta
    OTP, kata sandi, atau transfer ke rekening pribadi).
  - `scam` — penipuan tanpa tautan login (hadiah undian, pinjaman,
    investasi bodong, paket tertahan, bansos, lowongan palsu, dll).
  - `phishing` — mengarah ke tautan login/verifikasi palsu atau meminta
    OTP/kata sandi (akun diblokir, update data, tagihan, dll).
- **Konsekuensi:** metrik di §3 mengukur pembedaan pola kurasi ini,
  **bukan akurasi di SMS/WA asli**. Pesan scam asli bisa memakai bahasa
  gaul, singkatan, typo sengaja, atau pola baru yang tidak ada di
  template — model bisa salah di sana.

## 3. Preprocessing & model (angka asli, bukan karangan)

Preprocessing (`message_detection/text_features.py`, dipakai training
dan inference — satu sumber kebenaran):
- lowercase; URL → token `tautan`, nomor HP → `nomorhp`, deret digit
  panjang (≥10 digit) → `nomorrekening`; hapus tanda baca; hapus stopword
  Indonesia (kata pemicu seperti otp/verifikasi/transfer/hadiah/rekening
  SENGAJA tidak dihapus).
- TF-IDF kata 1–2 gram, min_df=2, max_features=3000.
- **+ 12 fitur buatan:** has_url, has_shortener, has_phone,
  has_long_digits, has_otp, has_transfer, has_hadiah, has_verifikasi,
  has_urgency, has_login, has_exclamation, digit_ratio. Alasannya:
  pola "ada tautan + ada kata OTP + nada mendesak" adalah sinyal
  struktural yang tidak tertangkap penuh oleh kata saja, dan mudah
  dijelaskan ke pengguna/dosen.

Perbandingan model (test set 58 pesan, 5-fold CV macro-F1):

| Model | Accuracy | Precision (macro) | Recall (macro) | F1 (macro) | CV F1 |
|---|---|---|---|---|---|
| **LogisticRegression (terpilih)** | **0.9655** | 0.9653 | 0.9645 | **0.9644** | 0.9502 ± 0.0217 |
| LinearSVC (terkalibrasi) | 0.9655 | 0.9653 | 0.9645 | 0.9644 | 0.9641 ± 0.023 |
| MultinomialNB | 0.9138 | 0.9161 | 0.9265 | 0.9142 | 0.941 ± 0.0387 |

- Logistic Regression dan LinearSVC seri di F1 test (0.9644); LR dipilih
  karena probabilitasnya native (bukan hasil kalibrasi) dan ekspor
  JSON-nya paling sederhana.
- Per kelas (LR, test): aman P 0.9444 / R 1.0000 / F1 0.9714 (17);
  spam P 0.9167 / R 0.9167 / F1 0.9167 (12); scam P 1.0000 / R 0.9412 /
  F1 0.9697 (17); phishing P 1.0000 / R 1.0000 / F1 1.0000 (12).
- Confusion matrix (baris = benar, kolom = prediksi; urutan
  aman/spam/scam/phishing): aman [17,0,0,0], spam [1,11,0,0],
  scam [0,1,16,0], phishing [0,0,0,12]. Dua kesalahan test: 1 spam
  diprediksi aman, 1 scam diprediksi spam.
- Detail lengkap: `results/message_metrics.json`,
  `results/message_model_comparison.csv`.

### Keamanan model: JSON, bukan pickle

Model teks diekspor ke `message_detection/models/message_model.json`
(vocabulary, idf, bobot linear, bias, urutan kelas). Backend
(`backend/message_model.py`) hanya memakai `json.load` — **tidak pernah
memuat pickle**, jadi tidak ada gate pickle baru yang dibutuhkan.
File `message_model.pkl` hanya artefak training (reproducibility) dan
tidak di-load oleh API manapun.

**Verifikasi konsistensi JSON vs sklearn** (`/tmp/verify_json.py`,
bukan file proyek): pipeline dilatih ulang di memori, prediksi JSON
dibandingkan dengan pipeline sklearn pada 58 pesan test — **0 label
berbeda, selisih probabilitas maks 0.00005**. Dua bug yang ditemukan
dan diperbaiki saat verifikasi ini:
1. Urutan kelas sklearn alfabetis (aman, phishing, scam, spam) vs
   urutan script (aman, spam, scam, phishing) — sempat menukar spam dan
   phishing; diperbaiki dengan menyimpan urutan kelas sklearn di JSON.
2. TF-IDF sklearn default `sublinear_tf=False` (tf = jumlah mentah),
   bukan `1+log(count)` — diperbaiki replikasinya.

## 4. API

| Endpoint | Fungsi |
|---|---|
| `GET /health` | Status server, `message_model_loaded` |
| `GET /model-info` | Info model URL + pesan, status Fase 2 = `built` |
| `POST /predict/message` | **Endpoint utama Fase 2.** Body `{"message": "..."}` |

Respons `POST /predict/message` (contoh):

```json
{
  "text": "Akun BRI Anda akan diblokir...",
  "type": "message",
  "prediction": "phishing",
  "label_id": 3,
  "probability": 0.9983,
  "probabilities": {"aman": 0.0017, "spam": 0.0007, "scam": 0.002, "phishing": 0.9956},
  "label": "Phishing",
  "risk_level": "Berbahaya",
  "reasons": ["Pesan terdeteksi sebagai phishing: ...", "Pesan mengandung tautan (link).", "..."],
  "trigger_words": ["otp", "kode otp", "verifikasi", "segera", "akan diblokir", "login"],
  "model": "LogisticRegression",
  "fallback": false,
  "language": "id",
  "checked_at": "2026-12-08T15:50:00+00:00"
}
```

- **Label (4 kelas):** Aman / Spam / Scam / Phishing.
- **Risk level:** Aman→Rendah, Spam→Sedang, Scam→Tinggi, Phishing→Berbahaya.
- **`probability` = probabilitas mencurigakan = 1 − P(aman)**, sejajar
  dengan probabilitas phishing di `/predict/url`.
- **Kata pemicu** dihitung dari pencocokan batas kata (bukan substring —
  supaya "pin" tidak tertangkap dari "pinjaman") ditambah 3 token
  TF-IDF kontributor teratas (token angka murni dan generik disaring).
- Bila file JSON tidak ada, endpoint memakai fallback rule-based yang
  ditandai jelas (`"fallback": true`) dan TIDAK pernah diklaim sebagai
  hasil ML.

## 5. Hasil tes live (2026-12-08, `results/api_test_message_id.log`)

Skrip: `scripts/test_message_live.py` (uvicorn port 8002,
`PHISHING_LOAD_MODEL=1` untuk regresi URL). Kasus uji ditulis baru
untuk tes ini — kalimatnya berbeda dari baris dataset training
(nominal/nomor/tautan sengaja berbeda dari slot dataset), walau
kosakatanya berbagi pola scam lokal. CSV:
`results/message_test_cases.csv`.

| Kasus | Diharapkan | Prob mencurigakan | Prediksi | Label | Risk | Hasil |
|---|---|---|---|---|---|---|
| Sapaan + tanya jadwal bimbingan | aman | 0.4781 | aman | Aman | Rendah | **PASS (tipis)** |
| Transfer iuran ke bendahara RT | aman | 0.3996 | aman | Aman | Rendah | **PASS** |
| Hadiah Rp15 jt + biaya klaim Rp200 rb | scam | 0.9945 | scam | Scam | Tinggi | **PASS** |
| Pinjaman online tanpa jaminan Rp8 jt | scam | 0.9665 | scam | Scam | Tinggi | **PASS** |
| Akun BRI diblokir + link + OTP | phishing | 0.9983 | phishing | Phishing | Berbahaya | **PASS** |
| Promo kemeja diskon 70% | spam | 0.9466 | spam | Spam | Sedang | **PASS** |

**Ringkasan: 6/6 target tercapai. Regresi Fase 1: google.com 0.03 Aman
PASS (URL Detection tidak rusak).**

Catatan jujur:
- Kasus aman-1 lolos tipis: P(aman) hanya 0.52 vs P(spam) 0.37.
  Kata "Selamat" di sapaan ("Selamat sore") berbagi pola dengan template
  scam ("SELAMAT! Anda memenangkan..."). Ini kelemahan nyata dataset
  kecil — jangan klaim model kebal terhadap sapaan yang mengandung kata
  hadiah/undian.
- Kasus aman-2 juga moderat (P(aman) 0.60, P(scam) 0.20) karena kata
  "transfer" dan "rekening" memang pemicu kuat; konteks sahnya hanya
  ditangkap lewat kata lain ("iuran", "bendahara RT").

## 6. Aplikasi Flutter (`mobile/`)

- Tab **Pesan** (`lib/screens/message_screen.dart`): input paste teks
  (multiline), tombol Periksa, contoh pesan cepat. Memanggil
  `POST /predict/message` (`lib/services/api_service.dart`,
  `predictMessage()`).
- **Hasil** (`lib/screens/message_result_screen.dart`): label 4 kelas,
  risk bar probabilitas mencurigakan, tingkat risiko, probabilitas per
  kelas, **teks asli dengan kata pemicu di-highlight**, daftar alasan,
  chip kata pemicu, penanda fallback bila berlaku.
- **Riwayat**: riwayat pesan tersimpan lokal terpisah (SharedPreferences
  key `message_history`, maks 50 entri). Layar Riwayat kini punya dua
  tab: URL | Pesan.
- **Share Intent**: `receive_sharing_intent_plus: ^1.0.1`
  (`getInitialText()` + `getTextStream()`) — bagikan pesan dari
  WhatsApp/Telegram/SMS ke aplikasi, teks masuk ke kolom input.
  **Belum terverifikasi di HP** (tidak ada Flutter SDK di VM, `flutter
  pub get` belum pernah jalan). Yang masih harus dilakukan di laptop:
  `flutter create .` (folder `android/`), tambahkan intent-filter
  ACTION_SEND `text/plain` di AndroidManifest.xml (lihat
  mobile/README.md), lalu uji berbagi dari WhatsApp.
- **Tentang**: versi 1.2.0, teks Fase 2 diperbarui.
- Placeholder Fase 2 (`message_placeholder_screen.dart`) sudah **dihapus**.

> **APK belum di-build.** Tidak ada Flutter SDK di VM ini. Kode Dart
> sudah lengkap (14 file) dan lolos cek statis (kurung seimbang, semua
> import relatif mengarah ke file yang ada, tidak ada referensi ke
> placeholder/501).

## 7. Limitasi (jujur, wajib dibaca sebelum sidang/demo)

1. **Dataset kurasi/sintetis 286 pesan, bukan SMS asli.** Akurasi
   96,55% hanya berlaku pada pola kurasi ini. Bahasa gaul, singkatan
   ("otp" → "otpnya", "transfer" → "tf"), typo sengaja, dan pola scam
   baru bisa lolos atau salah label.
2. **Dua kasus aman lolos tipis** (§5). Model sensitif terhadap kata
   "selamat" dan "transfer/rekening" di konteks sah.
3. **Kelas spam vs scam berbatasan.** Satu kesalahan test adalah scam
   yang diprediksi spam — wajar, karena promo agresif dan penipuan
   memakai kosakata yang mirip ("gratis", "diskon", "segera").
4. **Tidak ada stemming/normalisasi gaul.** "verifikasi" dan
   "verif" dianggap kata berbeda; singkatan umum tidak dinormalisasi.
5. **Share Intent + APK belum terverifikasi di HP.** Lihat §6.
6. **Fase 1 tidak diubah** kecuali penambahan endpoint pesan dan
   bump versi API 1.1.0 → 1.2.0; regresi URL terverifikasi PASS.

## 8. Cara menjalankan backend (Fase 1 + 2)

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection
~/workspace/projects/phishing-detection/.venv/bin/python \
  scripts/test_message_live.py   # tes live lengkap (log + CSV)
# atau manual:
cd backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 127.0.0.1 --port 8000
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/predict/message \
  -H 'Content-Type: application/json' \
  -d '{"message": "Selamat Anda menang hadiah Rp25.000.000, segera klaim"}'
```

Latih ulang model pesan (setelah mengubah dataset/template):

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection
~/workspace/projects/phishing-detection/.venv/bin/python \
  message_detection/data/build_dataset.py
~/workspace/projects/phishing-detection/.venv/bin/python \
  message_detection/train_message_model.py
```
