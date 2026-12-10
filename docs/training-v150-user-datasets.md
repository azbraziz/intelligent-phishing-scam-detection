# Training v1.5.0 — Dataset Pengguna: Statistik, Pemetaan Label, Bias & Metrik

Dokumen ini menjelaskan dua dataset yang diunggah pengguna pada
2026-12-09 02:50 WIB dan dipakai untuk melatih model v3
(`scripts/train_v150.py`). File asli pengguna **tidak diubah** — yang
dipakai adalah salinan di `data/user/`. Detail lengkap ada di
`results/v150_training_notes.md`; dokumen ini adalah versi ringkas
yang fokus pada datasetnya.

## 1. Dataset URL — `data/user/url_features_extracted1_1_10xz.csv`

- sha256: `8685e7901c3b4e73eb43c106cb166cc932dd14f76960a032c713c2c32f09dbcd`
- **101.219 baris mentah → 101.218 bersih.** 1 baris dibuang:
  `https://www.chocolatleroux.com` dengan `ClassLabel` NaN (URL-nya
  ada tapi label kosong — dibuang, bukan ditebak).
- **Label:** `ClassLabel` **0 = phishing (63.678)**, **1 = legitimate
  (37.540)**. Perhatian: kebalikan dari konvensi umum 1=positif —
  di dataset ini 0 yang phishing. Verifikasi manual: stackoverflow /
  facebook legit = 1; metamask palsu di godaddysites, clone vercel,
  phishing pages.dev, trojan `.exe` di github, formkey Google Docs = 0.
- **Duplikat:** 346 baris duplikat URL; **0** duplikat dengan label
  berbeda. Setelah dedup: 100.872 baris.
- Kolom: `URL` + 17 kolom fitur precomputed (`has_ip_address`,
  `https_flag`, `number_of_digits`, `dot_count`, `subdomain_count`,
  `tld_length`, `url_length`, …). **Fitur latih TIDAK memakai kolom
  precomputed** — semuanya dihitung ulang dari string URL dengan
  `url_lexical_features.lexical_features` (26 fitur, sumber kebenaran
  yang sama dengan Dart). Kolom CSV hanya dicek kecocokannya
  (n=20.000 acak): `https_flag` 0 mismatch, `number_of_digits` 0,
  `url_length` 0, `has_ip_address` 10 (0,05%), `dot_count` 8.864,
  `subdomain_count` 256, `tld_length` 8.330 — tiga terakhir memakai
  definisi berbeda (mis. dataset menghitung titik di seluruh URL
  termasuk path; leksikal hanya di host), bukan error, dan tidak
  berpengaruh karena tidak dipakai training.

### Bias / leakage (wajib dibaca sebelum memakai angka akurasi)

| Sinyal | Phishing (n=63.678) | Legit (n=37.540) |
|---|---|---|
| Berbasis IP (`has_ip_address`=1) | 49.079 (77,1%) | 0 |
| HTTPS (`https_flag`=1) | 3.523 (5,5%) | 37.535 (99,99%) |
| `number_of_digits` (rata-rata) | 13,48 | 0,08 |
| `percentage_numeric_chars` (rata-rata) | 38,2% | 0,25% |
| URL legit panjang > 45 karakter | — | hanya 408 dari 37.540 |
| URL legit mengandung digit | — | hanya 1.198 (≥4 digit: 221) |

Artinya: model yang hanya belajar dari dataset ini akan mengira
"https + tanpa angka = aman" dan gagal di phishing modern https di
vercel/pages.dev/godaddysites. Karena itu training v3 memakai tiga
penangkal: IP phishing di-cap, phishing https modern di-hold-out,
dan augmentasi legit panjang + aturan trusted-domain (lihat §3).

**Judol ambigu di dataset ini:** `jantanslot88kilat.com` label 0
(phishing), tapi `slotonlinegacor.net` label 1 (legit). Kata `slot`
muncul 11× (1 phishing, 10 legit); `gacor` 2× (1/1);
`togel`/`judol`/`maxwin` 0×. Karena itu rule boost judol v1.4.0
**dipertahankan**: judol tetap Berbahaya via kata kunci + TLD,
terlepas dari prediksi model.

## 2. Dataset pesan — `data/user/dataset_phishing_sms_indo_0_l49x.csv`

- sha256: `b94131b9bc67b4b158010b300a8a97a3c30568056a66a2cbc423b16e95c9eea5`
- **1.772 baris unik**, tanpa duplikat/kosong.
- **Label:** **0 = normal (703)**, **1 = phishing/scam (1.069)**.
- **Sumber:** `kaggle_email_indo` 1.234 (473 normal, 761 phishing —
  email), `yudiwbs_gist` 538 (230 normal/promo, 308 phishing — SMS
  Telkomsel).
