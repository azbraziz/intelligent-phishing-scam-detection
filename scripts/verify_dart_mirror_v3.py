"""Verifikasi rumus Dart v3 == rumus Python (tanpa Flutter SDK di VM).

Transliterasi 1:1 dari `mobile/lib/services/local_ml_service.dart` (cabang
v3) ke Python: `_lexicalFeatures`, `_randomForestProbability`,
`_trustedHostKey`, cabang v3 `predictUrlLocal`, `_cleanText`,
`_handcraftedFeatures`, dan softmax pesan. Dibandingkan dengan referensi
Python `scripts/verify_offline_json.py` (fungsi `url_pred`/`msg_pred`)
untuk semua probe gate (30 URL + 9 pesan) + probe independen (14 URL +
3 pesan tambahan dari probe independen). LOLOS bila selisih probabilitas
maks <= 0.005 dan label Dart == label referensi di semua kasus.

Jalankan dari root proyek:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/verify_dart_mirror_v3.py
"""
import json, math, re, sys
from pathlib import Path
from urllib.parse import urlparse

P = Path(__file__).resolve().parent.parent
url_m = json.loads((P / "mobile/assets/models/url_model_v3.json").read_text())
msg_m = json.loads((P / "mobile/assets/models/message_model_v3.json").read_text())
TRUSTED = set(url_m["trusted_domains"])
TRUSTED_MAX = float(url_m["trusted_rule"]["max_probability"])
JUDOL = url_m["judol_keywords"]
SUSP_TLDS = url_m["suspicious_tlds"]
BOOST_MIN = float(url_m["rule_boost"]["min_probability"])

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


def _normalized(u):
    u = u.strip().lower()
    return u if u.startswith(("http://", "https://")) else "https://" + u


def _host_of(u):
    try:
        return (urlparse(_normalized(u)).hostname or "").lower()
    except Exception:
        return ""


def _lexical(url):  # salinan persis _lexicalFeatures Dart
    u = _normalized(url)
    parsed = urlparse(u)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    query = (parsed.query or "").lower()
    scheme = (parsed.scheme or "https").lower()
    dots = host.count(".")
    tld = "." + host.split(".")[-1] if "." in host else ""
    brand_hit = any(b in host for b in BRANDS)
    official = False
    if brand_hit:
        for b in BRANDS:
            if host in (f"{b}.com", f"{b}.co.id", f"{b}.id") or host.endswith(
                    (f".{b}.com", f".{b}.co.id", f".{b}.id")):
                official = True
                break
    digits = sum(c.isdigit() for c in u)
    has_port = parsed.port not in (None, 80, 443)
    return [
        min(len(u) / 100.0, 2.0),
        min(len(host) / 50.0, 2.0),
        float(dots),
        float(len(host.split("-")) - 1),
        min(digits / 10.0, 2.0),
        1.0 if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host) else 0.0,
        1.0 if "@" in u else 0.0,
        1.0 if scheme == "http" else 0.0,
        1.0 if has_port else 0.0,
        float(max(dots - 1, 0)),
        1.0 if any(host.endswith(t) for t in SUSP_TLDS) else 0.0,
        1.0 if any(host == s or host.endswith("." + s) for s in SHORTENERS) else 0.0,
        1.0 if "xn--" in host else 0.0,
        1.0 if len(host) > 30 else 0.0,
        1.0 if len(u) > 75 else 0.0,
        1.0 if any(w in u for w in JUDOL_WORDS) else 0.0,
        1.0 if any(w in u for w in PHISH_WORDS) else 0.0,
        1.0 if (brand_hit and not official) else 0.0,
        1.0 if "_" in u else 0.0,
        1.0 if re.search(r"%[0-9a-f]{2}", u) else 0.0,
        1.0 if re.search(r"\d", host) else 0.0,
        1.0 if any(w in host for w in JUDOL_WORDS) else 0.0,
        1.0 if any(w in path for w in ["login", "verify", "secure", "signin"]) else 0.0,
        min(len(re.split(r"[-.]", host)) / 10.0, 2.0),
        float(len(tld)),
        min(len(query) / 50.0, 2.0),
    ]


def _rf_proba(feats):  # salinan persis _randomForestProbability Dart
    s = 0.0
    for t in url_m["trees"]:
        node = 0
        while t["feature"][node] != -2:
            fi = t["feature"][node]
            node = t["left"][node] if feats[fi] <= t["threshold"][node] else t["right"][node]
        v0, v1 = t["value"][node]
        s += v1 / (v0 + v1) if (v0 + v1) > 0 else 0.0
    return s / len(url_m["trees"])


def dart_url_proba(url):  # salinan persis cabang v3 predictUrlLocal Dart
    feats = _lexical(url)
    p = _rf_proba(feats)
    hk = _host_of(url)
    hk = hk[4:] if hk.startswith("www.") else hk
    if hk in TRUSTED:
        p = min(p, TRUSTED_MAX)
    lower = url.strip().lower()
    if any(w in lower for w in JUDOL) and (
            any(t in lower for t in SUSP_TLDS) or lower.startswith("http://")):
        p = max(p, BOOST_MIN)
    return max(0.0, min(1.0, p))


