"""Training v1.5.0 (offline): URL leksikal v3 + Pesan v3.

Jalankan dari root proyek dengan venv proyek lama:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/train_v150.py

DATASET (disalin ke data/user/, file asli user TIDAK diubah):
  URL   : data/user/url_features_extracted1_1_10xz.csv — 101.219 baris,
          101.218 bersih (1 baris label NaN dibuang), ClassLabel 0=phishing
          (63.678) / 1=legit (37.540). sha256 ada di results/v150_training_notes.md.
  Pesan : data/user/dataset_phishing_sms_indo_0_l49x.csv — 1.772 baris unik,
          label 0=normal (703) / 1=phishing-scam (1.069).

URL v3:
  - Fitur: 26 fitur leksikal dari url_lexical_features.lexical_features
    (SUMBER KEBENARAN yang sama persis dengan Dart). Kolom-kolom
    precomputed di CSV user HANYA dipakai untuk verifikasi ulang
    (has_ip/https/digits/dot/subdomain/tld_length/url_length).
  - Downsampling: phishing berbasis IP dibatasi maks 15.000 (dari 49.079)
    supaya shortcut IP/port/digit tidak mendominasi training.
  - Hold-out (a) phishing https modern TIDAK masuk training sama sekali:
    semua baris phishing https non-IP di platform vercel.app / pages.dev /
    godaddysites / github.io / netlify.app / wixsite.com / gitbook.io.
  - Ditambah dataset leksikal v1.4.0 (1.310 URL sintetis-kurasi incl. 300
    judol) + 1.500 URL legit panjang ber-digit (augmentasi v1.5.0, 14 pola:
    produk/search/berita/video/dokumen — perbaikan blocker false-positive
    03:00 WIB; sweep n=240 vs 1500 & C=1.0/0.3/0.1/0.05 memilih n=1500,
    C=1.0) + 120 phishing pendek https merek+keyword.
  - Rule boost judol v1.4.0 DIPERTAHANKAN (kata judol di host + TLD
    mencurigakan/http -> p minimal 0,78) + ATURAN BARU trusted-domain:
    host (tanpa www.) sama persis dengan daftar trusted_domains
    (Tranco top-5000 minus platform konten-pengguna/pemendek-URL/TLD
    mencurigakan + kurasi domain Indonesia) -> p maks 0,10. Dart WAJIB
    membaca trusted_domains + trusted_rule dari JSON saat wiring v3.
  - Model akhir: RandomForest (30 pohon, depth 8) — LR kalah jauh (F1 0,962 vs
    0,989; recall phishing https non-IP 0,70 vs 0,95), jadi "utamakan LR kalau
    selisih F1 kecil" tidak berlaku. Pohon diekspor ke JSON (lihat "note" di
    url_payload). RF 100/50/30 pohon: F1 0,9890/0,9887/0,9886 — 30 pohon cukup.

Pesan v3:
  - Gabungan v2 (843) + dataset user (1.772) + addon v3.1 (47) = 2.662 pesan,
    pemetaan 4 kelas eksplisit (lihat map_user_label). Konflik label dicek
    (0 konflik pada teks ternormalisasi maupun clean_text).
  - CATATAN DEVIASI dari instruksi awal: TF-IDF dilatih di atas
    clean_text(teks) — BUKAN teks_processed dari CSV user. Alasan:
    teks_processed adalah output stemming (Sastrawi) yang TIDAK bisa
    direproduksi Dart: Jaccard token vs clean_text hanya 0,43 (n=300),
    357 token stemmed tidak pernah dihasilkan clean_text, token URL
    "[url]" vs "tautan" di Dart, "selamat" dipertahankan di
    teks_processed tapi dibuang clean_text (stopword). Melatih di
    teks_processed akan membuat sebagian besar vocabulary JSON mati
    di aplikasi (Dart hanya bisa menghasilkan token clean_text).
    12 fitur buatan tetap dari teks asli, sama seperti v2.
  - Model: TF-IDF 1-2 gram (min_df=2, max_features=3000) + 12 fitur
    buatan; kandidat MultinomialNB / LogisticRegression / LinearSVC
    terkalibrasi; pilih dari F1 macro + CV.

Output:
  mobile/assets/models/url_model_v3.json (+ models/url_model_v3.json)
  mobile/assets/models/message_model_v3.json (+ message_detection/models/)
  results/url_metrics_v3.json, results/message_metrics_v3.json
  results/url_v3_comparison.csv, results/message_model_v3_comparison.csv
  (v2 JSON TIDAK dihapus.)
"""
from __future__ import annotations

import csv, json, math, random, re, sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "url_lexical"))
sys.path.insert(0, str(PROJECT / "message_detection"))

from url_lexical_features import FEATURE_NAMES, lexical_features, JUDOL_WORDS, SUSPICIOUS_TLDS  # noqa: E402

rng = random.Random(42)
RES = PROJECT / "results"; RES.mkdir(exist_ok=True)
ASSETS = PROJECT / "mobile" / "assets" / "models"; ASSETS.mkdir(parents=True, exist_ok=True)

from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, confusion_matrix, classification_report  # noqa: E402
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score  # noqa: E402

# ============================================================ URL v3 ====
print("=" * 60); print("URL v3")
u = pd.read_csv(PROJECT / "data" / "user" / "url_features_extracted1_1_10xz.csv")
print(f"URL user mentah: {len(u)} baris")
u = u.dropna(subset=["ClassLabel"]).copy()
u["ClassLabel"] = u["ClassLabel"].astype(int)
print(f"URL user bersih: {len(u)} baris (label 0=phishing: {(u['ClassLabel']==0).sum()}, "
      f"1=legit: {(u['ClassLabel']==1).sum()})")
# duplikat URL + konsistensi label duplikat
dup_mask = u.duplicated(subset=["URL"], keep=False)
dup_groups = u[dup_mask].groupby("URL")["ClassLabel"].nunique()
print(f"URL duplikat: {int(u['URL'].duplicated().sum())} baris; "
      f"URL duplikat dgn label BERBEDA: {int((dup_groups > 1).sum())}")
u = u.drop_duplicates(subset=["URL"], keep="first").copy()
print(f"Setelah dedup URL: {len(u)} baris")

# --- verifikasi kolom precomputed vs hitung ulang dari string URL ---
def _host(url: str) -> str:
    try:
        return (urlparse(url if url.startswith("http") else "https://" + url).hostname or "").lower()
    except Exception:
        return ""
