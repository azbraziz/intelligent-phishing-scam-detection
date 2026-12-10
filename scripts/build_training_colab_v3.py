"""Membangun docs/training-colab.ipynb (v3) + salinan identik di root.

Notebook v3 mereproduksi training v1.5.0 (scripts/train_v150.py) di
Google Colab: upload 2 CSV user -> fitur leksikal 26 -> downsample IP
-> hold-out -> augmentasi -> trusted-domain -> RF vs LR -> pesan
LinearSVC -> ekspor 2 JSON v3.

Agar tidak ada drift transkripsi, potongan kode berikut disalin VERBATIM
dari repo (bukan ditulis ulang):
  - fungsi fitur leksikal: url_lexical/url_lexical_features.py
  - clean_text + fitur buatan pesan: message_detection/text_features.py
  - generator sintetis + augmentasi: scripts/train_v150.py
  - konstanta trusted-domain: scripts/train_v150.py

Jalankan dari root proyek:
  python3 scripts/build_training_colab_v3.py
Output: docs/training-colab.ipynb dan training-colab.ipynb (identik).
"""
import json
import shutil
from pathlib import Path

import nbformat as nbf

P = Path(__file__).resolve().parent.parent


def _slice(path: Path, start_marker: str, end_marker: str | None) -> str:
    text = path.read_text(encoding="utf-8")
    i = text.index(start_marker)
    j = text.index(end_marker, i) if end_marker else len(text)
    return text[i:j].rstrip() + "\n"


LEXICAL_SRC = _slice(
    P / "url_lexical" / "url_lexical_features.py", "FEATURE_NAMES = [", None)
TEXT_SRC = _slice(
    P / "message_detection" / "text_features.py",
    "INDONESIAN_STOPWORDS = frozenset", None)
GEN_SRC = _slice(
    P / "scripts" / "train_v150.py",
    "# --- dataset leksikal v1.4.0", "synth = pd.DataFrame")
TRUSTED_CONST_SRC = _slice(
    P / "scripts" / "train_v150.py",
    "TRUSTED_EXCLUDE_PLATFORMS = {", "_tranco = [l.strip()")
# Slice di atas mengandung baris `from url_lexical_features import SHORTENERS`
# — di Colab modul itu tidak ada; SHORTENERS sudah didefinisikan di Sel 2.
TRUSTED_CONST_SRC = "\n".join(
    ln for ln in TRUSTED_CONST_SRC.splitlines()
    if not ln.strip().startswith("from url_lexical_features import")) + "\n"

JUDOL_PROBE = [
    "https://slot-gacor-gampang-menang.xyz/daftar",
    "https://togel-online-terpercaya.top/pasang",
    "https://maxwin-slot-88.live/login",
    "http://judol-deposit-dana.click/main",
    "https://rtp-gacor-hari-ini.site/",
    "https://situs-togel-4d-resmi.xyz/",
    "https://slot-pragmatic-gacor99.top/deposit",
    "http://togel-sydney-pools.club/",
    "https://gacor-slot-malam-ini.online/",
    "https://casino-jackpot-terbesar.win/",
    "https://gacor77-slot-maxwin.top/main",
    "https://togel-sgp-resmi-hari-ini.xyz/pasang",
    "http://slot-depo-10k-murah.live/daftar",
    "https://situs-judol-gacor-88.club/login",
    "https://maxwin-pragmatic-play99.online/",
]
MODERN_PROBE = [
    "https://login-bca-secure-verify.vercel.app/login",
    "https://bca-verifikasi-aman.pages.dev/verify",
    "https://dana-aman-login.netlify.app/verify",
    "https://shopee-promo-hadiah.gitbook.io/claim",
    "https://google-secure-login.godaddysites.com/signin",
]
LEGIT_PROBE = [
    "https://www.google.com/search?q=jadwal+kereta+2026",
    "https://www.tokopedia.com/sepatu-nike-air-max-12345678",
    "https://www.shopee.co.id/search?keyword=sepatu&price=100000",
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://en.wikipedia.org/wiki/Indonesia",
    "https://www.kompas.com/tren/read/2026/12/09/083000065/judul-berita-hari-ini",
    "https://github.com/python/cpython/issues/123456",
    "https://www.google.com",
    "https://www.bca.co.id",
    "https://www.gojek.com",
]
MSG_PROBES = [
    ("SLOT GACOR HARI INI! Menang maxwin Rp25.000.000, daftar di slot-gacor-maxwin.xyz, deposit Rp50.000 sekarang", "scam"),
    ("Pinjaman online tanpa jaminan cair 10 menit, hubungi WA 081234567890 sekarang, limit Rp8.000.000", "scam"),
    ("Akun BCA Anda akan diblokir, verifikasi di bca-verifikasi-aman.xyz dan masukkan kode OTP Anda", "phishing"),
    ("Paket Anda tertahan di bea cukai, bayar Rp350.000 ke rekening 1234567890 agar dikirim", "scam"),
    ("SELAMAT! Anda memenangkan hadiah undian Rp10.000.000, klaim sekarang di link berikut sebelum hangus", "scam"),
    ("Selamat ulang tahun Budi, semoga panjang umur dan sehat selalu", "aman"),
    ("Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya", "aman"),
    ("PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera sampai Minggu", "spam"),
    ("Kode OTP BNI Anda 482913, jangan berikan kode ini ke siapa pun termasuk petugas bank", "aman"),
]


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


cells = []

cells.append(md("""
# Pelatihan Model Offline v1.5.0 — Intelligent Phishing & Scam Detection System

Notebook ini melatih **dua model offline v3** dari **dataset pengguna**
(2 file CSV) + data kurasi v1.4.0, lalu mengekspornya sebagai JSON yang
dipakai aplikasi Flutter tanpa backend:

| Model | File hasil | Algoritma |
|---|---|---|
| URL | `url_model_v3.json` | RandomForest 30 pohon + trusted-domain + rule boost judol |
| Pesan | `message_model_v3.json` | LinearSVC terkalibrasi, TF-IDF Bahasa Indonesia + 12 fitur buatan |

**Yang harus disiapkan sebelum Run All:** 2 file CSV pengguna (lihat
Sel 1). File opsional: `messages_id_v2.csv`, `messages_id_v3_addon.csv`,
`tranco_top100k.txt` (bila tidak ada, notebook memakai fallback dan
menulis perbedaannya dengan jelas).

**Angka yang direproduksi** (boleh beda kecil karena seed/sampling):
URL RF akurasi 0,990 / F1 0,9886 / CV 0,9879; pesan LinearSVC akurasi
0,9625 / F1 macro 0,9633 / CV 0,9250; probe judol 15/15, legit 10/10,
pesan 9/9. Detail lengkap: `results/v150_training_notes.md`.
"""))

