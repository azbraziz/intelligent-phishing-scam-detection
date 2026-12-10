# Mode Offline & Cara Memasukkan ML ke Aplikasi (v1.4.0 → v1.5.0)

> **Ringkasan satu paragraf:** Sejak v1.4.0, aplikasi **bisa jalan tanpa backend dan tanpa internet**. Dua model ringan disimpan sebagai file JSON di dalam aplikasi (`mobile/assets/models/`), dihitung langsung di HP oleh `local_ml_service.dart`. Sejak v1.5.0, aplikasi mencoba server dulu (timeout 5 detik) **hanya bila** `API_BASE_URL` di-set lewat `--dart-define` (cloud Render atau laptop dev); tanpa itu, aplikasi langsung memakai model lokal. Badge di layar hasil menunjukkan sumbernya: **"Online — Server"** atau **"Offline — Model Lokal di HP"**.
>
> **Status penulisan dokumen ini (diperbarui 2026-12-09, v1.5.0):** file Dart mode offline (`mobile/lib/services/local_ml_service.dart` dan `mobile/lib/services/prediction_service.dart`) **sudah ada di repo** sejak v1.4.0 (dibangun 2026-12-08 19:30 WIB) dan dipakai `prediction_service.dart` untuk fallback 5 detik + badge offline. Sejak v1.5.0, model lokal yang aktif adalah **v3** (URL RandomForest + trusted-domain, pesan LinearSVC terkalibrasi) dengan **v2 sebagai fallback** bila v3 gagal dimuat. Backend lama (`backend/app.py`) **tidak diubah**.

Dokumen pendamping: [training-colab.ipynb](training-colab.ipynb) (notebook latihan ulang) · [training-colab.ipynb](../training-colab.ipynb) (salinan di root proyek) · `scripts/train_v150.py` (training v3) · `results/url_metrics_v3.json` · `results/message_metrics_v3.json` · [training-v150-user-datasets.md](training-v150-user-datasets.md) · [cloud-deploy.md](cloud-deploy.md) · [offline-v150-summary.md](offline-v150-summary.md).

---

## 1. Kenapa dulu harus ada backend?

Model pertama aplikasi ini (v1, Fase 1) adalah **RandomForest** yang dilatih pada dataset UCI Phishing Websites: **11.055 baris, 30 fitur**, akurasi **0,9769**, precision 0,9804, recall 0,9673, F1 0,9738, ROC-AUC 0,9964. Angka itu bagus — tapi 30 fitur tersebut **bukan hal yang bisa dibaca dari string URL saja**. Sebagian besar hanya bisa dihitung setelah:

1. **Fetch halaman** — mengunduh isi halaman target untuk menghitung fitur konten;
2. **WHOIS/RDAP** — menanyakan umur domain dan data registrar;
3. **DNS/DoH** — mengecek catatan DNS domain;
4. **Verifikasi SSL + daftar Tranco top-100k** — mengecek sertifikat dan popularitas domain.

Semua langkah itu butuh **internet, library Python, dan waktu** — dan dikerjakan oleh *extractor* (`backend/feature_extractor.py`, v2) yang berjalan di server FastAPI (`backend/app.py`). HP tidak bisa mengerjakannya sendiri: aplikasi Flutter hanya mengirim URL ke server lewat `ApiService`, lalu menampilkan jawaban server. Konsekuensinya:

- **Laptop backend harus selalu menyala.** Tutup laptop → aplikasi berhenti bekerja.
- **HP harus terhubung ke laptop** (emulator `10.0.2.2` atau IP LAN yang sama) — putus koneksi debugging, aplikasi mati.
- **Tidak ada internet → tidak ada deteksi**, meskipun URL-nya sudah jelas-jelas mencurigakan dari tulisannya.

Singkatnya: model v1 itu kuat, tapi **arsitekturnya menuntut server**. Itu keputusan yang benar di Fase 1 (akurasi tinggi, cepat dibangun), dan justru itu yang diperbaiki di v1.4.0 — bukan dengan membuang model v1, melainkan dengan **menambah model kedua yang ringan dan mandiri**.

---

## 2. Tiga mode menjalankan aplikasi (diperbarui v1.5.0)

