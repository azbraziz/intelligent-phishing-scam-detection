# Ringkasan v1.5.0 — Intelligent Phishing & Scam Detection System (Offline v3 + Cloud)

Tanggal: 2026-12-09. Versi aplikasi: **1.5.0** (`mobile/pubspec.yaml`).
Prioritas v1.5.0: **cloud + offline** — backend laptop hanya opsi dev,
bukan syarat aplikasi jalan. Model v2 dipertahankan sebagai fallback.

## 1. Apa yang berubah dari v1.4.0

| Aspek | v1.4.0 | v1.5.0 |
|---|---|---|
| Model URL lokal | LogisticRegression, 1.310 URL sintetis-kurasi, F1 1,0 (pola kurasi sendiri) | **RandomForest 30 pohon depth 8**, 69.415 URL (101.218 pengguna + sintetis + augmentasi), akurasi 0,990, F1 0,9886, CV 0,9879 ± 0,0010 |
| Model pesan lokal | MultinomialNB, 843 pesan kurasi, F1 macro 1,0 | **LinearSVC terkalibrasi**, 2.662 pesan (843 v2 + 1.772 pengguna + 47 addon), akurasi 0,9625, F1 macro 0,9633, CV 0,9250 ± 0,0062 |
| Aturan URL | Rule boost judol (min 0,78) | + **trusted-domain** (4.975 domain → p maks 0,10) |
| Mode online | Default `10.0.2.2` laptop | **Cloud utama (Render)** via `--dart-define=API_BASE_URL=...`; default kosong = offline penuh; laptop hanya dev |
| Wiring Dart | LR saja | **Traversal pohon RF + trusted cap + rule boost**; v3 dulu, gagal → v2 |
| Notebook | v2, dataset sintetis | **v3, 20 sel** — upload 2 CSV pengguna, reproduksi angka training |

## 2. Model v3 — angka utama

### URL (`mobile/assets/models/url_model_v3.json`, 520 KB)

- RandomForest 30 pohon, depth 8, 4.102 node; round-trip JSON-vs-sklearn
  selisih maks 0,000013 (n=2.000).
- Pipeline: skor model → trusted cap (host sama persis, tanpa `www.` →
  p maks 0,10; subdomain tidak ikut tepercaya) → rule boost judol
  (kata judol + TLD mencurigakan/http → p minimal 0,78).
- LR sebagai pembanding: akurasi 0,9669, F1 0,9619, recall phishing
  https non-IP 0,6972 (RF 0,9503) — selisih F1 tidak kecil, jadi RF
  yang dipilih.
- Confusion RF (test): [[7717, 80], [59, 6027]].

### Pesan (`mobile/assets/models/message_model_v3.json`, 396 KB)

- LinearSVC terkalibrasi (C=0,5); TF-IDF 1–2 gram di atas `clean_text`
  (BUKAN stemming Sastrawi — lihat `docs/training-v150-user-datasets.md`
  §2) + 12 fitur buatan; vocab 3.000.
- Per-class F1 (aman/spam/scam/phishing): 0,9751 / 0,9655 / 0,9560 /
  0,9565. Pembanding: LR F1 macro 0,9385, MultinomialNB 0,9233.
- Bobot diekspor dari estimator dasar SVC; softmax atas skor linear
  adalah aproksimasi probabilitas kalibrasi (didokumentasikan di JSON).

## 3. Dataset pengguna (salinan di `data/user/`, asli tidak diubah)

- URL: `url_features_extracted1_1_10xz.csv` — 101.219 → 101.218 bersih
  (1 label NaN dibuang), ClassLabel 0=phishing 63.678 / 1=legit 37.540.
  IP phishing di-cap 15.000 (dari 49.079); hold-out (a) phishing https
  modern 123 baris tidak masuk training; augmentasi 1.500 legit panjang
  + 120 phishing pendek; total latih 69.415 URL.
- Pesan: `dataset_phishing_sms_indo_0_l49x.csv` — 1.772 pesan
  (kaggle_email_indo 1.234 + SMS Telkomsel yudiwbs_gist 538), dipetakan
  ke aman 473 / spam 230 / phishing 666 / scam 403; gabungan akhir
  2.662 pesan dengan v2 (843) + addon v3.1 (47).
