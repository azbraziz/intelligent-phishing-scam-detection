# Message Detection — Fase 2 (SELESAI, terverifikasi live 2026-12-08)

Deteksi pesan mencurigakan (SMS, WhatsApp, Telegram, email) dengan
NLP + Machine Learning, **Bahasa Indonesia saja** (diputuskan pengguna
2026-12-08 22:41 WIB: "Ini bahasanya Indonesia doang").

**Status 2026-12-08: selesai.** Dataset, model teks, endpoint, dan
layar sudah dibangun dan dites live 6/6 PASS. Detail lengkap +
limitasi jujur: [docs/message-detection.md](../docs/message-detection.md).

## Ringkas

- **Dataset:** kurasi/sintetis Indonesia, 286 pesan (aman 84, scam 81,
  spam 61, phishing 60) — `data/messages_id.csv`, dibuat
  `data/build_dataset.py`. BUKAN korpus SMS asli; dataset Inggris
  (SMS Spam Collection UCI) sengaja tidak dipakai.
- **Model terbaik:** TF-IDF (1–2 gram) + Logistic Regression —
  accuracy **0.9655**, macro-F1 **0.9644** (test 58 pesan),
  CV F1 0.9502 ± 0.0217. Dibandingkan dengan MultinomialNB (0.9142)
  dan LinearSVC terkalibrasi (0.9644, seri — LR dipilih karena
  probabilitasnya native).
- **Fitur:** TF-IDF + 12 fitur buatan (ada URL, pemendek link, nomor
  HP, deret digit panjang, kata OTP/transfer/hadiah/verifikasi, nada
  mendesak, login, tanda seru, rasio digit).
- **Keamanan:** model diekspor ke `models/message_model.json` dan
  backend hanya memakai `json.load` — **TIDAK ada pickle yang di-load**
  untuk model teks. `models/message_model.pkl` hanya artefak training.
- **Endpoint:** `POST /predict/message` — label Aman/Spam/Scam/Phishing,
  risk level Rendah/Sedang/Tinggi/Berbahaya, probabilitas mencurigakan
  (1 − P(aman)), kata pemicu, alasan.
- **Tes live:** 6/6 PASS (`results/api_test_message_id.log`,
  `results/message_test_cases.csv`); regresi URL Fase 1 PASS.
- **Mobile:** tab Pesan sungguhan (`mobile/lib/screens/message_screen.dart`
  + `message_result_screen.dart`), riwayat pesan lokal, Share Intent
  dari WA/Telegram (belum terverifikasi di HP — lihat docs §6).

## Struktur folder

```
message_detection/
├── README.md                 # file ini
├── text_features.py          # preprocessing Indonesia + 12 fitur buatan
├── train_message_model.py    # latih & bandingkan 3 model, ekspor JSON
├── data/
│   ├── README.md             # sumber & limitasi dataset
│   ├── build_dataset.py      # generator dataset kurasi (seed=42)
│   └── messages_id.csv       # 286 pesan (dibangkitkan)
└── models/
    ├── message_model.json    # model untuk inference backend (aman)
    └── message_model.pkl     # artefak training (TIDAK di-load backend)
```

## Latih ulang

```bash
cd ~/workspace/projects/intelligent-phishing-scam-detection
~/workspace/projects/phishing-detection/.venv/bin/python \
  message_detection/data/build_dataset.py
~/workspace/projects/phishing-detection/.venv/bin/python \
  message_detection/train_message_model.py
```
