"""Preprocessing Bahasa Indonesia + fitur buatan (handcrafted) untuk
Message Detection (Fase 2).

Dipakai oleh DUA tempat (satu sumber kebenaran):
  - message_detection/train_message_model.py (training)
  - backend/message_model.py (inference dari model JSON)

Bahasa: Indonesia saja. Tidak ada stopword/model Inggris di sini.

Preprocessing (clean_text):
  1. lowercasing
  2. URL -> token "tautan", nomor HP -> "nomorhp", deret digit panjang
     (>=10 digit, mis. nomor rekening) -> "nomorrekening"
  3. hapus tanda baca, rapatkan spasi
  4. hapus stopword Indonesia — DAFTAR INI SENGAJA TIDAK BERISI kata
     pemicu (otp, verifikasi, transfer, hadiah, rekening, blokir,
     segera, gratis, menang, pinjaman, login, dll) supaya sinyal
     penipuan tidak ikut terhapus.

Fitur buatan (12 fitur, dihitung dari teks ASLI sebelum dibersihkan):
  has_url, has_shortener, has_phone, has_long_digits, has_otp,
  has_transfer, has_hadiah, has_verifikasi, has_urgency,
  has_login, has_exclamation, digit_ratio
Alasannya: TF-IDF hanya melihat kata; pola "ada tautan + ada kata
OTP + nada mendesak" adalah sinyal struktural yang tidak tertangkap
penuh oleh kata saja, dan mudah dijelaskan ke pengguna/dosen.
"""

from __future__ import annotations

import re

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

# Stopword Bahasa Indonesia (kata fungsi umum). Kata pemicu penipuan
# SENGAJA tidak ada di daftar ini.
INDONESIAN_STOPWORDS = frozenset("""
yang dan di ke dari pada untuk dengan ini itu saya aku kamu dia mereka
kita kami adalah ada tidak ada-ada adalah-ada sebagai secara oleh
karena kalau jika atau tetapi namun juga sudah telah akan sedang
masih belum janganlah saja pun lah kah pun-nya nya ku mu nya
saya-aku beliau bapak ibu mas mbak kak bang dek om tante
sini sana situ ketika saat sebelum sesudah antara hingga sampai
dalam luar atas bawah depan belakang samping tengah
satu dua tiga empat lima enam tujuh delapan sembilan sepuluh
hari ini kemarin besok pagi siang sore malam tadi nanti
tolong mohon silakan mari ayo yuk
halo hai selamat pagi siang sore malam terima kasih maaf permisi
sudahkah apakah bagaimana mengapa berapa siapa mana
""".split())

URL_RE = re.compile(r"https?://\S+|www\.\S+|\b[\w-]+\.(?:xyz|tk|top|site|club|online|link|ly|id|com|net|org)(?:/\S*)?", re.IGNORECASE)
SHORTENER_RE = re.compile(r"\b(?:bit\.ly|tinyurl\.com|s\.id|goo\.gl|t\.co|cutt\.ly|shorturl\.at)\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+62|0)8\d{7,11}\b")
LONG_DIGITS_RE = re.compile(r"\b\d{10,}\b")
DIGITS_RE = re.compile(r"\d")

TRIGGER_GROUPS = {
    "otp": ["otp", "kode otp", "kode verifikasi"],
    "transfer": ["transfer", "kirim uang", "bayar", "biaya admin", "ongkir"],
    "hadiah": ["hadiah", "menang", "undian", "pemenang", "gratis", "cashback"],
    "verifikasi": ["verifikasi", "aktivasi", "perbarui data", "update data"],
    "rekening": ["rekening", "pin", "kata sandi", "password", "nik", "ktp"],
    "mendesak": ["segera", "sekarang juga", "hari ini saja", "terakhir",
                 "akan diblokir", "akan ditutup", "akan dinonaktifkan",
                 "sebelum", "batas waktu"],
    "login": ["login", "masuk akun", "klik", "tautan"],
    "pinjaman": ["pinjaman", "dana cepat", "cair", "tanpa jaminan"],
    "investasi": ["investasi", "profit", "trading", "deposit"],
}

HANDCRAFTED_NAMES = [
    "has_url", "has_shortener", "has_phone", "has_long_digits",
    "has_otp", "has_transfer", "has_hadiah", "has_verifikasi",
    "has_urgency", "has_login", "has_exclamation", "digit_ratio",
]


def _has_any(text: str, words: list[str]) -> int:
    return 1 if any(
        re.search(r"\b" + re.escape(w) + r"\b", text) for w in words) else 0


def handcrafted_features_one(text: str) -> list[float]:
    """12 fitur buatan dari satu teks asli (belum dibersihkan)."""
    low = text.lower()
    digits = len(DIGITS_RE.findall(text))
    return [
        1.0 if URL_RE.search(text) else 0.0,
        1.0 if SHORTENER_RE.search(text) else 0.0,
        1.0 if PHONE_RE.search(text) else 0.0,
        1.0 if LONG_DIGITS_RE.search(text) else 0.0,
        float(_has_any(low, TRIGGER_GROUPS["otp"])),
        float(_has_any(low, TRIGGER_GROUPS["transfer"])),
        float(_has_any(low, TRIGGER_GROUPS["hadiah"])),
        float(_has_any(low, TRIGGER_GROUPS["verifikasi"])),
        float(_has_any(low, TRIGGER_GROUPS["mendesak"])),
        float(_has_any(low, TRIGGER_GROUPS["login"])),
        1.0 if "!" in text else 0.0,
        round(digits / max(len(text), 1), 4),
    ]


def find_trigger_words(text: str) -> list[str]:
    """Kata pemicu yang ditemukan di teks (untuk highlight di UI).

    Pencocokan memakai batas kata (word boundary) supaya kata pendek
    seperti "pin" tidak tertangkap dari dalam kata lain ("pinjaman").
    """
    low = text.lower()
    found: list[str] = []
    for group, words in TRIGGER_GROUPS.items():
        for w in words:
            if re.search(r"\b" + re.escape(w) + r"\b", low) and w not in found:
                found.append(w)
    return found


def clean_text(text: str) -> str:
    """Normalisasi teks Indonesia untuk TF-IDF."""
    if not isinstance(text, str):
        text = str(text)
    text = text.lower()
    text = URL_RE.sub(" tautan ", text)
    text = PHONE_RE.sub(" nomorhp ", text)
    text = LONG_DIGITS_RE.sub(" nomorrekening ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    tokens = [t for t in text.split() if t not in INDONESIAN_STOPWORDS]
    return " ".join(tokens)


class HandcraftedFeatures(BaseEstimator, TransformerMixin):
    """Transformer sklearn: teks -> matriks 12 fitur buatan."""

    def fit(self, X, y=None):  # noqa: D102
        return self

    def transform(self, X):  # noqa: D102
        return np.array(
            [handcrafted_features_one(str(t)) for t in X], dtype=float
        )
