"""Ekstraktor fitur URL -> 30 fitur dataset UCI Phishing Websites (v2).

Versi 2 — fetch konten + WHOIS + DNS (2026-12-02).
Versi 1 (`feature_extractor_v1.py`, fungsi `extract_features`) hanya memakai
string URL saja, sehingga 17/30 fitur selalu 0 dan tes live 2026-12-02
memberi probabilitas ~0,45-0,46 ("Waspada") untuk google.com MAUPUN untuk
contoh phishing — model tidak bisa membedakan keduanya.

Versi 2 mengisi 13 dari 17 fitur yang dulu 0:
- WHOIS (python-whois, port 43) + fallback RDAP via HTTPS (rdap.org):
  `age_of_domain`, `Domain_registeration_length`.
- DNS (dnspython) + fallback DNS-over-HTTPS (dns.google): `DNSRecord`.
- Verifikasi sertifikat SSL via HEAD request (verify=True, memakai proxy
  VM — socket TLS langsung diblokir sandbox): `SSLfinal_State` (dulu 0
  untuk https).
- Fetch konten halaman (requests + BeautifulSoup, maks 2 MB, maks 3 redirect,
  TIDAK mengeksekusi JavaScript): `Favicon`, `Request_URL`, `URL_of_Anchor`,
  `Links_in_tags`, `SFH`, `on_mouseover`, `RightClick`, `popUpWidnow`,
  `Iframe`, plus `Redirect` (jumlah redirect HTTP sebenarnya).
- Daftar Tranco top-100k lokal (`data/tranco_top100k.txt`): `web_traffic`.

Yang TETAP 0 (4 fitur) — tidak ada sumber gratis yang andal tanpa API key:
`Page_Rank`, `Google_Index`, `Links_pointing_to_page`, `Statistical_report`.
Lihat `V2_LIMITATIONS` dan `backend/README.md`.

CATATAN LINGKUNGAN (jujur, hasil pengujian 2026-12-02 di VM ini):
- Port 43 (WHOIS) DIBLOKIR: koneksi ke whois.iana.org di-reset
  (ConnectionResetError). Karena itu python-whois selalu gagal di VM ini
  dan fallback RDAP-HTTPS yang benar-benar dipakai.
- Port 53 (DNS langsung) DIBLOKIR: dnspython mendapat
  "Operation not permitted" dari nameserver. Fallback DoH (dns.google)
  yang benar-benar dipakai. `socket.getaddrinfo` TIDAK BOLEH dipakai
  untuk memeriksa keberadaan domain di VM ini: resolver VM mengembalikan
  IP palsu berurutan (198.18.66.x) bahkan untuk domain yang tidak ada.
- Fetch HTTP(S) lewat proxy VM berfungsi normal (google.com 200).

Nilai fitur mengikuti UCI: -1 = ciri phishing, 1 = ciri legitimate,
0 = netral / tidak diketahui. Urutan fitur mengikuti
`models/feature_names.json`.

`extract_features()` (v1, URL-only) TETAP ADA untuk kompatibilitas dan
untuk mode cepat (`?fetch=0`). `extract_features_full()` adalah default
baru yang dipakai `app.py`.
"""

from __future__ import annotations

import ipaddress
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

FEATURE_NAMES = [
    "having_IP_Address",
    "URL_Length",
    "Shortining_Service",
    "having_At_Symbol",
    "double_slash_redirecting",
    "Prefix_Suffix",
    "having_Sub_Domain",
    "SSLfinal_State",
    "Domain_registeration_length",
    "Favicon",
    "port",
    "HTTPS_token",
    "Request_URL",
    "URL_of_Anchor",
    "Links_in_tags",
    "SFH",
    "Submitting_to_email",
    "Abnormal_URL",
    "Redirect",
    "on_mouseover",
    "RightClick",
    "popUpWidnow",
    "Iframe",
    "age_of_domain",
    "DNSRecord",
    "web_traffic",
    "Page_Rank",
    "Google_Index",
    "Links_pointing_to_page",
    "Statistical_report",
]

# Layanan pemendek URL yang umum (daftar UCI + yang populer saat ini).
SHORTENERS = {
    "bit.ly", "goo.gl", "tinyurl.com", "t.co", "ow.ly", "is.gd", "buff.ly",
    "adf.ly", "bit.do", "mcaf.ee", "su.pr", "cli.gs", "shorturl.at",
    "s.id", "gg.gg", "rebrand.ly", "cutt.ly", "shorte.st", "bc.vc",
    "tiny.cc", "rb.gy", "v.gd", "qr.ae", "t.ly", "lnkd.in",
}

# Fitur yang TIDAK bisa dihitung dari URL saja -> selalu 0 (netral).
# Alasan tiap fitur ada di README backend. (Berlaku untuk v1.)
URL_ONLY_LIMITATIONS = {
    "Domain_registeration_length": "Butuh data WHOIS (lama domain terdaftar).",
    "Favicon": "Butuh mengambil konten halaman (apakah favicon dimuat dari domain lain).",
    "Request_URL": "Butuh konten halaman (persentase objek eksternal).",
    "URL_of_Anchor": "Butuh konten halaman (persentase anchor ke domain lain).",
    "Links_in_tags": "Butuh konten halaman (meta/script/link tags).",
    "SFH": "Butuh konten halaman (server form handler kosong/asing).",
    "on_mouseover": "Butuh konten halaman (JavaScript onMouseOver).",
    "RightClick": "Butuh konten halaman (JavaScript yang menonaktifkan klik kanan).",
    "popUpWidnow": "Butuh konten halaman (pop-up yang meminta data pribadi).",
    "Iframe": "Butuh konten halaman (iframe tersembunyi).",
    "age_of_domain": "Butuh data WHOIS (umur domain).",
    "DNSRecord": "Butuh DNS lookup (apakah domain punya DNS record).",
    "web_traffic": "Butuh data peringkat trafik (mis. Alexa/SimilarWeb).",
    "Page_Rank": "Butuh data PageRank Google (tidak lagi publik).",
    "Google_Index": "Butuh pengecekan apakah URL terindeks Google.",
    "Links_pointing_to_page": "Butuh data backlink (jumlah link yang menunjuk ke halaman).",
    "Statistical_report": "Butuh daftar laporan phishing (mis. PhishTank) — tidak dicek offline.",
}