- Detail statistik, pemetaan label, bias/leakage, dan cara
  downsampling/augmentasi:
  [docs/training-v150-user-datasets.md](training-v150-user-datasets.md).

## 4. Kriteria lolos — hasil probe

| Kriteria | Hasil |
|---|---|
| Judol 15/15 Berbahaya | **15/15** (0,960–1,000) |
| Legit 10/10 Aman (final) | **10/10** (mentah 8/10; 4 lolos hanya berkat trusted cap) |
| Verify gate URL 30/30 (judol 15 + https-modern bersinyal 5 + legit 10) | **30/30** (`scripts/verify_offline_json.py`, `results/verify_v3.log`) |
| Verify gate pesan 9/9 | **9/9** |
| Probe URL independen 17/17 | **17/17** (`scripts/probe_url_v3_independent.py`) |
| Probe pesan independen 16/16 | **16/16** (`scripts/probe_message_v3_independent.py`) |
| Rumus Dart = Python (transliterasi 1:1 `local_ml_service.dart`) | **40/40 URL + 12/12 pesan, selisih maks 0,000000** (`scripts/verify_dart_mirror_v3.py`) |
| Notebook Colab v3 Run All (VM) | **Lolos tanpa error** — pesan IDENTIK (0,9625/0,9633/0,9250, probe 9/9); URL RF 0,9903/0,989 vs 0,990/0,9886 (beda ≤0,0004); round-trip 1,1e-05 (`results/notebook_v3_run_all.log`) |

Sebelum vs sesudah perbaikan blocker (03:00 WIB): Google search
0,8618 Berbahaya → Aman (mentah 0,3623, final 0,100 via trusted);
Tokopedia produk 0,9593 → Aman (mentah 0,4826); Shopee search 0,986 →
Aman (mentah 0,3378).

## 5. File yang dibuat / diubah di v1.5.0 (tahap integrasi)

**Dart + config (baru/diubah):**

- `mobile/lib/services/local_ml_service.dart` — dukungan v3: traversal
  pohon RF, trusted cap, rule boost judol; pesan v3 (bobot SVC,
  rumus softmax sama); v2 sebagai fallback bila v3 gagal load
  (ditandai `urlModelVersion` / `messageModelVersion`).
- `mobile/lib/config.dart` — `API_BASE_URL` hanya dari `--dart-define`,
  default kosong (offline penuh); `hasServerUrl`,
  `serverStatusText`; default `10.0.2.2` dihapus.
- `mobile/lib/services/prediction_service.dart` — tanpa URL server,
  langsung model lokal (tidak mencoba server); bila ada, server 5 detik
  → fallback lokal v3; badge Online — Server / Offline — Model Lokal.
- `mobile/lib/screens/about_screen.dart` — versi 1.5.0 + kartu
  "Model Offline v1.5.0 & Mode Online" (model v3 + status server).
- `mobile/lib/screens/home_screen.dart`, `message_screen.dart` —
  kartu Mode Offline memakai `AppConfig.serverStatusText` dan tampil
  sejak layar dibuka bila URL cloud belum di-set.
- `mobile/pubspec.yaml` — versi **1.5.0+1**; asset v3 terdaftar
  (v2 dipertahankan). Tema glass, greeting/dashboard, dan plugin
  Share Intent **tidak diubah**.

**Script verifikasi (baru):**

- `scripts/verify_dart_mirror_v3.py` — transliterasi 1:1 Dart v3.
- `scripts/build_training_colab_v3.py` — generator notebook v3.

**Dokumen (baru/diubah):**

- `docs/cloud-deploy.md` (baru) — deploy backend ke Render gratis +
  cara set `--dart-define=API_BASE_URL=...`.
- `docs/training-v150-user-datasets.md` (baru) — statistik dataset,
  pemetaan label, bias/leakage, metrik v3 vs v2, probe sebelum/sesudah.
- `docs/training-colab.ipynb` + `training-colab.ipynb` (baru, v3,
  20 sel: 9 code + 11 markdown, salinan identik, `nbformat.validate`
  lolos) — notebook lama v2 diganti.
