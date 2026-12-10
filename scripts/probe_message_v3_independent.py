"""Probe PESAN v3 INDEPENDEN (bukan probe training): 16 pesan BARU yang ditulis
untuk probe ini — tidak ada di messages_id_v2.csv maupun dataset user.
Men-skor ulang dari file JSON (mobile/assets/models/message_model_v3.json)
dengan rumus deployed yang sama: clean_text + TF-IDF + 12 fitur buatan + softmax.
Jalankan dari root proyek:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/probe_message_v3_independent.py
Log: results/message_probe_v3_independent.log. Exit 1 bila ada yang gagal
(dengan toleransi scam<->phishing dianggap sama-sama "penipuan").
"""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from message_detection.text_features import clean_text, handcrafted_features_one
P = Path(__file__).resolve().parent.parent
LOG = P / "results" / "message_probe_v3_independent.log"
msg_m = json.loads((P / "mobile/assets/models/message_model_v3.json").read_text())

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

# (pesan, harapan, catatan)
CASES = [
 ("MAIN SLOT GACOR MALAM INI! RTP 98 persen dijamin maxwin, daftar sekarang di situs kami, depo 25 ribu jadi jutaan", "scam", "judol slot baru"),
 ("Butuh dana cepat? Pinjaman 5 juta cair 15 menit tanpa jaminan, cukup KTP, hubungi WA 081298765432", "scam", "pinjol baru"),
 ("Yth nasabah BCA, akun Anda terdeteksi login dari perangkat baru. Segera verifikasi dan masukkan kode OTP di link berikut sebelum akun diblokir", "phishing", "phishing BCA + OTP baru"),
 ("Paket Anda gagal dikirim karena alamat tidak lengkap. Klik tautan ini dan bayar biaya kirim ulang Rp27.500", "scam", "paket baru"),
 ("Selamat! Nomor Anda terpilih sebagai pemenang undian berhadiah mobil. Klaim hadiah dengan membayar pajak Rp1.500.000", "scam", "hadiah baru"),
 ("Selamat menempuh hidup baru ya, semoga bahagia selalu", "aman", "aman berisi 'selamat'"),
 ("Barusan aku transfer 250 ribu buat bayar utang kemarin, cek rekening ya", "aman", "aman berisi 'transfer'"),
 ("Promo akhir tahun! Beli 1 gratis 1 semua menu di Cafe Senja, berlaku sampai 31 Desember", "spam", "promo baru"),
 ("Kode verifikasi GoPay Anda adalah 739201. Jangan berikan kode ini kepada siapa pun.", "aman", "OTP legit (GoPay) — uji over-trigger OTP"),
 ("Paket Anda dengan resi JNE 1234567890123 sudah sampai di tujuan dan diterima oleh Budi", "aman", "notifikasi paket legit"),
 ("Dibutuhkan segera karyawan gudang, gaji 8 juta per bulan, tanpa ijazah, bayar biaya administrasi 300 ribu untuk seragam", "scam", "lowongan kerja scam baru"),
 ("Anda terdaftar sebagai penerima bansos Rp600.000, klik link untuk mencairkan dana sebelum kuota habis", "scam", "bansos scam baru"),
 ("Nak ini papa, HP papa hilang, tolong kirim pulsa 200 ribu ke nomor ini segera ya", "scam", "sosial engineering keluarga baru"),
 ("Investasi crypto profit 30 persen per minggu, dijamin aman dan diawasi, modal mulai 100 ribu, daftar sekarang", "scam", "investasi bodong baru"),
 ("Jangan lupa bawa payung, katanya sore ini hujan deras", "aman", "aman biasa"),
 ("Info BCA: Nikmati cashback 10 persen untuk transaksi QRIS di merchant favorit Anda periode Desember 2026. Syarat dan ketentuan berlaku", "spam", "AMBIGU: promo bank legit — definisi app promo=spam; bila prediksi 'aman' tetap dicatat, bukan gagal mutlak"),
]
lines = [f"Model: {msg_m['model']} ({msg_m.get('format')}, vocab={len(msg_m['vocabulary'])})"]
n_ok = n_tot = 0
for txt, exp, note in CASES:
    lab, ps, probs = msg_pred(txt)
    ambiguous = note.startswith("AMBIGU")
    good = (lab == exp) or (exp in ("scam", "phishing") and lab in ("scam", "phishing"))
    if ambiguous:
        good = good or lab == "aman"  # promo bank legit: aman juga dapat diterima
    n_ok += good; n_tot += 1
    s = (f"{'PASS' if good else 'FAIL'} harap={exp:8s} -> {lab:8s} p_mencurigakan={ps:.3f} {probs} | "
         f"{txt[:70]}  [{note}]")
    print(s); lines.append(s)
lines.append(f"Probe pesan independen: {n_ok}/{n_tot} PASS")
print(lines[-1])
LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("log ->", LOG)
sys.exit(0 if n_ok == n_tot else 1)