| | **A. Laptop Backend** (cara lama, Fase 1–2 — dev saja) | **B. Cloud Backend** (server di internet — utama untuk online) | **C. Offline On-Device** (v1.4.0–v1.5.0, selalu jalan) |
|---|---|---|---|
| **Model yang dipakai** | RandomForest 30 fitur UCI (URL) + TF-IDF+LR JSON (pesan) | Sama seperti A, tapi server di cloud (Render, lihat [cloud-deploy.md](cloud-deploy.md)) | Model v3 JSON: RandomForest 30 pohon + trusted-domain (URL) + TF-IDF+LinearSVC (pesan), dihitung di HP |
| **Yang harus menyala** | Laptop + backend FastAPI (`uvicorn`, port 8000) | Server cloud (Render gratis, bisa sleep) | Tidak ada — cukup aplikasinya |
| **Butuh internet?** | Ya (HP ↔ laptop, satu jaringan) | Ya (HP ↔ cloud) | **Tidak** |
| **Kecepatan** | Cepat di LAN; lambat kalau extractor WHOIS/DNS lemot | Tergantung jaringan + lokasi server; request pertama setelah server tidur bisa > 5 detik lalu fallback lokal | Paling cepat (hitung lokal, tanpa jaringan) |
| **Akurasi** | Paling tinggi di data UCI (0,9769) | Sama seperti A | URL v3: akurasi 0,990 / F1 0,9886 di data latih gabungan; pesan v3: akurasi 0,9625 / F1 macro 0,9633 — lihat §5 |
| **Biaya** | Gratis (laptop sendiri) | Gratis (Render free tier) | Gratis |
| **Privasi** | URL/pesan dikirim ke laptop sendiri | URL/pesan dikirim ke server cloud | **URL/pesan tidak keluar dari HP** |
| **Kelemahan utama** | Mati kalau laptop ditutup / HP pindah jaringan | Mati kalau server down; free tier tidur setelah 15 menit tanpa request | Model lebih sederhana; harus di-update berkala (§5) |
| **Cocok untuk** | Demo, sidang, pengembangan | Dipakai banyak orang / publik | **Dipakai sehari-hari di HP sendiri** |

**Mode yang dipakai aplikasi v1.5.0 adalah gabungan B + C (fallback otomatis), dengan A hanya untuk dev:**

```
Aplikasi dibuka
    │
    ├─► Coba server dulu (timeout 5 detik)
    │       ├─► Server menjawab → hasil dari server, badge "Online — Server"
    │       └─► Server tidak menjawab → lanjut ke bawah
    │
    └─► Hitung dengan model lokal di HP (JSON di assets)
            └─► Hasil dari HP, badge "Offline — Model Lokal di HP"
```

Jadi: kalau server cloud/laptop menyala, kamu dapat model server yang kuat. Kalau server mati atau HP sedang offline, aplikasi **tetap berfungsi** dengan model lokal v3 — tidak ada lagi layar error hanya karena backend mati. Mode B (cloud, Render gratis) adalah mode online utama sejak v1.5.0; arsitekturnya tidak berubah, hanya alamat servernya yang diganti lewat `--dart-define=API_BASE_URL=...` (lihat [cloud-deploy.md](cloud-deploy.md)). Tanpa `API_BASE_URL`, aplikasi tidak mencoba server sama sekali dan langsung memakai model lokal.

---

## 3. Di mana ML-nya di aplikasi? (peta file)

### 3.1 Diagram alur — jalur offline (v1.5.0, model v3 aktif)