- `sub_kategori` label 1 (terbesar): `lainnya` 199,
  `berhadiah|phishing_url|minta_data` 124, `minta_data` 110,
  `phishing_url` 103, `phishing_url|minta_data` 65, `urgensi` 65,
  `berhadiah` 59, `pinjaman` 18, `sosial_eng` 23, dst.
- Kata kunci: `hadiah` 139 (137 label 1), `pinjam` 46 (44 label 1),
  `togel` 7 (7 label 1), `slot` 1 (label 0!), `gacor` 0, `judol` 0,
  `otp` 0 (teks "OTP" tidak muncul harfiah — yang ada variasi `kode`
  40×, `verifikasi` 15×).

### Pemetaan ke 4 kelas aplikasi

| Dataset pengguna | → kelas aplikasi | Jumlah |
|---|---|---|
| label 0 + `kaggle_email_indo` (email normal) | **aman** | 473 |
| label 0 + `yudiwbs_gist` (promo Telkomsel) | **spam** (definisi aplikasi: promo = spam) | 230 |
| label 1 + `sub_kategori` mengandung `phishing_url` / `minta_data` | **phishing** | 666 |
| label 1 + lainnya (`berhadiah`/`pinjaman`/`urgensi`/`sosial_eng`/`lainnya`) | **scam** | 403 |

**Konflik label: 0.** Teks yang sama tidak pernah muncul di v2 dan
dataset pengguna dengan label berbeda (dicek pada teks ternormalisasi
maupun `clean_text`). Di dalam gabungan juga 0 teks dengan >1 label.

**Deviasi yang didokumentasikan:** TF-IDF dilatih di atas
`clean_text(teks)` — **BUKAN** `teks_processed` dari CSV pengguna.
`teks_processed` adalah output stemming Sastrawi yang tidak bisa
direproduksi Dart (Jaccard token vs `clean_text` hanya 0,43, n=300;
357 token stemmed tidak pernah dihasilkan `clean_text`; token URL
`[url]` vs `tautan` di Dart; `selamat` dipertahankan di
`teks_processed` tapi dibuang `clean_text` sebagai stopword). Melatih
di `teks_processed` akan membuat sebagian besar vocabulary JSON mati
di aplikasi. 12 fitur buatan tetap dari teks asli, sama seperti v2.

## 3. Cara downsampling + augmentasi

### URL — dari 101.218 baris pengguna menjadi 69.415 baris latih

| Langkah | Baris |
|---|---|
| Dataset pengguna bersih (setelah dedup) | 100.872 |
| Minus hold-out (a) phishing https modern, 123 baris (vercel.app 7, pages.dev 3, godaddysites.com 46, github.io 14, netlify.app 2, wixsite.com 5, gitbook.io 46) — **tidak masuk training sama sekali** | −123 |
| Minus downsampling IP phishing: 49.079 → cap **15.000** (sampel acak seed 42) | −34.079 |
| Pool pengguna akhir | 66.833 (phishing 29.453, legit 37.380) |
| + Sintetis-kurasi v1.4.0 (legit 420 + phishing 590 + judol 300) | +1.310 |
| + Augmentasi v1.5.0: legit panjang ber-digit, 14 pola | +1.500 |
| + Augmentasi v1.5.0: phishing pendek https merek+keyword | +120 |
| + 12 URL legit ber-digit (produk/pencarian/dokumen) | +12 |
| **Total setelah dedup string URL** | **69.415 (phishing 30.428, legit 38.987)** |

Split: 80/20 stratified, seed 42 → train 55.532 / test 13.883.

**Kenapa cap IP 15.000?** 49.079 phishing berbasis IP hampir semuanya
URL malware Mozi yang strukturnya nyaris identik
(`http://IP:port/Mozi.m` atau `/bin.sh`). Tanpa cap, model
menghabiskan kapasitasnya untuk shortcut "IP + port + digit" dan tidak
belajar sinyal leksikal untuk phishing modern.

**Kenapa augmentasi 1.500 (bukan 12)?** Blocker 2026-12-09 03:00 WIB:
model v3 pertama (LR) memberi Google search 0,8618, Tokopedia produk
0,9593, Shopee search 0,986 — semuanya Berbahaya padahal legit.
Penyebab: koefisien `url_len_div100` LR +18,58 — model belajar "URL
panjang + ada angka = phishing" karena legit latih hampir semua
homepage pendek. Sweep membuktikan regularisasi saja tidak cukup
(C=0,05 → legit mentah 7/10); augmentasi 1.500 menaikkan legit mentah
5/10 → 8–9/10. Sisa yang gagal mentah ditangani aturan trusted-domain
(Sel 5 notebook): host sama persis dengan daftar 4.975 domain
(Tranco top-5.000 minus 76 platform konten-pengguna / pemendek URL /
TLD mencurigakan + 58 domain kurasi Indonesia) → probabilitas maks
0,10. Subdomain tidak ikut tepercaya.

