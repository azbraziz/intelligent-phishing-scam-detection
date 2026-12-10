#!/usr/bin/env python3
"""Tes live Fase 1 — URL Detection (Intelligent Phishing & Scam Detection).

Menjalankan backend FastAPI baru (backend/app.py) dengan model v1
(PHISHING_LOAD_MODEL=1 — disetujui pengguna 2026-12-08 22:37 WIB),
lalu memanggil GET /health, GET /model-info, POST /predict/url untuk
5 URL, POST /predict (alias lama) untuk 1 URL, dan POST
/predict/message (harus 501 — Fase 2 belum dibangun).

Output:
  results/api_test_url_v1.log
  results/url_test_comparison.csv

Target (sama seperti uji v2 2026-12-02, TIDAK diubah agar tidak
memalsukan hasil): legit prob < 0.30, phishing prob > 0.65.
Label Berbahaya butuh prob >= 0.70; hasil dicatat apa adanya.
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
LOG_PATH = RESULTS_DIR / "api_test_url_v1.log"
CSV_PATH = RESULTS_DIR / "url_test_comparison.csv"
PORT = int(os.environ.get("PORT", "8001"))
BASE = f"http://127.0.0.1:{PORT}"
# Interpreter .venv proyek lama (punya semua dependensi backend).
OLD_VENV_PYTHON = (
    Path.home()
    / "workspace/projects/phishing-detection/.venv/bin/python"
)

CASES = [
    ("https://www.google.com", "legit", "<0.30"),
    ("https://www.wikipedia.org", "legit", "<0.30"),
    ("http://192.168.1.1/login@bank-secure-update.com", "phishing-sintetis", ">0.65"),
    ("https://login-bca-secure-verify.tk/update?user=admin@bank-bca.com", "phishing-sintetis", ">0.65"),
    # URL ke-5: feed OpenPhish 2026-12-08 22:38 WIB (curl -L openphish.com/feed.txt).
    ("http://netflix-azerbaycan.vercel.app/", "phishing-openphish", ">0.65"),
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
    log(lines, f"=== Tes Live Fase 1 — URL Detection — {now} ===")
    log(lines, f"Proyek: {PROJECT_DIR}")
    log(lines, "Model: RandomForest v1 (models/best_model.pkl, disalin dari proyek lama;")
    log(lines, "  SHA-256 2333f2e77b3bdbcecf2a75799a2c72353f05946b47ea22694bb0e9e4957d92c2)")
    log(lines, "  Gate: PHISHING_LOAD_MODEL=1 (disetujui pengguna 2026-12-08 22:37 WIB)")
    log(lines, "  Model v2 ablation TIDAK dipakai dan TIDAK disalin.")
    log(lines, "Endpoint utama: POST /predict/url (alias lama POST /predict tetap ada)")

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
        log(lines, f"\n--- GET /model-info (HTTP {status})")
        log(lines, "model=%s loaded=%s message_detection=%s" % (
            info.get("model"), info.get("model_loaded"),
            (info.get("message_detection") or {}).get("status")))

        rows: list[dict] = []
        n_pass = 0
        for url, kind, target in CASES:
            t0 = time.time()
            status, data = http_json("POST", "/predict/url", {"url": url})
            elapsed = time.time() - t0
            prob = data.get("probability") if isinstance(data, dict) else None
            if prob is None:
                log(lines, f"\n--- {url}\n    jenis: {kind} | GAGAL (HTTP {status}): {data}")
                rows.append({"url": url, "kind": kind, "prob": "", "prediction": "",
                             "label": "", "risk_level": "", "fetch_status": "",
                             "elapsed_sec": round(elapsed, 1), "target": target,
                             "target_pass": False, "reasons": str(data)[:200]})
                continue
            if kind == "legit":
                passed = prob < 0.30
            else:
                passed = prob > 0.65
            n_pass += 1 if passed else 0
            feats = data.get("features") or []
            log(lines, f"\n--- {url}")
            log(lines, f"    jenis: {kind} | target: prob {target}")
            log(lines, f"    v1-baru: prob={prob:.4f} pred={data.get('prediction')} "
                       f"label={data.get('label')} risk={data.get('risk_level')} "
                       f"fallback={data.get('fallback')} model={data.get('model')} "
                       f"extractor={data.get('extractor_version')} "
                       f"({elapsed:.1f} dtk) | TARGET: {'PASS' if passed else 'FAIL'}")
            log(lines, f"    fitur: {feats}")
            for reason in (data.get("reasons") or []):
                log(lines, f"    - {reason}")
            rows.append({
                "url": url, "kind": kind, "prob": prob,
                "prediction": data.get("prediction"), "label": data.get("label"),
                "risk_level": data.get("risk_level"),
                "fetch_status": "",
                "elapsed_sec": round(elapsed, 1), "target": target,
                "target_pass": passed,
                "reasons": " | ".join(data.get("reasons") or []),
            })

        # Alias lama + placeholder Fase 2.
        status, data = http_json("POST", "/predict", {"url": "https://www.google.com"})
        log(lines, f"\n--- POST /predict (alias lama, google.com, HTTP {status})")
        log(lines, f"    prob={data.get('probability')} label={data.get('label')} "
                   f"risk={data.get('risk_level')} fallback={data.get('fallback')}")
        status, data = http_json("POST", "/predict/message",
                                 {"message": "Selamat Anda menang hadiah, klik link ini"})
        log(lines, f"\n--- POST /predict/message (HTTP {status}, harus 501)")
        log(lines, f"    {data.get('detail', data)}")

        log(lines, f"\nRINGKASAN: {n_pass}/{len(CASES)} target tercapai.")
        log(lines, "CATATAN JUJUR: target yang FAIL dilaporkan apa adanya — "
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