u["_host"] = u["URL"].astype(str).apply(_host)
IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
sample = u.sample(n=min(20000, len(u)), random_state=42)
mism = {}
mism["has_ip"] = int((sample["_host"].apply(lambda h: 1 if IP_RE.match(h) else 0) != sample["has_ip_address"]).sum())
mism["https"] = int((sample["URL"].astype(str).str.startswith("https://").astype(int) != sample["https_flag"]).sum())
mism["digits"] = int((sample["URL"].astype(str).apply(lambda s: sum(c.isdigit() for c in s)) != sample["number_of_digits"]).sum())
mism["dots"] = int((sample["_host"].str.count(r"\.") != sample["dot_count"]).sum())
mism["subdomains"] = int((sample["_host"].str.count(r"\.").apply(lambda d: max(d - 1, 0)) != sample["subdomain_count"]).sum())
mism["tld_len"] = int((sample["_host"].apply(lambda h: len(h.rsplit(".", 1)[-1]) if "." in h else 0) != sample["tld_length"]).sum())
mism["url_len"] = int((sample["URL"].astype(str).str.len() != sample["url_length"]).sum())
print("Verifikasi kolom precomputed vs hitung ulang (n=20.000):", mism)

# --- hold-out (a): phishing https modern di platform hosting gratis ---
PLATFORMS = ["vercel.app", "pages.dev", "godaddysites.com", "github.io",
             "netlify.app", "wixsite.com", "gitbook.io"]
is_phish = (u["ClassLabel"] == 0)
is_https = (u["https_flag"] == 1)
is_noip = (u["has_ip_address"] == 0)
is_platform = u["_host"].apply(lambda h: any(p in h for p in PLATFORMS))
hold_a = u[is_phish & is_https & is_noip & is_platform].copy()
print(f"Hold-out (a) https-modern phishing: {len(hold_a)} baris "
      f"(per platform: {hold_a['_host'].apply(lambda h: next(p for p in PLATFORMS if p in h)).value_counts().to_dict()})")
pool = u.drop(index=hold_a.index).copy()

# --- downsampling IP phishing maks 15.000 ---
ip_phish = pool[is_phish[pool.index] & (pool["has_ip_address"] == 1)]
print(f"IP phishing di pool: {len(ip_phish)} (dari 49.079 di dataset penuh)")
IP_CAP = 15000
if len(ip_phish) > IP_CAP:
    keep_ip = ip_phish.sample(n=IP_CAP, random_state=42).index
    pool = pd.concat([pool.drop(index=ip_phish.index), pool.loc[keep_ip]])
print(f"Pool user setelah cap IP {IP_CAP}: {len(pool)} baris "
      f"(phishing {(pool['ClassLabel']==0).sum()}, legit {(pool['ClassLabel']==1).sum()})")

# --- dataset leksikal v1.4.0 (generator disalin verbatim dari train_v140.py) ---
LEGIT_DOMAINS = ["google.com","www.google.com","wikipedia.org","www.wikipedia.org",
 "bca.co.id","www.bca.co.id","bri.co.id","www.bri.co.id","bankmandiri.co.id",
 "gojek.com","www.gojek.com","tokopedia.com","www.tokopedia.com","shopee.co.id",
 "dana.id","ovo.id","kompas.com","detik.com","itera.ac.id","github.com",
 "youtube.com","www.youtube.com","instagram.com","facebook.com","kemenkeu.go.id",
 "pln.co.id","telkomsel.com","xl.co.id","bukalapak.com","lazada.co.id",
 "blibli.com","traveloka.com","tiket.com","halodoc.com","kemdikbud.go.id"]
LEGIT_PATHS = ["", "/", "/login", "/berita", "/produk", "/bantuan", "/tentang-kami",
 "/artikel/cara-mendaftar", "/promo", "/search?q=jadwal", "/user/profile"]
PHISH_HOSTS = [
 "login-bca-secure-verify","bca-verifikasi-aman","bri-update-data","bank-bca-login",
 "google-secure-login","facebook-verify-account","whatsapp-verify","dana-aman-login",
 "ovo-verifikasi","gopay-update","shopee-promo-hadiah","tokopedia-bonus-claim",
 "netflix-verify-account","paypal-secure-update","apple-id-verify","microsoft-login-secure",
 "hadiah-gratis-claim","bonus-cashback-klaim","undian-berhadiah-menang",
]
JUDOL_HOSTS = [
 "slot-gacor-maxwin","slot-gacor-hari-ini","togel-online-terpercaya","togel-singapore-hari-ini",
 "judol-deposit-pulsa","situs-slot-gacor","slot-maxwin-gampang","rtp-slot-gacor-live",
 "togel-hongkong-pools","slot-deposit-10rb","gacor-777-slot","maxwin-slot-pragmatic",
 "togel-4d-terpercaya","slot-scatter-hitam","casino-online-terpercaya","poker-online-uang-asli",
 "sabung-ayam-online","parlay-bola-jitu","slot-bonus-new-member","togel-macau-hari-ini",
]
SUSP_TLDS = [".xyz",".top",".tk",".click",".live",".site",".online",".buzz",".club",".fun",".win"]
def gen_legit(n=420):
    out=[]
    for i in range(n):
        d=rng.choice(LEGIT_DOMAINS); pth=rng.choice(LEGIT_PATHS)
        out.append(f"https://{d}{pth}")
    return out
def gen_phish(n=520):
    out=[]
    for i in range(n):
        h=rng.choice(PHISH_HOSTS); t=rng.choice(SUSP_TLDS+[".com",".xyz",".top"])
        sub=rng.choice(["","www.","secure.","login.","verify."])
        pth=rng.choice(["/login","/verify","/update?user=admin","/claim","/secure/login","/account/verify"])
        scheme=rng.choice(["http","https","http"])
        out.append(f"{scheme}://{sub}{h}{t}{pth}")
    for i in range(40):
        out.append(f"http://192.168.{rng.randint(0,9)}.{rng.randint(1,254)}/login@{rng.choice(PHISH_HOSTS)}.com")
    for i in range(30):
        out.append(f"http://{rng.choice(PHISH_HOSTS)}.xyz/login?user=admin@bank-bca.com")
    return out
def gen_judol(n=300):
    out=[]
    for i in range(n):
        h=rng.choice(JUDOL_HOSTS); t=rng.choice(SUSP_TLDS)
        out.append(f"{rng.choice(['http','https'])}://{rng.choice(['','www.','m.'])}{h}{t}{rng.choice(['/','/daftar','/login','/deposit','?ref=bonus'])}")
    return out
