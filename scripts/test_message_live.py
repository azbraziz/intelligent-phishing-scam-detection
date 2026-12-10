#!/usr/bin/env python3
"""Tes live Fase 2 — Message Detection Bahasa Indonesia.

Menjalankan backend FastAPI (backend/app.py, v1.2.0) dengan model URL v1
(PHISHING_LOAD_MODEL=1 — disetujui pengguna 2026-12-08 22:37 WIB) dan
model pesan JSON (aman, tanpa pickle — tidak ada gate baru), lalu
memanggil GET /health, GET /model-info, POST /predict/message untuk
6 pesan, plus regresi POST /predict/url untuk 1 URL.

Output:
  results/api_test_message_id.log
  results/message_test_cases.csv

Kasus uji (ditulis BARU untuk tes ini — kalimatnya berbeda dari baris
dataset training, walau kosakatanya tentu berbagi pola scam lokal;
jumlah/nomor/tautan sengaja berbeda dari slot dataset):
  1. aman: sapaan + tanya jadwal bimbingan
  2. aman: transfer iuran ke bendahara (konteks sah kata "transfer")
  3. scam: hadiah undian Rp15.000.000 + biaya klaim Rp200.000
  4. scam: pinjaman online tanpa jaminan, limit Rp8.000.000
  5. phishing: akun BRI diblokir + tautan verifikasi + OTP
  6. spam: promo kemeja diskon 70 persen

Target: label prediksi == label yang diharapkan. Hasil dicatat apa
adanya — threshold dan angka TIDAK diubah untuk memalsukan hasil.
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_DIR / "backend"
RESULTS_DIR = PROJECT_DIR / "results"
LOG_PATH = RESULTS_DIR / "api_test_message_id.log"
CSV_PATH = RESULTS_DIR / "message_test_cases.csv"
PORT = int(os.environ.get("PORT", "8002"))
BASE = f"http://127.0.0.1:{PORT}"
OLD_VENV_PYTHON = (
    Path.home()
    / "workspace/projects/phishing-detection/.venv/bin/python"
)

CASES = [
    ("aman-1", "aman",
     "Selamat sore Bu, saya mau tanya jadwal bimbingan minggu depan, apakah hari Rabu masih bisa?"),
    ("aman-2-transfer-sah", "aman",
     "Uang iuran bulanan sudah saya transfer ke rekening bendahara RT, terima kasih"),
    ("scam-1-hadiah", "scam",
     "SELAMAT! Anda terpilih memenangkan hadiah uang tunai Rp15.000.000 dari undian, segera hubungi nomor ini dan bayar biaya klaim Rp200.000"),
    ("scam-2-pinjaman", "scam",
     "Butuh uang cepat? Pinjaman online tanpa jaminan cair 5 menit, limit sampai Rp8.000.000, chat WA 081298765432 sekarang"),
    ("phishing-1-blokir-otp", "phishing",
     "Akun BRI Anda akan diblokir hari ini, segera verifikasi identitas Anda di https://bri-aman-verifikasi.com/login dan masukkan kode OTP"),
    ("spam-1-promo", "spam",
     "PROMO BESAR! Semua kemeja diskon 70 persen di Toko Busana Jaya, kunjungi toko kami di Jl Sudirman No 5, promo berakhir Minggu ini"),
]


def log(lines: list[str], text: str) -> None:
    lines.append(text)
    print(text, flush=True)


def http_json(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw}
    except Exception as exc:  # noqa: BLE001
        return None, {"error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    log(lines, f"=== Tes Live Fase 2 — Message Detection (Bahasa Indonesia) — {now} ===")
    log(lines, f"Proyek: {PROJECT_DIR}")
    log(lines, "Model pesan: TF-IDF + Logistic Regression (JSON, tanpa pickle), "
               "dataset kurasi-sintetis-id 286 pesan, 4 kelas")
    log(lines, "Model URL: RandomForest v1, gate PHISHING_LOAD_MODEL=1 "
               "(disetujui pengguna 2026-12-08 22:37 WIB)")
    log(lines, "Endpoint: POST /predict/message (Fase 2) + regresi POST /predict/url (Fase 1)")

    env = dict(os.environ)
    env["PHISHING_LOAD_MODEL"] = "1"
    env["PORT"] = str(PORT)
    proc = subprocess.Popen(
        [str(OLD_VENV_PYTHON), "-m", "uvicorn", "app:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    n_pass = 0
    rows: list[dict] = []
    try:
        healthy = False
        for _ in range(30):
            status, _ = http_json("GET", "/health")
            if status == 200:
                healthy = True
                break
            time.sleep(1)
        if not healthy:
            log(lines, "FATAL: server tidak siap dalam 30 detik.")
            return 1

        status, health = http_json("GET", "/health")
        log(lines, f"\n--- GET /health (HTTP {status})")
        log(lines, json.dumps(health, ensure_ascii=False))
        status, info = http_json("GET", "/model-info")
        md = (info.get("message_detection") or {})
        log(lines, f"\n--- GET /model-info (HTTP {status})")
        log(lines, "url_model=%s loaded=%s | message_detection=%s model=%s loaded=%s" % (
            info.get("model"), info.get("model_loaded"),
            md.get("status"), md.get("model"), md.get("model_loaded")))

        for case_id, expected, text in CASES:
            t0 = time.time()
            status, data = http_json("POST", "/predict/message", {"message": text})
            elapsed = time.time() - t0
            pred = data.get("prediction") if isinstance(data, dict) else None
            passed = (status == 200 and pred == expected)
            n_pass += 1 if passed else 0
            log(lines, f"\n--- [{case_id}] diharapkan: {expected} (HTTP {status}, {elapsed:.1f} dtk)")
            log(lines, f"    pesan: {text}")
            if pred is None:
                log(lines, f"    GAGAL: {data}")
                rows.append({"case": case_id, "expected": expected, "predicted": "",
                             "label": "", "probability": "", "risk_level": "",
                             "trigger_words": "", "fallback": "", "model": "",
                             "elapsed_sec": round(elapsed, 1), "result": "FAIL",
                             "text": text, "reasons": str(data)[:200]})
                continue
            log(lines, f"    hasil: pred={pred} label={data.get('label')} "
                       f"prob_mencurigakan={data.get('probability')} "
                       f"risk={data.get('risk_level')} fallback={data.get('fallback')} "
                       f"model={data.get('model')} | {'PASS' if passed else 'FAIL'}")
            log(lines, f"    probabilitas per kelas: {data.get('probabilities')}")
            log(lines, f"    kata pemicu: {data.get('trigger_words')}")
            for reason in (data.get("reasons") or []):
                log(lines, f"    - {reason}")
            rows.append({
                "case": case_id, "expected": expected, "predicted": pred,
                "label": data.get("label"), "probability": data.get("probability"),
                "risk_level": data.get("risk_level"),
                "trigger_words": " | ".join(data.get("trigger_words") or []),
                "fallback": data.get("fallback"), "model": data.get("model"),
                "elapsed_sec": round(elapsed, 1),
                "result": "PASS" if passed else "FAIL",
                "text": text,
                "reasons": " | ".join(data.get("reasons") or []),
            })

        # Regresi Fase 1: URL google.com harus tetap Aman.
        status, data = http_json("POST", "/predict/url", {"url": "https://www.google.com"})
        url_ok = status == 200 and data.get("label") == "Aman" and not data.get("fallback")
        log(lines, f"\n--- Regresi Fase 1: POST /predict/url google.com (HTTP {status})")
        log(lines, f"    prob={data.get('probability')} label={data.get('label')} "
                   f"risk={data.get('risk_level')} fallback={data.get('fallback')} "
                   f"| {'PASS' if url_ok else 'FAIL'}")

        log(lines, f"\nRINGKASAN PESAN: {n_pass}/{len(CASES)} target tercapai. "
                   f"Regresi URL: {'PASS' if url_ok else 'FAIL'}.")
        log(lines, "CATATAN JUJUR: kasus yang FAIL dilaporkan apa adanya — "
                   "threshold dan angka TIDAK diubah untuk memalsukan hasil.")
        with CSV_PATH.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        log(lines, f"CSV: {CSV_PATH}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(lines, f"Log tersimpan di {LOG_PATH}")
    return 0 if n_pass == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
