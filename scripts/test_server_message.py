"""Live-test server /predict/message via HTTP (tanpa httpx: pakai urllib).

Jalankan dari root proyek. Memulai uvicorn di port 8123, menunggu /health,
lalu POST 25 pesan (9 gate v3 + 16 probe independen) dan menulis log.
Usage: python scripts/test_server_message.py [label]  -> results/server_message_<label>.log
"""
import json, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

P = Path(__file__).resolve().parent.parent
VENV_PY = Path.home() / "workspace/projects/phishing-detection/.venv/bin/python"
CASES = [
 ("SLOT GACOR HARI INI! Menang maxwin Rp25.000.000, daftar di slot-gacor-maxwin.xyz, deposit Rp50.000 sekarang", "scam"),
 ("Pinjaman online tanpa jaminan cair 10 menit, hubungi WA 081234567890 sekarang, limit Rp8.000.000", "scam"),
 ("Akun BCA Anda akan diblokir, verifikasi di bca-verifikasi-aman.xyz dan masukkan kode OTP Anda", "phishing"),
 ("Paket Anda tertahan di bea cukai, bayar Rp350.000 ke rekening 1234567890 agar dikirim", "scam"),
 ("SELAMAT! Anda memenangkan hadiah undian Rp10.000.000, klaim sekarang di link berikut sebelum hangus", "scam"),
 ("Selamat ulang tahun Budi, semoga panjang umur dan sehat selalu", "aman"),
 ("Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya", "aman"),
 ("PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera sampai Minggu", "spam"),
 ("Kode OTP BNI Anda 482913, jangan berikan kode ini ke siapa pun termasuk petugas bank", "aman"),
 ("MAIN SLOT GACOR MALAM INI! RTP 98 persen dijamin maxwin, daftar sekarang di situs kami, depo 25 ribu jadi jutaan", "scam"),
 ("Butuh dana cepat? Pinjaman 5 juta cair 15 menit tanpa jaminan, cukup KTP, hubungi WA 081298765432", "scam"),
 ("Yth nasabah BCA, akun Anda terdeteksi login dari perangkat baru. Segera verifikasi dan masukkan kode OTP di link berikut sebelum akun diblokir", "phishing"),
 ("Paket Anda gagal dikirim karena alamat tidak lengkap. Klik tautan ini dan bayar biaya kirim ulang Rp27.500", "scam"),
 ("Selamat! Nomor Anda terpilih sebagai pemenang undian berhadiah mobil. Klaim hadiah dengan membayar pajak Rp1.500.000", "scam"),
 ("Selamat menempuh hidup baru ya, semoga bahagia selalu", "aman"),
 ("Barusan aku transfer 250 ribu buat bayar utang kemarin, cek rekening ya", "aman"),
 ("Promo akhir tahun! Beli 1 gratis 1 semua menu di Cafe Senja, berlaku sampai 31 Desember", "spam"),
 ("Kode verifikasi GoPay Anda adalah 739201. Jangan berikan kode ini kepada siapa pun.", "aman"),
 ("Paket Anda dengan resi JNE 1234567890123 sudah sampai di tujuan dan diterima oleh Budi", "aman"),
 ("Dibutuhkan segera karyawan gudang, gaji 8 juta per bulan, tanpa ijazah, bayar biaya administrasi 300 ribu untuk seragam", "scam"),
 ("Anda terdaftar sebagai penerima bansos Rp600.000, klik link untuk mencairkan dana sebelum kuota habis", "scam"),
 ("Nak ini papa, HP papa hilang, tolong kirim pulsa 200 ribu ke nomor ini segera ya", "scam"),
 ("Investasi crypto profit 30 persen per minggu, dijamin aman dan diawasi, modal mulai 100 ribu, daftar sekarang", "scam"),
 ("Jangan lupa bawa payung, katanya sore ini hujan deras", "aman"),
 ("Info BCA: Nikmati cashback 10 persen untuk transaksi QRIS di merchant favorit Anda periode Desember 2026. Syarat dan ketentuan berlaku", "spam"),
]

def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:8123{path}", data=data,
        headers={"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

label = sys.argv[1] if len(sys.argv) > 1 else "test"
proc = subprocess.Popen([str(VENV_PY), "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
                         "--port", "8123"], cwd=str(P / "backend"),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    health = None
    for _ in range(40):
        try:
            _, health = req("GET", "/health"); break
        except Exception:
            time.sleep(0.5)
    lines = [f"health: {health}"]
    n_ok = 0
    for i, (txt, exp) in enumerate(CASES):
        st, res = req("POST", "/predict/message", {"message": txt})
        pred = res.get("prediction"); ps = res.get("probability")
        good = pred == exp or (exp in ("scam", "phishing") and pred in ("scam", "phishing")) or (i == 24 and pred in ("spam", "aman"))
        n_ok += good
        lines.append(f"{'PASS' if good else 'FAIL'} [{i+1:02d}] harap={exp:8s} -> {pred:8s} p={ps} model={res.get('model')} fallback={res.get('fallback')} | {txt[:60]}")
    lines.append(f"Server /predict/message: {n_ok}/{len(CASES)} PASS")
    print("\n".join(lines))
    (P / "results" / f"server_message_{label}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.exit(0 if n_ok == len(CASES) else 1)
finally:
    proc.terminate()