- `docs/offline-mode-dan-cara-masukin-ml-ke-app.md` (diperbarui ke
  v1.5.0: model v3, cloud, fallback v2; catatan "file Dart belum ada
  di repo" sudah tidak ada).
- `README.md` (diperbarui: bagian v1.5.0 + cloud + model v3).
- `docs/offline-v150-summary.md` (baru) — dokumen ini.
- `results/notebook_v3_run_all.log` (baru) — log Run All notebook v3.

**Tidak diubah:** model v2 (`url_model_v2.json`,
`message_model_v2.json`), model v3 hasil training, `scripts/train_v150.py`,
dataset pengguna, `backend/` (pesan server masih model Fase 2 lama —
lihat §7).

## 6. Cara pakai

### Notebook Colab v3 (latih ulang)

1. Buka Google Colab → File → Upload notebook → `docs/training-colab.ipynb`.
2. Sel 1: upload `url_features_extracted1_1_10xz.csv` +
   `dataset_phishing_sms_indo_0_l49x.csv` (opsional:
   `messages_id_v2.csv`, `messages_id_v3_addon.csv`,
   `tranco_top100k.txt`).
3. Runtime → Run all (±3–6 menit) → download `url_model_v3.json` +
   `message_model_v3.json` → salin ke `mobile/assets/models/` (+
   `models/` / `message_detection/models/`). Jangan hapus v2.

### Deploy cloud (Render, gratis)

Lihat [docs/cloud-deploy.md](cloud-deploy.md): Build
`pip install -r requirements.txt`, Start
`uvicorn app:app --host 0.0.0.0 --port $PORT`, env
`PHISHING_LOAD_MODEL=1`, health check `/health`. Lalu:

```bash
flutter run --dart-define=API_BASE_URL=https://<nama-app>.onrender.com
flutter build apk --release --dart-define=API_BASE_URL=https://<nama-app>.onrender.com
```

### Test offline (di laptop/HP)

```bash
flutter run            # tanpa dart-define = offline penuh, model v3 di HP
```

Matikan backend + mode pesawat → hasil tetap keluar dengan badge
"Offline — Model Lokal di HP". Uji: judol Berbahaya, Google search /
Tokopedia produk Aman, OTP GoPay Aman, "papa minta pulsa" Scam.

## 7. Batasan jujur & yang belum terverifikasi

- Akurasi 0,99/0,96 mengukur pola dataset ini, **bukan** dunia nyata.
- Model URL masih buta terhadap phishing https tanpa kata kunci:
  hold-out (a) hanya 26,8% bukan-Aman (gitbook.io 8,7%);
  `netflix-azerbaycan.vercel.app` tetap 0,084 Aman.
- 4/10 legit lolos hanya berkat trusted cap (mentah masih Waspada
  0,34–0,69). URL legit panjang di domain di luar daftar 4.975 masih
  berisiko Waspada.
- Pesan scam↔spam masih tertukar di kasus batas; pesan aman berisi
  "selamat/transfer/OTP" masih tipis (p_mencurigakan 0,33–0,59).
- Backend `/predict/message` masih memakai model pesan Fase 2 lama
  (`message_detection/models/message_model.json`, LR vocab 919),
  bukan v3 — v3 baru dipakai di aplikasi Flutter. Menyamakan server
  ke v3 adalah langkah lanjutan yang belum diuji.
- **Belum terverifikasi (tidak ada Flutter SDK di VM):**
  `flutter analyze`, `flutter run`, uji di HP asli (fallback 5 detik,
  badge, Share Intent), build APK, dan deploy Render yang sebenarnya
  (langkah di `docs/cloud-deploy.md` belum dijalankan terhadap akun
  Render).
- **RAR revisi pengguna (400 MB) belum diterima** — integrasi ini
  dikerjakan dari basis v1.4.0. Merge dengan revisi laptop pengguna
  akan dilakukan besok saat file bersihnya tiba (sudah diminta:
  hapus `build/`, `.dart_tool/`, `.gradle/`, `.venv/`,
  `__pycache__` dulu, ~5–10 MB, atau kirim link Google Drive).
  Jangan timpa revisi pengguna dengan zip ini.
