# Ringkasan v1.4.0 — Mode Offline + Latih Ulang (2026-12-09)

Menjawab laporan user 2026-12-09 02:26 WIB: (1) app mati kalau backend
laptop ditutup / HP putus dari laptop — cuma loading terus; (2) link
judol terdeteksi Aman; (3) skor pesan penipuan rendah; minta dilatih
di Google Colab + penjelasan cara memasukkan ML ke app.

## 1. Apa yang berubah

App sekarang **jalan tanpa backend**. Alurnya: coba server dulu
(timeout pendek 5 detik) → kalau gagal/timeout, langsung pakai model
lokal di HP (JSON di `assets/models/`) → hasil tetap tampil dengan
badge sumber `Online — Server` atau `Offline — Model Lokal di HP`.
Tidak ada lagi dialog pemblokir "Server tidak terjangkau" dan tidak
ada lagi loading selamanya (`_isLoading` selalu di-reset di `finally`).

## 2. Model baru vs lama

| | Lama (server) | Baru (offline, v1.4.0) |
|---|---|---|
| URL | RandomForest v1, 30 fitur UCI, akurasi 0.9769 — butuh fetch+WHOIS+DNS+SSL, tidak bisa offline | LogisticRegression, **26 fitur leksikal dari string URL saja**, ekspor JSON 2,2 KB |
| Pesan | TF-IDF+LR, 286 pesan, akurasi 0.9655 | TF-IDF+**MultinomialNB**, **843 pesan**, ekspor JSON ~190 KB (vocab 1569, fitur 1581) |
| Jalan offline? | Tidak | Ya |

### URL leksikal — `results/url_lexical_metrics.json`
- Dataset **sintetis-kurasi 1.310 URL**: legit 420, phishing sintetis
  590 (termasuk 40 IP + 30 `@`), judol 300. UCI **tidak** dipakai di
  sini karena UCI hanya berisi 30 fitur, bukan string URL.
- LogisticRegression: akurasi test **1.0**, F1 **1.0**,
  CV F1 **0.9994 ± 0.0011**. RandomForest sama (1.0) — LR dipilih
  karena ekspor JSON paling mudah di Dart.
- **JUJUR: akurasi 1.0 mencerminkan dataset sintetis yang sangat mudah
  dipisah, BUKAN akurasi di URL asli.** Angka yang lebih jujur adalah
  CV F1 0.9994 — tetap tinggi karena pola sintetisnya jelas.
- Probe hold-out (domain judol BARU, tidak ada di training):
  **15/15 PASS** — 10 judol Berbahaya 0.958–1.0, 5 legit Aman 0.003–0.008.

### Pesan v2 — `results/message_metrics_v2.json`
- Dataset **843 pesan** (aman 205, spam 129, scam 375, phishing 134):
  v1 286 + template baru judol/slot, pinjol ilegal, paket, lowongan,
  bansos, plus pesan aman berisi "selamat/transfer/OTP" (anti
  false-positive). Bahasa Indonesia saja.
- Terbaik: **MultinomialNB** — akurasi test **1.0**, F1 macro **1.0**,
  CV F1 **0.9876 ± 0.012**. (LR 0.9591, LinearSVC 0.9732 di v2.)
  Lagi-lagi test 1.0 karena pola template mudah dipisah; CV lebih jujur.
- Probe 8/8 PASS: judol slot scam 1.0, pinjol scam 0.995, phishing
  BCA 0.999, paket scam 0.996, 3 pesan aman P(mencurigakan) 0.0–0.019,
  spam promo 0.988.

## 3. Judol sebelum vs sesudah

| Contoh | Sebelum (server v1, laporan user) | Sesudah (offline v2, terverifikasi JSON) |
|---|---|---|
| `slot-gacor-gampang-menang.xyz/daftar` | Aman (dilaporkan user) | **Berbahaya 0.998** |
| `togel-online-terpercaya.top/pasang` | Aman (dilaporkan user) | **Berbahaya 0.989** |
| `maxwin-slot-88.live/login` | Aman (dilaporkan user) | **Berbahaya 0.999** |
| `judol-deposit-dana.click/main` | Aman (dilaporkan user) | **Berbahaya 0.999** |
| `casino-jackpot-terbesar.win/` | Aman (dilaporkan user) | **Berbahaya 0.958** |
| `google.com` / `bca.co.id` | Aman 0.03 | **Aman 0.007 / 0.008** (tetap Aman) |

Kenapa dulu lolos: model 30-fitur tidak memakai kata di URL, dan
sinyal umur/SSL/DNS milik platform/registrar. Kenapa sekarang
ketangkap: fitur `kw_judol`/`host_has_judol` + TLD mencurigakan +
leksikal lain, plus **rule boost**: kata judol + (TLD mencurigakan
atau http) → probabilitas minimal **0.78**.

Pesan penipuan sebelum vs sesudah (probe): pesan judol/pinjol/phishing
yang dulu skornya rendah sekarang P(mencurigakan) 0.995–1.0, sementara
pesan aman berisi "selamat/transfer" tetap Aman (0.0–0.019).

## 4. File yang dibuat / diubah

