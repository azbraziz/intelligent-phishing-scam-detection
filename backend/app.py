"""Backend FastAPI — Intelligent Phishing & Scam Detection System.

Fase 1: URL Detection saja. Message Detection / NLP (Fase 2) DIBANGUN
2026-12-08 — lihat `message_detection/` dan status di /model-info.

Endpoint:
  GET  /health          -> status server & apakah model ML sudah termuat
  GET  /model-info      -> info model URL + model pesan, metrik, status Fase 2
  POST /predict/url     -> klasifikasi satu URL (endpoint utama Fase 1)
  POST /predict         -> alias lama dari /predict/url (kompatibilitas)
  POST /predict/message -> klasifikasi satu pesan Indonesia (Fase 2)

Model pesan dimuat dari `message_detection/models/message_model.json`
(ekspor JSON yang aman — TIDAK memakai pickle, jadi tidak ada gate
pickle baru). Model URL tetap memakai gate PHISHING_LOAD_MODEL=1
seperti Fase 1.

Ekstraktor v2 (`feature_extractor.py`, disalin dari proyek
phishing-detection 2026-12-02): 13 dari 17 fitur yang dulu 0 kini terisi
lewat fetch konten + WHOIS/RDAP + DNS/DoH + verifikasi SSL + Tranco
top-100k. 4 fitur tetap 0 (Page_Rank, Google_Index,
Links_pointing_to_page, Statistical_report) — tidak ada sumber gratis
tanpa API key.

Model dimuat dari ../models/best_model.pkl (joblib, RandomForest v1)
bila file sudah ada DAN pemuatan pickle diizinkan secara eksplisit lewat
environment variable PHISHING_LOAD_MODEL=1. Pemuatan ini disetujui
pengguna pada 2026-12-08 22:37 WIB ("Ya, setuju lanjutkan 5 langkah
itu"), yang mencakup: salin extractor v2, salin model v1 saja (bukan
model v2 ablation), load pickle v1 dengan pola PHISHING_LOAD_MODEL=1,
jalankan backend + tes live, dan adaptasi kode Flutter. Secara default
gate tetap MATI: file pickle dapat menjalankan kode saat di-load
(joblib.load). Selama gate mati, /predict/url memakai fallback
rule-based yang JUJUR: respons selalu membawa "fallback": true.

Label (3 tingkat, untuk UI utama):
  Aman (<0.40), Waspada (0.40–0.70), Berbahaya (>=0.70).
Tingkat risiko (4 tingkat, lebih granular):
  Rendah (<0.30), Sedang (0.30–0.50), Tinggi (0.50–0.70),
  Berbahaya (>=0.70).
Probabilitas = probabilitas phishing menurut model (0-1); label_id 1 =
phishing, 0 = legitimate (UCI Result -1 -> 1, 1 -> 0).
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))

from feature_extractor import (  # noqa: E402
    FEATURE_NAMES,
    FEATURE_SOURCES,
    URL_ONLY_LIMITATIONS,
    V2_LIMITATIONS,
    explain_features,
    extract_features,
    extract_features_full_detailed,
    fallback_probability,
)

try:
    import message_model as _message_model  # noqa: E402
except Exception:  # noqa: BLE001
    _message_model = None  # endpoint pesan memakai fallback rule-based

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
MODELS_DIR = PROJECT_DIR / "models"
RESULTS_DIR = PROJECT_DIR / "results"

MODEL_PATH = MODELS_DIR / "best_model.pkl"
MODEL_NAME_PATH = MODELS_DIR / "best_model_name.txt"
FEATURE_NAMES_PATH = MODELS_DIR / "feature_names.json"
METRICS_PATH = RESULTS_DIR / "metrics.json"

# GATE KEAMANAN: pemuatan file pickle (joblib.load) hanya diizinkan bila
# PHISHING_LOAD_MODEL=1. Disetujui pengguna 2026-12-08 22:37 WIB untuk
# model v1 ini. Default MATI sampai ada persetujuan eksplisit.
MODEL_LOAD_ENABLED = os.environ.get("PHISHING_LOAD_MODEL", "0") == "1"

app = FastAPI(
    title="Intelligent Phishing & Scam Detection API",
    description=(
        "API deteksi phishing & scam berbasis machine learning. "
        "Fase 1: URL Detection (dataset UCI Phishing Websites, 30 fitur, "
        "model RandomForest v1). Fase 2: Message Detection (NLP Bahasa "
        "Indonesia, TF-IDF + LinearSVC terkalibrasi v3, 2.662 pesan)."
    ),
    version="1.3.0",
)

# Mengizinkan frontend Mobile Web mengakses backend dari browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://jolly-kheer-998188.netlify.app"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

_model = None
_model_name = "not-loaded"


def _read_model_name() -> str:
    try:
        name = MODEL_NAME_PATH.read_text(encoding="utf-8").strip()
        return name or "not-loaded"
    except OSError:
        return "not-loaded"


def _try_load_model() -> bool:
    global _model, _model_name
    if _model is not None:
        return True
    if not MODEL_LOAD_ENABLED:
        return False
    if not MODEL_PATH.exists():
        return False
    try:
        _model = joblib.load(MODEL_PATH)
        _model_name = _read_model_name()
        return True
    except Exception:
        _model = None
        _model_name = "not-loaded"
        return False


def _read_metrics() -> dict | None:
    try:
        return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_feature_names() -> list[str]:
    try:
        names = json.loads(FEATURE_NAMES_PATH.read_text(encoding="utf-8"))
        if isinstance(names, list) and len(names) == 30:
            return names
    except (OSError, json.JSONDecodeError):
        pass
    return list(FEATURE_NAMES)


def _label(prob_phishing: float) -> str:
    """Label 3 tingkat untuk UI utama."""
    if prob_phishing >= 0.7:
        return "Berbahaya"
    if prob_phishing >= 0.4:
        return "Waspada"
    return "Aman"


def _risk_level(prob_phishing: float) -> str:
    """Tingkat risiko 4 tingkat (lebih granular dari label)."""
    if prob_phishing >= 0.7:
        return "Berbahaya"
    if prob_phishing >= 0.5:
        return "Tinggi"
    if prob_phishing >= 0.3:
        return "Sedang"
    return "Rendah"


def _model_probability(features: list[int]) -> float:
    import pandas as pd

    X = pd.DataFrame([features], columns=_read_feature_names())
    if hasattr(_model, "predict_proba"):
        proba = _model.predict_proba(X)[0]
        classes = list(getattr(_model, "classes_", [0, 1]))
        if 1 in classes:
            return float(proba[classes.index(1)])
        return float(proba[-1])
    if hasattr(_model, "decision_function"):
        score = float(_model.decision_function(X)[0])
        return 1.0 / (1.0 + math.exp(-score))
    pred = int(_model.predict(X)[0])
    return 0.9 if pred == 1 else 0.1


class PredictUrlRequest(BaseModel):
    url: str = Field(..., min_length=1, description="URL yang akan diperiksa")


class PredictUrlResponse(BaseModel):
    url: str
    type: str = "url"
    prediction: str  # "phishing" | "legitimate"
    label_id: int  # 1 = phishing, 0 = legitimate
    probability: float  # probabilitas phishing, 0-1
    label: str  # "Aman" | "Waspada" | "Berbahaya"
    risk_level: str  # "Rendah" | "Sedang" | "Tinggi" | "Berbahaya"
    reasons: list[str]
    model: str
    fallback: bool = False
    features: list[int] | None = None
    extractor_version: str = "v2-full"
    fetch_notes: list[str] = Field(default_factory=list)
    checked_at: str = ""


def _predict_url(url: str, fetch: int) -> PredictUrlResponse:
    url = url.strip()
    if not url:
        raise HTTPException(status_code=422, detail="URL tidak boleh kosong.")
    if len(url) > 2048:
        raise HTTPException(status_code=422, detail="URL terlalu panjang (maks 2048 karakter).")

    if fetch == 0:
        features = extract_features(url)
        extractor_version = "v1-url-only"
        fetch_notes = ["Mode URL-only (fetch=0): 17 fitur memakai nilai v1."]
    else:
        features, info = extract_features_full_detailed(url, fetch=True)
        extractor_version = "v2-full"
        fetch_notes = list(info.get("fetch_notes") or [])
    reasons = explain_features(url, features)
    reasons.extend(f"Ekstraktor: {note}" for note in fetch_notes)

    if _try_load_model():
        prob = _model_probability(features)
        model_name = _model_name
        fallback = False
    else:
        prob = fallback_probability(features)
        model_name = "rule-based-fallback"
        fallback = True
        reasons = [
            "PERINGATAN: model ML belum dimuat (pemuatan file pickle "
            "dinonaktifkan sementara menunggu persetujuan keamanan), "
            "hasil ini berasal dari heuristik rule-based, BUKAN dari "
            "model machine learning."
        ] + reasons

    label_id = 1 if prob >= 0.5 else 0
    return PredictUrlResponse(
        url=url,
        type="url",
        prediction="phishing" if label_id == 1 else "legitimate",
        label_id=label_id,
        probability=round(float(prob), 4),
        label=_label(prob),
        risk_level=_risk_level(prob),
        reasons=reasons,
        model=model_name,
        fallback=fallback,
        features=features,
        extractor_version=extractor_version,
        fetch_notes=fetch_notes,
        checked_at=datetime.now(timezone.utc).isoformat(),
    )


@app.on_event("startup")
def _startup() -> None:
    _try_load_model()


@app.get("/health")
def health() -> dict:
    loaded = _try_load_model()
    msg_loaded = bool(_message_model is not None and _message_model.is_loaded())
    return {
        "status": "ok",
        "system": "Intelligent Phishing & Scam Detection System",
        "phase": "1-url-detection+2-message-detection",
        "model": _read_model_name(),
        "model_loaded": loaded,
        "model_load_enabled": MODEL_LOAD_ENABLED,
        "extractor_version": "v2-full",
        "message_model": _message_model.model_name() if _message_model else "not-loaded",
        "message_model_file": _message_model.model_file() if _message_model else None,
        "message_model_loaded": msg_loaded,
        "message_model_load_note": (
            _message_model.load_error() if _message_model else "modul message_model tidak bisa diimpor"
        ),
        "model_load_note": (
            "Model tersedia tapi belum dimuat: pemuatan file pickle "
            "dinonaktifkan (PHISHING_LOAD_MODEL=0) menunggu persetujuan."
            if (not loaded and MODEL_PATH.exists())
            else None
        ),
    }


@app.get("/model-info")
def model_info() -> dict:
    loaded = _try_load_model()
    metrics = _read_metrics()
    msg_metrics = None
    for _metrics_file in ("message_metrics_v3.json", "message_metrics.json"):
        try:
            msg_metrics = json.loads(
                (RESULTS_DIR / _metrics_file).read_text(encoding="utf-8"))
            break
        except (OSError, json.JSONDecodeError):
            continue
    return {
        "system": "Intelligent Phishing & Scam Detection System",
        "phase": "1-url-detection+2-message-detection",
        "model": _read_model_name(),
        "model_loaded": loaded,
        "model_load_enabled": MODEL_LOAD_ENABLED,
        "training_status": (
            "selesai" if metrics is not None
            else "berjalan / belum selesai — metrics.json belum tersedia"
        ),
        "features": _read_feature_names(),
        "n_features": 30,
        "label_mapping": {"1": "phishing", "0": "legitimate"},
        "label_thresholds": {"Aman": "<0.40", "Waspada": "0.40-0.70", "Berbahaya": ">=0.70"},
        "risk_level_thresholds": {
            "Rendah": "<0.30",
            "Sedang": "0.30-0.50",
            "Tinggi": "0.50-0.70",
            "Berbahaya": ">=0.70",
        },
        "dataset": "UCI ML Repository dataset 327 (Phishing Websites)",
        "url_only_limitations": URL_ONLY_LIMITATIONS,
        "extractor": {
            "version": "v2-full",
            "default": "extract_features_full — fetch konten + WHOIS/RDAP + "
                       "DNS/DoH + verifikasi SSL + Tranco top-100k",
            "fast_mode": "tambah ?fetch=0 pada /predict/url untuk mode cepat "
                         "URL-only (v1, 17 fitur = 0)",
            "feature_sources": FEATURE_SOURCES,
            "still_zero_in_v2": V2_LIMITATIONS,
        },
        "message_detection": {
            "status": "built",
            "phase": 2,
            "language": "id",
            "model": _message_model.model_name() if _message_model else "not-loaded",
            "model_file": _message_model.model_file() if _message_model else None,
            "model_loaded": bool(_message_model is not None and _message_model.is_loaded()),
            "model_format": "JSON (aman, tanpa pickle)",
            "labels": ["aman", "spam", "scam", "phishing"],
            "dataset": "gabungan v3: kurasi v2 843 + dataset user 1.772 + addon 47 = 2.662 pesan Indonesia",
            "metrics": (msg_metrics or {}).get("models"),
            "best_model": (msg_metrics or {}).get("best_model"),
            "note": "Message Detection v3 (2026-12-09): server dan Flutter "
                    "offline sekarang memakai model yang sama "
                    "(LinearSVC terkalibrasi). POST /predict/message aktif.",
        },
        "metrics": metrics,
    }


@app.post("/predict/url", response_model=PredictUrlResponse)
def predict_url(req: PredictUrlRequest, fetch: int = 1) -> PredictUrlResponse:
    """Klasifikasi satu URL (endpoint utama Fase 1).

    Default (`fetch=1`): ekstraktor v2 — fetch konten + WHOIS/RDAP +
    DNS/DoH + verifikasi SSL + Tranco, maks ~10 detik per request.
    `?fetch=0`: mode cepat URL-only (v1, 17 fitur = 0).
    """
    return _predict_url(req.url, fetch)


@app.post("/predict", response_model=PredictUrlResponse)
def predict_legacy(req: PredictUrlRequest, fetch: int = 1) -> PredictUrlResponse:
    """Alias lama dari /predict/url (kompatibilitas dengan app v1)."""
    return _predict_url(req.url, fetch)


class PredictMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Isi pesan Bahasa Indonesia yang akan diperiksa")


class PredictMessageResponse(BaseModel):
    text: str
    type: str = "message"
    prediction: str  # "aman" | "spam" | "scam" | "phishing"
    label_id: int  # 0=aman, 1=spam, 2=scam, 3=phishing
    probability: float  # probabilitas mencurigakan = 1 - P(aman), 0-1
    probabilities: dict[str, float] = Field(default_factory=dict)
    label: str  # "Aman" | "Spam" | "Scam" | "Phishing"
    risk_level: str  # "Rendah" | "Sedang" | "Tinggi" | "Berbahaya"
    reasons: list[str]
    trigger_words: list[str] = Field(default_factory=list)
    model: str
    fallback: bool = False
    language: str = "id"
    checked_at: str = ""


_LABEL_ID = {"aman": 0, "spam": 1, "scam": 2, "phishing": 3}
_LABEL_TEXT = {"aman": "Aman", "spam": "Spam", "scam": "Scam", "phishing": "Phishing"}
_RISK_TEXT = {"aman": "Rendah", "spam": "Sedang", "scam": "Tinggi", "phishing": "Berbahaya"}


@app.post("/predict/message", response_model=PredictMessageResponse)
def predict_message(req: PredictMessageRequest) -> PredictMessageResponse:
    """Klasifikasi satu pesan Bahasa Indonesia (endpoint Fase 2).

    Label 4 kelas: Aman / Spam / Scam / Phishing. `probability` adalah
    probabilitas mencurigakan (1 - P(aman)), sejajar dengan probabilitas
    phishing di /predict/url. Tingkat risiko dipetakan dari label:
    Aman->Rendah, Spam->Sedang, Scam->Tinggi, Phishing->Berbahaya.
    """
    text = req.message.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Pesan tidak boleh kosong.")
    if len(text) > 5000:
        raise HTTPException(status_code=422, detail="Pesan terlalu panjang (maks 5000 karakter).")
    if _message_model is None:
        raise HTTPException(
            status_code=503,
            detail="Modul model pesan tidak bisa dimuat di server.",
        )
    result = _message_model.predict(text)
    label = str(result["label"])
    reasons = _message_model.explain(label, result, text)
    return PredictMessageResponse(
        text=text,
        prediction=label,
        label_id=_LABEL_ID[label],
        probability=round(float(result["probability"]), 4),
        probabilities={k: round(float(v), 4) for k, v in result["probabilities"].items()},
        label=_LABEL_TEXT[label],
        risk_level=_RISK_TEXT[label],
        reasons=reasons,
        trigger_words=list(result.get("trigger_words", [])),
        model=str(result["model"]),
        fallback=bool(result["fallback"]),
        checked_at=datetime.now(timezone.utc).isoformat(),
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        reload=False,
    )
