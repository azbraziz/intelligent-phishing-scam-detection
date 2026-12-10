"""Verifikasi offline JSON v3 (meniru persis rumus yang harus dipakai Dart):
- URL (RandomForest 30 pohon + trusted cap + rule boost judol):
    tiap pohon ditraversal dari node 0 (feature==-2 berarti daun; ke kiri bila
    fitur <= threshold, bila tidak ke kanan); p_pohon = value[daun][1] /
    (value[daun][0]+value[daun][1]); p = rata-rata p_pohon.
    Lalu: host tepercaya (exact, tanpa www.) -> p = min(p, 0.10).
    Lalu: rule boost judol (host mengandung kata judol DAN (TLD mencurigakan
    ATAU http) -> p = max(p, 0.78)).
- Pesan: clean_text + TF-IDF (tf mentah * idf, L2) + 12 fitur buatan,
  skor = W.x + b (untuk NB, W = feature_log_prob_, b = class_log_prior_),
  softmax. Bandingkan label dengan ekspektasi probe.

Probe URL (gate): 15 judol + 5 phishing https modern (dibangun, mengandung
sinyal leksikal: merek/kata pancingan di platform gratis) + 10 legit.
Hard probe (BUKAN gate, dilaporkan terpisah): 5 baris phishing https modern
ASLI dari dataset user (hold-out (a)) yang hampir tanpa sinyal leksikal —
pengukur jujur blind spot model; sebagian DIHARAPKAN gagal.
Probe pesan (gate): 9 pesan (sama seperti training).

Jalankan dari root proyek:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/verify_offline_json.py
Log ditulis ke results/verify_v3.log. Exit code 1 bila ada probe gate yang gagal.
"""
import json, math, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from url_lexical.url_lexical_features import lexical_features, FEATURE_NAMES
from message_detection.text_features import clean_text, handcrafted_features_one, find_trigger_words
P = Path(__file__).resolve().parent.parent
LOG = P / "results" / "verify_v3.log"
url_m = json.loads((P / "mobile/assets/models/url_model_v3.json").read_text())
msg_m = json.loads((P / "mobile/assets/models/message_model_v3.json").read_text())
assert url_m.get("model_version") == "v3", url_m.get("model_version")
assert msg_m.get("format") == "message-model-json-v3", msg_m.get("format")
assert url_m["feature_names"] == FEATURE_NAMES
TRUSTED = set(url_m.get("trusted_domains", []))
TRUSTED_MAX = float(url_m.get("trusted_rule", {}).get("max_probability", 0.10))

def sig(z): return 1 / (1 + math.exp(-z))

def _trusted_host(u: str) -> str:
    try:
        from urllib.parse import urlparse
        h = (urlparse(u if u.startswith("http") else "https://" + u).hostname or "").lower()
    except Exception:
        h = ""
    return h[4:] if h.startswith("www.") else h

def url_proba_raw(u):
    f = lexical_features(u)
    if url_m["model"] == "RandomForest":
        ps = []
        for t in url_m["trees"]:
            node = 0
            while t["feature"][node] != -2:
                node = t["left"][node] if f[t["feature"][node]] <= t["threshold"][node] else t["right"][node]
            v0, v1 = t["value"][node]
            ps.append(v1 / (v0 + v1) if (v0 + v1) > 0 else 0.0)
        return float(sum(ps) / len(ps))
    elif url_m["model"] == "LogisticRegression":
        return sig(url_m["intercept"] + sum(c * x for c, x in zip(url_m["coefficients"], f)))
    raise ValueError(f"model URL tidak dikenal: {url_m['model']}")

def url_pred(u):
    p_raw = url_proba_raw(u)
    p, via = p_raw, []
    if _trusted_host(u) in TRUSTED:
        p = min(p, TRUSTED_MAX); via.append("trusted")
    host = u.lower()
    if any(w in host for w in url_m["judol_keywords"]) and (
            any(t in host for t in url_m["suspicious_tlds"]) or u.startswith("http://")):
        p = max(p, url_m["rule_boost"]["min_probability"]); via.append("judol-boost")
    return p_raw, p, ("Berbahaya" if p >= 0.70 else "Waspada" if p >= 0.40 else "Aman"), via

def msg_pred(txt):
    toks = clean_text(txt).split()
    ngrams = list(toks) + [f"{toks[i]} {toks[i+1]}" for i in range(len(toks) - 1)]
    vocab = msg_m["vocabulary"]; idf = msg_m["idf"]
    counts = {}
    for ng in ngrams:
        i = vocab.get(ng)
        if i is not None: counts[i] = counts.get(i, 0) + 1
    vec = [0.0] * len(vocab)
    for i, c in counts.items(): vec[i] = c * idf[i]
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0; vec = [v / norm for v in vec]
    x = vec + handcrafted_features_one(txt)
    scores = []
    for row, b in zip(msg_m["weights"], msg_m["bias"]):
        scores.append(sum(w * xi for w, xi in zip(row, x)) + b)
    mx = max(scores); ex = [math.exp(s - mx) for s in scores]; probs = [e / sum(ex) for e in ex]
    idx = max(range(len(probs)), key=lambda i: probs[i])
    label = msg_m["classes"][idx]
    return label, 1 - probs[msg_m["classes"].index("aman")], {c: round(float(p), 4) for c, p in zip(msg_m["classes"], probs)}