# Yang masih 0 di v2 — dan kenapa.
V2_LIMITATIONS = {
    "Page_Rank": "PageRank Google tidak lagi publik — selalu 0.",
    "Google_Index": "Butuh API pencarian berbayar / kunci — selalu 0.",
    "Links_pointing_to_page": "Butuh data backlink berbayar (Ahrefs/Moz) — selalu 0.",
    "Statistical_report": (
        "Butuh daftar laporan phishing (PhishTank / Google Safe Browsing API, "
        "butuh key) — selalu 0. Alternatif gratis untuk pekerjaan lanjutan: "
        "feed publik OpenPhish (https://openphish.com/feed.txt) — cek apakah "
        "URL/host ada di daftar, tanpa key."
    ),
    "web_traffic": (
        "Hanya 1 bila domain masuk Tranco top-100k lokal; situs legitimate "
        "kecil juga 0 — 0 di sini BUKAN bukti phishing."
    ),
}

# Dari mana tiap fitur dihitung di v2.
FEATURE_SOURCES = {
    "having_IP_Address": "URL",
    "URL_Length": "URL",
    "Shortining_Service": "URL",
    "having_At_Symbol": "URL",
    "double_slash_redirecting": "URL",
    "Prefix_Suffix": "URL",
    "having_Sub_Domain": "URL",
    "SSLfinal_State": "SSL — HEAD request verify=True (timeout 5 dtk)",
    "Domain_registeration_length": "WHOIS port 43 (python-whois) -> fallback RDAP via HTTPS",
    "Favicon": "Konten halaman (fetch)",
    "port": "URL",
    "HTTPS_token": "URL",
    "Request_URL": "Konten halaman (fetch)",
    "URL_of_Anchor": "Konten halaman (fetch)",
    "Links_in_tags": "Konten halaman (fetch)",
    "SFH": "Konten halaman (fetch)",
    "Submitting_to_email": "URL",
    "Abnormal_URL": "URL",
    "Redirect": "URL + fetch (jumlah redirect HTTP sebenarnya)",
    "on_mouseover": "Konten halaman (fetch)",
    "RightClick": "Konten halaman (fetch)",
    "popUpWidnow": "Konten halaman (fetch)",
    "Iframe": "Konten halaman (fetch)",
    "age_of_domain": "WHOIS port 43 (python-whois) -> fallback RDAP via HTTPS",
    "DNSRecord": "dnspython -> fallback DNS-over-HTTPS (dns.google)",
    "web_traffic": "Tranco top-100k lokal (data/tranco_top100k.txt)",
    "Page_Rank": "tidak tersedia (selalu 0)",
    "Google_Index": "tidak tersedia (selalu 0)",
    "Links_pointing_to_page": "tidak tersedia (selalu 0)",
    "Statistical_report": "tidak tersedia (selalu 0)",
}

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# 9 fitur konten halaman (diisi -1 bila fetch gagal karena alasan yang
# jelas mencurigakan, 0 bila gagal karena alasan umum/diblokir bot).
_CONTENT_FEATURES = (
    "Favicon", "Request_URL", "URL_of_Anchor", "Links_in_tags", "SFH",
    "on_mouseover", "RightClick", "popUpWidnow", "Iframe",
)


def _ensure_scheme(url: str) -> str:
    """Tambah skema http:// bila pengguna menulis URL tanpa skema."""
    url = url.strip()
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = "http://" + url
    return url


def _host_is_ip(host: str) -> bool:
    host = host.strip("[]")  # buang kurung IPv6
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _is_private_ip(host: str) -> bool:
    """True bila host adalah IP privat/loopback/reserved (mis. 192.168.x.x)."""
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return (
        ip.is_private or ip.is_loopback or ip.is_link_local
        or ip.is_reserved or ip.is_multicast or ip.is_unspecified
    )


def _subdomain_level(host: str) -> int:
    """Jumlah label domain di luar TLD+SLD, mis. a.b.example.com -> 2."""
    labels = [p for p in host.split(".") if p]
    return max(0, len(labels) - 2)


# ===========================================================================
# v1 — URL-only (tidak diubah; dipakai untuk kompatibilitas & mode ?fetch=0)
# ===========================================================================