cells.append(md("""
## Sel 0 — Cek Python & instal library

Sel ini memastikan `scikit-learn`, `pandas`, dan `numpy` tersedia. Di
Google Colab, baris instalasi di bawah menginstal library yang
dibutuhkan; di laptop/VM yang sudah punya venv proyek, sel ini hanya
mengecek versi.
"""))

cells.append(code("""
import sys
print("Python:", sys.version)
try:
    import sklearn, pandas, numpy
    print("scikit-learn:", sklearn.__version__, "| pandas:", pandas.__version__, "| numpy:", numpy.__version__)
except ImportError:
    print("Library belum ada — menginstal...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "scikit-learn", "pandas", "numpy"])
    import sklearn, pandas, numpy
    print("Terinstal:", sklearn.__version__, pandas.__version__, numpy.__version__)
"""))

cells.append(md("""
## Sel 1 — Upload 2 CSV pengguna

**Di Google Colab:** jalankan sel ini, lalu pilih file-file berikut di
jendela upload:

| File (wajib) | Isi |
|---|---|
| `url_features_extracted1_1_10xz.csv` | 101.219 baris URL, kolom `URL` + `ClassLabel` (0=phishing, 1=legit) |
| `dataset_phishing_sms_indo_0_l49x.csv` | 1.772 pesan, kolom `teks`, `label` (0=normal, 1=phishing/scam), `sumber`, `sub_kategori` |

| File (opsional, bila ada) | Fungsi |
|---|---|
| `messages_id_v2.csv` | 843 pesan kurasi v2 (wajib bila tidak menjalankan dari repo proyek) |
| `messages_id_v3_addon.csv` | 47 baris perbaikan probe independen (OTP/paket legit, papa pulsa, bansos) |
| `tranco_top100k.txt` | Daftar domain Tranco untuk aturan trusted-domain (tanpanya dipakai fallback) |

**Di repo proyek (VM/laptop):** sel ini tidak perlu upload — file sudah
ada di `data/user/` dan `message_detection/data/`, sel hanya memeriksa
keberadaannya. File asli pengguna **tidak diubah**; yang dibaca adalah
salinan di `data/user/`.
"""))

cells.append(code("""
import os
from pathlib import Path

DATA_DIR = Path("data/user")
V2_MSG = Path("message_detection/data/messages_id_v2.csv")
ADDON_MSG = Path("message_detection/data/messages_id_v3_addon.csv")
TRANCO_PATH = Path("data/tranco_top100k.txt")
URL_CSV = DATA_DIR / "url_features_extracted1_1_10xz.csv"
MSG_CSV = DATA_DIR / "dataset_phishing_sms_indo_0_l49x.csv"

def _upload_colab():
    \"\"\"Di Google Colab: minta upload file. Di luar Colab: lewati.\"\"\"
    try:
        from google.colab import files
    except ImportError:
        print("Bukan Colab — memakai file lokal bila sudah ada.")
        return {}
    print("Upload di Colab: pilih 2 CSV pengguna (boleh juga messages_id_v2.csv, messages_id_v3_addon.csv, tranco_top100k.txt).")
    return files.upload()

uploaded = _upload_colab()
for name, content in uploaded.items():
    if name in ("url_features_extracted1_1_10xz.csv", "dataset_phishing_sms_indo_0_l49x.csv"):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / name).write_bytes(content)
    elif name == "messages_id_v2.csv":
        V2_MSG.parent.mkdir(parents=True, exist_ok=True)
        V2_MSG.write_bytes(content)
    elif name == "messages_id_v3_addon.csv":
        ADDON_MSG.parent.mkdir(parents=True, exist_ok=True)
        ADDON_MSG.write_bytes(content)
    elif name == "tranco_top100k.txt":
        TRANCO_PATH.parent.mkdir(parents=True, exist_ok=True)
        TRANCO_PATH.write_bytes(content)
    else:
        print("File upload tidak dikenal, diabaikan:", name)

for p in (URL_CSV, MSG_CSV):
    assert p.exists(), f"File tidak ditemukan: {p} — upload dulu di Colab (Sel 1) atau letakkan di {p}."
    print(p, "->", p.stat().st_size, "byte")
print("V2 pesan:", "ADA" if V2_MSG.exists() else "TIDAK ADA (upload messages_id_v2.csv bila di Colab)")
print("Addon v3.1:", "ADA" if ADDON_MSG.exists() else "TIDAK ADA (opsional — tanpanya metrik pesan sedikit berbeda)")
print("Tranco:", "ADA" if TRANCO_PATH.exists() else "TIDAK ADA (opsional — fallback daftar kurasi, lihat Sel 5)")
OUT_DIR = Path("mobile/assets/models") if Path("mobile/assets/models").exists() else Path(".")
RESULTS_DIR = Path("results") if Path("results").exists() else Path(".")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
print("JSON v3 akan ditulis ke:", OUT_DIR)
"""))

cells.append(md("""
## Sel 2 — Fungsi fitur leksikal URL (26 fitur, dari string URL saja)

**Kenapa leksikal saja?** Model server v1 butuh fetch halaman + WHOIS +
DNS — itu tidak bisa jalan offline di HP. Model leksikal hanya membaca
huruf-huruf URL-nya, jadi bisa jalan 100% di HP tanpa internet dan tanpa
backend. Kode di bawah **disalin verbatim** dari
`url_lexical/url_lexical_features.py` — sumber kebenaran yang sama
persis dengan Dart (`mobile/lib/services/local_ml_service.dart`).
Urutan 26 fitur PENTING dan tidak boleh diubah tanpa melatih ulang.
"""))

cells.append(code("import re\nfrom urllib.parse import urlparse\n\n" + LEXICAL_SRC + """
print("Fitur leksikal:", len(FEATURE_NAMES))
print(lexical_features("https://www.google.com/search?q=jadwal+kereta+2026"))
print(lexical_features("https://slot-gacor-gampang-menang.xyz/daftar"))
"""))

