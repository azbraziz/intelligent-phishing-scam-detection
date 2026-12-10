# Intelligent Phishing & Scam Detection — Aplikasi Mobile (Flutter)

Aplikasi keamanan digital berbasis Android untuk memeriksa apakah
sebuah URL merupakan situs phishing dan apakah sebuah pesan
berbahasa Indonesia merupakan penipuan, menggunakan model Machine
Learning. Bagian dari *Intelligent Phishing & Scam Detection System* —
**Fase 1: URL Detection (selesai)** dan **Fase 2: Message Detection
NLP Bahasa Indonesia (selesai 2026-12-08)**.

> ⚠️ **Status build:** APK **belum di-build** di VM ini karena Flutter SDK
> tidak tersedia di lingkungan ini (`flutter`/`dart` tidak ditemukan).
> Semua kode Dart sudah lengkap (14 file) dan lolos cek statis
> (kurung seimbang, semua import relatif mengarah ke file yang ada).
> Lihat [Instalasi](#instalasi) di bawah.

## Fitur

- **Periksa URL (tab URL)** — tempel URL, tekan *Periksa URL*, hasil dari
  backend FastAPI (`POST /predict/url`): label **Aman / Waspada / Berbahaya**,
  tingkat risiko **Rendah / Sedang / Tinggi / Berbahaya**, probabilitas
  phishing, dan alasan penilaian.
- **Mode Demo (tanpa server)** — jika backend tidak terjangkau, aplikasi
  menawarkan pemeriksaan heuristik sederhana di perangkat. Hasilnya
  **selalu diberi label jelas "Mode Demo (tanpa server)"** dan **bukan**
  hasil model Machine Learning.
- **Riwayat** — semua hasil pengecekan tersimpan lokal di perangkat
  (SharedPreferences, maks. 50 entri per jenis), bisa dibuka ulang atau
  dihapus. Tab URL dan tab Pesan terpisah.
- **Periksa Pesan (tab Pesan, Fase 2)** — tempel pesan Bahasa Indonesia
  dari SMS/WhatsApp/Telegram/email, tekan *Periksa Pesan*, hasil dari
  backend FastAPI (`POST /predict/message`): label **Aman / Spam / Scam /
  Phishing**, tingkat risiko **Rendah / Sedang / Tinggi / Berbahaya**,
  probabilitas mencurigakan, kata pemicu yang di-highlight di teks asli,
  dan alasan penilaian. Bisa juga membagikan pesan langsung dari
  WhatsApp/Telegram ke aplikasi lewat menu Bagikan (Android Share
  Intent, lihat [Share Intent](#share-intent-android) — belum
  terverifikasi di HP).
- **Edukasi** — ciri-ciri URL phishing, contoh asli vs palsu, tips aman,
  dan langkah darurat jika terlanjur mengisi data.
- **Tentang Model** — performa model (accuracy, precision, recall, F1,
  ROC-AUC) dibaca dari `assets/metrics.json` (metrik asli RandomForest:
  akurasi 97,69%, F1 97,38%).

## Struktur folder

```
mobile/
├── pubspec.yaml                  # nama proyek, dependensi (http, intl, shared_preferences, receive_sharing_intent_plus)
├── analysis_options.yaml         # aturan lint
├── README.md                     # file ini
├── assets/
│   └── metrics.json              # metrik model asli (RandomForest, akurasi 97,69%)
└── lib/
    ├── main.dart                 # entry point, Material 3, navigasi 5 tab
    ├── config.dart               # baseUrl backend — UBAH DI SINI
    ├── models/
    │   ├── check_result.dart     # RiskLevel (Aman/Waspada/Berbahaya) + riskLevelText + CheckResult
    │   └── message_result.dart   # MessageResult (Aman/Spam/Scam/Phishing) + kata pemicu
    ├── services/
    │   ├── api_service.dart      # POST /predict/url, POST /predict/message, GET /health
    │   ├── demo_detector.dart    # heuristik lokal Mode Demo (BUKAN model ML)
    │   └── history_service.dart  # simpan/baca riwayat URL + pesan di SharedPreferences
    └── screens/
        ├── home_screen.dart      # input URL + tombol Periksa (tab URL)
        ├── message_screen.dart   # input pesan + Share Intent (tab Pesan, Fase 2)
        ├── message_result_screen.dart  # hasil pesan: label, kata pemicu, alasan
        ├── result_screen.dart    # hasil: label, tingkat risiko, skor, alasan
        ├── history_screen.dart   # daftar riwayat (tab URL | Pesan)
        ├── education_screen.dart # materi edukasi phishing
        └── about_screen.dart     # tentang model + metrik
```

> **Catatan:** folder platform (`android/`, `ios/`, dll.) belum ada karena
> dibuat oleh `flutter create`. Setelah Flutter SDK terpasang, jalankan
> perintah di bawah — folder platform akan dibuat tanpa mengubah kode
> di `lib/`.

## Instalasi

1. Pasang Flutter SDK 3.x (https://docs.flutter.dev/get-started/install),
   lalu periksa dengan `flutter doctor`.
2. Dari folder proyek ini (`mobile/`), hasilkan folder platform:
   ```bash
   flutter create . --project-name phishing_detector --org com.azzabar.phishing_detector
   ```
   Perintah ini aman: file di `lib/`, `pubspec.yaml`, dan `assets/` tidak
   ditimpa.
3. Pasang dependensi:
   ```bash
   flutter pub get
   ```
4. Periksa kualitas kode:
   ```bash
   flutter analyze
   ```

## Menjalankan aplikasi

### 1. Jalankan backend dulu

Dari folder proyek utama:

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection/backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Backend memakai `.venv` proyek lama (sudah berisi semua dependensi
yang teruji). `PHISHING_LOAD_MODEL=1` memuat model pickle v1 —
disetujui pengguna 2026-12-08; tanpanya API memakai fallback
rule-based yang ditandai jelas.

### 2. Atur alamat server (baseUrl)

Alamat default di `lib/config.dart` adalah `http://10.0.2.2:8000`
(untuk **emulator Android** — `10.0.2.2` adalah alamat komputer host
dilihat dari emulator).

| Perangkat | baseUrl yang dipakai |
|---|---|
| Emulator Android | `http://10.0.2.2:8000` (default) |
| HP fisik (satu Wi-Fi dengan komputer) | `http://<IP-LAN-komputer>:8000`, contoh `http://192.168.1.10:8000` |
| iOS Simulator | `http://127.0.0.1:8000` |

Cara mengubahnya:

- **Tanpa mengubah kode** (disarankan):
  ```bash
  flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000
  ```
- **Dengan mengubah kode**: edit `defaultValue` di `lib/config.dart`.

> Untuk HP fisik, backend harus dijalankan dengan `--host 0.0.0.0`
> dan firewall komputer mengizinkan port 8000.

### 3. Jalankan aplikasi

```bash
flutter run
```

### 4. Build APK (setelah Flutter terpasang)

```bash
flutter build apk --release
```

File APK hasil build ada di `build/app/outputs/flutter-apk/app-release.apk`.

## Kontrak API backend

Aplikasi memanggil:

- `GET /health` — cek ketersediaan server.
- `POST /predict/url` dengan body `{"url": "https://..."}`.
  (`POST /predict` adalah alias lama yang juga masih bekerja.)
  Respons yang diharapkan:
  ```json
  {
    "url": "https://contoh.com",
    "prediction": "phishing",
    "label": "Berbahaya",
    "risk_level": "Berbahaya",
    "probability": 0.87,
    "reasons": ["Domain memakai alamat IP", "..."]
  }
  ```
  `label` adalah Aman / Waspada / Berbahaya (ambang 0,40 dan 0,70).
  `risk_level` adalah Rendah / Sedang / Tinggi / Berbahaya (ambang
  0,30 / 0,50 / 0,70). Parser di aplikasi toleran terhadap variasi
  nama field (`probability` / `phishing_probability` / `score`,
  `reasons` / `explanation`). Jika `label` tidak ada, level risiko
  dihitung dari probabilitas: `< 0,30` Aman, `0,30–0,70` Waspada,
  `> 0,70` Berbahaya.
- `POST /predict/message` dengan body `{"message": "Selamat Anda menang..."}`.
  Respons yang diharapkan:
  ```json
  {
    "text": "Selamat Anda menang...",
    "prediction": "scam",
    "label": "Scam",
    "risk_level": "Tinggi",
    "probability": 0.99,
    "probabilities": {"aman": 0.01, "spam": 0.06, "scam": 0.92, "phishing": 0.02},
    "reasons": ["Pesan terdeteksi sebagai penipuan (scam)..."],
    "trigger_words": ["hadiah", "menang", "segera"]
  }
  ```
  `label` adalah Aman / Spam / Scam / Phishing. `risk_level` dipetakan
  dari label: Aman = Rendah, Spam = Sedang, Scam = Tinggi,
  Phishing = Berbahaya. `probability` adalah probabilitas mencurigakan
  (1 − P(aman)). Model: TF-IDF + Logistic Regression, Bahasa Indonesia,
  dataset kurasi 286 pesan (akurasi data uji kurasi 96,55% — bukan
  akurasi di SMS asli).

## Share Intent (Android)

Tab Pesan memakai `receive_sharing_intent_plus` untuk menerima teks
yang dibagikan dari WhatsApp/Telegram/SMS. Setelah `flutter create .`
(folder `android/` terbentuk), tambahkan intent-filter ini di
`android/app/src/main/AndroidManifest.xml` di dalam `<activity>` utama:

```xml
<intent-filter>
  <action android:name="android.intent.action.SEND" />
  <category android:name="android.intent.category.DEFAULT" />
  <data android:mimeType="text/plain" />
</intent-filter>
```

Lalu verifikasi di HP/emulator: buka WhatsApp → tahan sebuah pesan →
Bagikan → pilih aplikasi ini → teks masuk ke kolom input, tekan
*Periksa Pesan*. **Status: BELUM terverifikasi di HP** (tidak ada
Flutter SDK di VM ini); langkah di atas harus dijalankan di laptop.

## Metrik model (`assets/metrics.json`)

File ini berisi **metrik asli** dari `results/metrics.json` di folder
proyek utama (RandomForest: akurasi 0.9769, presisi 0.9804, recall
0.9673, F1 0.9738, ROC-AUC 0.9964). Layar *Tentang Model* membaca
file ini. Format yang diharapkan:

```json
{
  "status": "ready",
  "best_model": "RandomForest",
  "metrics": {
    "accuracy": 0.9769,
    "precision": 0.9804,
    "recall": 0.9673,
    "f1": 0.9738,
    "roc_auc": 0.9964
  },
  "dataset": {"name": "UCI Phishing Websites", "rows": 11055, "features": 30}
}
```

## Dependensi

| Paket | Kegunaan |
|---|---|
| `http` | Memanggil API backend |
| `intl` | Format tanggal/waktu Bahasa Indonesia |
| `shared_preferences` | Menyimpan riwayat pengecekan secara lokal |
| `receive_sharing_intent_plus` | Menerima teks yang dibagikan dari aplikasi lain (Share Intent) |
| `flutter_localizations` | Dukungan locale `id_ID` |
| `flutter_lints` (dev) | Aturan lint standar Flutter |
