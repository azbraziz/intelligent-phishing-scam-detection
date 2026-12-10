# Intelligent Phishing & Scam Detection System

Aplikasi keamanan digital berbasis Android yang memanfaatkan Machine
Learning untuk mendeteksi phishing dan penipuan digital. Dua jenis
pemeriksaan utama:

1. **URL Detection (Fase 1 — selesai, terverifikasi live 2026-12-08)**
2. **Message Detection (Fase 2 — selesai, terverifikasi live 2026-12-08)**

## Fase 1 — URL Detection

- **Model:** RandomForest v1 — accuracy **0.9769**, precision 0.9804,
  recall 0.9673, F1 0.9738, ROC-AUC 0.9964 (dataset UCI Phishing
  Websites, 11.055 baris, 30 fitur, test set 2.211 URL).
- **Backend:** FastAPI (`backend/app.py`) — `GET /health`,
  `GET /model-info`, `POST /predict/url` (utama), `POST /predict`
  (alias lama). Respons: probabilitas, label Aman/Waspada/Berbahaya,
  tingkat risiko Rendah/Sedang/Tinggi/Berbahaya, dan alasan.
- **Extractor v2:** fetch konten + WHOIS/RDAP + DNS/DoH + verifikasi
  SSL + Tranco top-100k. 4 fitur tetap 0 (Page_Rank, Google_Index,
  Links_pointing_to_page, Statistical_report).
- **Tes live 2026-12-08 (5/5 target):** google.com 0.03 Aman,
  wikipedia.org 0.03 Aman, phishing sintetis 0.655 Waspada (tipis)
  dan 0.78 Berbahaya, OpenPhish hidup
  `netflix-azerbaycan.vercel.app` 0.66 Waspada (tipis).
  Log: `results/api_test_url_v1.log`, CSV:
  `results/url_test_comparison.csv`.
- **Mobile:** Flutter (`mobile/`) — tab URL, hasil + risk bar +
  alasan, riwayat lokal, tab Pesan (placeholder Fase 2), Edukasi,
  Tentang Model. **APK belum di-build** (tidak ada Flutter SDK di VM).

Detail lengkap + limitasi jujur: [docs/url-detection.md](docs/url-detection.md).

## Fase 2 — Message Detection (selesai, terverifikasi live 2026-12-08)

Deteksi pesan mencurigakan (SMS, WhatsApp, Telegram, email) dengan
NLP **Bahasa Indonesia saja**.

- **Dataset:** kurasi/sintetis Indonesia, 286 pesan (aman 84, scam 81,
  spam 61, phishing 60) — `message_detection/data/messages_id.csv`.
  BUKAN korpus SMS asli; dataset Inggris sengaja tidak dipakai.
- **Model terbaik:** TF-IDF + Logistic Regression — accuracy **0.9655**,
  macro-F1 **0.9644** (test 58 pesan), CV F1 0.9502 ± 0.0217.
  Dibandingkan dengan MultinomialNB (0.9142) dan LinearSVC (0.9644).
- **Backend:** FastAPI v1.2.0 — `POST /predict/message` (label
  Aman/Spam/Scam/Phishing, risk level, probabilitas mencurigakan,
  kata pemicu, alasan). Model dimuat dari JSON (aman, tanpa pickle).
- **Tes live 2026-12-08 (6/6):** 2 pesan aman PASS (satu tipis,
  P(aman) 0.52), 2 scam PASS, 1 phishing dengan link PASS, 1 spam
  promo PASS. Regresi URL Fase 1 PASS (google.com 0.03 Aman).
  Log: `results/api_test_message_id.log`, CSV:
  `results/message_test_cases.csv`.
- **Mobile:** Flutter (`mobile/`) — tab Pesan sungguhan, hasil dengan
  kata pemicu di-highlight, riwayat pesan lokal, Share Intent dari
  WA/Telegram (belum terverifikasi di HP). **APK belum di-build**
  (tidak ada Flutter SDK di VM).

Detail lengkap + limitasi jujur: [docs/message-detection.md](docs/message-detection.md).

## Mode Offline (v1.4.0) & v1.5.0 — aplikasi jalan tanpa backend