cells.append(md("""
## Sel 3 — Bersihkan dataset URL pengguna, pemetaan label, downsampling

Langkah di sel ini (sama persis dengan `scripts/train_v150.py`):

1. **Bersihkan:** buang 1 baris dengan `ClassLabel` kosong
   (`https://www.chocolatleroux.com` — URL-nya ada tapi label kosong,
   dibuang, bukan ditebak). Dedup URL (346 duplikat, 0 dengan label
   berbeda).
2. **Pemetaan label:** `ClassLabel` **0 = phishing (63.678)**,
   **1 = legitimate (37.540)**. (Perhatian: kebalikan dari konvensi
   umum 1=positif/phishing — di dataset ini 0 yang phishing.)
3. **Verifikasi kolom precomputed** (n=20.000 acak): `https_flag`,
   `number_of_digits`, `url_length` cocok sempurna; `dot_count`,
   `subdomain_count`, `tld_length` memakai definisi berbeda — kolom
   itu **tidak dipakai** training, fitur dihitung ulang dari string
   URL (Sel 2).
4. **Hold-out (a):** semua phishing https non-IP di 7 platform hosting
   gratis (vercel.app, pages.dev, godaddysites.com, github.io,
   netlify.app, wixsite.com, gitbook.io — 123 baris) dikeluarkan dari
   training sebagai pengukur jujur blind spot.
5. **Downsampling IP phishing maks 15.000** (dari 49.079): URL malware
   berbasis IP (77% phishing) strukturnya nyaris identik
   (`http://IP:port/Mozi.m`); tanpa cap, model hanya belajar shortcut
   "IP + port + digit".
"""))

cells.append(code("""
import random
import numpy as np
import pandas as pd

rng = random.Random(42)
IP_CAP = 15000

u = pd.read_csv(URL_CSV)
print("URL pengguna mentah:", len(u), "baris")
u = u.dropna(subset=["ClassLabel"]).copy()
u["ClassLabel"] = u["ClassLabel"].astype(int)
print(f"Bersih: {len(u)} baris (label 0=phishing: {int((u['ClassLabel']==0).sum())}, 1=legit: {int((u['ClassLabel']==1).sum())})")
print("Duplikat URL:", int(u["URL"].duplicated().sum()), "baris; duplikat dgn label BERBEDA:",
      int((u[u.duplicated(subset=['URL'], keep=False)].groupby("URL")["ClassLabel"].nunique() > 1).sum()))
u = u.drop_duplicates(subset=["URL"], keep="first").copy()
print("Setelah dedup URL:", len(u), "baris")

# --- verifikasi kolom precomputed vs hitung ulang dari string URL (n=20.000) ---
def _host(url):
    try:
        return (urlparse(url if url.startswith("http") else "https://" + url).hostname or "").lower()
    except Exception:
        return ""
u["_host"] = u["URL"].astype(str).apply(_host)
IP_RE2 = re.compile(r"^\\d{1,3}(\\.\\d{1,3}){3}$")
sample = u.sample(n=min(20000, len(u)), random_state=42)
mism = {
    "has_ip": int((sample["_host"].apply(lambda h: 1 if IP_RE2.match(h) else 0) != sample["has_ip_address"]).sum()),
    "https": int((sample["URL"].astype(str).str.startswith("https://").astype(int) != sample["https_flag"]).sum()),
    "digits": int((sample["URL"].astype(str).apply(lambda s: sum(c.isdigit() for c in s)) != sample["number_of_digits"]).sum()),
    "dots": int((sample["_host"].str.count(r"\\.") != sample["dot_count"]).sum()),
    "subdomains": int((sample["_host"].str.count(r"\\.").apply(lambda d: max(d - 1, 0)) != sample["subdomain_count"]).sum()),
    "tld_len": int((sample["_host"].apply(lambda h: len(h.rsplit(".", 1)[-1]) if "." in h else 0) != sample["tld_length"]).sum()),
    "url_len": int((sample["URL"].astype(str).str.len() != sample["url_length"]).sum()),
}
print("Mismatch kolom precomputed vs hitung ulang (n=20.000):", mism)

# --- hold-out (a): phishing https modern di platform gratis ---
# PENTING: definisi ini persis train_v150.py — memakai kolom PRECOMPUTED
# (https_flag / has_ip_address) dan pencocokan SUBSTRING platform
# (bukan exact/suffix), supaya jumlah hold-out sama persis (123 baris).
HOLDOUT_HOSTS = ["vercel.app", "pages.dev", "godaddysites.com", "github.io", "netlify.app", "wixsite.com", "gitbook.io"]
_is_https = (u["https_flag"] == 1)
_is_ip = (u["has_ip_address"] == 1)
_is_platform = u["_host"].apply(lambda h: any(p in h for p in HOLDOUT_HOSTS))
hold_a = u[(u["ClassLabel"] == 0) & _is_https & (~_is_ip) & _is_platform].copy()
print("Hold-out (a) phishing https modern:", len(hold_a), "baris — dikeluarkan dari training.")
pool = u.drop(index=hold_a.index).copy()

# --- downsampling IP phishing maks 15.000 (kolom precomputed has_ip_address) ---
ip_phish = pool[(pool["ClassLabel"] == 0) & (pool["has_ip_address"] == 1)]
print(f"IP phishing di pool: {len(ip_phish)} (dari 49.079 di dataset penuh)")
if len(ip_phish) > IP_CAP:
    keep_ip = ip_phish.sample(n=IP_CAP, random_state=42).index
    pool = pd.concat([pool.drop(index=ip_phish.index), pool.loc[keep_ip]])
print(f"Pool pengguna akhir: {len(pool)} baris (phishing: {int((pool['ClassLabel']==0).sum())}, legit: {int((pool['ClassLabel']==1).sum())})")
"""))

cells.append(md("""
## Sel 4 — Dataset sintetis-kurasi v1.4.0 + augmentasi v1.5.0

Dataset pengguna saja tidak cukup: legit-nya hampir semua homepage
pendek, sehingga model belajar "URL panjang + ada angka = phishing"
(koefisien `url_len` LR awal +18,6!) dan URL produk/pencarian legit
ikut Berbahaya — blocker yang ditemukan probe independen 2026-12-09
03:00 WIB (Google search 0,8618; Tokopedia produk 0,9593; Shopee
search 0,986). Perbaikannya dua lapis:

1. **Augmentasi 1.500 URL legit panjang ber-digit** (14 pola: produk/
   search e-commerce, artikel berita ber-ID tanggal, Google search,
   YouTube `watch?v=`, GitHub issues, StackOverflow, Amazon/eBay,
   Wikipedia, travel, Reddit, gov/edu) + **120 phishing pendek https**
   merek+keyword. URL probe **tidak** masuk augmentasi (dicek dengan
   assert di Sel 6).
2. **Aturan trusted-domain** (Sel 5) untuk sisa yang tidak bisa
   dipisahkan model linear/RF.

Kode generator di bawah disalin verbatim dari `scripts/train_v150.py`
(generator yang sama dengan `train_v140.py` untuk bagian v1.4.0).
"""))