LEGIT_DIGIT_AUGMENT = [  # legit ber-digit (produk/pencarian/berita) — BUKAN probe
 "https://www.tokopedia.com/toko-sejahtera/sepatu-nike-air-max-2024-987654321",
 "https://shopee.co.id/product/123456789/987654321",
 "https://www.google.com/search?q=jadwal+kereta+api+2026",
 "https://www.youtube.com/watch?v=9bZkp7q19f0",
 "https://www.tokopedia.com/p/handphone/samsung-galaxy-a55-8-256gb-87654321",
 "https://www.bukalapak.com/p/komputer/laptop/asus-vivobook-14-11223344",
 "https://www.kompas.com/tren/read/2026/12/08/192200065/harga-emas-hari-ini-turun",
 "https://www.detik.com/sepakbola/liga-indonesia/d-1234567/hasil-pertandingan-tadi-malam",
 "https://github.com/golang/go/issues/65432",
 "https://www.wikipedia.org/wiki/Indonesia_2026",
 "https://traveloka.com/id-id/hotel/detail/123456/hotel-abc-jakarta",
 "https://www.tiket.com/pesawat/jakarta-jkg-to-surabaya-sub-2026-12-20",
]
LEGIT_LONG_SLUGS = ["sepatu-nike-air-max-2024", "samsung-galaxy-a55-8-256gb", "laptop-asus-vivobook-14",
 "kamera-canon-eos-2000d", "tas-ransel-eiger-pria", "jam-tangan-casio-original",
 "baju-kemeja-pria-lengan-panjang", "headset-bluetooth-sony-wh1000",
 "kursi-gaming-ergonomis", "meja-lipat-portable-kayu-jati"]
LEGIT_LONG_QUERIES = ["jadwal+kereta+api+2026", "harga+emas+hari+ini", "cara+daftar+npwp+online",
 "lowongan+kerja+jakarta+2026", "resep+ayam+geprek", "cuaca+bandar+lampung+besok",
 "jadwal+sholat+desember+2026", "tiket+pesawat+murah+jakarta+surabaya"]
LEGIT_LONG_SO_QUESTIONS = [
 "how-to-skip-alternating-header-rows-in-csv-during-ftp-and-atp-integration-in-ora",
 "how-to-avoid-exchange-timeout-in-redhat-fuse-adapter-working-with-apache-camel-a",
 "azure-application-insights-how-to-make-a-nice-time-graph-from-a-custom-kql-quer",
 "how-to-automatically-compute-a-signal-with-withcomputed-in-ngrx-signals-library",
 "can-i-install-and-run-coral-usb-accelerator-on-ubuntu-22-04-without-downgrading",
 "what-are-some-of-the-most-visited-websites-in-the-world-after-youtube-facebook-and-google",
]
def gen_legit_long(n=1500):
    """URL legit PANJANG & ber-digit (produk, berita, pencarian, video, dokumen).
    Alasan: dataset user + sintetis v1.4.0 hampir semua legit = homepage pendek,
    sehingga model belajar 'URL panjang + ada angka = phishing' (koef url_len
    LR v3-awal +18,6!) dan probe legit ber-digit gagal Berbahaya (blocker
    03:00 WIB). Eksperimen sweep (n=240 vs 1500, C=1.0/0.3/0.1/0.05):
    n=1500 + C=1.0 menaikkan probe legit mentah 5/10 -> 9/10 (koef url_len
    16,0 -> 11,4; koef digits 1,54 -> 0,16) dengan harga F1 test 0,979 -> 0,963.
    Sisa 1/10 mentah (artikel Kompas 75 karakter) + URL sangat panjang
    (StackOverflow 125 karakter, skor ~1,0 meski ADA di data latih — bukti
    model linear tidak bisa memisahkan kasus ini) ditangani aturan
    trusted-domain (lihat TRUSTED_DOMAINS). TIDAK berisi URL probe."""
    out = []
    for i in range(n):
        k = rng.randrange(14)
        d = rng.randint(100000, 99999999)
        if k == 0:
            out.append(f"https://www.{rng.choice(['tokopedia.com','shopee.co.id','bukalapak.com','lazada.co.id','blibli.com'])}/product/{rng.choice(LEGIT_LONG_SLUGS)}-{d}")
        elif k == 1:
            out.append(f"https://www.{rng.choice(['kompas.com','detik.com','tribunnews.com','liputan6.com','cnnindonesia.com'])}/read/2026/12/{rng.randint(1,28):02d}/{rng.randint(1000000,9999999)}/judul-berita-hari-ini-tentang-ekonomi-indonesia")
        elif k == 2:
            out.append(f"https://www.google.com/search?q={rng.choice(LEGIT_LONG_QUERIES)}")
        elif k == 3:
            vid = "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") for _ in range(11))
            out.append(f"https://www.youtube.com/watch?v={vid}")
        elif k == 4:
            out.append(f"https://github.com/{rng.choice(['python/cpython','golang/go','flutter/flutter'])}/issues/{rng.randint(1000,99999)}")
        elif k == 5:
            out.append(f"https://www.{rng.choice(['tokopedia.com','shopee.co.id'])}/search?st=product&q={rng.choice(LEGIT_LONG_QUERIES)}&page={rng.randint(1,9)}")
        elif k == 6:
            out.append(f"https://{rng.choice(['traveloka.com','tiket.com'])}/id-id/hotel/detail/{rng.randint(100000,999999)}/hotel-{rng.choice(['santika','swiss-belinn','aston'])}-jakarta")
        elif k == 7:
            out.append(f"https://www.{rng.choice(['kemenkeu.go.id','kemdikbud.go.id','itera.ac.id'])}/berita/{rng.randint(100,999)}/pengumuman-resmi-tahun-anggaran-2026")
        elif k == 8:
            out.append(f"https://stackoverflow.com/questions/{rng.randint(10000000,99999999)}/{rng.choice(LEGIT_LONG_SO_QUESTIONS)}")
        elif k == 9:
            out.append(f"https://www.{rng.choice(['amazon.com','ebay.com'])}/dp/{'B0' + ''.join(rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(8))}")
        elif k == 10:
            out.append(f"https://www.{rng.choice(['shopee.co.id','lazada.co.id','blibli.com'])}/search?keyword={rng.choice(['sepatu','laptop','tas','jam-tangan'])}&price={rng.randint(50000,5000000)}")
        elif k == 11:
            out.append(f"https://id.wikipedia.org/wiki/{rng.choice(['Proklamasi_Kemerdekaan_Indonesia','Sejarah_Indonesia','Pancasila'])}_{rng.randint(1945,2026)}")
        elif k == 12:
            out.append(f"https://www.{rng.choice(['tokopedia.com','bukalapak.com'])}/p/{rng.choice(['handphone','komputer','fashion'])}/{rng.choice(LEGIT_LONG_SLUGS)}-{d}")
        else:
            out.append(f"https://www.reddit.com/r/{rng.choice(['indonesia','programming','technology'])}/comments/{''.join(rng.choice('abcdefghijklmnopqrstuvwxyz0123456789') for _ in range(6))}/judul_diskusi_tentang_teknologi_2026/")
    return out