def extract_features(raw_url: str) -> list[int]:
    """Ubah URL mentah menjadi vektor 30 fitur UCI (-1/0/1).

    Hanya dari string URL (tanpa fetch, WHOIS, DNS). 17 fitur yang tidak
    bisa dihitung dari URL saja diisi 0. Mengembalikan list panjang 30,
    urut sesuai FEATURE_NAMES.
    """
    url = _ensure_scheme(raw_url)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    domain = host  # host sudah tanpa port & tanpa userinfo
    path_and_query = (parsed.path or "") + ("?" + parsed.query if parsed.query else "")

    feats: dict[str, int] = {name: 0 for name in FEATURE_NAMES}

    # 1. having_IP_Address: -1 jika host berupa alamat IP, 1 jika bukan.
    feats["having_IP_Address"] = -1 if _host_is_ip(host) else 1

    # 2. URL_Length (UCI): <54 -> 1, 54-75 -> 0, >75 -> -1.
    n = len(url)
    feats["URL_Length"] = 1 if n < 54 else (0 if n <= 75 else -1)

    # 3. Shortining_Service: -1 jika domain termasuk layanan pemendek URL.
    feats["Shortining_Service"] = -1 if domain in SHORTENERS else 1

    # 4. having_At_Symbol: -1 jika ada '@' di URL.
    feats["having_At_Symbol"] = -1 if "@" in url else 1

    # 5. double_slash_redirecting: -1 jika ada '//' setelah posisi ke-7
    #    (setelah "http://" / "https://"), 1 jika tidak.
    feats["double_slash_redirecting"] = -1 if "//" in url[7:] else 1

    # 6. Prefix_Suffix: -1 jika ada '-' pada domain.
    feats["Prefix_Suffix"] = -1 if "-" in domain else 1

    # 7. having_Sub_Domain (UCI): 1 jika <=1 subdomain, 0 jika 2, -1 jika >2.
    dots = host.count(".")
    feats["having_Sub_Domain"] = 1 if dots <= 1 else (0 if dots == 2 else -1)

    # 8. SSLfinal_State: dari URL saja sertifikat tidak bisa diverifikasi,
    #    jadi https -> 0 (tidak bisa dipastikan terpercaya), http -> -1.
    feats["SSLfinal_State"] = 0 if parsed.scheme == "https" else -1

    # 9. Domain_registeration_length: butuh WHOIS -> 0 (netral).
    feats["Domain_registeration_length"] = 0

    # 10. Favicon: butuh konten halaman -> 0 (netral).
    feats["Favicon"] = 0

    # 11. port: -1 jika ada port non-standar yang eksplisit di URL.
    try:
        port = parsed.port
    except ValueError:
        port = None  # port tidak valid -> perlakukan sebagai mencurigakan
    if port is None and parsed.netloc and ":" in parsed.netloc.rsplit("@", 1)[-1]:
        feats["port"] = -1
    elif port is not None and port not in (80, 443):
        feats["port"] = -1
    else:
        feats["port"] = 1

    # 12. HTTPS_token: -1 jika string 'https' muncul di bagian domain.
    feats["HTTPS_token"] = -1 if "https" in domain else 1

    # 13-16. Request_URL, URL_of_Anchor, Links_in_tags, SFH: butuh konten -> 0.
    feats["Request_URL"] = 0
    feats["URL_of_Anchor"] = 0
    feats["Links_in_tags"] = 0
    feats["SFH"] = 0

    # 17. Submitting_to_email: -1 jika URL mengandung 'mailto:' atau 'mail('.
    feats["Submitting_to_email"] = (
        -1 if ("mailto:" in url.lower() or "mail(" in url.lower()) else 1
    )

    # 18. Abnormal_URL: -1 jika host kosong / URL tidak memuat hostname yang
    #     valid, 1 jika hostname ada dan menjadi bagian dari URL.
    feats["Abnormal_URL"] = 1 if host else -1

    # 19. Redirect: pendekatan dari jumlah '//' di URL (UCI menghitung jumlah
    #     redirect halaman; dari URL saja ini hanya aproksimasi):
    #     <=1 -> 1, 2-4 -> 0, >4 -> -1.
    slashes = url.count("//")
    feats["Redirect"] = 1 if slashes <= 1 else (0 if slashes <= 4 else -1)

    # 20-23. on_mouseover, RightClick, popUpWidnow, Iframe: butuh konten -> 0.
    feats["on_mouseover"] = 0
    feats["RightClick"] = 0
    feats["popUpWidnow"] = 0
    feats["Iframe"] = 0

    # 24-30. age_of_domain, DNSRecord, web_traffic, Page_Rank, Google_Index,
    #        Links_pointing_to_page, Statistical_report: butuh data eksternal -> 0.
    feats["age_of_domain"] = 0
    feats["DNSRecord"] = 0
    feats["web_traffic"] = 0
    feats["Page_Rank"] = 0
    feats["Google_Index"] = 0
    feats["Links_pointing_to_page"] = 0
    feats["Statistical_report"] = 0

    return [feats[name] for name in FEATURE_NAMES]


def explain_features(raw_url: str, features: list[int]) -> list[str]:
    """Alasan berbahasa Indonesia berdasarkan fitur yang mencurigakan.

    Hanya fitur yang nilainya -1 (ciri phishing) atau 0 yang relevan yang
    dijelaskan; fitur bernilai 1 (legitimate) tidak perlu disebut kecuali
    tidak ada satupun sinyal mencurigakan.
    """
    feat = dict(zip(FEATURE_NAMES, features))
    reasons: list[str] = []

    if feat["having_IP_Address"] == -1:
        reasons.append("Host URL berupa alamat IP, bukan nama domain — ciri umum situs phishing.")
    if feat["having_At_Symbol"] == -1:
        reasons.append("URL mengandung simbol '@' yang bisa menyembunyikan domain asli.")
    if feat["Shortining_Service"] == -1:
        reasons.append("URL memakai layanan pemendek URL sehingga tujuan aslinya tersembunyi.")
    if feat["double_slash_redirecting"] == -1:
        reasons.append("URL mengandung '//' setelah bagian awal — indikasi redirect mencurigakan.")
    if feat["Prefix_Suffix"] == -1:
        reasons.append("Domain mengandung tanda '-' (prefix/suffix), sering dipakai untuk meniru domain resmi.")
    if feat["having_Sub_Domain"] == -1 and feat["having_IP_Address"] != -1:
        reasons.append("URL memiliki banyak subdomain, pola yang sering dipakai situs phishing.")
    elif feat["having_Sub_Domain"] == 0 and feat["having_IP_Address"] != -1:
        reasons.append("URL memiliki subdomain tambahan.")
    if feat["SSLfinal_State"] == -1:
        reasons.append(
            "Sertifikat SSL tidak valid / kedaluwarsa, atau URL tidak memakai HTTPS — "
            "data yang dikirim tidak terenkripsi atau tidak tepercaya."
        )
    if feat["URL_Length"] == -1:
        reasons.append("URL sangat panjang, pola yang sering dipakai untuk menyembunyikan domain asli.")
    elif feat["URL_Length"] == 0:
        reasons.append("URL cukup panjang.")
    if feat["port"] == -1:
        reasons.append("URL memakai port non-standar.")
    if feat["HTTPS_token"] == -1:
        reasons.append("Kata 'https' muncul di dalam nama domain — trik untuk terlihat aman.")
    if feat["Submitting_to_email"] == -1:
        reasons.append("URL mengirimkan data ke alamat email (mailto:).")
    if feat["Abnormal_URL"] == -1:
        reasons.append("URL tidak memiliki hostname yang valid.")
    if feat["Redirect"] == -1:
        reasons.append("URL mengandung banyak '//' (banyak redirect).")
    # --- sinyal v2 (konten / WHOIS / DNS) ---
    if feat["Domain_registeration_length"] == -1:
        reasons.append("Domain terdaftar kurang dari 1 tahun (data WHOIS/RDAP).")
    if feat["age_of_domain"] == -1:
        reasons.append("Domain baru berumur kurang dari 6 bulan (data WHOIS/RDAP).")
    if feat["DNSRecord"] == -1:
        reasons.append("Domain tidak memiliki DNS record (A/MX) — domain tidak dapat di-resolve.")
    if feat["Favicon"] == -1:
        reasons.append("Favicon halaman dimuat dari domain lain.")
    if feat["Request_URL"] == -1:
        reasons.append("Lebih dari 61% objek halaman (gambar/script) dimuat dari domain lain.")
    if feat["URL_of_Anchor"] == -1:
        reasons.append("Lebih dari 67% link di halaman mengarah ke domain lain.")
    if feat["Links_in_tags"] == -1:
        reasons.append("Lebih dari 81% tag meta/script/link mengarah ke domain lain.")
    if feat["SFH"] == -1:
        reasons.append("Form di halaman mengirim data ke domain lain atau handler-nya kosong.")
    if feat["on_mouseover"] == -1:
        reasons.append("Halaman memakai onMouseOver — sering dipakai menyembunyikan link asli.")
    if feat["RightClick"] == -1:
        reasons.append("Halaman menonaktifkan klik kanan (context menu).")
    if feat["popUpWidnow"] == -1:
        reasons.append("Halaman membuka pop-up (window.open).")
    if feat["Iframe"] == -1:
        reasons.append("Halaman memakai iframe tersembunyi atau lintas domain.")

    if not reasons:
        reasons.append(
            "Tidak ditemukan ciri phishing dari struktur URL "
            "(panjang normal, memakai HTTPS, domain tanpa tanda mencurigakan)."
        )
    return reasons