cells.append(code("import random\n\nrng = random.Random(42)\n\n" + GEN_SRC + """
synth = pd.DataFrame({"URL": legit140 + phish140 + judol140 + LEGIT_DIGIT_AUGMENT + legit_long + short_phish,
                      "y": [0]*len(legit140) + [1]*(len(phish140)+len(judol140)) + [0]*(len(LEGIT_DIGIT_AUGMENT)+len(legit_long)) + [1]*len(short_phish)})
synth["src"] = "v140"
print(f"Sintetis v1.4.0: legit {len(legit140)+len(LEGIT_DIGIT_AUGMENT)}, phishing {len(phish140)}, judol {len(judol140)}")
print(f"Augmentasi v1.5.0: legit panjang {len(legit_long)}, phishing pendek {len(short_phish)}")
user_xy = pd.DataFrame({"URL": pool["URL"].astype(str).tolist(),
                        "y": (pool["ClassLabel"] == 0).astype(int).tolist(), "src": "user"})
all_df = pd.concat([user_xy, synth], ignore_index=True)
before = len(all_df)
all_df = all_df.drop_duplicates(subset=["URL"], keep="first").copy()
print(f"Gabungan: {before} -> {len(all_df)} setelah dedup URL (phishing {int(all_df['y'].sum())}, legit {int((all_df['y']==0).sum())})")
"""))

cells.append(md("""
## Sel 5 — Aturan trusted-domain (perbaikan blocker false-positive)

Model — bahkan RandomForest — tidak bisa memisahkan URL legit SANGAT
panjang ber-digit (artikel Kompas 75 karakter, pertanyaan
StackOverflow 125 karakter yang bahkan ADA di data latih tapi tetap
diskor ~1,0) dari phishing, karena sinyal panjang/digit di data
pengguna terlalu kuat. Aturan ini menambal kelemahan itu untuk domain
yang sudah mapan, TANPA mengubah fitur/model:

- Host (huruf kecil, tanpa awalan `www.`) yang **sama persis** dengan
  daftar → probabilitas dibatasi maks **0,10**.
- **Subdomain TIDAK ikut tepercaya** (`xxx.github.io`,
  `xxx.vercel.app` tetap dinilai model).
- Daftar = Tranco top-5.000 **minus 76** platform konten-pengguna /
  pemendek URL / TLD mencurigakan, **plus 58 domain kurasi Indonesia**
  (bank, e-commerce, `.go.id`, telko, berita, kampus termasuk
  `itera.ac.id`). Total **4.975 domain**.

Bila `tranco_top100k.txt` tidak di-upload di Colab, notebook memakai
daftar fallback (domain umum + kurasi ID) — jumlah trusted akan lebih
kecil dan 1–2 probe legit bisa tetap Waspada mentah; itu ditulis
dengan jelas di output sel ini.
"""))

cells.append(code(TRUSTED_CONST_SRC + """
FALLBACK_TOP_DOMAINS = [
    "google.com", "youtube.com", "facebook.com", "instagram.com", "wikipedia.org",
    "twitter.com", "x.com", "linkedin.com", "github.com", "stackoverflow.com",
    "amazon.com", "ebay.com", "paypal.com", "microsoft.com", "apple.com",
    "netflix.com", "reddit.com", "whatsapp.com", "telegram.org", "tiktok.com",
    "tokopedia.com", "shopee.co.id", "bukalapak.com", "lazada.co.id", "blibli.com",
    "gojek.com", "grab.com", "traveloka.com", "tiket.com", "dana.id", "ovo.id",
    "bca.co.id", "bri.co.id", "bankmandiri.co.id", "bni.co.id", "kompas.com",
    "detik.com", "tribunnews.com", "liputan6.com", "cnnindonesia.com", "tempo.co",
    "kemenkeu.go.id", "kemdikbud.go.id", "itera.ac.id", "ui.ac.id", "ugm.ac.id",
    "itb.ac.id", "telkomsel.com", "xl.co.id", "pln.co.id", "halodoc.com",
]
if TRANCO_PATH.exists():
    _tranco = [l.strip() for l in open(TRANCO_PATH) if l.strip()]
    print("Tranco dibaca:", len(_tranco), "baris")
else:
    _tranco = FALLBACK_TOP_DOMAINS
    print("Tranco TIDAK ada — fallback daftar domain umum + kurasi ID (trusted lebih sedikit).")
_trusted, _n_excl = set(), 0
for _d in _tranco[:5000]:
    _dl = _d.lower()
    _tld = "." + _dl.rsplit(".", 1)[-1] if "." in _dl else ""
    if _dl in TRUSTED_EXCLUDE_PLATFORMS or _dl in SHORTENERS or _tld in SUSPICIOUS_TLDS:
        _n_excl += 1
        continue
    _trusted.add(_dl)
_trusted |= {d.lower() for d in CURATED_ID_DOMAINS}
TRUSTED_DOMAINS = sorted(_trusted)
TRUSTED_SET = set(TRUSTED_DOMAINS)
TRUSTED_MAX_P = 0.10
print(f"Trusted domains: {len(TRUSTED_DOMAINS)} (Tranco top-5000 minus {_n_excl} platform/shortener/TLD + {len(CURATED_ID_DOMAINS)} kurasi ID)")
assert not any(h in TRUSTED_SET for h in hold_a["_host"].unique()), "Host hold-out (a) masuk daftar trusted!"
print("Cek lolos: tidak ada host hold-out (a) yang jadi trusted.")
"""))

cells.append(md("""
## Sel 6 — Latih URL: LogisticRegression vs RandomForest + evaluasi

Split 80/20 stratified, seed 42. Dua kandidat dilatih pada 26 fitur
leksikal; yang dipilih adalah **RandomForest (30 pohon, depth 8)** —
selisih F1 terhadap LR **tidak** kecil (LR 0,9619 vs RF 0,9886) dan RF
jauh lebih baik pada phishing https non-IP (recall 0,95 vs 0,70).
RF 100/50/30 pohon: F1 0,9890/0,9887/0,9886 — 30 pohon cukup
(JSON pohon ~144 KB mentah).

Pipeline deployed (urutan penting): skor model → trusted cap (maks
0,10) → rule boost judol (min 0,78). Keduanya tidak pernah bertabrakan
(host tepercaya tidak mengandung kata judol).

Probe di sel ini (judol 15 + https-modern bersinyal 5 + legit 10)
**tidak masuk training** — assert di bawah memastikan 0 bocor untuk
probe judol dan 7 legit non-homepage (3 homepage google/bca/gojek
memang ada di training sebagai contoh legit — hanya sanity check,
bukan ukuran generalisasi).
"""))

