"""Training model Message Detection (Fase 2) — Bahasa Indonesia saja.

Dataset: message_detection/data/messages_id.csv (kurasi/sintetis,
286 baris, 4 kelas: aman/spam/scam/phishing). Lihat build_dataset.py
untuk kejujuran sumber dataset.

Model yang dibandingkan (semua memakai pipeline yang sama:
TF-IDF word 1-2 gram, min_df=2 + 12 fitur buatan):
  1. TF-IDF + Logistic Regression
  2. TF-IDF + Multinomial Naive Bayes
  3. TF-IDF + Linear SVM (dikalibrasi agar punya probabilitas)

Split: 80/20 stratified, random_state=42. Metrik dilaporkan apa adanya
dari test set; model terbaik dipilih dari macro-F1 test (tie-break:
accuracy). Selain itu dilaporkan 5-fold CV macro-F1 di seluruh data.

Output:
  - results/message_metrics.json (metrik lengkap + info dataset)
  - results/message_model_comparison.csv (perbandingan 3 model)
  - message_detection/models/message_model.pkl (artefak training;
    TIDAK di-load oleh backend — backend memakai JSON di bawah)
  - message_detection/models/message_model.json (ekspor aman untuk
    inference: vocabulary, idf, bobot linear, bias, kelas.
    JSON tidak menjalankan kode saat di-load, tidak seperti pickle.)

Jalankan dari root proyek:
  ~/workspace/projects/phishing-detection/.venv/bin/python \\
      message_detection/train_message_model.py
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from message_detection.text_features import (  # noqa: E402
    HANDCRAFTED_NAMES, clean_text, HandcraftedFeatures)

DATA_PATH = PROJECT_DIR / "message_detection" / "data" / "messages_id.csv"
MODELS_DIR = PROJECT_DIR / "message_detection" / "models"
RESULTS_DIR = PROJECT_DIR / "results"
CLASSES = ["aman", "spam", "scam", "phishing"]


def build_pipeline(classifier):
    tfidf = TfidfVectorizer(
        preprocessor=clean_text,
        tokenizer=str.split,
        token_pattern=None,
        lowercase=False,
        ngram_range=(1, 2),
        min_df=2,
        max_features=3000,
    )
    features = FeatureUnion([
        ("tfidf", tfidf),
        ("hand", HandcraftedFeatures()),
    ])
    return Pipeline([("features", features), ("clf", classifier)])


def evaluate(pipe, X_test, y_test):
    pred = pipe.predict(X_test)
    proba = pipe.predict_proba(X_test) if hasattr(pipe, "predict_proba") else None
    report = classification_report(
        y_test, pred, labels=CLASSES, output_dict=True, zero_division=0)
    return {
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "precision_macro": round(float(precision_score(y_test, pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_test, pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_test, pred, average="macro", zero_division=0)), 4),
        "per_class": {
            c: {
                "precision": round(float(report[c]["precision"]), 4),
                "recall": round(float(report[c]["recall"]), 4),
                "f1": round(float(report[c]["f1-score"]), 4),
                "support": int(report[c]["support"]),
            } for c in CLASSES
        },
        "confusion_matrix": confusion_matrix(y_test, pred, labels=CLASSES).tolist(),
        "confusion_labels": CLASSES,
    }


def extract_linear_weights(pipe):
    """Ambil bobot linear (n_classes x n_features) + bias dari pipeline.

    Dipakai untuk ekspor JSON. Untuk Calibrated LinearSVC, ambil coef_
    dari estimator dasar hasil kalibrasi (probabilitas kalibrasi tidak
    diekspor; backend memakai softmax atas skor linear — didokumentasikan
    sebagai aproksimasi bila SVM yang menang).
    """
    clf = pipe.named_steps["clf"]
    if hasattr(clf, "coef_"):
        return np.asarray(clf.coef_, dtype=float), np.asarray(clf.intercept_, dtype=float), "coef"
    if hasattr(clf, "feature_log_prob_"):
        return (np.asarray(clf.feature_log_prob_, dtype=float),
                np.asarray(clf.class_log_prior_, dtype=float), "log_prob")
    if hasattr(clf, "calibrated_classifiers_") and clf.calibrated_classifiers_:
        base = clf.calibrated_classifiers_[0].estimator
        return np.asarray(base.coef_, dtype=float), np.asarray(base.intercept_, dtype=float), "coef_calibrated_svc"
    raise RuntimeError(f"Tidak bisa mengekstrak bobot dari {type(clf)}")


def export_json(pipe, model_name: str, out_path: Path) -> None:
    features = pipe.named_steps["features"]
    tfidf = features.transformer_list[0][1]
    weights, bias, kind = extract_linear_weights(pipe)
    # PENTING: baris bobot mengikuti urutan kelas sklearn (alfabetis:
    # aman, phishing, scam, spam), BUKAN urutan CLASSES di script ini.
    # Simpan urutan itu apa adanya supaya backend tidak salah memetakan.
    clf_classes = [str(c) for c in pipe.named_steps["clf"].classes_]
    n_tfidf = len(tfidf.vocabulary_)
    feature_names = list(tfidf.get_feature_names_out()) + HANDCRAFTED_NAMES
    assert weights.shape[1] == len(feature_names), (
        f"bobot {weights.shape} != fitur {len(feature_names)}")
    payload = {
        "format": "message-model-json-v1",
        "language": "id",
        "model": model_name,
        "weight_kind": kind,
        "classes": clf_classes,
        "vocabulary": {k: int(v) for k, v in tfidf.vocabulary_.items()},
        "idf": [float(v) for v in tfidf.idf_],
        "n_tfidf_features": n_tfidf,
        "feature_names": feature_names,
        "weights": [[float(v) for v in row] for row in weights],
        "bias": [float(v) for v in bias],
        "note": (
            "Ekspor aman (JSON) dari model linear. Inference: TF-IDF "
            "(tf=jumlah mentah, kali idf, normalisasi L2) + 12 fitur "
            "buatan, lalu logits = W.x + b dan softmax. Urutan kelas "
            "mengikuti sklearn (alfabetis). Untuk SVC "
            "terkalibrasi, bobot berasal dari estimator dasar; softmax "
            "atas skor linear adalah aproksimasi probabilitas kalibrasi."
        ),
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"JSON diekspor -> {out_path} ({len(feature_names)} fitur)")


def main() -> None:
    df = pd.read_csv(DATA_PATH)
    print(f"Dataset: {len(df)} baris")
    print(df["label"].value_counts().to_dict())
    assert set(df["label"].unique()) <= set(CLASSES)

    X = df["text"].astype(str).tolist()
    y = df["label"].tolist()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y)
    print(f"Train: {len(X_train)}, Test: {len(X_test)} (80/20 stratified, seed 42)")

    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=1000, C=1.0, random_state=42),
        "MultinomialNB": MultinomialNB(alpha=0.1),
        "LinearSVC_calibrated": CalibratedClassifierCV(
            LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3),
    }

    results: dict[str, dict] = {}
    pipes: dict[str, Pipeline] = {}
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    for name, clf in candidates.items():
        pipe = build_pipeline(clf)
        pipe.fit(X_train, y_train)
        pipes[name] = pipe
        metrics = evaluate(pipe, X_test, y_test)
        cv_scores = cross_val_score(
            build_pipeline(type(clf)(**clf.get_params()) if name != "LinearSVC_calibrated"
                           else CalibratedClassifierCV(LinearSVC(C=0.5, max_iter=5000, random_state=42), cv=3)),
            X, y, cv=cv, scoring="f1_macro")
        metrics["cv_f1_mean"] = round(float(cv_scores.mean()), 4)
        metrics["cv_f1_std"] = round(float(cv_scores.std()), 4)
        results[name] = metrics
        print(f"{name}: acc={metrics['accuracy']} f1_macro={metrics['f1_macro']} "
              f"cv_f1={metrics['cv_f1_mean']}±{metrics['cv_f1_std']}")

    best_name = max(results, key=lambda n: (results[n]["f1_macro"], results[n]["accuracy"]))
    best = pipes[best_name]
    print(f"Model terbaik: {best_name} (macro-F1 test {results[best_name]['f1_macro']})")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, MODELS_DIR / "message_model.pkl")
    print(f"Pickle (artefak training, tidak di-load backend) -> {MODELS_DIR / 'message_model.pkl'}")
    export_json(best, best_name, MODELS_DIR / "message_model.json")

    metrics_payload = {
        "system": "Intelligent Phishing & Scam Detection System — Message Detection (Fase 2)",
        "language": "id",
        "dataset": {
            "source": "kurasi-sintetis-id (lihat message_detection/data/build_dataset.py)",
            "file": "message_detection/data/messages_id.csv",
            "rows": int(len(df)),
            "label_counts": {c: int((df['label'] == c).sum()) for c in CLASSES},
            "split": "80/20 stratified, random_state=42",
            "train_rows": len(X_train),
            "test_rows": len(X_test),
            "honest_note": (
                "Dataset kurasi/sintetis dari pola scam lokal, BUKAN korpus "
                "SMS asli. Metrik mengukur pembedaan pola kurasi ini, bukan "
                "akurasi di pesan nyata."
            ),
        },
        "preprocessing": (
            "lowercase; URL->tautan, nomor HP->nomorhp, digit panjang->"
            "nomorrekening; hapus tanda baca; hapus stopword Indonesia "
            "(kata pemicu tidak dihapus); TF-IDF word 1-2 gram, min_df=2, "
            "max_features=3000; + 12 fitur buatan "
            f"({', '.join(HANDCRAFTED_NAMES)})"
        ),
        "best_model": best_name,
        "models": results,
    }
    (RESULTS_DIR / "message_metrics.json").write_text(
        json.dumps(metrics_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    with (RESULTS_DIR / "message_model_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[
            "model", "accuracy", "precision_macro", "recall_macro",
            "f1_macro", "cv_f1_mean", "cv_f1_std"])
        w.writeheader()
        for name, m in results.items():
            w.writerow({"model": name, "accuracy": m["accuracy"],
                        "precision_macro": m["precision_macro"],
                        "recall_macro": m["recall_macro"],
                        "f1_macro": m["f1_macro"],
                        "cv_f1_mean": m["cv_f1_mean"],
                        "cv_f1_std": m["cv_f1_std"]})
    print("Metrik ditulis ke results/message_metrics.json + message_model_comparison.csv")


if __name__ == "__main__":
    main()
