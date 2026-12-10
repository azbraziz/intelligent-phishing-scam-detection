# URL Detection — Fase 1 (Selesai & Terverifikasi Live)

**Sistem:** Intelligent Phishing & Scam Detection System
**Tanggal selesai:** 2026-12-08
**Status:** Selesai, terverifikasi live 5/5 target (lihat §4 — dua lolos tipis).

## 1. Arsitektur

```
Android (Flutter) ──POST /predict/url──▶ FastAPI ──▶ RandomForest v1 (.pkl)
   mobile/                                backend/app.py      models/best_model.pkl
   - URL Detection (tab URL)              - extractor v2      - 30 fitur UCI
   - Hasil + risk bar + alasan            - WHOIS/RDAP, DNS/DoH, SSL, konten, Tranco
   - Riwayat lokal (SharedPreferences)    - fallback rule-based bila gate mati
```

Integrasi memakai **cara API server** (bukan TFLite): model tinggal di
server, app hanya mengirim URL dan menerima hasil. Alasannya: model
RandomForest + extractor v2 butuh WHOIS/DNS/fetch halaman yang tidak
bisa jalan andal di HP, dan update model tidak butuh update app.

## 2. Model & dataset (angka asli, bukan karangan)

- Dataset: UCI ML Repository dataset 327 (Phishing Websites) —
  11.055 baris, 30 fitur, 4.898 phishing / 6.157 legitimate,
  split 80/20 stratified, random_state=42.
- Model terbaik: **RandomForest v1** — accuracy **0.9769**, precision
  **0.9804**, recall **0.9673**, F1 **0.9738**, ROC-AUC **0.9964**,
  test set 2.211 URL. Detail semua model di `results/metrics.json`.
- Model v2 ablation (URL-only, akurasi 91,09%) **TIDAK dipakai** dan
  **TIDAK disalin** ke proyek ini — hanya v1.
  SHA-256 `models/best_model.pkl`:
  `2333f2e77b3bdbcecf2a75799a2c72353f05946b47ea22694bb0e9e4957d92c2`
  (sama dengan file di proyek lama).

## 3. API

| Endpoint | Fungsi |
|---|---|
| `GET /health` | Status server, `model_loaded`, `model_load_enabled` |
| `GET /model-info` | Info model, 30 fitur, metrik, status Fase 2 |
| `POST /predict/url` | **Endpoint utama Fase 1.** Body `{"url": "..."}` |
| `POST /predict` | Alias lama dari `/predict/url` (kompatibilitas) |
| `POST /predict/message` | 501 — Fase 2 belum dibangun |

Respons `POST /predict/url` (contoh):

```json
{
  "url": "https://www.google.com",
  "type": "url",
  "prediction": "legitimate",
  "label_id": 0,
  "probability": 0.03,
  "label": "Aman",
  "risk_level": "Rendah",
  "reasons": ["URL memiliki subdomain tambahan.", "Ekstraktor: SSL: ..."],
  "model": "RandomForest",
  "fallback": false,
  "features": [1, 1, 1, 1, 1, 1, 0, 1, 0, -1, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 0, 0, 0],
  "extractor_version": "v2-full",
  "fetch_notes": ["WHOIS: ...", "DNS: ...", "SSL: ...", "Konten: ...", "Trafik: ..."],
  "checked_at": "2026-12-08T15:39:03+00:00"
}
```

- **Label (3 tingkat):** Aman (prob < 0.40), Waspada (0.40–0.70),
  Berbahaya (≥ 0.70).
- **Risk level (4 tingkat):** Rendah (< 0.30), Sedang (0.30–0.50),
  Tinggi (0.50–0.70), Berbahaya (≥ 0.70).
- `?fetch=0`: mode cepat URL-only (v1) — 17 fitur = 0, hasil
  ~0.45–0.46 untuk legit maupun phishing (tidak bisa membedakan).
  Default `fetch=1` memakai extractor v2.

### Gate keamanan pickle

Model `.pkl` hanya di-load bila `PHISHING_LOAD_MODEL=1`. Pemuatan
untuk proyek ini disetujui pengguna **2026-12-08 22:37 WIB**
("Ya, setuju lanjutkan 5 langkah itu": salin extractor v2, salin
model v1 saja, load pickle v1, jalankan backend + tes live, adaptasi
Flutter). Bila gate mati, API tetap jalan dengan fallback rule-based
yang ditandai jelas (`"fallback": true`) dan TIDAK pernah diklaim
sebagai hasil ML.

## 4. Hasil tes live (2026-12-08, `results/api_test_url_v1.log`)

Skrip: `scripts/test_url_live.py` (menjalankan uvicorn port 8001
dengan `PHISHING_LOAD_MODEL=1`). Target sama seperti uji v2
2026-12-02 dan TIDAK diubah: legit prob < 0.30, phishing prob > 0.65.
CSV: `results/url_test_comparison.csv`.

| URL | Jenis | Prob | Prediksi | Label | Risk | Target |
|---|---|---|---|---|---|---|
| https://www.google.com | legit | 0.03 | legitimate | Aman | Rendah | **PASS** |
| https://www.wikipedia.org | legit | 0.03 | legitimate | Aman | Rendah | **PASS** |
| http://192.168.1.1/login@bank-secure-update.com | phishing sintetis | 0.655 | phishing | Waspada | Tinggi | **PASS (tipis)** |
| https://login-bca-secure-verify.tk/update?user=admin@bank-bca.com | phishing sintetis (baru) | 0.78 | phishing | Berbahaya | Berbahaya | **PASS** |
| http://netflix-azerbaycan.vercel.app/ | phishing OpenPhish hidup | 0.66 | phishing | Waspada | Tinggi | **PASS (tipis)** |

