"""Inference Message Detection (Fase 2) — Bahasa Indonesia saja.

v3.0 (2026-12-09): model pesan server = message_model_v3.json
(LinearSVC terkalibrasi, 2.662 pesan, akurasi test 0,9625, F1 macro
0,9633) — sama dengan model offline di Flutter, jadi server dan HP
sekarang sepakat. Fallback otomatis ke message_model.json v1 bila
file v3 tidak ada/rusak.

KEAMANAN (penting): modul ini TIDAK PERNAH memuat file pickle.
Model teks dimuat dari `message_detection/models/message_model.json`
— ekspor aman berisi vocabulary, idf, bobot linear, dan bias.
`json.load` tidak menjalankan kode, tidak seperti `joblib.load`.
File pickle `message_model.pkl` hanya artefak training dan tidak
dipakai di sini.

Inference meniru persis pipeline training (sklearn):
  TF-IDF: token = clean_text(teks).split(), n-gram kata 1-2,
  tf = jumlah mentah, kali idf, normalisasi L2
  pada bagian TF-IDF saja, lalu 12 fitur buatan ditambahkan apa adanya.
  logits = W.x + b, probabilitas = softmax(logits).

Kelas: aman / spam / scam / phishing.
`probability` di API = 1 - P(aman) (probabilitas mencurigakan),
sejajar dengan `probability` URL (= probabilitas phishing).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

PROJECT_DIR = Path(__file__).resolve().parent.parent
# v3.0 (2026-12-09): server memakai model pesan v3 — LinearSVC terkalibrasi,
# latih dari 2.662 pesan (v2 843 + dataset user 1.772 + addon 47), akurasi
# test 0,9625 / F1 macro 0,9633. Format JSON-nya sama persis dengan v1/v2
# (TF-IDF 1-2 gram + 12 fitur buatan, logits = W.x + b, softmax), jadi
# inference di bawah tidak berubah. Satu catatan jujur: untuk SVC
# terkalibrasi, softmax atas skor linear adalah aproksimasi probabilitas
# kalibrasi (lihat note di file JSON v3). Bila v3 hilang/rusak, fallback
# otomatis ke message_model.json v1 (LogisticRegression, 286 pesan).
MODEL_JSON_PATH = PROJECT_DIR / "message_detection" / "models" / "message_model_v3.json"
MODEL_JSON_FALLBACK_PATH = PROJECT_DIR / "message_detection" / "models" / "message_model.json"

# Agar `from message_detection.text_features import ...` di bawah bisa
# jalan saat modul ini diimpor dari backend/app.py.
import sys as _sys

if str(PROJECT_DIR) not in _sys.path:
    _sys.path.insert(0, str(PROJECT_DIR))

CLASSES = ["aman", "spam", "scam", "phishing"]
LABEL_ID = {"aman": 0, "spam": 1, "scam": 2, "phishing": 3}
RISK_LEVEL = {"aman": "Rendah", "spam": "Sedang", "scam": "Tinggi", "phishing": "Berbahaya"}

_model: dict | None = None
_model_path: str | None = None
_load_error: str | None = None


def _load() -> dict | None:
    global _model, _model_path, _load_error
    if _model is not None:
        return _model
    for path in (MODEL_JSON_PATH, MODEL_JSON_FALLBACK_PATH):
        if not path.exists():
            continue
        try:
            # json.load: aman, tidak mengeksekusi kode.
            _model = json.loads(path.read_text(encoding="utf-8"))
            _model_path = str(path)
            return _model
        except Exception as exc:  # noqa: BLE001
            _load_error = f"Gagal membaca model JSON {path}: {exc}"
    if _model is None and _load_error is None:
        _load_error = (
            f"File model JSON tidak ditemukan: {MODEL_JSON_PATH} "
            f"dan {MODEL_JSON_FALLBACK_PATH}"
        )
    return None


def model_file() -> str | None:
    _load()
    return _model_path


def is_loaded() -> bool:
    return _load() is not None


def load_error() -> str | None:
    _load()
    return _load_error


def model_name() -> str:
    m = _load()
    return str(m.get("model", "not-loaded")) if m else "not-loaded"


def _tfidf_vector(text: str, model: dict) -> tuple[np.ndarray, list[str]]:
    """Vektor TF-IDF ternormalisasi L2 + daftar token n-gram yang ada."""
    from message_detection.text_features import clean_text

    tokens = clean_text(text).split()
    ngrams: list[str] = list(tokens)
    ngrams += [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
    vocab: dict = model["vocabulary"]
    idf: list = model["idf"]
    counts: dict[int, int] = {}
    present: list[str] = []
    for ng in ngrams:
        idx = vocab.get(ng)
        if idx is not None:
            counts[idx] = counts.get(idx, 0) + 1
            if ng not in present:
                present.append(ng)
    vec = np.zeros(len(vocab), dtype=float)
    for idx, c in counts.items():
        # sklearn default sublinear_tf=False: tf = jumlah mentah.
        vec[idx] = float(c) * float(idf[idx])
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec, present


def _handcrafted(text: str) -> list[float]:
    from message_detection.text_features import handcrafted_features_one

    return handcrafted_features_one(text)


def _softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - float(np.max(logits))
    e = np.exp(z)
    return e / float(np.sum(e))


def predict(text: str) -> dict:
    """Prediksi satu pesan Indonesia. Mengembalikan dict hasil ML."""
    from message_detection.text_features import (
        find_trigger_words, handcrafted_features_one, HANDCRAFTED_NAMES)

    model = _load()
    if model is None:
        return _fallback_predict(text)
    classes: list[str] = list(model.get("classes", CLASSES))
    weights = np.array(model["weights"], dtype=float)
    bias = np.array(model["bias"], dtype=float)
    tfidf_vec, _ = _tfidf_vector(text, model)
    hand = np.array(_handcrafted(text), dtype=float)
    x = np.concatenate([tfidf_vec, hand])
    logits = weights @ x + bias
    probs = _softmax(logits)
    pred_idx = int(np.argmax(probs))
    label = classes[pred_idx]
    prob_map = {c: round(float(probs[i]), 4) for i, c in enumerate(classes)}

    # Token kontributor: fitur TF-IDF yang paling mendorong kelas
    # prediksi dibanding kelas "aman".
    aman_idx = classes.index("aman")
    contrib: list[tuple[float, str]] = []
    for j, val in enumerate(tfidf_vec):
        if val > 0:
            delta = float(weights[pred_idx, j] - weights[aman_idx, j])
            if delta > 0:
                contrib.append((float(val) * delta, model["feature_names"][j]))
    contrib.sort(reverse=True)
    # Saring token generik / angka murni supaya highlight bermakna
    # ("000" dari nominal, "nomor"/"anda" terlalu umum).
    _generic = {"nomor", "anda", "tautan", "nomorhp", "nomorrekening", "rp"}
    top_tokens = [tok for _, tok in contrib[:6]
                  if not tok.replace(" ", "").isdigit() and tok not in _generic][:3]
    trigger_words = find_trigger_words(text)
    for tok in top_tokens:
        if tok not in trigger_words and " " not in tok:
            trigger_words.append(tok)

    hand_flags = {
        name: bool(v) if i < 11 else round(float(v), 4)
        for i, (name, v) in enumerate(zip(HANDCRAFTED_NAMES, hand))
    }
    return {
        "label": label,
        "label_id": LABEL_ID[label],
        "probabilities": prob_map,
        "probability": round(1.0 - prob_map["aman"], 4),
        "trigger_words": trigger_words,
        "top_tokens": top_tokens,
        "handcrafted": hand_flags,
        "model": str(model.get("model", "unknown")),
        "fallback": False,
    }


def _fallback_predict(text: str) -> dict:
    """Fallback rule-based bila file JSON tidak ada — ditandai jujur."""
    from message_detection.text_features import find_trigger_words

    low = text.lower()
    triggers = find_trigger_words(text)
    score = 0.0
    if re.search(r"https?://\S+|www\.\S+|bit\.ly|tinyurl\.com|s\.id", text):
        score += 0.35
    if any(w in low for w in ["otp", "kode otp", "verifikasi", "aktivasi"]):
        score += 0.25
    if any(w in low for w in ["hadiah", "menang", "undian", "gratis"]):
        score += 0.2
    if any(w in low for w in ["transfer", "rekening", "biaya admin"]):
        score += 0.2
    if any(w in low for w in ["segera", "akan diblokir", "hari ini saja"]):
        score += 0.1
    score = min(score, 0.95)
    if score >= 0.7:
        label = "phishing" if "http" in low or "otp" in low else "scam"
    elif score >= 0.4:
        label = "scam"
    elif score >= 0.15:
        label = "spam"
    else:
        label = "aman"
    prob_map = {c: 0.0 for c in CLASSES}
    prob_map["aman"] = round(1.0 - score, 4)
    if label != "aman":
        prob_map[label] = round(score, 4)
    return {
        "label": label,
        "label_id": LABEL_ID[label],
        "probabilities": prob_map,
        "probability": round(score, 4),
        "trigger_words": triggers,
        "top_tokens": triggers[:3],
        "handcrafted": {},
        "model": "rule-based-fallback",
        "fallback": True,
    }


def explain(label: str, result: dict, text: str) -> list[str]:
    """Alasan singkat berbahasa Indonesia untuk hasil prediksi."""
    reasons: list[str] = []
    hand = result.get("handcrafted", {})
    if hand.get("has_url"):
        reasons.append("Pesan mengandung tautan (link).")
    if hand.get("has_shortener"):
        reasons.append("Tautan memakai pemendek link (mis. bit.ly) yang menyembunyikan alamat asli.")
    if hand.get("has_phone"):
        reasons.append("Pesan mencantumkan nomor HP untuk dihubungi.")
    if hand.get("has_long_digits"):
        reasons.append("Pesan mencantumkan deretan angka panjang (kemungkinan nomor rekening).")
    if hand.get("has_otp"):
        reasons.append("Pesan menyebut OTP / kode verifikasi — bank tidak pernah meminta kode ini.")
    if hand.get("has_verifikasi"):
        reasons.append("Pesan meminta verifikasi / aktivasi akun.")
    if hand.get("has_transfer"):
        reasons.append("Pesan meminta transfer atau pembayaran biaya.")
    if hand.get("has_hadiah"):
        reasons.append("Pesan menjanjikan hadiah / kemenangan / sesuatu yang gratis.")
    if hand.get("has_urgency"):
        reasons.append("Pesan memakai nada mendesak (segera, hari ini saja, akan diblokir).")
    if hand.get("has_login"):
        reasons.append("Pesan mengarahkan untuk login / mengklik tautan.")
    for w in result.get("trigger_words", [])[:3]:
        reasons.append(f"Kata pemicu terdeteksi: “{w}”.")
    if label == "aman":
        reasons = reasons or ["Tidak ditemukan pola penipuan yang jelas pada pesan ini."]
        reasons.insert(0, "Pesan terlihat seperti percakapan normal sehari-hari.")
    elif label == "spam":
        reasons.insert(0, "Pesan terdeteksi sebagai promo/iklan (spam), bukan percakapan biasa.")
    elif label == "scam":
        reasons.insert(0, "Pesan terdeteksi sebagai penipuan (scam) berdasarkan pola bahasanya.")
    else:
        reasons.insert(0, "Pesan terdeteksi sebagai phishing: mengarah ke tautan / permintaan data sensitif.")
    if result.get("fallback"):
        reasons.insert(0, "PERINGATAN: model ML teks belum dimuat, hasil ini dari aturan sederhana, BUKAN dari model Machine Learning.")
    return reasons