**Training (VM, terverifikasi):**
- `url_lexical/url_lexical_features.py` — 26 fitur leksikal (satu
  sumber kebenaran Python + Dart) + `reasons_for()`
- `scripts/train_v140.py` — training URL + pesan v2
- `scripts/verify_offline_json.py` — verifikasi rumus JSON:
  **15/15 URL, 8/8 pesan** (rumus JSON Python = rumus Dart)
- `message_detection/data/build_dataset_v2.py`,
  `message_detection/data/messages_id_v2.csv` (843 baris)
- `results/url_lexical_metrics.json`,
  `results/url_lexical_comparison.csv`,
  `results/message_metrics_v2.json`,
  `results/message_model_v2_comparison.csv`
- `mobile/assets/models/url_model_v2.json`,
  `mobile/assets/models/message_model_v2.json`
  (juga disalin ke `models/url_model_v2.json` dan
  `message_detection/models/message_model_v2.json`)

**Flutter (kode ditulis, kurung seimbang, belum `flutter analyze`):**
- Baru: `mobile/lib/services/local_ml_service.dart` (697 baris),
  `mobile/lib/services/prediction_service.dart` (108 baris)
- Diubah: `mobile/lib/models/check_result.dart`,
  `mobile/lib/models/message_result.dart` (field `source`),
  `mobile/lib/services/api_service.dart` (param `timeout` opsional),
  `mobile/lib/screens/home_screen.dart`,
  `mobile/lib/screens/message_screen.dart` (pakai wrapper, dialog
  pemblokir + Mode Demo dihapus),
  `mobile/lib/screens/result_screen.dart`,
  `mobile/lib/screens/message_result_screen.dart` (badge sumber),
  `mobile/pubspec.yaml` (v1.4.0, assets model),
  `mobile/lib/screens/about_screen.dart` (Versi 1.4.0)

**Notebook + dokumen:**
- `docs/training-colab.ipynb` + `training-colab.ipynb` (root, identik)
  — 16 sel (7 code + 9 markdown), `json.tool` + `nbformat.validate`
  lolos, uji eksekusi Run All penuh berhasil dan mereproduksi angka VM.
- `docs/offline-mode-dan-cara-masukin-ml-ke-app.md` — penjelasan
  paling jelas: kenapa dulu butuh backend, 3 mode, peta file ML di
  app, cara latih ulang di Colab, kenapa judol dulu lolos.
- `README.md` — bagian baru "Mode Offline (v1.4.0)".

**Tidak diubah:** `backend/app.py` dan API lama, model lama
(`best_model.pkl` v1, `message_model.json` v1), tema glass, plugin
Share Intent.

## 5. Cara pakai notebook di Colab (ringkas)

1. Buka https://colab.research.google.com → Upload
   `training-colab.ipynb` (dari zip proyek).
2. Runtime → Run all. Sel 0 install library; Sel 1–3 latih URL;
   Sel 4–5 latih pesan (default generator ~339 pesan; untuk hasil
   persis VM 843 pesan, set `PAKAI_CSV_UPLOAD = True` dan upload
   `message_detection/data/messages_id_v2.csv`); Sel 6 ekspor JSON
   dan download.
3. Timpa `mobile/assets/models/url_model_v2.json` dan
   `message_model_v2.json` dengan hasil download → `flutter pub get`
   → `flutter run`. Detail lengkap di dokumen offline-mode §4.

## 6. Cara test mode offline di HP

1. Build/install APK v1.4.0 dari zip terbaru (lihat panduan build).
2. **Backend MATI** (jangan jalankan uvicorn): buka app, cek
   `https://www.google.com` → Aman + badge
   `Offline — Model Lokal di HP`; cek
   `https://slot-gacor-gampang-menang.xyz/daftar` → Berbahaya;
   cek pesan hadiah undian → Scam, pesan rapat → Aman.
   Banner "Mode Offline…" muncul, tidak ada dialog pemblokir,
   tidak ada loading menggantung.
3. **Backend HIDUP**: hasil yang sama harus berbadge
   `Online — Server`.
4. Matikan Wi-Fi/data (mode pesawat) dan ulangi langkah 2 — hasil
   offline harus tetap keluar.

## 7. Yang masih BELUM terverifikasi (jujur)

- `flutter analyze` / `flutter run` di laptop/HP — **tidak ada
  Flutter SDK di VM**, jadi kode Dart hanya dicek kurung seimbang
  (10 file, semua 0) + mirror rumus Python (15/15, 8/8). Sintaks
  Dart belum dikompilasi.
- Share Intent dari WhatsApp (tidak diubah, belum pernah terverifikasi).
- Akurasi 1.0 di atas adalah akurasi pada data sintetis-kurasi,
  bukan di URL/SMS asli. Phishing di platform legit tetap sulit.
  Model lokal perlu update berkala (latih ulang di Colab, ganti JSON).
- Catatan: vocabulary JSON sebenarnya 1569 (bukan 1430) dan weights
  4×1581 — kode Dart memakai panjang dinamis dari JSON, jadi aman.
  RiskLevelText pesan dipetakan dari label (seperti server), bukan
  ambang probabilitas.