```
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  LATIHAN (sekali, di Colab / VM — bukan di HP)                         │
 │                                                                         │
 │  docs/training-colab.ipynb  (atau scripts/train_v150.py di VM)         │
 │        │  latih RF 30 pohon (URL) + LinearSVC terkalibrasi (pesan),    │
 │        │  evaluasi + hold-out + probe judol/legit                      │
 │        ▼                                                                │
 │  ┌──────────────────────────────────┐  ┌───────────────────────────┐  │
 │  │ url_model_v3.json  (~520 KB)     │  │ message_model_v3.json     │  │
 │  │ 30 pohon RF + trusted_domains    │  │ (~396 KB) vocab 3.000 +   │  │
 │  │ 4.975 + trusted_rule + rule      │  │ bobot SVC + stopwords +   │  │
 │  │ boost judol 0.78                 │  │ trigger_groups            │  │
 │  └──────────────────────────────────┘  └───────────────────────────┘  │
 │  (v2 tetap tersimpan sebagai fallback: url_model_v2.json ~2 KB,        │
 │   message_model_v2.json ~206 KB)                                       │
 │        └──────────────┬─────────────────┘                           │
 └────────────────────────┼──────────────────────────────────────────────┘
                          │  disalin ke (timpa file lama)
                          ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │  APLIKASI FLUTTER (di HP)                                              │
 │                                                                         │
 │  mobile/assets/models/url_model_v3.json (+ v2 sebagai fallback)         │
 │  mobile/assets/models/message_model_v3.json (+ v2 sebagai fallback)     │
 │        │  dimuat sekali saat aplikasi dibuka (coba v3, gagal → v2)     │
 │        ▼                                                                │
 │  mobile/lib/services/local_ml_service.dart                              │
 │    • URL:  26 fitur leksikal → traversal 30 pohon RF → rata-rata p →   │
 │      trusted cap (host tepercaya → p maks 0,10) → rule boost judol     │
 │    • Pesan: clean_text → TF-IDF + 12 fitur buatan → skor → softmax     │
 │        │                                                               │
 │        ▼                                                                │
 │  mobile/lib/services/prediction_service.dart                            │
 │    • tanpa API_BASE_URL: langsung model lokal (tanpa coba server)      │
 │    • ada API_BASE_URL: coba server dulu (timeout 5 detik) → kalau      │
 │      gagal, pakai lokal                                                │
 │    • menempel badge "Online — Server" / "Offline — Model Lokal di HP"  │
 │        │                                                               │
 │        ▼                                                                │
 │  Screen (tab URL / tab Pesan) → Hasil + risk bar + alasan + kata pemicu│
 └─────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Diagram alur — jalur lama via server (tetap ada)

```
 Screen (tab URL / tab Pesan)
        │  kirim URL/teks mentah
        ▼
 mobile/lib/services/api_service.dart  (ApiService — HTTP ke backend)
        │  POST /predict/url  atau  POST /predict/message
        ▼
 backend/app.py  (FastAPI — laptop dev atau cloud Render, lihat docs/cloud-deploy.md)
        │  URL: feature_extractor.py v2 (fetch + WHOIS/RDAP + DNS/DoH + SSL + Tranco)
        │       → models/best_model.pkl (RandomForest v1, 30 fitur UCI)
        │  Pesan: message_model.py (baca message_detection/models/message_model.json — model Fase 2 lama, BUKAN v3)
        ▼
 Hasil + alasan  →  Screen (badge "Online — Server")