Sejak v1.4.0, aplikasi **tidak lagi mati saat laptop backend ditutup**. Dua model
ringan disimpan sebagai JSON di dalam aplikasi dan dihitung langsung di HP:

- **URL leksikal v3 (v1.5.0, aktif)** (`mobile/assets/models/url_model_v3.json`, ~520 KB):
  **RandomForest 30 pohon (depth 8)** di atas 26 fitur leksikal dari string URL saja
  + **trusted-domain** (4.975 domain, probabilitas maks 0,10) + rule boost judol
  (probabilitas minimal **0,78**). Dilatih dari **dataset pengguna 101.218 URL**
  (IP phishing di-cap 15.000, phishing https modern di-hold-out) + sintetis-kurasi
  v1.4.0 + augmentasi 1.500 legit panjang ber-digit: akurasi test **0,990**,
  F1 **0,9886**, CV F1 0,9879 ± 0,0010; probe judol 15/15, legit 10/10,
  gate verify 30/30. Model v2 (LR, ~2 KB) tetap tersimpan sebagai fallback.
- **Pesan v3 (v1.5.0, aktif)** (`mobile/assets/models/message_model_v3.json`, ~396 KB):
  TF-IDF (1–2 gram, vocab 3.000) + 12 fitur buatan + **LinearSVC terkalibrasi**.
  Dataset gabungan 2.662 pesan (843 v2 + 1.772 pesan pengguna + 47 addon):
  akurasi test **0,9625**, F1 macro **0,9633**, CV F1 0,9250 ± 0,0062;
  probe 9/9. Model v2 (MultinomialNB, ~206 KB) tetap tersimpan sebagai fallback.
- **URL v2 / pesan v2 (v1.4.0, fallback):** URL LR di atas 26 fitur leksikal
  (dataset sintetis-kurasi 1.310 URL: akurasi test **1,0**, F1 1,0, CV F1
  0,9994 ± 0,0011; probe 15/15) dan pesan MultinomialNB (843 pesan:
  akurasi test **1,0**, F1 macro 1,0, CV F1 0,9876 ± 0,012; probe 8/8).
  Angka 1,0 itu hanya mengukur pola kurasi sendiri — v3 mengukurnya di data
  nyata pengguna, jadi angkanya lebih rendah tapi jauh lebih jujur.

**Cara kerja (v1.5.0):** `prediction_service.dart` — tanpa `API_BASE_URL`
langsung memakai model lokal v3 di HP; bila `API_BASE_URL` di-set
(`--dart-define`, lihat [docs/cloud-deploy.md](docs/cloud-deploy.md)),
coba server dulu (timeout **5 detik**), kalau server tidak menjawab,
jatuh ke `local_ml_service.dart` (hitung JSON di HP).
Badge di layar hasil menunjukkan sumbernya: **"Online — Server"** vs
**"Offline — Model Lokal di HP"**. Backend lama (`backend/app.py`) tidak diubah.

**Batasan jujur:** akurasi 0,99/0,96 mengukur pola dataset ini, **bukan**
akurasi di URL/pesan asli. Model URL masih buta terhadap phishing https
tanpa kata kunci (hold-out modern-https hanya 26,8% bukan-Aman;
`netflix-azerbaycan.vercel.app` tetap 0,084 Aman); 4/10 legit lolos
hanya berkat trusted cap; pesan scam↔spam masih tertukar di kasus batas
dan pesan aman berisi "selamat/transfer/OTP" masih tipis.

Detail lengkap + cara latih ulang di Colab dan ganti JSON:
[docs/offline-mode-dan-cara-masukin-ml-ke-app.md](docs/offline-mode-dan-cara-masukin-ml-ke-app.md).
Notebook latihan ulang: [docs/training-colab.ipynb](docs/training-colab.ipynb).
Dataset pengguna, pemetaan label, bias, dan metrik v3 vs v2:
[docs/training-v150-user-datasets.md](docs/training-v150-user-datasets.md).
Deploy cloud: [docs/cloud-deploy.md](docs/cloud-deploy.md).
Ringkasan v1.5.0: [docs/offline-v150-summary.md](docs/offline-v150-summary.md).

## Cloud (v1.5.0) — mode online tanpa laptop