**Ringkasan: 5/5 target tercapai.** Catatan jujur:

- Dua lolos tipis (0.655 dan 0.66, hanya 0.005–0.01 di atas ambang
  0.65) dan keduanya hanya sampai label **Waspada**, bukan Berbahaya
  (butuh ≥ 0.70). Ambang TIDAK diturunkan untuk memalsukan hasil.
- URL OpenPhish `netflix-azerbaycan.vercel.app` diambil dari feed
  OpenPhish 2026-12-08 (masih ada di feed saat tes). Ini perbaikan
  dari uji v2 2026-12-02 yang FAIL di `twomensnap.com` (0.145 Aman),
  tapi tetap tipis — jangan diklaim "sudah kebal OpenPhish".
- google.com kali ini 0.03 (bukan 0.02 seperti 2026-12-02) karena
  WHOIS/RDAP gagal via proxy (`ProxyError`), sehingga
  `Domain_registeration_length`/`age_of_domain` = 0. Tetap PASS.
- Alias lama `POST /predict` terverifikasi bekerja (google.com 0.03,
  Aman, Rendah, fallback=false).
- `POST /predict/message` terverifikasi mengembalikan **501** sesuai
  rencana (Fase 2 belum dibangun).

## 5. Aplikasi Flutter (`mobile/`)

- Tab **URL**: input paste URL, tombol Periksa, contoh URL cepat.
  Memanggil `POST /predict/url` (`lib/services/api_service.dart`,
  timeout 30 detik karena extractor v2 butuh fetch + WHOIS/DNS).
- **Hasil** (`lib/screens/result_screen.dart`): label Aman/Waspada/
  Berbahaya, risk bar probabilitas, **tingkat risiko 4 tingkat**
  (Rendah/Sedang/Tinggi/Berbahaya), daftar alasan, dan penanda Mode
  Demo bila server tidak terjangkau.
- **Riwayat**: tersimpan lokal (SharedPreferences, maks 50 entri),
  bisa dibuka ulang / dihapus. `CheckResult` kini menyimpan
  `riskLevelText` dari API.
- Tab **Pesan** sudah ada sebagai placeholder jujur
  (`lib/screens/message_placeholder_screen.dart`): "Segera hadir —
  Fase 2", tanpa klaim deteksi pesan berfungsi.
- **Tentang Model**: metrik asli dari `assets/metrics.json`.

> **APK belum di-build.** Tidak ada Flutter SDK di VM ini
> (`flutter`/`dart` tidak ditemukan). Kode Dart sudah lengkap dan
> lolos cek statis (12 file, kurung seimbang, semua import relatif
> mengarah ke file yang ada). Build APK dilakukan di laptop dengan
> Flutter SDK 3.x — lihat `mobile/README.md`.

## 6. Limitasi (jujur, wajib dibaca sebelum sidang/demo)

1. **Akurasi 97,69% berlaku untuk fitur UCI**, bukan untuk raw URL.
   Dari URL saja, 17/30 fitur netral; extractor v2 menutup 13 di
   antaranya, tapi 4 fitur tetap 0: `Page_Rank`, `Google_Index`,
   `Links_pointing_to_page`, `Statistical_report` (butuh API key).
2. **Phishing di platform legit masih rawan false negative.**
   Sinyal umur/SSL/DNS/Tranco milik platform (mis. `vercel.app`,
   `pages.dev`), bukan halaman phishingnya. Buktinya: OpenPhish di
   `vercel.app` hanya 0.66 (Waspada, tipis). Uji v2 2026-12-02 gagal
   total di `twomensnap.com` (0.145) dan di `pages.dev`/`gitbook.io`.
3. **WHOIS/RDAP tidak stabil di VM ini**: port 43 diblokir, RDAP
   kadang 403/404/ProxyError sehingga umur domain = 0. Di laptop/
   server lain hasilnya bisa berbeda.
4. **DNS langsung (port 53) diblokir** di VM ini; yang dipakai adalah
   DoH (dns.google). `socket.getaddrinfo` mengembalikan IP palsu
   (198.18.66.x) bahkan untuk domain yang tidak ada — jangan dipakai
   untuk cek keberadaan domain.
5. **Dua hasil phishing hanya Waspada, bukan Berbahaya.** Untuk demo,
   pakai contoh sintetis ke-2 (0.78 Berbahaya) bila butuh contoh yang
   tegas, dan sebutkan ambang 0.70 secara eksplisit.
6. Backend memakai `.venv` proyek lama
   (`~/workspace/projects/phishing-detection/.venv`) karena berisi
   semua dependensi yang sudah teruji. Bila membuat venv baru, samakan
   versinya dengan `backend/requirements.txt`.

## 7. Cara menjalankan backend

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  scripts/test_url_live.py        # tes live lengkap (log + CSV)
# atau manual:
cd backend
PHISHING_LOAD_MODEL=1 ~/workspace/projects/phishing-detection/.venv/bin/python \
  -m uvicorn app:app --host 127.0.0.1 --port 8000
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/predict/url \
  -H 'Content-Type: application/json' -d '{"url": "https://www.google.com"}'
```

## 8. Yang TIDAK dilakukan di Fase 1

Message Detection / NLP (dataset pesan, model teks, endpoint
`/predict/message`, layar deteksi pesan, share intent) — lihat
`message_detection/README.md` dan §5 di
`docs/phase1-audit-and-plan.md`.