# ---------------------------------------------------------------------------
# Fallback rule-based (dipakai HANYA bila model ML belum tersedia).
# Jujur: ini heuristik, bukan hasil model ML, dan API selalu menandainya
# dengan field "fallback": true.
# ---------------------------------------------------------------------------

# Bobot tiap sinyal mencurigakan untuk skor fallback (skala logit).
_FALLBACK_WEIGHTS: dict[str, float] = {
    "having_IP_Address": 1.6,
    "having_At_Symbol": 1.0,
    "Shortining_Service": 1.0,
    "double_slash_redirecting": 0.8,
    "Prefix_Suffix": 0.7,
    "having_Sub_Domain": 0.8,   # hanya bila -1
    "SSLfinal_State": 0.6,      # hanya bila -1 (http)
    "URL_Length": 0.6,          # hanya bila -1
    "port": 0.7,
    "HTTPS_token": 0.7,
    "Submitting_to_email": 0.8,
    "Abnormal_URL": 1.2,
    "Redirect": 0.6,            # hanya bila -1
}
_FALLBACK_INTERCEPT = -2.2


def fallback_probability(features: list[int]) -> float:
    """Probabilitas phishing (0-1) dari heuristik rule-based.

    Skor logit = intercept + jumlah bobot fitur yang bernilai -1, lalu
    diubah ke probabilitas dengan fungsi sigmoid. Dipakai HANYA saat
    model ML belum tersedia; hasilnya SELALU ditandai fallback=true.
    """
    feat = dict(zip(FEATURE_NAMES, features))
    logit = _FALLBACK_INTERCEPT
    for name, w in _FALLBACK_WEIGHTS.items():
        if feat.get(name) == -1:
            logit += w
    prob = 1.0 / (1.0 + math.exp(-logit))
    return round(min(max(prob, 0.01), 0.99), 4)


# ===========================================================================
# v2 — WHOIS / DNS / SSL / konten halaman / Tranco
# Semua impor berat dilakukan lazy di dalam fungsi, supaya mengimpor modul
# ini (dan jalur v1) tetap bisa jalan tanpa dependensi baru.
# ===========================================================================

_TWO_LEVEL_SUFFIXES = {
    "co.id", "ac.id", "go.id", "or.id", "sch.id", "co.uk", "org.uk",
    "ac.uk", "com.au", "net.au", "org.au", "co.nz", "com.br", "co.jp",
}


def _registrable_domain(host: str) -> str:
    """Domain terdaftar dari host, mis. www.google.com -> google.com,
    www.bankmandiri.co.id -> bankmandiri.co.id."""
    host = host.lower().strip(".")
    parts = host.split(".")
    if parts and parts[0] == "www":
        parts = parts[1:]
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_LEVEL_SUFFIXES:
        return ".".join(parts[-3:])
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def _registrable_candidates(host: str) -> set[str]:
    """Kandidat nama domain untuk dicek ke daftar Tranco."""
    host = host.lower().strip(".")
    parts = host.split(".")
    cands = {host}
    if parts and parts[0] == "www":
        cands.add(".".join(parts[1:]))
    if len(parts) >= 2:
        cands.add(".".join(parts[-2:]))
    if len(parts) >= 3:
        cands.add(".".join(parts[-3:]))
    return cands


def _to_datetimes(value) -> list[datetime]:
    """Normalisasi nilai tanggal WHOIS/RDAP (datetime/list/str) ke list."""
    out: list[datetime] = []
    if value is None:
        return out
    if isinstance(value, list):
        for item in value:
            out.extend(_to_datetimes(item))
        return out
    if isinstance(value, datetime):
        return [value if value.tzinfo else value.replace(tzinfo=timezone.utc)]
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z",
                    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d-%b-%Y"):
            try:
                parsed = datetime.strptime(text, fmt)
                return [parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)]
            except ValueError:
                continue
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return [parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)]
        except ValueError:
            return out
    return out