def dart_label(p):
    return "Berbahaya" if p >= 0.70 else ("Waspada" if p >= 0.40 else "Aman")


# ---- pesan: salinan persis Dart ----
STOP = set(msg_m["stopwords"])
TRIG = msg_m["trigger_groups"]
URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+\.(?:xyz|tk|top|site|club|online|link|ly|id|com|net|org)(?:/\S*)?", re.I)
SHORT_RE = re.compile(r"\b(?:bit\.ly|tinyurl\.com|s\.id|goo\.gl|t\.co|cutt\.ly|shorturl\.at)\b", re.I)
PHONE_RE = re.compile(r"(?:\+62|0)8\d{7,11}\b")
LONGDIG_RE = re.compile(r"\b\d{10,}\b")


def _clean(text):
    c = text.lower()
    c = URL_RE.sub(" tautan ", c)
    c = PHONE_RE.sub(" nomorhp ", c)
    c = LONGDIG_RE.sub(" nomorrekening ", c)
    c = re.sub(r"[^a-z0-9\s]", " ", c)
    c = re.sub(r"\s+", " ", c).strip()
    if not c:
        return ""
    return " ".join(t for t in c.split(" ") if t not in STOP)


def _has_any(low, words):
    return any(re.search(r"\b" + re.escape(w) + r"\b", low, re.I) for w in words)


def _hand(text):
    low = text.lower()
    nd = sum(c.isdigit() for c in text)
    return [1.0 if URL_RE.search(text) else 0.0,
            1.0 if SHORT_RE.search(text) else 0.0,
            1.0 if PHONE_RE.search(text) else 0.0,
            1.0 if LONGDIG_RE.search(text) else 0.0,
            1.0 if _has_any(low, TRIG.get("otp", [])) else 0.0,
            1.0 if _has_any(low, TRIG.get("transfer", [])) else 0.0,
            1.0 if _has_any(low, TRIG.get("hadiah", [])) else 0.0,
            1.0 if _has_any(low, TRIG.get("verifikasi", [])) else 0.0,
            1.0 if _has_any(low, TRIG.get("mendesak", [])) else 0.0,
            1.0 if _has_any(low, TRIG.get("login", [])) else 0.0,
            1.0 if "!" in text else 0.0,
            round(nd / max(len(text), 1), 4)]


def dart_msg(text):
    cleaned = _clean(text)
    toks = cleaned.split(" ") if cleaned else []
    ngrams = list(toks) + [f"{toks[i]} {toks[i+1]}" for i in range(len(toks) - 1)]
    vocab, idf = msg_m["vocabulary"], msg_m["idf"]
    counts = {}
    for ng in ngrams:
        i = vocab.get(ng)
        if i is not None:
            counts[i] = counts.get(i, 0) + 1
    vec = [0.0] * len(vocab)
    for i, c in counts.items():
        vec[i] = c * idf[i]
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    x = vec + _hand(text)
    logits = [sum(w * xi for w, xi in zip(row, x)) + b
              for row, b in zip(msg_m["weights"], msg_m["bias"])]
    mx = max(logits)
    ex = [math.exp(v - mx) for v in logits]
    s = sum(ex)
    probs = [e / s for e in ex]
    bi = max(range(len(probs)), key=lambda i: probs[i])
    return (msg_m["classes"][bi],
            1 - probs[msg_m["classes"].index("aman")],
            {c: round(float(p), 4) for c, p in zip(msg_m["classes"], probs)})