cells.append(code(f"""
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, confusion_matrix
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score

JUDOL_PROBE = {JUDOL_PROBE!r}
MODERN_PROBE = {MODERN_PROBE!r}
LEGIT_PROBE = {LEGIT_PROBE!r}
# Cek bocor persis train_v150.py: probe judol + 7 legit non-homepage TIDAK
# boleh ada di training; 3 homepage (google/bca/gojek) MEMANG ada di
# training sebagai contoh legit (bukan ukuran generalisasi, hanya sanity).
_urls_all = set(all_df["URL"])
_overlap_j = set(JUDOL_PROBE) & _urls_all
print(f"Probe judol yang bocor ke training: {{len(_overlap_j)}} -> {{_overlap_j}}")
assert not _overlap_j, "probe judol bocor ke training!"
assert not any((_h[4:] if _h.startswith("www.") else _h) in TRUSTED_SET
               for _h in [urlparse(u_).hostname or "" for u_ in JUDOL_PROBE]), "probe judol masuk trusted!"
_overlap_l7 = set(LEGIT_PROBE[:7]) & _urls_all
print(f"Probe legit non-homepage yang bocor ke training: {{len(_overlap_l7)}} -> {{_overlap_l7}}")
assert not _overlap_l7, "probe legit bocor ke training!"
_overlap_l = set(LEGIT_PROBE) & _urls_all
print(f"Probe legit yang SAMA PERSIS dgn baris latih: {{len(_overlap_l)}} (diharapkan: homepage domain besar memang contoh legit di training)")
assert not set(hold_a["URL"].astype(str)) & _urls_all, "hold-out (a) bocor!"

X = np.array([lexical_features(x) for x in all_df["URL"].astype(str)], dtype=float)
y = all_df["y"].to_numpy()
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
Xte_url, yte_url = Xte, yte  # simpan terpisah: Sel 7 memakai ulang nama Xte untuk pesan
print(f"Train {{len(Xtr)}} / test {{len(Xte)}} (80/20 stratified seed 42)")

def _trusted_host(url):
    h = _host(url)
    return h[4:] if h.startswith("www.") else h

def apply_rules(urls, probs):
    out = []
    for url, p in zip(urls, probs):
        if _trusted_host(url) in TRUSTED_SET:
            p = min(p, TRUSTED_MAX_P)
        low = url.lower()
        if any(w in low for w in JUDOL_WORDS) and (any(t in low for t in SUSPICIOUS_TLDS) or url.startswith("http://")):
            p = max(p, 0.78)
        out.append(p)
    return np.array(out)

def _label(p):
    return "Berbahaya" if p >= 0.70 else ("Waspada" if p >= 0.40 else "Aman")

def url_eval(name, clf):
    pred = clf.predict(Xte)
    proba = clf.predict_proba(Xte)[:, 1]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_f1 = cross_val_score(type(clf)(**clf.get_params()), X, y, cv=cv, scoring="f1")
    X_hold = np.array([lexical_features(x) for x in hold_a["URL"].astype(str)], dtype=float)
    p_hold = apply_rules(hold_a["URL"].astype(str).tolist(), clf.predict_proba(X_hold)[:, 1])
    hold_nonaman = float((p_hold >= 0.40).mean())
    hold_berb = float((p_hold >= 0.70).mean())
    m = {{"model": name,
         "accuracy": round(float(accuracy_score(yte, pred)), 4),
         "precision": round(float(precision_score(yte, pred, zero_division=0)), 4),
         "recall": round(float(recall_score(yte, pred, zero_division=0)), 4),
         "f1": round(float(f1_score(yte, pred, zero_division=0)), 4),
         "cv_f1_mean": round(float(cv_f1.mean()), 4), "cv_f1_std": round(float(cv_f1.std()), 4),
         "confusion_matrix": confusion_matrix(yte, pred).tolist(),
         "holdout_modern_https": {{"n": int(len(hold_a)), "recall_bukan_aman": round(hold_nonaman, 4),
                                    "recall_berbahaya": round(hold_berb, 4), "mean_prob": round(float(p_hold.mean()), 4)}}}}
    # probe judol + legit (mentah vs final)
    for key, urls, expect_phish in (("probe_judol", JUDOL_PROBE, True), ("probe_legit", LEGIT_PROBE, False)):
        rows = []
        for u_ in urls:
            f_ = np.array([lexical_features(u_)])
            raw = float(clf.predict_proba(f_)[0, 1])
            fin = float(apply_rules([u_], np.array([raw]))[0])
            lab, lab_raw = _label(fin), _label(raw)
            ok = (lab != "Aman") if expect_phish else (lab == "Aman")
            ok_raw = (lab_raw != "Aman") if expect_phish else (lab_raw == "Aman")
            rows.append({{"url": u_, "probability_raw": round(raw, 4), "probability": round(fin, 4),
                         "label": lab, "label_raw": lab_raw, "pass": bool(ok), "pass_raw": bool(ok_raw)}})
        m[key] = rows
        m[key + "_pass"] = f"{{sum(r['pass'] for r in rows)}}/{{len(rows)}}"
        if key == "probe_legit":
            m[key + "_pass_raw"] = f"{{sum(r['pass_raw'] for r in rows)}}/{{len(rows)}}"
    print(name, {{k: m[k] for k in ("accuracy", "precision", "recall", "f1", "cv_f1_mean")}},
          "holdout(a) bukan-Aman:", m["holdout_modern_https"]["recall_bukan_aman"],
          "| judol:", m["probe_judol_pass"], "| legit:", m["probe_legit_pass"], "(mentah", m["probe_legit_pass_raw"] + ")")
    return m

lr_url = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
lr_url.fit(Xtr, ytr)
rf_url = RandomForestClassifier(n_estimators=30, max_depth=8, random_state=42, n_jobs=-1)
rf_url.fit(Xtr, ytr)
lr_m = url_eval("LogisticRegression", lr_url)
rf_m = url_eval("RandomForest", rf_url)
best_url = "RandomForest"  # selisih F1 tidak kecil (0,9619 vs 0,9886) + recall https non-IP jauh lebih baik
clf_url = rf_url
print("Model URL terpilih:", best_url)
"""))

cells.append(md("""
## Sel 7 — Dataset pesan + latih TF-IDF + LinearSVC terkalibrasi

**Pemetaan 4 kelas** dari dataset pengguna (1.772 baris):

| Dataset pengguna | → kelas aplikasi |
|---|---|
| label 0 + `kaggle_email_indo` (email normal) | **aman** (473) |
| label 0 + `yudiwbs_gist` (promo Telkomsel) | **spam** (230) — definisi aplikasi: promo = spam |
| label 1 + `sub_kategori` mengandung `phishing_url` / `minta_data` | **phishing** (666) |
| label 1 + lainnya (`berhadiah`/`pinjaman`/`urgensi`/`sosial_eng`/`lainnya`) | **scam** (403) |

Konflik label: 0 (teks yang sama tidak pernah muncul di v2 dan dataset
pengguna dengan label berbeda).

**Deviasi yang didokumentasikan:** TF-IDF dilatih di atas
`clean_text(teks)` — **BUKAN** `teks_processed` dari CSV pengguna.
`teks_processed` adalah output stemming Sastrawi yang tidak bisa
direproduksi Dart (Jaccard token vs `clean_text` hanya 0,43; 357 token
stemmed tidak pernah dihasilkan `clean_text`). Melatih di
`teks_processed` akan membuat sebagian besar vocabulary JSON mati di
aplikasi. 12 fitur buatan tetap dari teks asli, sama seperti v2.

**Addon v3.1 (47 baris):** perbaikan false-positive probe independen —
OTP legit 15, paket legit 12, papa/bapak pulsa scam 8, transfer legit 6,
bansos scam 6. Semuanya VARIAN (kode/nomor/nama/angka berbeda), bukan
pesan probe itu sendiri.
"""))