def _whois_via_rdap(domain: str, timeout: float = 5.0):
    """WHOIS lewat RDAP (HTTPS) — fallback saat port 43 diblokir.

    Mengembalikan (creation, expiration, sumber). RDAP gratis tanpa key:
    https://rdap.org/domain/<domain> (redirect ke server RDAP otoritatif
    TLD). Bila rdap.org gagal dan TLD-nya .com/.net, dicoba langsung ke
    server RDAP Verisign. Bila keduanya gagal, (None, None, alasan).
    """
    try:
        import requests
    except ImportError:
        return None, None, "requests tidak terpasang"

    def _fetch_rdap(url: str):
        resp = requests.get(
            url,
            headers={"User-Agent": _BROWSER_UA, "Accept": "application/json"},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None, f"RDAP HTTP {resp.status_code}"
        try:
            return resp.json(), None
        except Exception:
            return None, "RDAP: respons bukan JSON"

    def _events(data: dict):
        creation = expiration = None
        for event in data.get("events", []) or []:
            dates = _to_datetimes(event.get("eventDate"))
            if not dates:
                continue
            if event.get("eventAction") == "registration":
                creation = min(dates) if creation is None else min(creation, min(dates))
            elif event.get("eventAction") == "expiration":
                expiration = max(dates) if expiration is None else max(expiration, max(dates))
        return creation, expiration

    data, error = _fetch_rdap("https://rdap.org/domain/" + domain)
    if data is None and domain.lower().endswith((".com", ".net")):
        tld = domain.lower().rsplit(".", 1)[-1]
        data, error = _fetch_rdap(
            f"https://rdap.verisign.com/{tld}/v1/domain/{domain}")
        if data is not None:
            creation, expiration = _events(data)
            return creation, expiration, "RDAP Verisign (HTTPS)"
    if data is None:
        return None, None, error or "RDAP gagal"
    creation, expiration = _events(data)
    return creation, expiration, "RDAP (HTTPS)"


def _whois_features(domain: str):
    """(Domain_registeration_length, age_of_domain, catatan).

    Aturan UCI: umur > 6 bulan -> 1, < 6 bulan -> -1; masa registrasi
    > 1 tahun -> 1, < 1 tahun -> -1; tidak diketahui -> 0.
    Mencoba python-whois (port 43) dulu, lalu RDAP (HTTPS).
    """
    creation = expiration = None
    source = None
    try:
        import whois
        record = whois.whois(domain)
        if record is not None:
            creations = _to_datetimes(getattr(record, "creation_date", None))
            expirations = _to_datetimes(getattr(record, "expiration_date", None))
            if creations:
                creation = min(creations)
            if expirations:
                expiration = max(expirations)
            if creation is not None or expiration is not None:
                source = "WHOIS (port 43)"
    except Exception:  # noqa: BLE001 - port 43 diblokir di VM ini -> RDAP
        creation = expiration = None
    if creation is None and expiration is None:
        creation, expiration, source = _whois_via_rdap(domain)
        if creation is None and expiration is None:
            return 0, 0, f"WHOIS/RDAP gagal ({source}) — umur & masa registrasi = 0"
    now = datetime.now(timezone.utc)
    if creation is not None:
        age_days = (now - creation).days
        age = 1 if age_days > 180 else -1
    else:
        age_days = None
        age = 0
    if creation is not None and expiration is not None:
        reg_days = (expiration - creation).days
        reg = 1 if reg_days > 365 else -1
    else:
        reg_days = None
        reg = 0
    note = (
        f"{source}: umur domain "
        + (f"{age_days} hari" if age_days is not None else "tidak diketahui")
        + ", masa registrasi "
        + (f"{reg_days} hari" if reg_days is not None else "tidak diketahui")
    )
    return reg, age, note


def _dns_via_dnspython(host: str):
    """Cek DNS lewat dnspython. Mengembalikan (nilai, catatan) atau
    (None, catatan) bila transport DNS gagal (bukan NXDOMAIN) — pemanggil
    lalu mencoba DoH. Nilai: 1 bila ada A/MX, -1 bila NXDOMAIN."""
    try:
        import dns.exception
        import dns.resolver
    except ImportError:
        return None, "dnspython tidak terpasang"
    try:
        resolver = dns.resolver.Resolver()
        resolver.lifetime = 3.0
        resolver.timeout = 3.0
        try:
            resolver.resolve(host, "A")
            return 1, "ada A record (dnspython)"
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            pass
        try:
            resolver.resolve(host, "MX")
            return 1, "ada MX record (dnspython)"
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return -1, "tidak ada A/MX record (dnspython)"
        except dns.exception.DNSException:
            return None, "DNS error saat cek MX (dnspython)"
    except dns.exception.DNSException:
        return None, "DNS timeout/error (dnspython)"
    except Exception as exc:  # noqa: BLE001
        return None, f"DNS error: {type(exc).__name__}"


def _dns_via_doh(host: str):
    """Cek DNS lewat DNS-over-HTTPS (dns.google, gratis tanpa key).
    Mengembalikan (nilai, catatan) atau (None, catatan) bila gagal."""
    try:
        import requests
    except ImportError:
        return None, "requests tidak terpasang"
    for qtype in ("A", "MX"):
        try:
            resp = requests.get(
                "https://dns.google/resolve",
                params={"name": host, "type": qtype},
                headers={"User-Agent": _BROWSER_UA},
                timeout=5,
            )
            if resp.status_code != 200:
                continue
            data = resp.json()
            status = data.get("Status")
            if status == 0:
                if data.get("Answer"):
                    return 1, f"ada {qtype} record (DoH)"
                continue  # NODATA untuk tipe ini, coba tipe berikutnya
            if status == 3:
                return -1, "NXDOMAIN — domain tidak ada (DoH)"
        except Exception:  # noqa: BLE001
            return None, "DoH gagal"
    return None, "DoH tidak menjawab"


def _dns_feature(host: str):
    """DNSRecord: 1 bila ada A/MX, -1 bila NXDOMAIN/tidak ada record,
    0 bila tidak dapat diperiksa. Host berupa IP -> -1 (tidak ada DNS
    record untuk literal IP)."""
    if _host_is_ip(host):
        return -1, "host berupa IP — tidak ada DNS record"
    value, note = _dns_via_dnspython(host)
    if value is not None:
        return value, note
    value, note = _dns_via_doh(host)
    if value is not None:
        return value, note + " (DoH, karena port DNS 53 diblokir di VM ini)"
    return 0, "DNS tidak dapat diperiksa (dnspython + DoH gagal)"


def _ssl_feature(url: str, host: str, timeout: float = 5.0):
    """SSLfinal_State: https + sertifikat valid & belum kedaluwarsa -> 1;
    https tapi sertifikat tidak valid/kedaluwarsa/self-signed -> -1;
    http -> -1; verifikasi gagal/timeout -> 0.

    Verifikasi dilakukan lewat HEAD request (requests, verify=True) yang
    memakai proxy VM — socket TLS langsung TIDAK BISA di VM ini (sandbox
    mengembalikan SSL WRONG_VERSION_NUMBER untuk koneksi TCP:443
    langsung). Respons HTTP apa pun (termasuk 403) berarti handshake TLS
    berhasil dan sertifikat terverifikasi.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return -1, "HTTP tanpa SSL"
    if _is_private_ip(host):
        return -1, "host IP privat — sertifikat tidak mungkin valid"
    try:
        import requests
    except ImportError:
        return 0, "requests tidak terpasang"
    try:
        resp = requests.head(
            url, headers={"User-Agent": _BROWSER_UA},
            timeout=timeout, allow_redirects=False,
        )
        resp.close()
        return 1, f"sertifikat valid & terverifikasi (HEAD HTTP {resp.status_code})"
    except requests.exceptions.SSLError:
        return -1, "sertifikat tidak valid / self-signed"
    except (requests.exceptions.ConnectTimeout,
            requests.exceptions.ReadTimeout,
            requests.exceptions.Timeout):
        return 0, "timeout verifikasi SSL"
    except Exception as exc:  # noqa: BLE001
        return 0, f"verifikasi SSL gagal: {type(exc).__name__}"


_TRANCO_SET = None  # None = belum dimuat, False = tidak tersedia


def _load_tranco():
    """Muat daftar Tranco top-100k lokal (data/tranco_top100k.txt)."""
    global _TRANCO_SET
    if _TRANCO_SET is not None:
        return _TRANCO_SET
    path = Path(__file__).resolve().parent.parent / "data" / "tranco_top100k.txt"
    try:
        _TRANCO_SET = {
            line.strip().lower()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
    except OSError:
        _TRANCO_SET = False
    return _TRANCO_SET


def _web_traffic_feature(host: str):
    """web_traffic: 1 bila domain masuk Tranco top-100k, 0 bila tidak.
    TIDAK PERNAH -1 — situs legitimate kecil juga tidak masuk top-100k."""
    if _host_is_ip(host):
        return 0, "host berupa IP — web_traffic = 0"
    top = _load_tranco()
    if top is False or not top:
        return 0, "daftar Tranco tidak tersedia"
    if _registrable_candidates(host) & top:
        return 1, "domain masuk Tranco top-100k"
    return 0, "domain tidak masuk Tranco top-100k (situs kecil juga 0)"


def _fetch_content(url: str, timeout: float = 8.0) -> dict:
    """Ambil konten halaman secara aman (TIDAK mengeksekusi JavaScript,
    TIDAK submit form, maks 2 MB, maks 3 redirect).

    Mengembalikan dict: html, final_url, status, redirects, failed,
    suspicious, note. `suspicious=True` HANYA bila penyebab gagal jelas
    mencurigakan (DNS gagal / IP privat / halaman tidak ada / redirect
    berlebih). Gagal karena diblokir bot / timeout / error server -> 0.
    """
    result = {
        "html": None, "final_url": url, "status": None, "redirects": 0,
        "failed": False, "suspicious": False, "note": "",
    }
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host:
        result.update(failed=True, note="Tidak ada hostname.")
        return result
    if _host_is_ip(host) and _is_private_ip(host):
        result.update(
            failed=True, suspicious=True,
            note="Host berupa IP privat — fetch tidak dilakukan.",
        )
        return result
    try:
        import requests
    except ImportError:
        result.update(failed=True, note="requests tidak terpasang.")
        return result

    headers = {"User-Agent": _BROWSER_UA}
    current = url
    redirects = 0
    resp = None
    try:
        for _ in range(4):  # request awal + maks 3 redirect
            resp = requests.get(
                current, headers=headers, timeout=(3, timeout),
                allow_redirects=False, stream=True, verify=True,
            )
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location")
                resp.close()
                if not location:
                    break
                redirects += 1
                if redirects > 3:
                    result.update(
                        failed=True, suspicious=True,
                        note="Terlalu banyak redirect (>3).",
                    )
                    return result
                current = urljoin(current, location)
                continue
            break
        if resp is None:
            result.update(failed=True, note="Tidak ada respons HTTP.")
            return result
        status = resp.status_code
        result["status"] = status
        result["final_url"] = current
        result["redirects"] = redirects
        if status in (404, 410):
            resp.close()
            result.update(
                failed=True, suspicious=True,
                note=f"Halaman tidak ada (HTTP {status}).",
            )
            return result
        if status in (403, 429):
            resp.close()
            result.update(
                failed=True,
                note=f"Diblokir server (HTTP {status}) — kemungkinan proteksi bot.",
            )
            return result
        if status >= 400:
            resp.close()
            result.update(failed=True, note=f"HTTP {status}.")
            return result
        content_type = resp.headers.get("Content-Type", "")
        if "text/html" not in content_type.lower():
            resp.close()
            result.update(
                failed=True, note=f"Konten bukan HTML ({content_type})."
            )
            return result
        chunks: list[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > 2_000_000:
                keep = 2_000_000 - (total - len(chunk))
                if keep > 0:
                    chunks.append(chunk[:keep])
                break
            chunks.append(chunk)
        resp.close()
        html = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
        result["html"] = html
        result["note"] = (
            f"OK (HTTP {status}, {len(html)} karakter, {redirects} redirect)."
        )
        return result
    except Exception as exc:  # noqa: BLE001 - klasifikasi di bawah
        import requests as _req

        if isinstance(exc, _req.exceptions.SSLError):
            result.update(failed=True, note="Gagal verifikasi SSL saat fetch.")
        elif isinstance(exc, (_req.exceptions.ConnectTimeout,
                              _req.exceptions.ReadTimeout,
                              _req.exceptions.Timeout)):
            result.update(failed=True, note="Timeout saat fetch.")
        elif isinstance(exc, _req.exceptions.TooManyRedirects):
            result.update(
                failed=True, suspicious=True, note="Terlalu banyak redirect."
            )
        elif isinstance(exc, _req.exceptions.ConnectionError):
            msg = str(exc).lower()
            if any(key in msg for key in (
                "name or service not known", "nodename nor servname",
                "temporary failure in name resolution", "name resolution",
                "failed to resolve", "dns",
            )):
                result.update(
                    failed=True, suspicious=True,
                    note="DNS gagal — domain tidak dapat di-resolve.",
                )
            else:
                result.update(failed=True, note=f"Koneksi gagal: {exc}"[:120])
        elif isinstance(exc, _req.exceptions.InvalidURL):
            result.update(failed=True, note="URL tidak valid.")
        else:
            result.update(failed=True, note=f"Fetch gagal: {type(exc).__name__}")
        return result


def _content_features(html: str, final_url: str) -> dict[str, int]:
    """Hitung 9 fitur konten dari HTML (aturan ambang UCI)."""
    from bs4 import BeautifulSoup

    parsed = urlparse(final_url)
    base_host = (parsed.hostname or "").lower()
    # "Domain" di sini = domain terdaftar (mis. wikipedia.org), BUKAN host
    # penuh (www.wikipedia.org): subdomain dari domain terdaftar yang sama
    # (en.wikipedia.org) dihitung INTERNAL. Domain terdaftar lain — termasuk
    # CDN milik sendiri seperti gstatic/upload.wikimedia.org — tetap
    # eksternal, sesuai definisi UCI.
    base_domain = _registrable_domain(base_host)

    def is_external(link: str) -> bool:
        link = (link or "").strip()
        if not link:
            return False
        if link.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            return False
        host = (urlparse(urljoin(final_url, link)).hostname or "").lower()
        if not host:
            return False
        return host != base_domain and not host.endswith("." + base_domain)

    def pct_external(urls: list[str]):
        urls = [
            u for u in urls
            if u and not u.strip().startswith(
                ("#", "javascript:", "mailto:", "tel:", "data:"))
        ]
        if not urls:
            return None
        return sum(1 for u in urls if is_external(u)) / len(urls)

    soup = BeautifulSoup(html, "html.parser")
    feats: dict[str, int] = {}

    # Favicon: -1 bila favicon dimuat dari domain lain, 1 bila tidak ada /
    # dari domain yang sama.
    favicon_href = None
    for link in soup.find_all("link"):
        rel = " ".join(link.get("rel", [])).lower()
        if "icon" in rel:
            favicon_href = link.get("href")
            break
    feats["Favicon"] = -1 if (favicon_href and is_external(favicon_href)) else 1

    # Request_URL: objek eksternal <22% -> 1, 22-61% -> 0, >61% -> -1.
    objects: list[str] = []
    for tag, attr in (("img", "src"), ("script", "src"), ("link", "href"),
                      ("source", "src"), ("video", "src"), ("audio", "src"),
                      ("iframe", "src"), ("embed", "src")):
        for element in soup.find_all(tag):
            value = element.get(attr)
            if value:
                objects.append(value)
    pct = pct_external(objects)
    feats["Request_URL"] = 1 if pct is None else (
        1 if pct < 0.22 else (0 if pct <= 0.61 else -1))

    # URL_of_Anchor: anchor eksternal <31% -> 1, 31-67% -> 0, >67% -> -1.
    anchors = [a.get("href") for a in soup.find_all("a", href=True)]
    pct = pct_external(anchors)
    feats["URL_of_Anchor"] = 1 if pct is None else (
        1 if pct < 0.31 else (0 if pct <= 0.67 else -1))

    # Links_in_tags: tag meta/script/link eksternal <17% -> 1,
    # 17-81% -> 0, >81% -> -1.
    tagged: list[str] = []
    for meta in soup.find_all("meta"):
        content = meta.get("content") or ""
        if "http://" in content or "https://" in content:
            tagged.append(content)
    for tag, attr in (("script", "src"), ("link", "href")):
        for element in soup.find_all(tag):
            value = element.get(attr)
            if value:
                tagged.append(value)
    pct = pct_external(tagged)
    feats["Links_in_tags"] = 1 if pct is None else (
        1 if pct < 0.17 else (0 if pct <= 0.81 else -1))

    # SFH: -1 bila ada form dengan action kosong / asing, 1 bila tidak ada
    # form atau semua action ke domain yang sama.
    sfh = 1
    for form in soup.find_all("form"):
        action = form.get("action")
        if action is None or action.strip() == "" \
                or action.strip().lower() == "about:blank":
            sfh = -1
            break
        if is_external(action):
            sfh = -1
            break
    feats["SFH"] = sfh

    lowered = html.lower()
    # on_mouseover: -1 bila ada atribut/event onmouseover di HTML.
    feats["on_mouseover"] = -1 if "onmouseover" in lowered else 1
    # RightClick: -1 bila halaman menonaktifkan klik kanan.
    feats["RightClick"] = -1 if (
        "oncontextmenu" in lowered
        or "addeventlistener('contextmenu'" in lowered
        or 'addeventlistener("contextmenu"' in lowered
    ) else 1
    # popUpWidnow: -1 bila ada window.open di HTML.
    feats["popUpWidnow"] = -1 if "window.open" in lowered else 1
    # Iframe: -1 bila ada iframe tersembunyi atau lintas domain.
    iframe_value = 1
    for frame in soup.find_all("iframe"):
        src = frame.get("src") or ""
        style = (frame.get("style") or "").lower().replace(" ", "")
        width = str(frame.get("width") or "")
        height = str(frame.get("height") or "")
        hidden = (
            "display:none" in style or "visibility:hidden" in style
            or width in ("0", "1") or height in ("0", "1")
        )
        if hidden or (src and is_external(src)):
            iframe_value = -1
            break
    feats["Iframe"] = iframe_value

    return feats


def _apply(feats: dict[str, int], changed: dict, name: str, value: int) -> None:
    """Tulis fitur dan catat bila nilainya berubah dari v1."""
    if feats[name] != value:
        changed[name] = (feats[name], value)
    feats[name] = value


def extract_features_full_detailed(raw_url: str, fetch: bool = True,
                                   timeout: float = 8.0):
    """Versi lengkap: v1 + WHOIS + DNS + SSL + fetch konten + Tranco.

    Mengembalikan (vektor_30_fitur, info) dengan info berisi:
    fetch_status ("ok" | "failed" | "failed-suspicious" | "disabled"),
    fetch_notes (list alasan per sumber), changed (fitur yang berubah
    dari v1: {nama: (nilai_v1, nilai_v2)}), final_url, redirect_count.
    Total waktu dibatasi anggaran `timeout` detik (WHOIS/DNS/SSL/fetch
    jalan paralel; yang tidak selesai tepat waktu bernilai 0).
    """
    url = _ensure_scheme(raw_url)
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    v1 = extract_features(raw_url)
    feats: dict[str, int] = dict(zip(FEATURE_NAMES, v1))
    notes: list[str] = []
    changed: dict[str, tuple[int, int]] = {}
    info: dict = {
        "fetch_status": "disabled",
        "fetch_notes": notes,
        "changed": changed,
        "final_url": url,
        "redirect_count": 0,
    }
    if not fetch:
        notes.append("Mode URL-only (fetch=0): 17 fitur memakai nilai v1.")
        return v1, info

    is_ip = _host_is_ip(host)
    private_ip = is_ip and _is_private_ip(host)

    # --- jalan paralel: WHOIS / DNS / SSL / fetch ---
    jobs: dict[str, object] = {}
    executor = ThreadPoolExecutor(max_workers=4)
    try:
        if host and not is_ip:
            jobs["whois"] = executor.submit(
                _whois_features, _registrable_domain(host))
        if host:
            jobs["dns"] = executor.submit(_dns_feature, host)
        if parsed.scheme == "https" and host and not private_ip:
            jobs["ssl"] = executor.submit(_ssl_feature, url, host, 5.0)
        if not private_ip:
            jobs["fetch"] = executor.submit(_fetch_content, url, timeout)
        deadline = time.monotonic() + timeout
        results: dict[str, object] = {}
        for name, future in jobs.items():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                results[name] = None
                notes.append(f"{name}: timeout (melebihi anggaran {timeout} dtk).")
                continue
            try:
                results[name] = future.result(timeout=remaining)
            except Exception as exc:  # noqa: BLE001
                results[name] = None
                notes.append(f"{name}: gagal ({type(exc).__name__}).")
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    # --- WHOIS: umur domain + masa registrasi ---
    whois_result = results.get("whois")
    if whois_result is None:
        if host and not is_ip:
            notes.append("WHOIS: tidak selesai dalam anggaran waktu — umur & "
                         "masa registrasi domain = 0.")
    else:
        reg_value, age_value, whois_note = whois_result  # type: ignore[misc]
        _apply(feats, changed, "Domain_registeration_length", reg_value)
        _apply(feats, changed, "age_of_domain", age_value)
        notes.append(f"WHOIS: {whois_note}")
    if is_ip:
        notes.append("WHOIS: host berupa IP — umur & masa registrasi = 0.")

    # --- DNS ---
    dns_result = results.get("dns")
    if dns_result is None:
        if host:
            notes.append("DNS: tidak selesai dalam anggaran waktu — DNSRecord = 0.")
    else:
        dns_value, dns_note = dns_result  # type: ignore[misc]
        _apply(feats, changed, "DNSRecord", dns_value)
        notes.append(f"DNS: {dns_note}")

    # --- SSL ---
    if parsed.scheme == "https" and host and not private_ip:
        ssl_result = results.get("ssl")
        if ssl_result is None:
            notes.append("SSL: verifikasi tidak selesai — SSLfinal_State tetap 0.")
        else:
            ssl_value, ssl_note = ssl_result  # type: ignore[misc]
            _apply(feats, changed, "SSLfinal_State", ssl_value)
            notes.append(f"SSL: {ssl_note}")
    elif parsed.scheme == "https" and private_ip:
        _apply(feats, changed, "SSLfinal_State", -1)
        notes.append("SSL: host IP privat — sertifikat tidak mungkin valid.")

    # --- Konten halaman ---
    if private_ip:
        for name in _CONTENT_FEATURES:
            _apply(feats, changed, name, -1)
        info["fetch_status"] = "failed-suspicious"
        notes.append("Konten: host berupa IP privat — fetch tidak dilakukan; "
                     "9 fitur konten = -1 (mencurigakan).")
    else:
        fetch_result = results.get("fetch")
        if fetch_result is None:
            info["fetch_status"] = "failed"
            notes.append("Konten: fetch tidak selesai dalam anggaran waktu — "
                         "9 fitur konten = 0.")
        elif fetch_result.get("failed"):
            if fetch_result.get("suspicious"):
                for name in _CONTENT_FEATURES:
                    _apply(feats, changed, name, -1)
                info["fetch_status"] = "failed-suspicious"
            else:
                info["fetch_status"] = "failed"
            notes.append(f"Konten: fetch gagal — {fetch_result.get('note')}")
        else:
            content = _content_features(
                fetch_result["html"], fetch_result["final_url"])
            for name, value in content.items():
                _apply(feats, changed, name, value)
            info["fetch_status"] = "ok"
            info["final_url"] = fetch_result["final_url"]
            info["redirect_count"] = fetch_result["redirects"]
            notes.append(f"Konten: {fetch_result.get('note')}")
            redirects = fetch_result["redirects"]
            _apply(feats, changed, "Redirect",
                   1 if redirects <= 1 else (0 if redirects <= 4 else -1))

    # --- Tranco: web_traffic ---
    if host and not is_ip:
        traffic_value, traffic_note = _web_traffic_feature(host)
        _apply(feats, changed, "web_traffic", traffic_value)
        notes.append(f"Trafik: {traffic_note}")
    else:
        notes.append("Trafik: host berupa IP — web_traffic = 0.")

    # --- 4 fitur yang tetap 0 (tidak ada sumber gratis tanpa key) ---
    for name in ("Page_Rank", "Google_Index",
                 "Links_pointing_to_page", "Statistical_report"):
        feats[name] = 0

    return [feats[name] for name in FEATURE_NAMES], info


def extract_features_full(raw_url: str, fetch: bool = True,
                          timeout: float = 8.0) -> list[int]:
    """Vektor 30 fitur UCI versi lengkap (v2). Sama dengan
    `extract_features_full_detailed(...)` tetapi hanya mengembalikan
    vektornya. `fetch=False` sama dengan `extract_features()` (v1)."""
    features, _info = extract_features_full_detailed(
        raw_url, fetch=fetch, timeout=timeout)
    return features


if __name__ == "__main__":
    import sys

    urls = sys.argv[1:] or (
        "https://www.google.com",
        "https://www.wikipedia.org",
        "http://192.168.1.1/login@bank-secure-update.com",
    )
    for u in urls:
        v1 = extract_features(u)
        v2, info = extract_features_full_detailed(u)
        print(u)
        print("  v1:", v1)
        print("  v2:", v2)
        print("  status:", info["fetch_status"],
              "| berubah:", info["changed"])
        print("  catatan:", info["fetch_notes"])
        print("  prob fallback v1:", fallback_probability(v1),
              "| v2:", fallback_probability(v2))