SHORT_PHISH_HOSTS = ["bca-login","login-bca","dana-secure","verify-ovo","gopay-update",
 "shopee-hadiah","netflix-verify","paypal-secure","apple-verify","bri-update",
 "google-secure","facebook-verify","whatsapp-verify","tokopedia-bonus","ovo-verifikasi",
 "mandiri-secure","bni-login","instagram-verify","microsoft-login","doku-secure",
 "bca-verifikasi","bri-login","dana-verify","ovo-secure","shopee-verify"]
def gen_short_phish(n=120):
    """Phishing PENDEK berbasis merek+kata pancingan, mayoritas HTTPS.
    Alasan: sintetis v1.4.0 phishing = host panjang ber-hyphen; model jadi
    mengandalkan panjang/host-hyphen dan buta terhadap phishing https pendek
    (pola umum di vercel/pages.dev/godaddysites). TIDAK memakai platform
    hold-out (a) — platform itu tetap tidak pernah masuk training."""
    out = []
    for i in range(n):
        h = rng.choice(SHORT_PHISH_HOSTS); t = rng.choice([".xyz",".top",".site",".online",".live",".click",".com"])
        sub = rng.choice(["", "www.", "secure.", "login."])
        pth = rng.choice(["/login","/verify","/claim","/secure/login",""])
        scheme = rng.choice(["https","https","https","http"])
        out.append(f"{scheme}://{sub}{h}{t}{pth}")
    return out
legit140 = gen_legit(); phish140 = gen_phish(); judol140 = gen_judol()
legit_long = gen_legit_long(); short_phish = gen_short_phish()
synth = pd.DataFrame({"URL": legit140 + phish140 + judol140 + LEGIT_DIGIT_AUGMENT + legit_long + short_phish,
                      "y": [0]*len(legit140) + [1]*(len(phish140)+len(judol140)) + [0]*(len(LEGIT_DIGIT_AUGMENT)+len(legit_long)) + [1]*len(short_phish)})
print(f"Sintetis v1.4.0: legit {len(legit140)+len(LEGIT_DIGIT_AUGMENT)}, "
      f"phishing {len(phish140)}, judol {len(judol140)}")
print(f"Augmentasi v1.5.0: legit panjang {len(legit_long)}, phishing pendek {len(short_phish)}")

# --- gabung: pool user + sintetis, dedup string URL ---
user_xy = pd.DataFrame({"URL": pool["URL"].astype(str).tolist(),
                        "y": (pool["ClassLabel"] == 0).astype(int).tolist(),
                        "src": "user"})
synth["src"] = "v140"
all_df = pd.concat([user_xy, synth], ignore_index=True)
before = len(all_df)
all_df = all_df.drop_duplicates(subset=["URL"], keep="first").copy()
print(f"Gabungan: {before} -> {len(all_df)} setelah dedup URL "
      f"(phishing {int(all_df['y'].sum())}, legit {int((all_df['y']==0).sum())})")

# --- trusted domains (aturan tambahan pasca-blocker false-positive 03:00 WIB) ---
# Alasan: model linear 26 fitur tidak bisa memisahkan URL legit SANGAT panjang
# ber-digit (artikel berita 75 karakter, pertanyaan StackOverflow 125 karakter
# yang bahkan ADA di data latih tapi tetap diskor ~1,0) dari phishing — sinyal
# panjang/digit di data user terlalu kuat. Aturan ini menambal kelemahan itu
# untuk domain yang sudah mapan, TANPA mengubah fitur/model (Dart tetap sama).
# Cocok HANYA bila host (tanpa awalan www.) SAMA PERSIS dengan daftar — subdomain
# TIDAK ikut tepercaya (mis. xxx.github.io / xxx.vercel.app tetap dinilai model).
# Platform konten-pengguna, pemendek URL, dan TLD mencurigakan SENGAJA dikeluarkan
# dari daftar meski masuk Tranco top-5000.
TRUSTED_EXCLUDE_PLATFORMS = {
    "vercel.app", "pages.dev", "netlify.app", "github.io", "gitbook.io", "wixsite.com",
    "godaddysites.com", "wordpress.com", "blogspot.com", "sites.google.com", "weebly.com",
    "squarespace.com", "jimdo.com", "webnode.com", "tumblr.com", "medium.com", "notion.site",
    "webflow.io", "herokuapp.com", "onrender.com", "glitch.me", "repl.co", "firebaseapp.com",
    "web.app", "azurewebsites.net", "cloudfront.net", "s3.amazonaws.com",
    "githubusercontent.com", "surge.sh", "000webhostapp.com", "infinityfreeapp.com",
}
from url_lexical_features import SHORTENERS  # noqa: E402
CURATED_ID_DOMAINS = [
    # bank
    "bca.co.id", "bri.co.id", "bankmandiri.co.id", "bni.co.id", "cimbniaga.co.id",
    "danamon.co.id", "permata.co.id", "bsi.co.id", "btn.co.id", "ocbc.co.id",
    "maybank.co.id", "panin.co.id", "mega.co.id", "btpn.co.id", "bjb.co.id",
    # e-commerce / layanan Indonesia
    "tokopedia.com", "shopee.co.id", "bukalapak.com", "lazada.co.id", "blibli.com",
    "zalora.co.id", "gojek.com", "traveloka.com", "tiket.com", "grab.com",
    "dana.id", "ovo.id", "gopay.co.id", "doku.com", "halodoc.com", "alodokter.com",
    "ruangguru.com", "telkomsel.com", "xl.co.id", "indosat.com", "tri.co.id",
    "smartfren.com", "pln.co.id",
    # berita Indonesia
    "kompas.com", "detik.com", "tribunnews.com", "liputan6.com", "cnnindonesia.com",
    "tempo.co", "kumparan.com", "idntimes.com", "antaranews.com",
    # pemerintah / kampus
    "kemenkeu.go.id", "kemdikbud.go.id", "kemkes.go.id", "polri.go.id", "pajak.go.id",
    "bpk.go.id", "itera.ac.id", "ui.ac.id", "ugm.ac.id", "itb.ac.id", "unpad.ac.id",
]
_tranco = [l.strip() for l in open(PROJECT / "data" / "tranco_top100k.txt") if l.strip()]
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
print(f"Trusted domains: {len(TRUSTED_DOMAINS)} (Tranco top-5000 minus {_n_excl} "
      f"platform/shortener/TLD + {len(CURATED_ID_DOMAINS)} kurasi ID)")
# sanity: tidak ada host hold-out (a) yang jadi trusted (exact match)
assert not any(_h in TRUSTED_SET for _h in hold_a["_host"].astype(str).tolist()), "hold-out (a) bocor ke trusted!"