cells.append(code(f"""
import math
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.linear_model import LogisticRegression as LR2
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score

import re
import numpy as np
""" + TEXT_SRC + """
CLASSES = ["aman", "spam", "scam", "phishing"]

def build_pipeline(classifier):
    tfidf = TfidfVectorizer(preprocessor=clean_text, tokenizer=str.split, token_pattern=None,
                            lowercase=False, ngram_range=(1, 2), min_df=2, max_features=3000)
    features = FeatureUnion([("tfidf", tfidf), ("hand", HandcraftedFeatures())])
    return Pipeline([("features", features), ("clf", classifier)])

def evaluate(pipe, X_test, y_test):
    pred = pipe.predict(X_test)
    report = classification_report(y_test, pred, labels=CLASSES, output_dict=True, zero_division=0)
    return {"accuracy": round(float(accuracy_score(y_test, pred)), 4),
            "precision_macro": round(float(precision_score(y_test, pred, average="macro", zero_division=0)), 4),
            "recall_macro": round(float(recall_score(y_test, pred, average="macro", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_test, pred, average="macro", zero_division=0)), 4),
            "per_class": {c: {"precision": round(float(report[c]["precision"]), 4), "recall": round(float(report[c]["recall"]), 4),
                               "f1": round(float(report[c]["f1-score"]), 4), "support": int(report[c]["support"])} for c in CLASSES},
            "confusion_matrix": confusion_matrix(y_test, pred, labels=CLASSES).tolist(),
            "confusion_labels": CLASSES}

def map_user_label(r):
    if r["label"] == 0:
        # email normal -> aman; SMS promo Telkomsel -> spam (definisi aplikasi: promo = spam)
        return "aman" if r["sumber"] == "kaggle_email_indo" else "spam"
    sub = str(r["sub_kategori"])
    if "phishing_url" in sub or "minta_data" in sub:
        return "phishing"
    return "scam"  # berhadiah/pinjaman/urgensi/sosial_eng/lainnya tanpa phishing_url

v2 = pd.read_csv(V2_MSG)
print(f"v2: {len(v2)} baris {v2['label'].value_counts().to_dict()}")
su = pd.read_csv(MSG_CSV)
print(f"pengguna: {len(su)} baris (label 0={int((su['label']==0).sum())}, 1={int((su['label']==1).sum())})")
su["label4"] = su.apply(map_user_label, axis=1)
print("Pengguna -> 4 kelas:", su["label4"].value_counts().to_dict())
addon = pd.read_csv(ADDON_MSG) if ADDON_MSG.exists() else pd.DataFrame({"text": [], "label": []})
if len(addon):
    print(f"Addon v3.1: {len(addon)} baris {addon['label'].value_counts().to_dict()}")
else:
    print("Addon TIDAK ada — model dilatih tanpa 47 baris perbaikan probe (metrik sedikit berbeda).")
df = pd.DataFrame({"text": v2["text"].astype(str).tolist() + su["teks"].astype(str).tolist() + addon["text"].astype(str).tolist(),
                   "label": v2["label"].tolist() + su["label4"].tolist() + addon["label"].tolist()})
print(f"Gabungan pesan v3: {len(df)} baris {df['label'].value_counts().to_dict()}")
X = df["text"].tolist(); y = df["label"].tolist()
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
print(f"Train {len(Xtr)} / test {len(Xte)} (80/20 stratified seed 42)")

cands = {"LogisticRegression": LR2(max_iter=1000, C=1.0, random_state=42),
         "MultinomialNB": MultinomialNB(alpha=0.1),
         "LinearSVC_calibrated": CalibratedClassifierCV(LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3)}
msg_results = {}; pipes = {}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
for name, clf in cands.items():
    pipe = build_pipeline(clf); pipe.fit(Xtr, ytr); pipes[name] = pipe
    m = evaluate(pipe, Xte, yte)
    cv_scores = cross_val_score(build_pipeline(type(clf)(**clf.get_params()) if name != "LinearSVC_calibrated"
        else CalibratedClassifierCV(LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3)),
        X, y, cv=cv, scoring="f1_macro")
    m["cv_f1_mean"] = round(float(cv_scores.mean()), 4); m["cv_f1_std"] = round(float(cv_scores.std()), 4)
    msg_results[name] = m
    print(name, {k: m[k] for k in ("accuracy", "f1_macro", "cv_f1_mean", "cv_f1_std")})
best_msg = max(msg_results, key=lambda n: (msg_results[n]["f1_macro"], msg_results[n]["accuracy"]))
print("Pesan terbaik:", best_msg)

MSG_PROBES = __MSG_PROBES_REPR__
pipe = pipes[best_msg]
probe_rows = []
for txt, exp in MSG_PROBES:
    pred = pipe.predict([txt])[0]
    proba = pipe.predict_proba([txt])[0]
    classes = list(pipe.named_steps["clf"].classes_)
    p_susp = 1 - float(proba[classes.index("aman")])
    ok = (pred == exp) or (exp in ("scam", "phishing") and pred in ("scam", "phishing"))
    probe_rows.append({"text": txt, "expected": exp, "predicted": str(pred),
                       "prob_suspicious": round(p_susp, 4), "pass": bool(ok)})
    print("MSG", exp, "->", pred, round(p_susp, 3), "PASS" if ok else "FAIL")
print(f"Pesan probe: {sum(r['pass'] for r in probe_rows)}/{len(probe_rows)}")
"""))

cells.append(md("""
## Sel 8 — Ekspor kedua model ke JSON v3 + download

Sel ini mengubah dua model yang sudah dilatih menjadi **file JSON**
yang aman di-load aplikasi (JSON tidak menjalankan kode saat di-load,
tidak seperti pickle):

- **URL:** 30 pohon RandomForest diekspor sebagai `trees`
  (`feature`/`threshold`/`left`/`right`/`value` per pohon) +
  `trusted_domains` + `trusted_rule` + `rule_boost` judol. Sel ini juga
  memverifikasi round-trip: skor dari JSON yang diekspor harus sama
  dengan sklearn (selisih maks < 0,01; hasil training 0,000013).
- **Pesan:** vocabulary TF-IDF (3.000) + `idf` + bobot linear per kelas
  + bias + stopwords + trigger_groups. Untuk LinearSVC terkalibrasi,
  bobot berasal dari estimator dasar; softmax atas skor linear adalah
  aproksimasi probabilitas kalibrasi (didokumentasikan di `note` JSON,
  sama seperti v2).

Di Colab, file diunduh lewat `files.download`. Di repo proyek, file
ditulis ke `mobile/assets/models/` (dan salinannya ke `models/` /
`message_detection/models/` oleh langkah selanjutnya).
"""))