### Pesan — dari 1.772 baris pengguna menjadi 2.662 pesan latih

| Sumber | Baris |
|---|---|
| v2 `messages_id_v2.csv` (aman 205, spam 129, scam 375, phishing 134) | 843 |
| Dataset pengguna (terpetakan, lihat §2) | 1.772 |
| Addon v3.1 `messages_id_v3_addon.csv` (OTP legit 15, paket legit 12, papa/bapak pulsa scam 8, transfer legit 6, bansos scam 6) | 47 |
| **Total** | **2.662 (aman 711, spam 359, scam 792, phishing 800)** |

Split 80/20 stratified, seed 42 → train 2.129 / test 533. Addon dibuat
SETELAH probe independen menemukan 3 kegagalan (OTP legit GoPay →
phishing, notifikasi paket JNE legit → phishing, "papa minta pulsa" →
spam); semua baris addon adalah VARIAN (kode/nomor/nama/angka
berbeda), bukan pesan probe itu sendiri.

## 4. Metrik v3 vs v2 / v1.4.0

### URL

| Sistem | Dataset latih | Model terbaik | Akurasi / F1 | Catatan |
|---|---|---|---|---|
| URL v2 (v1.4.0) | 1.310 sintetis-kurasi | LR | F1 1,0 | Hanya mengukur pola kurasi sendiri; probe-nya meniru template latih. |
| **URL v3** | 69.415 (101.218 pengguna + sintetis + augmentasi) | **RandomForest 30 pohon, depth 8** | **akurasi 0,990, F1 0,9886, CV 0,9879 ± 0,0010** | Data nyata + hold-out; F1 lebih rendah dari 1,0 karena data jauh lebih sulit. |

Pembanding LR di v3: akurasi 0,9669, F1 0,9619, CV 0,9602 ± 0,0022.
RF dipilih karena selisih F1 tidak kecil dan recall phishing https
non-IP jauh lebih baik (RF 0,9503 vs LR 0,6972; n=644). Recall
phishing IP: RF 0,9950 vs LR 0,9833 (n=5.442). Confusion RF (test):
[[7717, 80], [59, 6027]] — 59 phishing lolos, 80 legit salah.
Round-trip JSON-vs-sklearn: selisih maks 0,000013 (n=2.000).

### Pesan

| Sistem | Dataset latih | Model terbaik | Akurasi / F1 macro | Catatan |
|---|---|---|---|---|
| Pesan v2 (Fase 2) | 843 kurasi-sintetis | LR | akurasi 0,9655, F1 macro 0,9644 | Hanya pola kurasi. |
| **Pesan v3** | **2.662 (843 v2 + 1.772 pengguna + 47 addon)** | **LinearSVC terkalibrasi (C=0,5)** | **akurasi 0,9625, F1 macro 0,9633, CV 0,9250 ± 0,0062** | Data nyata (email+SMS) + kurasi; F1 mirip v2 tapi pada data jauh lebih sulit. |

Per-class F1 v3 (aman/spam/scam/phishing): 0,9751 / 0,9655 / 0,9560 /
0,9565. Pembanding: LR F1 macro 0,9385, MultinomialNB 0,9233.
Confusion SVC (test, baris=aktual aman/spam/scam/phishing):
[[137,0,3,2],[0,70,0,2],[2,1,152,4],[0,2,4,154]] — 21 kesalahan dari
533. Bobot yang diekspor berasal dari estimator dasar SVC (softmax
atas skor linear adalah aproksimasi probabilitas kalibrasi — sama
seperti v2).

## 5. Hasil probe judol / legit — sebelum vs sesudah perbaikan

### URL (verify gate `scripts/verify_offline_json.py` — 30/30 LOLOS)

| Probe | Sebelum (v3 LR awal) | Sesudah mentah (RF) | Sesudah final |
|---|---|---|---|
| 15 judol | 15/15 Berbahaya | 15/15 Berbahaya (0,960–1,000) | 15/15 Berbahaya |
| Google search `q=jadwal+kereta+2026` | **0,8618 Berbahaya** | 0,3623 Aman | **0,100 Aman** (trusted) |
| Tokopedia produk `sepatu-nike-air-max-12345678` | **0,9593 Berbahaya** | 0,4826 Waspada | **0,100 Aman** (trusted) |
| Shopee search `keyword=sepatu&price=100000` | **0,986 Berbahaya** | 0,3378 Aman | **0,100 Aman** (trusted) |
| Tokopedia produk `12345-sepatu` | 0,682 Waspada | 0,505 Waspada | **0,100 Aman** (trusted) |
| Kompas artikel 75 karakter | — | 0,5007 Waspada | **0,100 Aman** (trusted) |
| 10 legit (final) | 8/10 | 8/10 mentah | **10/10 Aman** |