judol = ["https://slot-gacor-gampang-menang.xyz/daftar","https://togel-online-terpercaya.top/pasang",
 "https://maxwin-slot-88.live/login","http://judol-deposit-dana.click/main","https://rtp-gacor-hari-ini.site/",
 "https://situs-togel-4d-resmi.xyz/","https://slot-pragmatic-gacor99.top/deposit","http://togel-sydney-pools.club/",
 "https://gacor-slot-malam-ini.online/","https://casino-jackpot-terbesar.win/","https://gacor77-slot-maxwin.top/main",
 "https://togel-sgp-resmi-hari-ini.xyz/pasang","http://slot-depo-10k-murah.live/daftar",
 "https://situs-judol-gacor-88.club/login","https://maxwin-pragmatic-play99.online/"]
modern_https = [  # phishing https modern DENGAN sinyal leksikal (merek/kata pancingan) — kelas yang memang bisa dideteksi
 "https://login-bca-secure-verify.vercel.app/login",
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
 "https://www.google.com","https://www.bca.co.id","https://www.gojek.com"]
hard_modern = [  # hold-out (a) ASLI dari dataset user — hampir tanpa sinyal leksikal; BUKAN gate
 "https://netflix-frontend-dun.vercel.app/",
 "https://ordivalifusion.pages.dev/",
 "https://keraekken-loagginnusa.godaddysites.com/",
 "https://officalmetamask.gitbook.io/us/",
 "https://dheo96.github.io/"]

lines = []
def log(s):
    print(s); lines.append(s)
log(f"URL model: {url_m['model']} {url_m.get('model_version')} "
    f"({url_m.get('n_estimators', '-')} pohon, trusted_domains={len(TRUSTED)})")
log(f"Pesan model: {msg_m['model']} ({msg_m.get('format')}, vocab={len(msg_m['vocabulary'])})")
ok = 0; tot = 0
for u in judol + modern_https + legit:
    p_raw, p, lab, via = url_pred(u)
    exp = "Aman" if u in legit else "bukan Aman"
    good = (lab == "Aman") if u in legit else (lab != "Aman")
    ok += good; tot += 1
    log(f"URL p_raw={p_raw:.3f} p={p:.3f} {lab:9s} via={','.join(via) or '-':12s} {u} {'PASS' if good else 'FAIL'}")
log(f"URL gate probe {ok}/{tot}")
hard_ok = 0
for u in hard_modern:
    p_raw, p, lab, via = url_pred(u)
    good = lab != "Aman"; hard_ok += good
    log(f"HARD p_raw={p_raw:.3f} p={p:.3f} {lab:9s} {u} {'bukan-Aman' if good else 'AMAN (gagal deteksi — blind spot diketahui)'}")
log(f"Hard probe (bukan gate): {hard_ok}/{len(hard_modern)} bukan-Aman")

tests = [("SELAMAT! Anda menang slot gacor Rp25.000.000, klaim di slot-gacor-maxwin.xyz dengan deposit Rp200.000", "scam"),
 ("Pinjaman online tanpa jaminan cair 10 menit, hubungi WA 081234567890 sekarang, limit Rp8.000.000", "scam"),
 ("Akun BCA Anda akan diblokir, verifikasi di bca-verifikasi-aman.xyz dan masukkan kode OTP Anda", "phishing"),
 ("Paket Anda tertahan di bea cukai, bayar Rp350.000 ke rekening 1234567890 agar dikirim", "scam"),
 ("SELAMAT! Anda memenangkan hadiah undian Rp10.000.000, klaim sekarang di link berikut sebelum hangus", "scam"),
 ("Selamat ulang tahun Budi, semoga panjang umur dan sehat selalu", "aman"),
 ("Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya", "aman"),
 ("PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera sampai Minggu", "spam"),
 ("Kode OTP BNI Anda 482913, jangan berikan kode ini ke siapa pun termasuk petugas bank", "aman")]
mok = 0
for txt, exp in tests:
    lab, ps, probs = msg_pred(txt)
    good = (lab == exp) or (exp in ("scam", "phishing") and lab in ("scam", "phishing"))
    mok += good
    log(f"MSG {exp:8s} -> {lab:8s} p_mencurigakan={ps:.3f} {probs} {'PASS' if good else 'FAIL'} | {txt[:60]}")
log(f"Pesan probe {mok}/{len(tests)}")
gate_ok = (ok == tot) and (mok == len(tests))
log("HASIL: " + ("SEMUA PROBE GATE LOLOS" if gate_ok else "ADA PROBE GATE GAGAL"))
LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("log ->", LOG)
sys.exit(0 if gate_ok else 1)