cells.append(code("""
import json

# ---------- 1) Ekspor model URL (RandomForest -> pohon JSON) ----------
def export_rf_trees(rf_model):
    \"\"\"Per pohon: feature[], threshold[], left[], right[], value[][2].
    Daun: feature == -2. value[node] = [n_legit, n_phish].
    p pohon = n_phish / (n_legit + n_phish); p model = rata-rata antar pohon.\"\"\"
    trees = []
    for est in rf_model.estimators_:
        tr = est.tree_
        trees.append({
            "feature": [int(v) for v in tr.feature],
            "threshold": [round(float(v), 6) for v in tr.threshold],
            "left": [int(v) for v in tr.children_left],
            "right": [int(v) for v in tr.children_right],
            "value": [[round(float(tr.value[n][0][0]), 4), round(float(tr.value[n][0][1]), 4)]
                      for n in range(tr.node_count)],
        })
    return trees

def rf_json_proba(payload, feats_row):
    ps = []
    for t in payload["trees"]:
        node = 0
        while t["feature"][node] != -2:
            node = t["left"][node] if feats_row[t["feature"][node]] <= t["threshold"][node] else t["right"][node]
        v0, v1 = t["value"][node]
        ps.append(v1 / (v0 + v1) if (v0 + v1) > 0 else 0.0)
    return float(np.mean(ps))

url_payload = {
    "format": "url-model-json-v1", "language": "id", "model": "RandomForest",
    "model_version": "v3",
    "feature_names": FEATURE_NAMES,
    "n_estimators": int(len(clf_url.estimators_)), "max_depth": 8,
    "trees": export_rf_trees(clf_url),
    "judol_keywords": JUDOL_WORDS,
    "suspicious_tlds": sorted(SUSPICIOUS_TLDS),
    "rule_boost": {"description": "Jika host mengandung kata judol DAN (TLD mencurigakan ATAU http), probabilitas minimal 0.78. Aturan ini yang menjamin link judol tidak lolos sebagai Aman.",
                   "min_probability": 0.78},
    "trusted_domains": TRUSTED_DOMAINS,
    "trusted_rule": {"description": ("Jika host (huruf kecil, tanpa awalan www.) SAMA PERSIS dengan "
                                     "salah satu trusted_domains, probabilitas dibatasi maks 0.10 "
                                     "(tetap Aman). Subdomain TIDAK ikut tepercaya: xxx.github.io, "
                                     "xxx.vercel.app, xxx.blogspot.com tetap dinilai model. Platform "
                                     "konten-pengguna, pemendek URL, dan TLD mencurigakan dikeluarkan "
                                     "dari daftar. Diterapkan SEBELUM rule_boost judol."),
                     "max_probability": TRUSTED_MAX_P,
                     "match": "exact host, www. stripped, lowercase",
                     "source": "Tranco top-5000 (data/tranco_top100k.txt) minus platform/shortener/TLD-mencurigakan + kurasi domain Indonesia",
                     "count": len(TRUSTED_DOMAINS)},
    "thresholds": {"aman_max": 0.40, "berbahaya_min": 0.70},
    "risk_levels": {"rendah_max": 0.30, "sedang_max": 0.50, "tinggi_max": 0.70},
    "note": ("RandomForest 30 pohon, max_depth 8. Skor: tiap pohon ditraversal dari node 0 "
             "(feature[node]==-2 berarti daun; ke kiri bila fitur <= threshold, bila tidak "
             "ke kanan); p_pohon = value[daun][1] / (value[daun][0]+value[daun][1]); "
             "p = rata-rata p_pohon. Lalu trusted cap (host tepercaya -> p maks 0.10); "
             "lalu rule boost judol (p min 0.78). Sama persis di Python dan Dart — DART "
             "WAJIB mengimplementasikan traversal pohon + trusted_domains + trusted_rule "
             "dari JSON ini (lihat scripts/verify_offline_json.py sebagai referensi)."),
}
(OUT_DIR / "url_model_v3.json").write_text(json.dumps(url_payload, ensure_ascii=False, indent=2), encoding="utf-8")
print("URL JSON ->", OUT_DIR / "url_model_v3.json")

# round-trip: skor JSON vs sklearn (n=2.000 acak dari test set URL)
_reload = json.loads((OUT_DIR / "url_model_v3.json").read_text(encoding="utf-8"))
_idx = np.random.RandomState(42).choice(len(Xte_url), size=min(2000, len(Xte_url)), replace=False)
_diffs = [abs(rf_json_proba(_reload, Xte_url[i]) - float(clf_url.predict_proba(Xte_url[i:i + 1])[:, 1][0])) for i in _idx]
print("Round-trip JSON vs sklearn: n =", len(_idx), "maks =", round(float(np.max(_diffs)), 6), "rata-rata =", round(float(np.mean(_diffs)), 6))
assert float(np.max(_diffs)) < 0.01, "JSON pohon TIDAK sama dengan sklearn!"

# ---------- 2) Ekspor model pesan (bobot linear -> JSON) ----------
def extract_linear_weights(pipe):
    clf = pipe.named_steps["clf"]
    if hasattr(clf, "coef_"):
        return np.asarray(clf.coef_, dtype=float), np.asarray(clf.intercept_, dtype=float), "coef"
    if hasattr(clf, "feature_log_prob_"):
        return (np.asarray(clf.feature_log_prob_, dtype=float),
                np.asarray(clf.class_log_prior_, dtype=float), "log_prob")
    if hasattr(clf, "calibrated_classifiers_") and clf.calibrated_classifiers_:
        base = clf.calibrated_classifiers_[0].estimator
        return np.asarray(base.coef_, dtype=float), np.asarray(base.intercept_, dtype=float), "coef_calibrated_svc"
    raise RuntimeError(f"Tidak bisa mengekstrak bobot dari {type(clf)}")

features = pipe.named_steps["features"]
tfidf = features.transformer_list[0][1]
weights, bias, kind = extract_linear_weights(pipe)
clf_classes = [str(c) for c in pipe.named_steps["clf"].classes_]
n_tfidf = len(tfidf.vocabulary_)
feature_names = list(tfidf.get_feature_names_out()) + HANDCRAFTED_NAMES
assert weights.shape[1] == len(feature_names), f"bobot {weights.shape} != fitur {len(feature_names)}"
msg_payload = {
    "format": "message-model-json-v3", "language": "id", "model": best_msg,
    "weight_kind": kind, "classes": clf_classes,
    "vocabulary": {k: int(v) for k, v in tfidf.vocabulary_.items()},
    "idf": [float(v) for v in tfidf.idf_],
    "n_tfidf_features": n_tfidf, "feature_names": feature_names,
    "weights": [[float(v) for v in row] for row in weights],
    "bias": [float(v) for v in bias],
    "note": ("Ekspor aman (JSON) dari model linear. Inference: TF-IDF "
             "(tf=jumlah mentah, kali idf, normalisasi L2) + 12 fitur "
             "buatan, lalu logits = W.x + b dan softmax. Urutan kelas "
             "mengikuti sklearn (alfabetis). Untuk SVC terkalibrasi, "
             "bobot berasal dari estimator dasar; softmax atas skor "
             "linear adalah aproksimasi probabilitas kalibrasi."),
    "stopwords": sorted(INDONESIAN_STOPWORDS),
    "trigger_groups": {k: v for k, v in TRIGGER_GROUPS.items()},
    "handcrafted_names": HANDCRAFTED_NAMES,
}
(OUT_DIR / "message_model_v3.json").write_text(json.dumps(msg_payload, ensure_ascii=False), encoding="utf-8")
print("Pesan JSON ->", OUT_DIR / "message_model_v3.json")

# ---------- 3) Simpan metrik ringkas ----------
(RESULTS_DIR / "url_metrics_v3.json").write_text(json.dumps(
    {"system": "URL lexical v3 (offline)", "version": "v3", "best_model": best_url,
     "models": {"LogisticRegression": lr_m, "RandomForest": rf_m},
     "roundtrip_json_vs_sklearn": {"n_checked": int(len(_idx)),
        "max_abs_diff_json_vs_sklearn": round(float(np.max(_diffs)), 6),
        "mean_abs_diff": round(float(np.mean(_diffs)), 6)},
     "probe_judol_15": rf_m["probe_judol"], "probe_legit_10": rf_m["probe_legit"]},
    ensure_ascii=False, indent=2), encoding="utf-8")
(RESULTS_DIR / "message_metrics_v3.json").write_text(json.dumps(
    {"system": "Message Detection v3", "language": "id", "version": "v3",
     "best_model": best_msg, "models": msg_results,
     "probe_tests": probe_rows,
     "probe_pass": f"{sum(r['pass'] for r in probe_rows)}/{len(probe_rows)}"},
    ensure_ascii=False, indent=2), encoding="utf-8")
print("Metrik ->", RESULTS_DIR / "url_metrics_v3.json", "+", RESULTS_DIR / "message_metrics_v3.json")
print("Ukuran JSON:", (OUT_DIR / "url_model_v3.json").stat().st_size, "byte (URL) |",
      (OUT_DIR / "message_model_v3.json").stat().st_size, "byte (pesan)")

try:
    from google.colab import files
    files.download(str(OUT_DIR / "url_model_v3.json"))
    files.download(str(OUT_DIR / "message_model_v3.json"))
    print("Download dimulai (Colab).")
except ImportError:
    print("Bukan Colab — file sudah tersimpan di", OUT_DIR)
"""))