# --- fitur leksikal (satu-satunya sumber kebenaran: url_lexical_features) ---
print("Hitung 26 fitur leksikal ...")
X = np.array([lexical_features(u_) for u_ in all_df["URL"].tolist()], dtype=float)
y = all_df["y"].to_numpy(dtype=int)
urls_all = all_df["URL"].tolist()

# --- probe sets (TIDAK masuk training; semua URL probe dicek tidak ada di all_df) ---
JUDOL_PROBE = [  # 10 dari v1.4.0 + 5 baru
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
LEGIT_PROBE = [  # 10 probe legit (kriteria lolos; termasuk URL probe independen 03:00 WIB)
 "https://www.google.com/search?q=jadwal+kereta+2026",
 "https://www.tokopedia.com/sepatu-nike-air-max-12345678",
 "https://www.shopee.co.id/search?keyword=sepatu&price=100000",
 "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
 "https://en.wikipedia.org/wiki/Indonesia",
 "https://www.kompas.com/tren/read/2026/12/09/083000065/judul-berita-hari-ini",
 "https://github.com/python/cpython/issues/123456",
 "https://www.google.com", "https://www.bca.co.id", "https://www.gojek.com"]
overlap_j = set(JUDOL_PROBE) & set(urls_all)
print(f"Probe judol yang bocor ke training: {len(overlap_j)} -> {overlap_j}")
assert not overlap_j, "probe judol bocor ke training!"
assert not any((_h[4:] if _h.startswith("www.") else _h) in TRUSTED_SET
               for _h in [urlparse(u_).hostname or "" for u_ in JUDOL_PROBE]), "probe judol masuk trusted!"
overlap_l7 = set(LEGIT_PROBE[:7]) & set(urls_all)
print(f"Probe legit non-homepage yang bocor ke training: {len(overlap_l7)} -> {overlap_l7}")
assert not overlap_l7, "probe legit bocor ke training!"
overlap_l = set(LEGIT_PROBE) & set(urls_all)
print(f"Probe legit yang SAMA PERSIS dgn baris latih: {len(overlap_l)} (diharapkan: "
      f"homepage domain besar memang contoh legit di training; probe legit hanya "
      f"sanity check, bukan ukuran generalisasi)")
# hold-out (a) juga tidak boleh ada di training (sudah di-drop dari pool)
assert not set(hold_a["URL"].astype(str)) & set(urls_all), "hold-out (a) bocor!"

Xtr, Xte, ytr, yte, utr, ute = train_test_split(
    X, y, urls_all, test_size=0.2, random_state=42, stratify=y)
print(f"Train {len(Xtr)} / test {len(Xte)} (80/20 stratified seed 42)")

def _trusted_host(url: str) -> str:
    h = _host(url)
    return h[4:] if h.startswith("www.") else h


def apply_boost_only(urls, probs):
    """Hanya rule boost judol (dipakai metrik test & hold-out, sama seperti v2/v3-run-1)."""
    out = []
    for u_, p in zip(urls, probs):
        h = u_.lower()
        if any(w in h for w in JUDOL_WORDS) and (
                any(t in h for t in SUSPICIOUS_TLDS) or u_.lower().startswith("http://")):
            p = max(p, 0.78)
        out.append(p)
    return np.array(out)


def apply_rules(urls, probs):
    """Pipeline deployed (urutan PENTING, sama persis yang harus diterapkan Dart):
    skor model -> trusted cap (host tepercaya: p maks 0.10) -> judol boost (min 0.78).
    Host tepercaya tidak pernah mengandung kata judol, jadi urutan cap-vs-boost
    tidak pernah bertabrakan."""
    out = []
    for u_, p in zip(urls, probs):
        if _trusted_host(u_) in TRUSTED_SET:
            p = min(p, TRUSTED_MAX_P)
        h = u_.lower()
        if any(w in h for w in JUDOL_WORDS) and (
                any(t in h for t in SUSPICIOUS_TLDS) or u_.lower().startswith("http://")):
            p = max(p, 0.78)
        out.append(p)
    return np.array(out)


apply_judol_boost = apply_boost_only  # alias lama (dipakai url_eval: test & hold-out)

def url_eval(name, clf):
    clf.fit(Xtr, ytr)
    prob = clf.predict_proba(Xte)[:, 1]
    prob_b = apply_judol_boost(ute, prob)
    pred = (prob_b >= 0.5).astype(int)
    m = {"model": name,
         "accuracy": round(float(accuracy_score(yte, pred)), 4),
         "precision": round(float(precision_score(yte, pred, zero_division=0)), 4),
         "recall": round(float(recall_score(yte, pred, zero_division=0)), 4),
         "f1": round(float(f1_score(yte, pred, zero_division=0)), 4),
         "confusion_matrix": confusion_matrix(yte, pred).tolist()}
    cv = cross_val_score(clf, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="f1")
    m["cv_f1_mean"] = round(float(cv.mean()), 4); m["cv_f1_std"] = round(float(cv.std()), 4)
    # --- hold-out (a): phishing https modern (label=1 phishing) ---
    Xa = np.array([lexical_features(u_) for u_ in hold_a["URL"].astype(str).tolist()], dtype=float)
    pa = apply_judol_boost(hold_a["URL"].astype(str).tolist(), clf.predict_proba(Xa)[:, 1])
    lab_a = ["Berbahaya" if p >= 0.70 else ("Waspada" if p >= 0.40 else "Aman") for p in pa]
    m["holdout_modern_https"] = {
        "n": int(len(hold_a)),
        "recall_bukan_aman": round(float(np.mean([l != "Aman" for l in lab_a])), 4),
        "recall_berbahaya": round(float(np.mean([l == "Berbahaya" for l in lab_a])), 4),
        "mean_prob": round(float(pa.mean()), 4),
        "per_platform": {p: (lambda rows_p, probs_p: {
                              "n": int(len(rows_p)),
                              "recall_bukan_aman": round(float(np.mean([l != "Aman" for l in rows_p])), 4) if rows_p else None,
                              "mean_prob": round(float(np.mean(probs_p)), 4) if rows_p else None})(
                                  [l for h, l in zip(hold_a["_host"], lab_a) if p in h],
                                  [pp for h, pp in zip(hold_a["_host"], pa) if p in h])
                         for p in PLATFORMS},
    }
    # --- subset test: https non-IP phishing & IP phishing (bias check) ---
    ute_s = pd.Series(ute)
    https_nonip = ute_s.str.startswith("https://") & (~ute_s.str.contains(r"://\d+\.\d+\.\d+\.\d+"))
    for nm, mask in [("https_nonip_phishing_in_test", (yte == 1) & https_nonip.to_numpy()),
                     ("ip_phishing_in_test", (yte == 1) & (~https_nonip.to_numpy()))]:
        if mask.sum():
            m[nm] = {"n": int(mask.sum()),
                     "recall": round(float(recall_score(yte[mask], pred[mask], zero_division=0)), 4)}
    # --- probe judol (15) + legit (10): catat skor MENTAH model dan FINAL (setelah rules) ---
    def _probe(url_list, expect_phish):
        rows = []
        for u_ in url_list:
            p_raw = float(clf.predict_proba(
                np.array([lexical_features(u_)], dtype=float))[:, 1][0])
            p = float(apply_rules([u_], [p_raw])[0])
            lab = "Berbahaya" if p >= 0.70 else ("Waspada" if p >= 0.40 else "Aman")
            lab_raw = "Berbahaya" if p_raw >= 0.70 else ("Waspada" if p_raw >= 0.40 else "Aman")
            ok = (lab != "Aman") if expect_phish else (lab == "Aman")
            ok_raw = (lab_raw != "Aman") if expect_phish else (lab_raw == "Aman")
            rows.append({"url": u_, "probability_raw": round(p_raw, 4), "probability": round(p, 4),
                         "label": lab, "label_raw": lab_raw, "pass": bool(ok), "pass_raw": bool(ok_raw)})
        return rows
    m["probe_judol"] = _probe(JUDOL_PROBE, True)
    m["probe_legit"] = _probe(LEGIT_PROBE, False)
    m["probe_judol_pass"] = f"{sum(r['pass'] for r in m['probe_judol'])}/{len(m['probe_judol'])}"
    m["probe_legit_pass"] = f"{sum(r['pass'] for r in m['probe_legit'])}/{len(m['probe_legit'])}"
    m["probe_legit_pass_raw"] = f"{sum(r['pass_raw'] for r in m['probe_legit'])}/{len(m['probe_legit'])}"
    print(name, {k: v for k, v in m.items() if k not in ("probe_judol", "probe_legit", "holdout_modern_https")})
    print("  hold-out (a):", m["holdout_modern_https"]["recall_bukan_aman"],
          "bukan-Aman /", m["holdout_modern_https"]["recall_berbahaya"], "Berbahaya;",
          "mean p =", m["holdout_modern_https"]["mean_prob"])
    print(f"  probe judol {m['probe_judol_pass']}  legit {m['probe_legit_pass']} "
          f"(mentah/model saja: {m['probe_legit_pass_raw']})")
    return clf, m

lr, lr_m = url_eval("LogisticRegression",
                    LogisticRegression(max_iter=1000, C=1.0, class_weight="balanced", random_state=42))
rf, rf_m = url_eval("RandomForest",
                    RandomForestClassifier(n_estimators=30, max_depth=8, random_state=42,
                                           class_weight="balanced", n_jobs=-1))
# PILIH RF (bukan LR): selisih F1 TIDAK kecil (LR 0,9619 vs RF 0,9886) dan RF jauh
# lebih baik pada phishing https non-IP (recall 0,95 vs 0,70) — kelas yang paling
# penting untuk aplikasi. Eksperimen: RF 100/50/30 pohon F1 0,9890/0,9887/0,9886 —
# 30 pohon kehilangan 0,0004 F1 tapi JSON pohon hanya ~144KB (vs ~494KB).
# Depth 6 terlalu dangkal (F1 0,9735, legit mentah 4/10). Lihat /tmp/exp_rf.py.
best_url = "RandomForest"
print(f"URL: LR f1={lr_m['f1']} RF f1={rf_m['f1']} -> pilih {best_url} "
      f"(selisih F1 {abs(lr_m['f1']-rf_m['f1']):.4f}, RF menang besar di recall https-nonip)")
clf_url = rf


def export_rf_trees(rf_model):
    """Ekspor pohon sklearn ke JSON (format yang bisa ditraversal Dart/Python).
    Per pohon: feature[], threshold[], left[], right[], value[][2].
    Daun: feature == -2. value[node] = [n_legit, n_phish] (bobot class_weight).
    p pohon = n_phish / (n_legit + n_phish); p model = rata-rata antar pohon."""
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
                     "count": len(TRUSTED_DOMAINS),
                     "excluded_platforms": sorted(TRUSTED_EXCLUDE_PLATFORMS)},
    "thresholds": {"aman_max": 0.40, "berbahaya_min": 0.70},
    "risk_levels": {"rendah_max": 0.30, "sedang_max": 0.50, "tinggi_max": 0.70},
    "note": ("RandomForest 30 pohon, max_depth 8. Skor: tiap pohon ditraversal dari node 0 "
             "(feature[node]==-2 berarti daun; ke kiri bila fitur <= threshold, bila tidak "
             "ke kanan); p_pohon = value[daun][1] / (value[daun][0]+value[daun][1]); "
             "p = rata-rata p_pohon. Lalu trusted cap (host tepercaya -> p maks 0.10); "
             "lalu rule boost judol (p min 0.78). Sama persis di Python dan Dart — DART "
             "WAJIB mengimplementasikan traversal pohon + trusted_domains + trusted_rule "
             "dari JSON ini (lihat scripts/verify_offline_json.py sebagai referensi). "
             "v3 dilatih dari dataset URL user (101.218, IP phishing di-cap 15.000) + leksikal "
             "v1.4.0 (1.310) + augmentasi legit panjang 1.500 + phishing pendek 120."),
}
(ASSETS / "url_model_v3.json").write_text(json.dumps(url_payload, ensure_ascii=False, indent=2), encoding="utf-8")
(PROJECT / "models" / "url_model_v3.json").write_text(json.dumps(url_payload, ensure_ascii=False, indent=2), encoding="utf-8")