Probe independen URL (`scripts/probe_url_v3_independent.py`):
**17/17 PASS** (di luar 2 kasus sulit yang diketahui; twomensnap.com
membaik 0,145 (v2) → 0,605 Waspada; `netflix-azerbaycan.vercel.app`
tetap 0,084 Aman — blind spot, lihat §6).

### Pesan (verify gate 9/9; probe independen 16/16)

| Pesan baru | Sebelum addon | Sesudah addon |
|---|---|---|
| OTP legit GoPay ("Kode verifikasi GoPay Anda adalah 739201...") | phishing 0,434 (FAIL) | **aman 0,672**, p_mencurigakan 0,328 |
| Notifikasi paket JNE legit (resi 1234567890123) | phishing 0,294 (FAIL) | **aman 0,614**, p_mencurigakan 0,386 |
| "Nak ini papa, HP papa hilang, kirim pulsa 200 ribu..." | spam 0,307 (FAIL) | **scam 0,401** |
| Bansos "klik link ... mencairkan dana sebelum kuota habis" | scam 0,294 PASS tipis → spam 0,298 FAIL | **scam (PASS)** setelah 6 baris bansos |

Skor tipis tersisa: "Selamat menempuh hidup baru" aman 0,447
(p_mencurigakan 0,553); "Barusan aku transfer 250 ribu..." aman 0,408
(p_mencurigakan 0,592).

## 6. Batasan jujur (baca sebelum sidang / sebelum klaim apa pun)

1. **Akurasi di data kurasi/sintetis + dataset pengguna BUKAN akurasi
   di dunia nyata.** Dataset URL pengguna didominasi malware IP (77%
   phishing) dan https hampir memisahkan sempurna; dataset pesan
   gabungan sebagian kurasi/sintetis. Angka 0,99 (URL) / 0,96 (pesan)
   mengukur pembedaan pola data ini, bukan kinerja pada SMS/URL acak.
2. **Model URL masih buta terhadap phishing https baru tanpa kata
   kunci.** Hold-out (a): hanya 26,8% yang terdeteksi bukan-Aman (3,3%
   Berbahaya); gitbook.io 8,7%, godaddysites.com 21,7%.
   `netflix-azerbaycan.vercel.app` 0,084 Aman. Phishing yang menumpang
   domain platform gratis tanpa kata pancingan/merek di URL-nya tidak
   bisa dideteksi model leksikal — butuh cek blocklist/feed OpenPhish
   saat online (di luar v1.5.0).
3. **Aturan trusted-domain adalah penambal, bukan kecerdasan model.**
   4 dari 10 probe legit lolos HANYA karena trusted cap (mentah masih
   Waspada 0,34–0,69). URL legit panjang di domain yang TIDAK masuk
   daftar 4.975 masih berisiko Waspada/Berbahaya. Daftar ini juga perlu
   pemeliharaan (domain bisa berpindah tangan / disusupi; tidak ada
   mekanisme update otomatis di v1.5.0).
4. **Bias https/digit dari dataset pengguna tetap ada.** Recall
   phishing https non-IP di test RF 0,9503 (bagus), tapi LR hanya
   0,6972 — dan hold-out (a) menunjukkan angka test itu menyanjung
   karena test masih berisi pola yang sama dengan latih.
5. **Judol di luar kata kunci/TLD tidak tertangkap model.**
   `slotonlinegacor.net` berlabel legit di dataset pengguna; tanpa
   rule boost judol, link judol di domain `.com`/`.net` tanpa kata
   kunci yang dikenal bisa lolos. Rule boost adalah jaring pengaman,
   bukan pemahaman.
6. **Pesan: scam vs spam masih tertukar di kasus batas** (bansos,
   mama/papa pulsa — skor antar kelas berselisih <0,05). Keduanya tetap
   "mencurigakan", tapi label sub-kelasnya bisa salah. Pesan aman berisi
   "selamat/transfer/OTP" masih tipis (p_mencurigakan 0,33–0,59).
7. **Belum terverifikasi di VM:** `flutter analyze`/`run` (tidak ada
   Flutter SDK di VM), uji di HP asli, uji cloud Render. Yang
   terverifikasi di VM: rumus Dart = Python (mirror 40/40 URL + 12/12
   pesan, selisih 0,000000), gate verify 30/30 + 9/9, probe independen
   17/17 + 16/16, notebook Colab v3 Run All.
