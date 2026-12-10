# Deploy Backend ke Cloud (Render, Gratis) — v1.5.0

> **Kenapa cloud?** Sejak v1.5.0, prioritas aplikasi adalah **cloud +
> offline**. Backend laptop **bukan lagi syarat aplikasi jalan** — aplikasi
> tetap bekerja penuh secara offline dengan model lokal v3 di HP. Cloud
> hanya dibutuhkan bila ingin hasil dari server (model v1 30 fitur +
> extractor WHOIS/DNS/konten) tanpa laptop harus menyala.
>
> **Tanpa URL cloud pun aplikasi jalan.** Bila `API_BASE_URL` tidak
> di-set saat build/run, aplikasi langsung memakai model lokal
> (lihat `mobile/lib/config.dart`) dan layar utama + Tentang menampilkan
> bahwa mode online belum diatur. **Jangan hardcode URL cloud palsu** —
> URL Render baru ada setelah deploy selesai, dan di-set lewat
> `--dart-define` (lihat §4).

## 1. Yang di-deploy

Folder `backend/` — FastAPI (`backend/app.py`):

| Endpoint | Fungsi |
|---|---|
| `GET /health` | Health check Render (lihat §3). Mengembalikan status + `model_loaded` + `fallback`. |
| `GET /model-info` | Info model server. |
| `POST /predict/url` | Prediksi URL (model v1 RandomForest 30 fitur + extractor v2, atau fallback rule-based bila pickle tidak dimuat). |
| `POST /predict/message` | Prediksi pesan (model JSON v2/v3, tanpa pickle). |
| `POST /predict` | Alias lama `/predict/url`. |

**Yang TIDAK ikut di-deploy:** folder `mobile/`, dataset user
(`data/user/`), dan file `.pkl` di luar backend. Render hanya butuh
`backend/` + `requirements.txt`-nya. File pickle model v1
(`models/best_model.pkl`) **harus tersedia** di repo/Render bila ingin
`model_loaded: true` — lihat catatan di §2 tentang `PHISHING_LOAD_MODEL`.

> **Catatan keamanan pickle:** `backend/app.py` hanya memuat pickle
> bila `PHISHING_LOAD_MODEL=1`. Pemuatan ini disetujui pengguna
> 2026-12-08 untuk model v1 (`models/best_model.pkl`) di laptop. Di
> Render, set variabel yang sama (lihat §3). Tanpa variabel itu, API
> memakai fallback rule-based yang ditandai `"fallback": true` — bukan
> hasil ML — dan `/predict/url` tetap menjawab, hanya kurang akurat.
> Model pesan tidak butuh gate ini (dimuat dari JSON, aman).

## 2. Persiapan di laptop (sebelum deploy)

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection

# 1) Pastikan backend jalan lokal dulu (smoke test):
cd backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 127.0.0.1 --port 8000
# di terminal lain:
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/predict/url \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://www.google.com"}'
# Berhentikan dengan Ctrl+C setelah keduanya menjawab 200.
```

Pastikan repo yang di-push ke GitHub/GitLab berisi:

- `backend/app.py`, `backend/feature_extractor.py`,
  `backend/message_model.py`, `backend/requirements.txt`
- `models/best_model.pkl` (+ `models/best_model_name.txt`,
  `models/feature_names.json`) — **hanya bila** ingin server memakai
  model v1; bila file ini tidak ada di repo, Render tetap jalan dengan
  fallback rule-based (lihat §1).
- `message_detection/models/message_model_v3.json` — dipakai
  `backend/message_model.py` untuk `/predict/message` sejak backend
  v1.3.0 (2026-12-09); `message_model.json` v1 tetap ada sebagai
  cadangan otomatis. Path ini dihitung dari lokasi `app.py`
  (`PROJECT_DIR = parent backend/`), bukan dari working directory,
  jadi tetap ketemu meski Root Directory di Render di-set ke `backend/`.

> **Catatan versi model pesan di server (diperbarui 2026-12-09,
> backend v1.3.0):** server sekarang memakai model pesan v3
> (LinearSVC terkalibrasi, vocab 3.000, 2.662 pesan) — model yang
> sama dengan Flutter offline, jadi server dan HP sepakat. Bila file
> v3 tidak ada/rusak, backend otomatis fallback ke
> `message_detection/models/message_model.json` v1 dan itu terlihat
> di `/health` (`message_model_file`). Tes live di VM: server v3
> 25/25 PASS (sebelumnya v1: 17/25) — lihat
> `docs/server-message-v3.md`. Jangan timpa `message_model.json`
> dengan v3; kedua file dipakai (v3 utama, v1 cadangan).

## 3. Deploy ke Render (paket gratis)

Render gratis (Web Service, free tier): 512 MB RAM, sleep setelah
15 menit tanpa request (request pertama setelah tidur bisa lambat
~30–60 detik — aplikasi Flutter menunggu server 5 detik lalu fallback
ke model lokal, jadi pengguna tidak akan menggantung; request
berikutnya setelah server bangun akan online lagi).

1. Buka <https://dashboard.render.com> → **New +** → **Web Service** →
   pilih repo proyek.
2. Isi form:
   - **Name:** mis. `phishing-detector-api` (nama ini menentukan URL:
     `https://phishing-detector-api.onrender.com`).
   - **Region:** Singapore (paling dekat dengan Indonesia).
   - **Root Directory:** `backend` (tempat `requirements.txt` dan
     `app.py` berada; path model di `app.py` dihitung dari lokasi
     file, jadi `models/` dan `message_detection/` di root repo tetap
     ketemu karena Render meng-clone seluruh repo).
   - **Runtime:** Python 3.
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
     (Render mengisi `$PORT` sendiri — **jangan** hardcode 8000 di
     Start Command; port 8000 hanya untuk laptop).
   - **Instance Type:** Free.