# --- validasi round-trip: skor JSON yang diekspor HARUS sama dengan sklearn ---
def rf_json_proba(payload, feats_row):
    ps = []
    for t in payload["trees"]:
        node = 0
        while t["feature"][node] != -2:
            node = t["left"][node] if feats_row[t["feature"][node]] <= t["threshold"][node] else t["right"][node]
        v0, v1 = t["value"][node]
        ps.append(v1 / (v0 + v1) if (v0 + v1) > 0 else 0.0)
    return float(np.mean(ps))

_reload = json.loads((ASSETS / "url_model_v3.json").read_text(encoding="utf-8"))
_idx = np.random.RandomState(42).choice(len(Xte), size=min(2000, len(Xte)), replace=False)
_diffs = [abs(rf_json_proba(_reload, Xte[i]) - float(clf_url.predict_proba(Xte[i:i + 1])[:, 1][0])) for i in _idx]
roundtrip = {"n_checked": int(len(_idx)),
             "max_abs_diff_json_vs_sklearn": round(float(np.max(_diffs)), 6),
             "mean_abs_diff": round(float(np.mean(_diffs)), 6)}
print("Round-trip JSON vs sklearn:", roundtrip)
assert roundtrip["max_abs_diff_json_vs_sklearn"] < 0.01, "JSON pohon TIDAK sama dengan sklearn!"
metrics_url = {
    "system": "URL lexical v3 (offline)", "version": "v3",
    "dataset": {
        "user_file": "data/user/url_features_extracted1_1_10xz.csv",
        "user_rows_raw": 101219, "user_rows_clean": int(len(u)),
        "user_label_counts": {"phishing_ClassLabel0": 63678, "legit_ClassLabel1": 37540},
        "user_ip_phishing_total": 49079, "user_ip_phishing_cap": IP_CAP,
        "holdout_modern_https_n": int(len(hold_a)),
        "trusted_domains_count": len(TRUSTED_DOMAINS),
        "trusted_domains_source": ("Tranco top-5000 minus platform konten-pengguna / "
                                   "pemendek URL / TLD mencurigakan + kurasi domain Indonesia"),
        "trusted_rule_max_probability": TRUSTED_MAX_P,
        "v140_synthetic_rows": int(len(synth)),
        "v150_augmentation": {"legit_panjang_berdigit": int(len(legit_long)),
                              "phishing_pendek_https": int(len(short_phish)),
                              "alasan": ("Koreksi bias panjang/digit: legit latih hampir semua "
                                         "homepage pendek, model belajar url_len->phishing "
                                         "(koef +18,6) sampai URL produk/pencarian legit ikut "
                                         "Berbahaya; phishing pendek merek+keyword menaikkan "
                                         "bobot brand_mismatch/kw_phishing untuk phishing https "
                                         "modern. BUKAN dari URL probe; probe tetap terpisah.")},
        "combined_rows": int(len(all_df)),
        "combined_phishing": int(all_df["y"].sum()), "combined_legit": int((all_df["y"] == 0).sum()),
        "split": "80/20 stratified seed 42",
        "column_recheck_mismatch_n20000": mism,
        "honest_note": ("Dataset user didominasi URL malware berbasis IP (77% phishing) dan "
                        "https hampir memisahkan sempurna (legit 99,99% https, phishing 5,5% https). "
                        "IP phishing di-cap 15.000 dan phishing https modern di platform gratis "
                        "di-hold-out, tapi bias https/digit tetap ada di data latih. "
                        "Akurasi di sini BUKAN akurasi di dunia nyata."),
    },
    "feature_names": FEATURE_NAMES,
    "best_model": best_url,
    "models": {"LogisticRegression": lr_m, "RandomForest": rf_m},
    "roundtrip_json_vs_sklearn": roundtrip,
    "probe_judol_15": rf_m["probe_judol"], "probe_legit_10": rf_m["probe_legit"],
    "export": "mobile/assets/models/url_model_v3.json (+ models/url_model_v3.json)",
}
(RES / "url_metrics_v3.json").write_text(json.dumps(metrics_url, ensure_ascii=False, indent=2), encoding="utf-8")
with open(RES / "url_v3_comparison.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["model", "accuracy", "precision", "recall", "f1",
                                      "cv_f1_mean", "cv_f1_std", "holdout_modern_https_recall_bukan_aman",
                                      "holdout_modern_https_recall_berbahaya", "probe_judol_pass", "probe_legit_pass",
                                      "probe_legit_pass_raw"])
    w.writeheader()
    for m in (lr_m, rf_m):
        w.writerow({"model": m["model"], "accuracy": m["accuracy"], "precision": m["precision"],
                    "recall": m["recall"], "f1": m["f1"], "cv_f1_mean": m["cv_f1_mean"],
                    "cv_f1_std": m["cv_f1_std"],
                    "holdout_modern_https_recall_bukan_aman": m["holdout_modern_https"]["recall_bukan_aman"],
                    "holdout_modern_https_recall_berbahaya": m["holdout_modern_https"]["recall_berbahaya"],
                    "probe_judol_pass": m["probe_judol_pass"], "probe_legit_pass": m["probe_legit_pass"],
                    "probe_legit_pass_raw": m["probe_legit_pass_raw"]})