Prioritas v1.5.0 adalah **cloud + offline**; backend laptop hanya opsi dev.
Backend FastAPI (`backend/`) di-deploy ke **Render (gratis)** — langkah
lengkap di [docs/cloud-deploy.md](docs/cloud-deploy.md): Build
`pip install -r requirements.txt`, Start
`uvicorn app:app --host 0.0.0.0 --port $PORT`, env
`PHISHING_LOAD_MODEL=1`, health check `/health`. Lalu jalankan aplikasi
dengan URL cloud:

```bash
flutter run --dart-define=API_BASE_URL=https://<nama-app>.onrender.com
flutter build apk --release --dart-define=API_BASE_URL=https://<nama-app>.onrender.com
```

Tanpa `--dart-define`, aplikasi jalan penuh secara offline (model v3 di HP)
dan layar menampilkan bahwa mode online butuh URL cloud. Catatan: backend
`/predict/message` saat ini masih memakai model pesan Fase 2 lama
(`message_detection/models/message_model.json`), bukan v3 — v3 baru
dipakai di aplikasi Flutter; menyamakan server ke v3 adalah langkah
lanjutan (lihat `docs/cloud-deploy.md` §2).

## Struktur proyek

```
intelligent-phishing-scam-detection/
├── backend/            # FastAPI: app.py, feature_extractor.py (v2), message_model.py (JSON), requirements.txt
├── mobile/             # Flutter: lib/, assets/metrics.json, pubspec.yaml
├── models/             # best_model.pkl (RandomForest v1 SAJA), best_model_name.txt, feature_names.json
├── data/               # tranco_top100k.txt
├── results/            # metrics.json, message_metrics.json, api_test_url_v1.log, api_test_message_id.log, url_test_comparison.csv, message_test_cases.csv, message_model_comparison.csv
├── scripts/            # test_url_live.py, test_message_live.py
├── message_detection/  # Fase 2 — dataset, training, model JSON + pkl (lihat message_detection/README.md)
└── docs/               # phase1-audit-and-plan.md, url-detection.md, message-detection.md
```

## Menjalankan backend (Fase 1)

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection/backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 127.0.0.1 --port 8000
```

`PHISHING_LOAD_MODEL=1` memuat file pickle model v1. Pemuatan ini
disetujui pengguna 2026-12-08 22:37 WIB (5 langkah: salin extractor
v2, salin model v1 saja, load pickle v1, jalankan backend + tes live,
adaptasi Flutter). Tanpa variabel itu, API memakai fallback rule-based
yang ditandai `"fallback": true` — bukan hasil ML. Model pesan Fase 2
tidak butuh gate ini: dimuat otomatis dari file JSON (aman, tanpa
pickle).

## Menjalankan aplikasi mobile

Lihat [mobile/README.md](mobile/README.md). Singkatnya: pasang Flutter
SDK 3.x, `flutter create .` di folder `mobile/` (untuk folder
platform), `flutter pub get`, lalu:

```bash
# Offline penuh (tanpa server) — default v1.5.0:
flutter run
# Dengan server cloud (Render) — mode online utama:
flutter run --dart-define=API_BASE_URL=https://<nama-app>.onrender.com
# Dengan backend laptop (dev saja):
flutter run --dart-define=API_BASE_URL=http://<IP-LAN>:8000
```

Backend laptop (dev saja, bukan syarat jalan) tetap seperti biasa —
lihat [docs/cloud-deploy.md](docs/cloud-deploy.md) §5.

## Limitasi penting (ringkas)

- Akurasi 97,69% berlaku untuk fitur UCI, bukan raw URL.
- Phishing di platform legit (vercel.app, pages.dev, gitbook.io)
  rawan false negative — OpenPhish di vercel.app hanya 0.66.
- WHOIS/RDAP tidak stabil di VM ini; DNS port 53 diblokir (dipakai DoH).
- Model v2 ablation TIDAK dipakai dan TIDAK ada di proyek ini.
- APK belum di-build (tidak ada Flutter SDK di VM).
- Fase 2: dataset pesan kurasi/sintetis 286 baris, bukan SMS asli —
  akurasi 96,55% hanya berlaku pada pola kurasi itu; bahasa gaul,
  singkatan, dan pola scam baru bisa salah dideteksi. Share Intent
  belum terverifikasi di HP.