def main():
    # Referensi Python: eksekusi hanya bagian definisi verify_offline_json.py
    # (file itu memanggil sys.exit() di akhir, jadi tidak bisa di-import).
    sys.path.insert(0, str(P))
    src = (P / "scripts" / "verify_offline_json.py").read_text()
    src = src.split("\nlines = []")[0]
    ns = {"__file__": str(P / "scripts" / "verify_offline_json.py")}
    exec(compile(src, "verify_offline_json.py", "exec"), ns)
    ref_url_pred = ns["url_pred"]
    ref_msg_pred = ns["msg_pred"]

    judol = ["https://slot-gacor-gampang-menang.xyz/daftar",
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
             "https://maxwin-pragmatic-play99.online/"]
    modern = ["https://login-bca-secure-verify.vercel.app/login",
              "https://bca-verifikasi-aman.pages.dev/verify",
              "https://dana-aman-login.netlify.app/verify",
              "https://shopee-promo-hadiah.gitbook.io/claim",
              "https://google-secure-login.godaddysites.com/signin"]
    legit = ["https://www.google.com/search?q=jadwal+kereta+2026",
             "https://www.tokopedia.com/sepatu-nike-air-max-12345678",
             "https://www.shopee.co.id/search?keyword=sepatu&price=100000",
             "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
             "https://en.wikipedia.org/wiki/Indonesia",
             "https://www.kompas.com/tren/read/2026/12/09/083000065/judul-berita-hari-ini",
             "https://github.com/python/cpython/issues/123456",
             "https://www.google.com", "https://www.bca.co.id",
             "https://www.gojek.com"]
    indep = [("https://stackoverflow.com/questions/79631234/how-to-skip-alternating-header-rows-in-csv-during-ftp-and-atp-integration-in-ora", True),
             ("https://www.shopee.co.id/product/987654321/123456789", True),
             ("https://www.detik.com/sepakbola/liga-indonesia/d-7654321/hasil-pertandingan-tadi-malam", True),
             ("https://www.tiket.com/hotel/detail/987654/hotel-santika-jakarta", True),
             ("https://www.youtube.com/watch?v=jNQXAC9IVRw", True),
             ("https://slot-gacor-777.xyz/daftar", False),
             ("https://togel-macau-2026.top/pasang", False),
             ("https://gacor-slot-88.club/login", False),
             ("https://bri-verifikasi-data.top/login", False),
             ("https://twomensnap.com/login", False)]
    msgs = [("SELAMAT! Anda menang slot gacor Rp25.000.000, klaim di slot-gacor-maxwin.xyz dengan deposit Rp200.000", "scam"),
            ("Pinjaman online tanpa jaminan cair 10 menit, hubungi WA 081234567890 sekarang, limit Rp8.000.000", "scam"),
            ("Akun BCA Anda akan diblokir, verifikasi di bca-verifikasi-aman.xyz dan masukkan kode OTP Anda", "phishing"),
            ("Paket Anda tertahan di bea cukai, bayar Rp350.000 ke rekening 1234567890 agar dikirim", "scam"),
            ("SELAMAT! Anda memenangkan hadiah undian Rp10.000.000, klaim sekarang di link berikut sebelum hangus", "scam"),
            ("Selamat ulang tahun Budi, semoga panjang umur dan sehat selalu", "aman"),
            ("Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya", "aman"),
            ("PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera sampai Minggu", "spam"),
            ("Kode OTP BNI Anda 482913, jangan berikan kode ini ke siapa pun termasuk petugas bank", "aman"),
            ("Kode verifikasi GoPay Anda adalah 739201. Jangan berikan kode ini kepada siapa pun.", "aman"),
            ("Paket Anda dengan resi JNE 1234567890123 sudah sampai di tujuan dan diterima oleh Budi", "aman"),
            ("Nak ini papa, HP papa hilang, tolong kirim pulsa 200 ribu ke nomor ini segera ya", "scam")]

    worst_u = 0.0
    bad = 0
    ok_u = tot_u = 0
    for u in judol + modern + legit:
        pd = dart_url_proba(u)
        _, pr, lab_r, _ = ref_url_pred(u)
        worst_u = max(worst_u, abs(pd - pr))
        good = (dart_label(pd) == "Aman") if u in legit else (dart_label(pd) != "Aman")
        ok_u += good
        tot_u += 1
        if abs(pd - pr) > 0.005 or dart_label(pd) != lab_r:
            bad += 1
            print(f"SELISIH URL {u} dart={pd:.4f} ref={pr:.4f} dart={dart_label(pd)} ref={lab_r}")
    for u, exp_aman in indep:
        pd = dart_url_proba(u)
        _, pr, lab_r, _ = ref_url_pred(u)
        worst_u = max(worst_u, abs(pd - pr))
        good = (dart_label(pd) == "Aman") if exp_aman else (dart_label(pd) != "Aman")
        ok_u += good
        tot_u += 1
        if abs(pd - pr) > 0.005 or dart_label(pd) != lab_r:
            bad += 1
            print(f"SELISIH URL-indep {u} dart={pd:.4f} ref={pr:.4f}")
    print(f"URL Dart-mirror: label cocok ekspektasi {ok_u}/{tot_u}, "
          f"selisih p maks vs referensi Python: {worst_u:.6f}")

    worst_m = 0.0
    ok_m = 0
    for txt, exp in msgs:
        lab, ps, _ = dart_msg(txt)
        lab_r, ps_r, _ = ref_msg_pred(txt)
        worst_m = max(worst_m, abs(ps - ps_r))
        good = (lab == exp) or (exp in ("scam", "phishing") and lab in ("scam", "phishing"))
        ok_m += good
        if lab != lab_r:
            print(f"SELISIH MSG label dart={lab} ref={lab_r} | {txt[:50]}")
    print(f"Pesan Dart-mirror: {ok_m}/{len(msgs)} label cocok, "
          f"selisih p_mencurigakan maks vs referensi: {worst_m:.6f}")
    ok = worst_u <= 0.005 and worst_m <= 0.005 and bad == 0
    print("HASIL DART-MIRROR:", "LOLOS (selisih <= 0.005, label sama)"
          if ok else "ADA SELISIH — PERIKSA")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