print("URL v3 selesai ->", ASSETS / "url_model_v3.json")

# ========================================================= PESAN v3 ====
print("=" * 60); print("Pesan v3")
from message_detection.text_features import HANDCRAFTED_NAMES, clean_text, INDONESIAN_STOPWORDS, TRIGGER_GROUPS  # noqa: E402
from message_detection.train_message_model import build_pipeline, evaluate, export_json, CLASSES  # noqa: E402
from sklearn.linear_model import LogisticRegression as LR2  # noqa: E402
from sklearn.naive_bayes import MultinomialNB  # noqa: E402
from sklearn.svm import LinearSVC  # noqa: E402
from sklearn.calibration import CalibratedClassifierCV  # noqa: E402

v2 = pd.read_csv(PROJECT / "message_detection" / "data" / "messages_id_v2.csv")
print(f"v2: {len(v2)} baris {v2['label'].value_counts().to_dict()}")
su = pd.read_csv(PROJECT / "data" / "user" / "dataset_phishing_sms_indo_0_l49x.csv")
print(f"user: {len(su)} baris (label 0={int((su['label']==0).sum())}, 1={int((su['label']==1).sum())})")

def map_user_label(r):
    if r["label"] == 0:
        # email normal -> aman; SMS promo Telkomsel -> spam (definisi app: promo = spam)
        return "aman" if r["sumber"] == "kaggle_email_indo" else "spam"
    sub = str(r["sub_kategori"])
    if "phishing_url" in sub or "minta_data" in sub:
        return "phishing"
    return "scam"  # berhadiah/pinjaman/urgensi/sosial_eng/lainnya tanpa phishing_url

su["label4"] = su.apply(map_user_label, axis=1)
print("User -> 4 kelas:", su["label4"].value_counts().to_dict())

# --- cek konflik label: teks sama (normalisasi & clean_text), label berbeda ---
v2n = v2[["text", "label"]].copy(); v2n["norm"] = v2n["text"].astype(str).str.lower().str.strip()
v2n["ct"] = v2n["text"].astype(str).apply(clean_text)
sun = su[["teks", "label4"]].copy(); sun["norm"] = sun["teks"].astype(str).str.lower().str.strip()
sun["ct"] = sun["teks"].astype(str).apply(clean_text)
conflicts = {}
for key in ("norm", "ct"):
    mrg = v2n[[key, "label"]].rename(columns={"label": "label_v2"}).merge(
        sun[[key, "label4"]].rename(columns={"label4": "label_user"}), on=key, how="inner")
    bad = mrg[mrg["label_v2"] != mrg["label_user"]]
    conflicts[key] = {"teks_sama_total": int(len(mrg)), "label_berbeda": int(len(bad))}
