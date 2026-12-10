# Phase 1 — URL Detection: Audit dan Rencana (STATUS: SELESAI 2026-12-08)

> **Addendum 2026-12-08 22:37 WIB:** Persetujuan 5 langkah diterima
> pengguna ("Ya, setuju lanjutkan 5 langkah itu"). Fase 1 kemudian
> diselesaikan: extractor v2 + model v1 disalin (SHA-256 cocok),
> backend baru `POST /predict/url` dibangun, tes live 5/5 PASS
> (lihat `results/api_test_url_v1.log` dan
> `results/url_test_comparison.csv`), layar Flutter diadaptasi, dan
> dokumentasi ditulis di `docs/url-detection.md` + `README.md`.
> Model v2 ablation TIDAK disalin/dipakai. Detail di bawah ini adalah
> catatan audit awal (sebelum persetujuan) dan tetap dibiarkan apa adanya.

Tanggal: 2026-12-08
Proyek baru: Intelligent Phishing & Scam Detection System
Fase ini: URL Detection saja. Message Detection / NLP sengaja belum dibangun.

## 1. Hasil audit proyek lama (dibaca saja, tidak dijalankan)

Proyek lama: `phishing-detection/`, selesai 2026-12-02.

Yang masih bisa dipakai ulang (menurut dokumen dan metrik yang dibaca):
- Dataset UCI Phishing Websites: 11.055 baris, 30 fitur, 4.898 phishing / 6.157 legitimate.
- Model terbaik: RandomForest — akurasi 0,9769, presisi 0,9804, recall 0,9673, F1 0,9738, ROC-AUC 0,9964 (test set 2.211 URL, split 80/20 stratified). Angka ini berasal dari file metrik proyek lama, bukan hasil baru.
- Backend FastAPI lama dengan endpoint health, model-info, dan predict untuk satu URL.
- Ekstraktor v2: memakai WHOIS/RDAP, DNS/DoH, verifikasi SSL, konten halaman, dan daftar Tranco top-100k. 13 dari 17 fitur yang dulu netral kini terisi.
- Aplikasi Flutter lama: layar input URL, layar hasil, riwayat lokal, edukasi, dan tentang model.

Yang perlu diperbaiki / diwaspadai (dari catatan proyek lama):
- 4 fitur tetap bernilai 0 di v2: Page_Rank, Google_Index, Links_pointing_to_page, Statistical_report. Tidak ada sumber gratis tanpa API key.
- Tes live v2 (2026-12-02): google.com dan wikipedia.org lolos ke Aman, contoh phishing sintetis lolos tipis ke Waspada, tetapi satu URL OpenPhish yang hidup gagal dideteksi (diberi label Aman). Ini harus dilaporkan apa adanya di fase baru.
- Phishing yang menumpang platform legitimate (contoh: pages.dev, gitbook.io) pernah lolos sebagai false negative, karena sinyal umur domain / SSL / DNS milik platform, bukan halaman phishingnya.
- Model ablation v2 (URL-only) TIDAK boleh menggantikan model v1. Hanya model v1 yang boleh dipakai di fase ini.
- Tidak ada Flutter SDK di VM, jadi APK tidak bisa dibangun di sini. Kode Flutter hanya bisa disiapkan dan diperiksa secara statis.

## 2. Struktur baru yang direncanakan

```
intelligent-phishing-scam-detection/
  backend/     — FastAPI, endpoint health, model-info, predict/url
  mobile/      — Flutter, layar URL Detection, hasil, riwayat lokal
  data/        — referensi dataset dan daftar Tranco
  models/      — hanya model v1 (bila disetujui)
  docs/        — dokumentasi URL Detection (file ini + docs/url-detection.md)
  results/     — log dan CSV tes live (bila tes sudah dijalankan)
  scripts/     — skrip tes live (bila tes sudah dijalankan)
```

Tempat untuk Message Detection / NLP disiapkan sebagai struktur kosong saja di fase ini, dan tidak dibangun.

## 3. Yang TIDAK dilakukan dalam tugas ini — dan kenapa

Selama pengerjaan, satu hasil tool eksekusi ditandai gagal dalam pemeriksaan risiko eksekusi. Sesuai pemberitahuan sistem tersebut:

- Saya TIDAK menyalin atau memindahkan file apa pun dari proyek lama ke proyek baru.
- Saya TIDAK memuat model pickle lama.
- Saya TIDAK menjalankan backend, tes live, atau skrip apa pun dari proyek lama.
- Saya TIDAK membuat file backend / Flutter dengan menyalin kode lama.
- Saya TIDAK mengklaim ada hasil tes live baru, angka baru, atau APK.

Alasannya: memproses file-file tersebut dapat menjalankan kode saat pemrosesan biasa, termasuk saat memuat model pickle dan saat menjalankan backend. Langkah itu hanya boleh dilanjutkan setelah pengguna menyetujui secara eksplisit, dengan menyebut langkahnya.

## 4. Persetujuan yang dibutuhkan sebelum lanjut

Pengguna perlu menyetujui, dalam kata-kata biasa, langkah-langkah berikut:

1. Menyalin dan mengadaptasi ekstraktor fitur URL v2 dari proyek lama ke proyek baru.
2. Menyalin model v1 saja (bukan model v2 ablation) dari proyek lama ke proyek baru.
3. Memuat file model pickle tersebut dengan pola lama yang memakai variabel lingkungan persetujuan.
4. Menjalankan backend FastAPI baru dan tes live terhadap google.com, wikipedia.org, dua contoh phishing sintetis, dan satu URL OpenPhish hidup bila masih bisa diakses.
5. Menyalin dan mengadaptasi kode Flutter lama (layar URL, hasil, riwayat) ke endpoint baru.

Setelah persetujuan itu ada, pekerjaan yang tertunda adalah: membangun backend dengan endpoint predict/url, menjalankan tes live dan menyimpan log serta CSV perbandingannya, membangun layar Flutter URL Detection, lalu menulis docs/url-detection.md dan README proyek baru dengan metrik asli dan limitasi yang jujur.

## 5. Langkah selanjutnya untuk Message Detection (Fase 2, belum dimulai)

- Menentukan bahasa pesan yang dideteksi (Indonesia atau Inggris) karena dataset dan preprocessing-nya berbeda.
- Menyiapkan dataset pesan dan melatih model NLP terpisah.
- Menambah endpoint pesan di backend dan layar Message Detection di Flutter, termasuk dukungan share intent dari WhatsApp / Telegram / SMS.
- Tidak ada pekerjaan NLP yang dilakukan di fase ini.