```

### 3.3 Penjelasan tiap file (yang perlu kamu kenal)

**Latihan (bukan di HP):**

| File | Isi / peran |
|---|---|
| `docs/training-colab.ipynb` (+ salinan `training-colab.ipynb` di root) | Notebook latihan ulang v3 di Google Colab, 9 sel kode (Sel 0–8). Satu-satunya tempat pemula perlu membuka untuk melatih ulang. Dibangun oleh `scripts/build_training_colab_v3.py` (fungsi/generators disalin verbatim dari repo). |
| `scripts/train_v150.py` | Versi VM dari notebook di atas — sumber kebenaran angka v3. |
| `scripts/build_training_colab_v3.py` | Generator notebook v3 (menyalin fungsi leksikal, `clean_text`, generator sintetis, dan konstanta trusted-domain langsung dari repo supaya tidak ada drift transkripsi). |
| `scripts/verify_offline_json.py` | Gate verifikasi v3: 30/30 URL + 9/9 pesan (`results/verify_v3.log`). |
| `scripts/verify_dart_mirror_v3.py` | Transliterasi 1:1 kode Dart v3 ke Python — bukti rumus Dart = Python (40/40 URL + 12/12 pesan, selisih 0,000000). |
| `scripts/probe_url_v3_independent.py`, `scripts/probe_message_v3_independent.py` | Probe independen v3: 17/17 URL + 16/16 pesan. |
| `url_lexical/url_lexical_features.py` | Rumus 26 fitur leksikal URL (satu sumber kebenaran; disalin ke notebook Sel 1 dan ke Dart). |
| `message_detection/text_features.py` | `clean_text`, 12 fitur buatan, stopword Indonesia, `TRIGGER_GROUPS`. |
| `message_detection/train_message_model.py` | Pipeline TF-IDF + perbandingan LR/NB/SVC (dipakai ulang di notebook Sel 5). |
| `message_detection/data/messages_id_v2.csv` | Dataset pesan v2, 843 pesan (aman 205, spam 129, scam 375, phishing 134). |
| `results/url_metrics_v3.json` | Metrik URL v3 (RF akurasi 0,990, F1 0,9886; LR sebagai pembanding; hold-out modern-https; probe judol/legit). |
| `results/message_metrics_v3.json` | Metrik pesan v3 (LinearSVC akurasi 0,9625, F1 macro 0,9633; probe 9/9). |
| `scripts/verify_offline_json.py` | Bukti rumus JSON Python = rumus Dart (30/30 URL, 9/9 pesan). |

**Di dalam aplikasi (di HP):**

| File | Isi / peran |
|---|---|
| `mobile/assets/models/url_model_v3.json` (~520 KB) | Model URL v3: RandomForest 30 pohon (`trees`: `feature`/`threshold`/`left`/`right`/`value` per pohon), `trusted_domains` (4.975), `trusted_rule` (p maks 0,10), `judol_keywords`, `suspicious_tlds`, `rule_boost` (`min_probability` 0,78), `thresholds` (Aman < 0,40; Berbahaya ≥ 0,70), `risk_levels`. |
| `mobile/assets/models/message_model_v3.json` (~396 KB) | Model pesan v3: `vocabulary` (3.000 kata/frasa), `idf`, `weights` (4 kelas × 3.012 fitur), `bias`, `classes` (`aman, phishing, scam, spam` — urutan alfabetis sklearn, jangan diubah), `weight_kind` (`coef_calibrated_svc` untuk LinearSVC terkalibrasi), plus `stopwords` (115 kata) dan `trigger_groups` (9 grup) agar Dart bisa meniru `clean_text` dan highlight kata pemicu. |
| `mobile/assets/models/url_model_v2.json` (~2 KB) + `message_model_v2.json` (~206 KB) | Model v2 — **dipertahankan sebagai fallback** bila v3 gagal dimuat. URL v2: `coefficients` (26 angka) + `intercept` (LR). Pesan v2: `weight_kind` `log_prob` (MultinomialNB). |
| `mobile/lib/services/local_ml_service.dart` | Membaca JSON v3 dulu dari `assets/models/`, bila gagal pakai v2 — tanpa library ML. URL v3: 26 fitur leksikal → traversal 30 pohon RF → rata-rata probabilitas → trusted cap → rule boost judol. Pesan v3/v2: TF-IDF (tf mentah × idf, normalisasi L2) + 12 fitur buatan → skor `W·x + b` per kelas → softmax (rumus sama untuk v2 dan v3; bedanya hanya isi bobot). |
| `mobile/lib/services/prediction_service.dart` | Satu pintu untuk semua prediksi: tanpa `API_BASE_URL` langsung model lokal; bila ada, coba server dulu (timeout 5 detik), kalau gagal pakai `local_ml_service.dart`, dan menempel badge sumber hasil. Screen tidak perlu tahu model mana yang dipakai. |
| `mobile/lib/config.dart` | `API_BASE_URL` hanya dari `--dart-define` (default kosong = offline penuh); `hasServerUrl` + `serverStatusText` untuk layar + Tentang. |
| `mobile/lib/services/api_service.dart` | (lama, tidak diubah) HTTP client ke backend FastAPI. Dipakai `prediction_service.dart` untuk percobaan server. |
| `backend/app.py` | (lama, **tidak diubah**) Server FastAPI: `POST /predict/url`, `POST /predict/message`. Tetap jadi pilihan pertama saat online. |

**Kenapa JSON, bukan pickle?** JSON tidak menjalankan kode saat di-load (pickle bisa — itu risiko keamanan), ukurannya kecil, dan Dart bisa membacanya dengan `jsonDecode` bawaan tanpa library ML apa pun. Modelnya memang harus "dibongkar" jadi angka-angka mentah (pohon, vocab, idf, bobot) — dan hanya model yang strukturnya bisa diekspor seperti itu yang dipakai offline. Itulah alasan v3 memakai RandomForest yang pohonnya diekspor ke JSON (bukan pickle) dan LinearSVC yang bobotnya diekspor (bukan objek kalibrasi).

---

## 4. Cara latih ulang di Colab dan ganti JSON di aplikasi

### Langkah 1 — Latih ulang di Google Colab (tanpa install apa pun)

1. Buka [Google Colab](https://colab.research.google.com).
2. **File → Upload notebook** → pilih `docs/training-colab.ipynb` dari proyek ini.
3. Klik **Runtime → Run all**. Tunggu sampai semua sel selesai (sekitar 3–6 menit). Yang terjadi di tiap sel:
   - **Sel 0** — cek Python, instal `scikit-learn`, `pandas`, `numpy`.
   - **Sel 1** — upload 2 CSV pengguna (`url_features_extracted1_1_10xz.csv`, `dataset_phishing_sms_indo_0_l49x.csv`) + file opsional (`messages_id_v2.csv`, `messages_id_v3_addon.csv`, `tranco_top100k.txt`). Di repo proyek, sel ini hanya memeriksa file lokal.
   - **Sel 2** — fungsi 26 fitur leksikal URL (salinan verbatim dari proyek).
   - **Sel 3** — bersihkan dataset URL pengguna, verifikasi kolom precomputed, hold-out (a) 123 baris, downsampling IP phishing maks 15.000.
   - **Sel 4** — generator sintetis-kurasi v1.4.0 + augmentasi 1.500 legit panjang + 120 phishing pendek (total gabungan 69.415 URL).
   - **Sel 5** — aturan trusted-domain (4.975 domain; fallback bila Tranco tidak di-upload).
   - **Sel 6** — latih LR vs RandomForest, evaluasi + hold-out + probe judol 15/15 + legit 10/10 (terpilih RF).
   - **Sel 7** — dataset pesan gabungan 2.662 (v2 + pengguna + addon), pemetaan 4 kelas, latih LR/NB/LinearSVC terkalibrasi + probe 9/9 (terpilih LinearSVC).
   - **Sel 8** — ekspor `url_model_v3.json` + `message_model_v3.json` (termasuk verifikasi round-trip JSON vs sklearn), lalu **download otomatis** kedua file.
4. Kalau ada sel yang merah (error), baca pesan errornya — paling sering karena Sel 1 upload CSV dibatalkan, atau Colab kehabisan sesi (klik **Runtime → Restart and run all**). Angka hasil boleh beda kecil dari `results/*_metrics_v3.json` karena seed/sampling — yang penting probe judol 15/15, legit 10/10, pesan 9/9 tetap lolos.

### Langkah 2 — Ganti JSON di aplikasi

1. Di laptop, timpa file-file ini dengan hasil download dari Colab:
   - `mobile/assets/models/url_model_v3.json` (+ salinan `models/url_model_v3.json`)
   - `mobile/assets/models/message_model_v3.json` (+ salinan `message_detection/models/message_model_v3.json`)
2. **Jangan hapus/timpa model v2** (`url_model_v2.json`, `message_model_v2.json`) — v2 adalah fallback bila v3 gagal dimuat.
3. **Jangan ubah nama file dan jangan ubah isi JSON dengan tangan** (satu koma yang hilang bisa membuat aplikasi gagal load model). Kalau mau mengubah perilaku model, ubah **template/pola di notebook** (Sel 4/Sel 7), bukan angka di JSON.
4. Pastikan `pubspec.yaml` tetap mendaftarkan keempat file model di `assets` (sudah ada sejak v1.5.0).

### Langkah 3 — Jalankan ulang dan uji mode offline

```bash
cd mobile
flutter pub get
flutter run
```

Lalu uji dengan cara ini (ini ujian yang paling penting):

1. **Uji online dulu (cloud atau laptop):** jalankan dengan `--dart-define=API_BASE_URL=...` (lihat [cloud-deploy.md](cloud-deploy.md)), cek satu URL judol dan satu pesan scam — badge harus **"Online — Server"**.
2. **Tanpa URL cloud / matikan backend**, lalu cek URL dan pesan yang **sama** lagi di aplikasi — hasilnya harus tetap keluar, sekarang dengan badge **"Offline — Model Lokal di HP"**.
3. **Uji offline total:** matikan Wi-Fi/data HP (mode pesawat), ulangi cek — harus tetap keluar hasil lokal.
4. **Uji kasus yang dulu gagal:** `https://slot-gacor-maxwin.xyz/daftar` harus **Berbahaya**, dan pesan `"SELAMAT! Anda menang slot gacor Rp25.000.000, klaim di slot-gacor-maxwin.xyz dengan deposit Rp200.000"` harus **Scam**. Uji juga kasus yang dulu false-positive: Google search `https://www.google.com/search?q=jadwal+kereta+2026` dan Tokopedia produk ber-digit harus **Aman** (v3, berkat augmentasi + trusted cap).

Kalau langkah 2/3 gagal (aplikasi error atau tidak ada hasil), yang rusak biasanya: JSON belum tertimpa, `flutter pub get` belum dijalankan ulang, atau asset v3 belum terdaftar di `pubspec.yaml` — cek ketiganya berurutan.

---

## 5. Kenapa judol dulu lolos, dan kenapa sekarang ketangkap

### 5.1 Kenapa dulu lolos (model server v1)

Pada 2026-12-09, sebuah link judol dilaporkan terdeteksi **Aman** oleh aplikasi. Penyebabnya bukan "modelnya bodoh", melainkan **modelnya tidak pernah diberi kesempatan melihat kata judol**:

- Model v1 (RandomForest 30 fitur UCI) **tidak punya satu pun fitur "kata di URL"**. Fitur-fiturnya adalah hal seperti umur domain, ada/tidaknya SSL, jumlah link — bukan isi tulisannya. Kata `slot`, `gacor`, atau `togel` di dalam URL **tidak dipakai sama sekali**.
- Sinyal yang dipakai model v1 — umur domain, SSL, DNS — adalah **sinyal milik platform/registrar, bukan milik halaman penipunya**. Link judol yang menumpang di domain yang sudah berumur, bersertifikat SSL valid, dan DNS-nya sehat akan terlihat "terpercaya" oleh model, meskipun isi halamannya jelas-jelas judi.
- Pola yang sama sudah terlihat di pengujian v2: phishing yang menumpang di platform legit (`pages.dev`, `gitbook.io`, `vercel.app`) lolos sebagai false negative karena sinyal umur/SSL/DNS-nya milik platform tersebut.

### 5.2 Kenapa sekarang ketangkap (model leksikal v3)

Model URL v3 sengaja dibuat **membaca tulisannya** — dan sejak v1.5.0
dilatih dari **data nyata pengguna** (101.218 URL), bukan hanya
sintetis:

1. **Fitur kata kunci judol** (`kw_judol`, fitur 15; dan `host_has_judol`, fitur 21): kalau URL mengandung `slot`, `gacor`, `togel`, `judol`, `maxwin`, `rtp`, `scatter`, `depo`, `jackpot`, `casino`, `poker`, `sabung`, atau `parlay` — apalagi **di host-nya** — fiturnya menyala. Ini sinyal yang dulu tidak ada.
2. **Fitur TLD mencurigakan** (fitur 10): `.xyz`, `.top`, `.tk`, `.click`, `.live`, `.site`, `.online`, `.buzz`, `.club`, `.fun`, `.win`, dan sejenisnya — akhiran yang murah dan sering dipakai situs judol/phishing.
3. **Fitur leksikal lain** yang ikut memberatkan: `http` tanpa HTTPS (fitur 7), banyak tanda hubung (fitur 3), host panjang (fitur 13), kata pancingan `login/verify/bonus/hadiah` (fitur 16), dan nama bank/merek yang bukan domain resmi (fitur 17, `brand_mismatch`).
4. **Rule boost judol (jaminan terakhir):** jika host mengandung kata judol **dan** (TLD-nya mencurigakan **atau** skemanya `http`), probabilitas **minimal 0,78** — langsung masuk kategori **Berbahaya** (ambang 0,70), apa pun kata modelnya. Aturan ini hidup di tiga tempat sekaligus (training, JSON, Dart) supaya tidak ada yang lupa.
5. **RandomForest + trusted cap (baru v1.5.0):** model v3 adalah RF 30 pohon (F1 0,9886, mengalahkan LR 0,9619) ditambah aturan trusted-domain — host yang sama persis dengan daftar 4.975 domain mapan dibatasi probabilitasnya maks 0,10, supaya URL legit panjang ber-digit (produk Tokopedia, pencarian Google, artikel Kompas) tidak lagi ikut Berbahaya. Tanpa ini, perbaikan blocker 2026-12-09 tidak lengkap: mentah saja model hanya 8/10 legit.
6. **Pesan juga diperkuat:** dataset pesan v3 (2.662 pesan: v2 + 1.772 pesan pengguna + addon 47) — dan pesan judol `"menang slot gacor … deposit …"` kini terdeteksi **Scam**; OTP legit GoPay dan notifikasi paket JNE legit kini **Aman** (dulu sempat salah sebagai phishing sebelum addon).

Bukti angka (VM, `results/url_metrics_v3.json` + `results/verify_v3.log`): probe 15 URL judol semuanya **Berbahaya 0,960–1,000**, 5 phishing https-modern bersinyal **Berbahaya 0,814–0,915**, dan 10 URL legit semuanya **Aman** — total gate **30/30 PASS**. Verifikasi rumus JSON (Python = Dart): transliterasi Dart **40/40 URL + 12/12 pesan, selisih 0,000000** (`scripts/verify_dart_mirror_v3.py`). Probe independen: **17/17 URL + 16/16 pesan**.

### 5.3 Batasan jujur — baca sebelum percaya penuh (diperbarui v1.5.0)

- **Akurasi 0,99/0,96 bukan akurasi dunia nyata.** URL v3: akurasi test 0,990, F1 0,9886, CV F1 0,9879 ± 0,0010. Pesan v3: akurasi test 0,9625, F1 macro 0,9633, CV F1 0,9250 ± 0,0062. Angka-angka itu mengukur **pembedaan pola dataset gabungan** (data pengguna + kurasi/sintetis) — dataset URL pengguna didominasi malware IP dan https hampir memisahkan sempurna. Di URL/pesan asli, angkanya **pasti lebih rendah**. Angka CV lebih jujur daripada angka test.
- **Model lokal lebih ringan (dan lebih bodoh) daripada model server.** Model lokal hanya membaca huruf URL dan kata pesan. Ia tidak tahu umur domain, tidak bisa fetch halaman, tidak kenal daftar hitam (blocklist) apa pun. Model server v1 tetap lebih kuat untuk kasus sulit — karena itu aplikasi mencoba server dulu saat online (bila `API_BASE_URL` di-set).
- **Phishing di platform legit tetap sulit.** URL seperti `...vercel.app`, `...pages.dev`, `...gitbook.io` punya TLD/host yang bersih dan kata-kata yang tidak mencurigakan — model leksikal hampir tidak punya sinyal untuk menangkapnya. Hold-out (a) v3: hanya 26,8% bukan-Aman (gitbook.io 8,7%); `netflix-azerbaycan.vercel.app` tetap 0,084 Aman. Ini kelemahan yang sudah diketahui sejak v2 dan **tidak diperbaiki** oleh v1.5.0 — butuh cek blocklist/feed OpenPhish saat online (di luar v1.5.0).
- **Trusted-domain adalah penambal, bukan kecerdasan model.** 4 dari 10 probe legit lolos HANYA karena trusted cap (mentah masih Waspada 0,34–0,69). URL legit panjang di domain yang tidak masuk daftar 4.975 masih berisiko Waspada. Daftar ini perlu pemeliharaan dan tidak ada mekanisme update otomatis.
- **Pesan masih sebagian kurasi, bukan SMS asli.** 2.662 pesan v3 = 843 kurasi v2 + 1.772 email/SMS pengguna + 47 addon. Bahasa gaul, singkatan, typo sengaja, dan pola scam baru bisa salah dideteksi. Pesan aman yang mengandung kata `selamat`/`transfer`/`OTP` masih tipis (p_mencurigakan 0,33–0,59); scam vs spam masih tertukar di kasus batas (bansos, papa/bapak pulsa).
- **Butuh update berkala.** Kata kunci judol dan pola scam berubah mengikuti tren. Kalau 3 bulan tidak ada template baru, model lokal akan makin ketinggalan. Alurnya sudah disiapkan: tambah template di notebook (Sel 4/Sel 7) → Run All → timpa JSON (§4). Tidak ada update otomatis — seseorang harus melakukannya.
- **Yang belum terverifikasi:** `flutter analyze`/`run` (tidak ada Flutter SDK di VM), uji di HP asli (fallback 5 detik + badge offline + Share Intent), dan deploy cloud Render. APK juga belum di-build. Uji §4 langkah 3 adalah ujian yang harus dilakukan di laptop/HP. Yang SUDAH terverifikasi di VM: rumus Dart = Python (mirror 40/40 + 12/12, selisih 0,000000), gate verify 30/30 + 9/9, probe independen 17/17 + 16/16, notebook Colab v3 Run All penuh.