print("Konflik v2 vs user:", conflicts)
# duplikat dalam gabungan (setelah mapping) dengan label berbeda
comb_chk = pd.concat([v2n[["norm", "label"]].rename(columns={"label": "lab"}),
                      sun[["norm", "label4"]].rename(columns={"label4": "lab"})])
g = comb_chk.groupby("norm")["lab"].nunique()
print("Teks ternormalisasi dgn >1 label di gabungan:", int((g > 1).sum()))

# --- addon v3.1: perbaikan false-positive dari probe independen ---
# Probe independen menemukan 2 false-positive harian: notifikasi OTP legit
# (GoPay) dan notifikasi paket legit (JNE) ikut terdeteksi phishing, plus
# varian "papa minta pulsa" lolos sebagai spam (bukan scam) dan pesan bansos
# "klik link" (frasa yang tidak ada di v2) ikut terdeteksi spam. Addon 47 baris
# kurasi (OTP legit 15, paket legit 12, papa/bapak pulsa scam 8, transfer
# legit 6, bansos scam 6) — semuanya VARIAN, bukan pesan probe itu sendiri
# (kode/nomor/nama/angka berbeda), supaya probe independen tetap tidak
# terlihat training.
addon = pd.read_csv(PROJECT / "message_detection" / "data" / "messages_id_v3_addon.csv")
print(f"addon v3.1: {len(addon)} baris {addon['label'].value_counts().to_dict()}")
df = pd.DataFrame({"text": v2["text"].astype(str).tolist() + su["teks"].astype(str).tolist() + addon["text"].astype(str).tolist(),
                   "label": v2["label"].tolist() + su["label4"].tolist() + addon["label"].tolist()})
print(f"Gabungan pesan v3: {len(df)} baris {df['label'].value_counts().to_dict()}")
X = df["text"].tolist(); y = df["label"].tolist()
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
print(f"Train {len(Xtr)} / test {len(Xte)} (80/20 stratified seed 42)")

cands = {"LogisticRegression": LR2(max_iter=1000, C=1.0, random_state=42),
         "MultinomialNB": MultinomialNB(alpha=0.1),
         "LinearSVC_calibrated": CalibratedClassifierCV(LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3)}
results = {}; pipes = {}
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
for name, clf in cands.items():
    pipe = build_pipeline(clf); pipe.fit(Xtr, ytr); pipes[name] = pipe
    m = evaluate(pipe, Xte, yte)
    cv_scores = cross_val_score(
        build_pipeline(type(clf)(**clf.get_params()) if name != "LinearSVC_calibrated"
                       else CalibratedClassifierCV(LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3)),
        X, y, cv=cv, scoring="f1_macro")
    m["cv_f1_mean"] = round(float(cv_scores.mean()), 4); m["cv_f1_std"] = round(float(cv_scores.std()), 4)
    results[name] = m
    print(name, {k: m[k] for k in ("accuracy", "f1_macro", "cv_f1_mean", "cv_f1_std")})
best_msg = max(results, key=lambda n: (results[n]["f1_macro"], results[n]["accuracy"]))
print("Pesan terbaik:", best_msg)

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

export_json(pipe, best_msg, PROJECT / "message_detection" / "models" / "message_model_v3.json")
import shutil
shutil.copy(PROJECT / "message_detection" / "models" / "message_model_v3.json",
            ASSETS / "message_model_v3.json")
for dest in [PROJECT / "message_detection" / "models" / "message_model_v3.json",
             ASSETS / "message_model_v3.json"]:
    p = json.loads(dest.read_text(encoding="utf-8"))
    p["format"] = "message-model-json-v3"
    p["stopwords"] = sorted(INDONESIAN_STOPWORDS)
    p["trigger_groups"] = {k: v for k, v in TRIGGER_GROUPS.items()}
    p["handcrafted_names"] = HANDCRAFTED_NAMES
    dest.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    print("ditambah stopwords/trigger ->", dest, len(p["vocabulary"]), "vocab")

payload_msg = {
    "system": "Message Detection v3", "language": "id", "version": "v3",
    "dataset": {
        "v2_file": "message_detection/data/messages_id_v2.csv", "v2_rows": int(len(v2)),
        "v2_label_counts": {c: int((v2["label"] == c).sum()) for c in CLASSES},
        "user_file": "data/user/dataset_phishing_sms_indo_0_l49x.csv", "user_rows": int(len(su)),
        "user_label_map": ("label 0 + kaggle_email_indo -> aman; label 0 + yudiwbs_gist -> spam; "
                           "label 1 + sub_kategori mengandung phishing_url/minta_data -> phishing; "
                           "label 1 lainnya -> scam"),
        "user_mapped_counts": {c: int((su["label4"] == c).sum()) for c in CLASSES},
        "addon_file": "message_detection/data/messages_id_v3_addon.csv", "addon_rows": int(len(addon)),
        "addon_label_counts": {c: int((addon["label"] == c).sum()) for c in CLASSES},
        "addon_note": ("Perbaikan false-positive probe independen: OTP legit 15, paket legit 12, "
                       "papa/bapak pulsa scam 8, transfer legit 6, bansos scam 6 — varian, "
                       "BUKAN pesan probe."),
        "combined_rows": int(len(df)),
        "combined_label_counts": {c: int((df["label"] == c).sum()) for c in CLASSES},
        "label_conflicts_v2_vs_user": conflicts,
        "split": "80/20 stratified seed 42", "train_rows": len(Xtr), "test_rows": len(Xte),
        "tfidf_note": ("TF-IDF dilatih di atas clean_text(teks) — BUKAN teks_processed CSV user "
                       "(stemming Sastrawi, Jaccard token vs clean_text 0,43; tidak bisa "
                       "direproduksi Dart). 12 fitur buatan dari teks asli, sama seperti v2."),
        "honest_note": ("Dataset gabungan = kurasi/sintetis v2 + SMS/email nyata user "
                        "(kaggle_email_indo + SMS Telkomsel yudiwbs_gist). BUKAN korpus SMS "
                        "acak dunia nyata; metrik hanya mengukur pola data ini."),
    },
    "best_model": best_msg, "models": results,
    "probe_tests": probe_rows,
    "probe_pass": f"{sum(r['pass'] for r in probe_rows)}/{len(probe_rows)}",
    "export": "mobile/assets/models/message_model_v3.json (format v3: + stopwords + trigger_groups)",
}
(RES / "message_metrics_v3.json").write_text(json.dumps(payload_msg, ensure_ascii=False, indent=2), encoding="utf-8")
with open(RES / "message_model_v3_comparison.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["model", "accuracy", "precision_macro", "recall_macro",
                                      "f1_macro", "cv_f1_mean", "cv_f1_std"])
    w.writeheader()
    for n, m in results.items():
        w.writerow({"model": n, **{k: m[k] for k in w.fieldnames if k != "model"}})
print("SELESAI v1.5.0 training")