cells.append(md("""
## Langkah selanjutnya (setelah JSON terunduh / tersimpan)

1. **Di repo proyek:** salin JSON baru ke tempatnya (bila notebook
   dijalankan di Colab, bukan di repo):
   - `url_model_v3.json` → `mobile/assets/models/` **dan** `models/`
   - `message_model_v3.json` → `mobile/assets/models/` **dan**
     `message_detection/models/`
   - **Jangan hapus/timpa** `url_model_v2.json` dan
     `message_model_v2.json` — v2 adalah fallback bila v3 gagal load.
2. **Verifikasi rumus Dart = Python** (wajib sebelum kirim):
   ```bash
   ~/workspace/projects/phishing-detection/.venv/bin/python scripts/verify_offline_json.py
   ~/workspace/projects/phishing-detection/.venv/bin/python scripts/verify_dart_mirror_v3.py
   ~/workspace/projects/phishing-detection/.venv/bin/python scripts/probe_url_v3_independent.py
   ~/workspace/projects/phishing-detection/.venv/bin/python scripts/probe_message_v3_independent.py
   ```
   Harapkan: gate 30/30 URL + 9/9 pesan, mirror Dart 40/40 + 12/12,
   probe independen 17/17 URL + 16/16 pesan.
3. **Bump versi** di `mobile/pubspec.yaml` bila ini rilis baru, dan
   pastikan kedua JSON v3 terdaftar di `assets`.
4. **Di laptop (belum bisa di VM):** `flutter analyze`,
   `flutter run`, uji offline dengan backend mati + mode pesawat, dan
   uji cloud dengan URL Render (`--dart-define=API_BASE_URL=...`).

## Batasan jujur (baca sebelum sidang / sebelum klaim apa pun)

- Akurasi 0,99 (URL) / 0,96 (pesan) mengukur pola dataset ini, **bukan**
  dunia nyata. Dataset URL didominasi malware IP (77% phishing) dan
  https hampir memisahkan sempurna; dataset pesan gabungan sebagian
  kurasi/sintetis.
- Model URL masih buta terhadap phishing https tanpa kata kunci:
  hold-out (a) hanya 26,8% bukan-Aman (gitbook.io 8,7%);
  `netflix-azerbaycan.vercel.app` tetap 0,084 Aman.
- 4 dari 10 probe legit lolos **hanya** berkat trusted cap (mentah
  masih Waspada 0,34–0,69). URL legit panjang di domain yang tidak
  masuk daftar 4.975 masih berisiko Waspada.
- Pesan scam↔spam masih tertukar di kasus batas; pesan aman berisi
  "selamat/transfer/OTP" masih tipis (p_mencurigakan 0,33–0,59).
"""))

for _c in cells:
    if _c.cell_type == "code":
        _c.source = _c.source.replace("__MSG_PROBES_REPR__", repr(MSG_PROBES))

nb = nbf.v4.new_notebook(cells=cells)
nb.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.12"},
}
nbf.validate(nb)
out1 = P / "docs" / "training-colab.ipynb"
out2 = P / "training-colab.ipynb"
nbf.write(nb, out1)
shutil.copy(out1, out2)
print(f"Notebook v3 ditulis: {out1} ({len(cells)} sel) + salinan identik {out2}")
print("Sel code:", sum(1 for c in cells if c.cell_type == "code"),
      "| sel markdown:", sum(1 for c in cells if c.cell_type == "markdown"))
