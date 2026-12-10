"""Probe URL v3 INDEPENDEN (bukan probe training): URL baru yang tidak ada di
training maupun di verify_offline_json.py. Men-skor ulang dari file JSON
(mobile/assets/models/url_model_v3.json) dengan rumus deployed yang sama:
RF traversal -> trusted cap -> judol boost.
Jalankan dari root proyek:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/probe_url_v3_independent.py
Log: results/url_probe_v3_independent.log. Exit 1 bila ada kasus Aman/legit yang gagal.
Kasus phishing https tanpa sinyal leksikal (vercel) dilaporkan apa adanya (diketahui).
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from url_lexical.url_lexical_features import lexical_features
P = Path(__file__).resolve().parent.parent
LOG = P / "results" / "url_probe_v3_independent.log"
url_m = json.loads((P / "mobile/assets/models/url_model_v3.json").read_text())
TRUSTED = set(url_m.get("trusted_domains", []))
TRUSTED_MAX = float(url_m.get("trusted_rule", {}).get("max_probability", 0.10))

def _trusted_host(u):
    from urllib.parse import urlparse
    h = (urlparse(u if u.startswith("http") else "https://" + u).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h

def url_pred(u):
    f = lexical_features(u)
    ps = []
    for t in url_m["trees"]:
        node = 0
        while t["feature"][node] != -2:
            node = t["left"][node] if f[t["feature"][node]] <= t["threshold"][node] else t["right"][node]
        v0, v1 = t["value"][node]
        ps.append(v1 / (v0 + v1) if (v0 + v1) > 0 else 0.0)
    p_raw = float(sum(ps) / len(ps))
    p, via = p_raw, []
    if _trusted_host(u) in TRUSTED:
        p = min(p, TRUSTED_MAX); via.append("trusted")
    host = u.lower()
    if any(w in host for w in url_m["judol_keywords"]) and (
            any(t in host for t in url_m["suspicious_tlds"]) or u.startswith("http://")):
        p = max(p, url_m["rule_boost"]["min_probability"]); via.append("judol-boost")
    return p_raw, p, ("Berbahaya" if p >= 0.70 else "Waspada" if p >= 0.40 else "Aman"), via

# (url, harapan: "Aman" atau "bukan Aman", catatan)
CASES = [
 # legit — termasuk varian yang gagal di probe independen 03:00 WIB
 ("https://www.tokopedia.com/product/12345-sepatu", "Aman", "varian produk Tokopedia; 03:00 WIB skor 0,682 Waspada"),
 ("https://www.shopee.co.id/search?keyword=sepatu&price=100000", "Aman", "03:00 WIB skor 0,986 Berbahaya"),
 ("https://www.google.com/search?q=jadwal+kereta+2026", "Aman", "03:00 WIB skor 0,862 Berbahaya"),
 ("https://www.tokopedia.com/sepatu-nike-air-max-12345678", "Aman", "03:00 WIB skor 0,959 Berbahaya"),
 ("https://www.wikipedia.org/wiki/Sejarah", "Aman", "03:00 WIB skor 0,096 Aman"),
 ("https://www.bca.co.id/login", "Aman", "03:00 WIB skor 0,166 Aman"),
 ("https://stackoverflow.com/questions/79631234/how-to-fix-null-pointer-exception-in-java-spring-boot", "Aman", "pertanyaan SO panjang ber-digit (baru)"),
 ("https://www.shopee.co.id/product/987654321/123456789", "Aman", "produk Shopee ber-digit (baru)"),
 ("https://www.detik.com/sepakbola/liga-indonesia/d-7654321/hasil-pertandingan-tadi-malam", "Aman", "artikel Detik ber-ID (baru)"),
 ("https://www.youtube.com/watch?v=jNQXAC9IVRw", "Aman", "video YouTube (baru)"),
 ("https://www.tiket.com/hotel/detail/987654/hotel-aston-jakarta", "Aman", "hotel Tiket ber-digit (baru)"),
 # phishing / judol — baru, tidak ada di training
 ("https://slot-gacor-777-terbaru.xyz/daftar", "bukan Aman", "judol host baru"),
 ("https://togel-macau-2026.live/pasang", "bukan Aman", "judol host baru"),
 ("https://gacor-slot-88-baru.online/", "bukan Aman", "judol host baru"),
 ("https://bri-verifikasi-data.top/login", "bukan Aman", "phishing pendek baru"),
 ("https://login-bca-secure-verify.tk/update?user=admin@bank-bca.com", "bukan Aman", "phishing sintetis v1 (1,000 dulu)"),
 ("http://192.168.1.1/login@bank-secure-update.com", "bukan Aman", "phishing IP+@ sintetis v1 (1,000 dulu)"),
 # kasus sulit yang diketahui (dilaporkan apa adanya, bukan gate)
 ("https://netflix-azerbaycan.vercel.app/", "bukan Aman", "KENOWN MISS 03:00 WIB 0,098 Aman — phishing https tanpa sinyal leksikal"),
 ("https://twomensnap.com/login", "bukan Aman", "live miss v2 0,145 — cek perbaikan"),
]
# cek kebocoran kasar: URL tidak boleh sama persis dengan baris dataset user
user_csv = (P / "data" / "user" / "url_features_extracted1_1_10xz.csv").read_text(errors="ignore")
lines = [f"Model: {url_m['model']} {url_m.get('model_version')} (trusted={len(TRUSTED)})"]
n_ok = n_tot = 0
n_known = 0
for u, exp, note in CASES:
    leak = u in user_csv
    p_raw, p, lab, via = url_pred(u)
    good = (lab == "Aman") if exp == "Aman" else (lab != "Aman")
    known = "KENOWN" in note or "live miss" in note
    if not known:
        n_ok += good; n_tot += 1
    else:
        n_known += good
    s = (f"{'PASS' if good else 'FAIL'} p_raw={p_raw:.3f} p={p:.3f} {lab:9s} via={','.join(via) or '-':12s} "
         f"harap={exp:10s} {'BOCOR-DATASET!' if leak else ''} {u}  [{note}]")
    print(s); lines.append(s)
lines.append(f"Probe independen (di luar kasus sulit yang diketahui): {n_ok}/{n_tot} PASS")
lines.append(f"Kasus sulit yang diketahui: {n_known}/2 bukan-Aman")
print(lines[-2]); print(lines[-1])
LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("log ->", LOG)
sys.exit(0 if n_ok == n_tot else 1)
