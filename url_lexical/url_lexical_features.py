"""Fitur LEKSIKAL URL saja (dari string URL, tanpa fetch/WHOIS/DNS/SSL).

Dipakai di DUA tempat dengan rumus yang SAMA PERSIS:
  - Python: scripts/train_url_lexical.py (training) + notebook Colab
  - Dart: mobile/lib/services/local_ml_service.dart (inferensi offline di HP)

Kenapa leksikal saja? Model server v1 (RandomForest 30 fitur UCI) butuh
extractor yang fetch halaman + WHOIS + DNS — itu tidak bisa jalan offline
di HP. Model leksikal hanya membaca huruf-huruf URL-nya, jadi bisa jalan
100% di HP tanpa internet dan tanpa backend.

Fitur (26, urutan PENTING — jangan diubah tanpa melatih ulang):
 0 url_len_div100      panjang URL / 100 (dibatasi maks 2.0)
 1 host_len_div50      panjang host / 50 (maks 2.0)
 2 dots_host           jumlah titik di host
 3 hyphens_host        jumlah '-' di host
 4 digits_url_div10    jumlah digit di URL / 10 (maks 2.0)
 5 has_ip              host berupa IP (1/0)
 6 has_at              ada '@' di URL
 7 is_http             skema http (bukan https)
 8 has_port            ada port non-standar
 9 num_subdomains      jumlah subdomain (titik host - 1)
10 suspicious_tld      TLD .tk/.xyz/.top/.click/.live/.buzz/.site/.online/.club/.fun/.win/.bet/.shop/.cc/.icu
11 has_shortener       bit.ly/tinyurl/s.id/t.co/cutt.ly/dll
12 has_punycode        ada 'xn--'
13 host_long           host > 30 karakter
14 url_long            URL > 75 karakter
15 kw_judol            ada kata slot/gacor/togel/judol/maxwin/rtp/scatter/depo/jackpot/casino/poker
16 kw_phishing         ada kata login/verify/verifikasi/secure/update/confirm/account/signin/free/bonus/claim/hadiah
17 brand_mismatch      ada nama merek (bca/bri/bank/google/dana/ovo/gopay/shopee/tokopedia/paypal/netflix/apple) tapi host BUKAN domain resmi merek itu
18 has_underscore      ada '_' di URL
19 has_percent         ada '%xx' encoding
20 digits_host         ada digit di host
21 host_has_judol      kata judol ada DI HOST (lebih kuat dari di path)
22 path_has_login      path mengandung login/verify/secure
23 num_words_host      jumlah kata (dipisah '-' dan '.') di host / 10
24 tld_len             panjang TLD
25 query_long          panjang query string / 50

Label: 1 = phishing/judol, 0 = legit.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

FEATURE_NAMES = [
    "url_len_div100", "host_len_div50", "dots_host", "hyphens_host",
    "digits_url_div10", "has_ip", "has_at", "is_http", "has_port",
    "num_subdomains", "suspicious_tld", "has_shortener", "has_punycode",
    "host_long", "url_long", "kw_judol", "kw_phishing", "brand_mismatch",
    "has_underscore", "has_percent", "digits_host", "host_has_judol",
    "path_has_login", "num_words_host", "tld_len", "query_long",
]

SUSPICIOUS_TLDS = {".tk", ".xyz", ".top", ".click", ".live", ".buzz", ".site",
                   ".online", ".club", ".fun", ".win", ".bet", ".shop", ".cc", ".icu",
                   ".ml", ".ga", ".cf", ".gq"}
SHORTENERS = {"bit.ly", "tinyurl.com", "goo.gl", "t.co", "ow.ly", "is.gd",
              "buff.ly", "adf.ly", "shorte.st", "cutt.ly", "rb.gy", "s.id",
              "shorturl.at"}
JUDOL_WORDS = ["slot", "gacor", "togel", "judol", "maxwin", "rtp", "scatter",
               "depo", "jackpot", "casino", "poker", "sabung", "parlay"]
PHISH_WORDS = ["login", "verify", "verifikasi", "secure", "update", "confirm",
               "account", "signin", "free", "bonus", "claim", "hadiah", "aman",
               "resmi", "terpercaya"]
BRANDS = ["bca", "bri", "mandiri", "bni", "bank", "google", "facebook",
          "instagram", "whatsapp", "dana", "ovo", "gopay", "shopee",
          "tokopedia", "paypal", "netflix", "apple", "microsoft", "doku"]
OFFICIAL_SUFFIX = (".co.id", ".com", ".id", ".net", ".org")

IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def _has_word(text: str, words) -> int:
    return 1 if any(w in text for w in words) else 0


def lexical_features(url: str) -> list[float]:
    u = (url or "").strip().lower()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    try:
        p = urlparse(u)
    except Exception:
        p = urlparse("https://invalid/")
    host = (p.hostname or "").lower()
    path = (p.path or "").lower()
    query = (p.query or "").lower()
    dots = host.count(".")
    tld = "." + host.rsplit(".", 1)[-1] if "." in host else ""
    # domain resmi: host == merek.com / merek.co.id, atau berakhiran itu
    brand_hit = any(b in host for b in BRANDS)
    official = False
    if brand_hit:
        for b in BRANDS:
            if host == f"{b}.com" or host.endswith(f".{b}.com") or \
               host == f"{b}.co.id" or host.endswith(f".{b}.co.id") or \
               host == f"{b}.id" or host.endswith(f".{b}.id"):
                official = True
    return [
        min(len(u) / 100.0, 2.0),
        min(len(host) / 50.0, 2.0),
        float(dots),
        float(host.count("-")),
        min(sum(c.isdigit() for c in u) / 10.0, 2.0),
        1.0 if IP_RE.match(host) else 0.0,
        1.0 if "@" in u else 0.0,
        1.0 if p.scheme == "http" else 0.0,
        1.0 if p.port not in (None, 80, 443) else 0.0,
        float(max(dots - 1, 0)),
        1.0 if tld in SUSPICIOUS_TLDS else 0.0,
        1.0 if any(host == s or host.endswith("." + s) for s in SHORTENERS) else 0.0,
        1.0 if "xn--" in host else 0.0,
        1.0 if len(host) > 30 else 0.0,
        1.0 if len(u) > 75 else 0.0,
        float(_has_word(u, JUDOL_WORDS)),
        float(_has_word(u, PHISH_WORDS)),
        1.0 if (brand_hit and not official) else 0.0,
        1.0 if "_" in u else 0.0,
        1.0 if re.search(r"%[0-9a-f]{2}", u) else 0.0,
        1.0 if any(c.isdigit() for c in host) else 0.0,
        float(_has_word(host, JUDOL_WORDS)),
        float(_has_word(path, ["login", "verify", "secure", "signin"])),
        min(len(re.split(r"[-.]", host)) / 10.0, 2.0),
        float(len(tld)),
        min(len(query) / 50.0, 2.0),
    ]


def reasons_for(url: str, feats: list[float]) -> list[str]:
    """Alasan Bahasa Indonesia dari fitur yang aktif (untuk UI)."""
    u = (url or "").lower()
    host = urlparse(u if u.startswith("http") else "https://" + u).hostname or ""
    out: list[str] = []
    if feats[5]: out.append("Alamat memakai angka IP, bukan nama domain.")
    if feats[6]: out.append('Mengandung karakter "@" yang bisa menyembunyikan alamat asli.')
    if feats[7]: out.append("Tidak menggunakan HTTPS.")
    if feats[10]: out.append("Menggunakan akhiran domain yang sering disalahgunakan untuk phishing/judol.")
    if feats[11]: out.append("Memakai layanan pemendek URL — tujuan asli tersembunyi.")
    if feats[15] or feats[21]: out.append("Mengandung kata kunci judi online (slot/gacor/togel/maxwin) di alamatnya.")
    if feats[16]: out.append("Mengandung kata pancingan (login/verify/bonus/hadiah) di alamatnya.")
    if feats[17]: out.append("Mengandung nama bank/merek terkenal tetapi bukan domain resminya.")
    if feats[3] >= 3: out.append("Domain mengandung banyak tanda hubung (-).")
    if feats[2] >= 3: out.append("Memiliki terlalu banyak subdomain.")
    if feats[13]: out.append("Nama domain sangat panjang.")
    if feats[14]: out.append("Alamat URL sangat panjang.")
    if not out:
        out.append("Tidak ditemukan ciri leksikal mencurigakan yang kuat dari alamat URL.")
    return out