3. **Environment Variables** (tab Environment):
   - `PHISHING_LOAD_MODEL` = `1` — supaya model v1 dimuat dari pickle
     (lihat §1). Bila dikosongkan / tidak di-set, API memakai fallback
     rule-based.
   - Tidak ada variabel lain yang wajib. Jangan isi `API_BASE_URL` di
     sini — itu variabel Flutter, bukan server.
4. **Health Check Path:** `/health` — Render memakai ini untuk
   memastikan service hidup. Endpoint ini menjawab 200 meski model
   fallback (cek field `fallback` di responsnya).
5. Klik **Create Web Service**. Tunggu build selesai (±3–5 menit
   pertama kali), lalu buka URL service:
   `https://<nama-app>.onrender.com/health` — harus menjawab JSON
   dengan `status: "ok"` (atau setara) dan `model_loaded: true`
   bila pickle dimuat.

### Uji endpoint cloud setelah deploy

```bash
BASE=https://<nama-app>.onrender.com
curl $BASE/health
curl -X POST $BASE/predict/url -H 'Content-Type: application/json' \
  -d '{"url": "https://slot-gacor-gampang-menang.xyz/daftar"}'
# Harapkan label Berbahaya dengan probabilitas tinggi.
curl -X POST $BASE/predict/message -H 'Content-Type: application/json' \
  -d '{"text": "SELAMAT! Anda memenangkan hadiah Rp10.000.000, klaim di link berikut"}'
```

## 4. Hubungkan aplikasi Flutter ke cloud

URL cloud **tidak** ditulis di kode — di-set lewat `--dart-define`
saat run/build, supaya satu codebase bisa dipakai untuk dev (laptop),
cloud (Render), maupun offline penuh (tanpa dart-define).

```bash
cd mobile

# Coba di HP/emulator dengan server cloud:
flutter run --dart-define=API_BASE_URL=https://<nama-app>.onrender.com

# Build APK release dengan server cloud:
flutter build apk --release \
  --dart-define=API_BASE_URL=https://<nama-app>.onrender.com

# Tanpa dart-define = offline penuh (tidak ada percobaan server):
flutter run
```

Perilaku di aplikasi (`mobile/lib/services/prediction_service.dart`):

- Ada `API_BASE_URL` → coba server dulu, timeout **5 detik**; bila
  server menjawab, badge **"Online — Server"**; bila gagal/timeout
  (termasuk Render yang sedang sleep di free tier), fallback ke model
  lokal v3 dengan badge **"Offline — Model Lokal di HP"**.
- Tidak ada `API_BASE_URL` → server tidak dicoba sama sekali,
  langsung model lokal; layar utama + Tentang menampilkan
  `AppConfig.serverStatusText` (mode online butuh URL cloud).

## 5. Backend laptop tetap bisa dipakai (dev saja)

Untuk pengembangan di laptop, backend lama tetap jalan seperti biasa:

```bash
cd backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Lalu jalankan aplikasi dengan URL laptop:

```bash
# HP fisik satu Wi-Fi: ganti dengan IP LAN laptop
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000
# Emulator Android: host komputer = 10.0.2.2
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

**Tegaskan:** ini opsi dev, **bukan syarat jalan**. Tutup laptop →
aplikasi tetap jalan offline (model v3 di HP). Itulah masalah yang
diperbaiki v1.4.0/v1.5.0.

## 6. Batasan yang jujur (cloud)

- **Free tier Render tidur** setelah 15 menit tanpa request; request
  pertama setelah tidur lambat dan biasanya jatuh ke fallback lokal
  (5 detik). Itu disengaja — pengguna tetap dapat hasil, hanya dari
  model lokal.
- **Model server ≠ model lokal.** Server memakai model v1 (30 fitur
  UCI + WHOIS/DNS/konten) yang lebih kaya sinyal tapi dilatih di data
  UCI 2026-12-02; model lokal v3 dilatih dari dataset user 101.218 URL
  + 1.772 pesan. Keduanya bisa berbeda pendapat pada URL yang sama —
  badge sumber di layar hasil menunjukkan yang mana yang dipakai.
- **Tidak ada autentikasi** di API ini (sengaja, untuk tugas kuliah).
  Jangan pakai URL Render untuk data sensitif di luar tugas; siapa pun
  yang tahu URL bisa memanggil endpoint-nya.
- **Pickle di cloud:** `PHISHING_LOAD_MODEL=1` memuat pickle v1 dari
  repo sendiri. Jangan ganti file pickle itu dengan file dari sumber
  tidak dikenal — pickle dapat menjalankan kode saat di-load.
