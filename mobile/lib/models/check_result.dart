import 'package:flutter/material.dart';

/// Tingkat risiko hasil pengecekan URL.
enum RiskLevel {
  aman,
  waspada,
  berbahaya;

  /// Label Bahasa Indonesia untuk ditampilkan di UI.
  String get label {
    switch (this) {
      case RiskLevel.aman:
        return 'Aman';
      case RiskLevel.waspada:
        return 'Waspada';
      case RiskLevel.berbahaya:
        return 'Berbahaya';
    }
  }

  /// Warna utama level risiko (Material 3).
  Color get color {
    switch (this) {
      case RiskLevel.aman:
        return Colors.green;
      case RiskLevel.waspada:
        return Colors.orange;
      case RiskLevel.berbahaya:
        return Colors.red;
    }
  }

  /// Ikon yang mewakili level risiko.
  IconData get icon {
    switch (this) {
      case RiskLevel.aman:
        return Icons.verified_user;
      case RiskLevel.waspada:
        return Icons.warning_amber_rounded;
      case RiskLevel.berbahaya:
        return Icons.dangerous;
    }
  }

  /// Pesan singkat yang menjelaskan arti level risiko.
  String get description {
    switch (this) {
      case RiskLevel.aman:
        return 'URL ini terlihat aman berdasarkan pemeriksaan model. '
            'Tetap berhati-hati saat memasukkan data pribadi.';
      case RiskLevel.waspada:
        return 'URL ini menunjukkan beberapa ciri mencurigakan. '
            'Periksa kembali alamatnya sebelum melanjutkan.';
      case RiskLevel.berbahaya:
        return 'URL ini sangat mungkin phishing. Jangan memasukkan '
            'data pribadi, kata sandi, atau kode OTP di halaman ini.';
    }
  }

  /// Menentukan level risiko dari probabilitas phishing (0.0 – 1.0).
  static RiskLevel fromProbability(double probability) {
    if (probability < 0.30) return RiskLevel.aman;
    if (probability < 0.70) return RiskLevel.waspada;
    return RiskLevel.berbahaya;
  }

  /// Menentukan level risiko dari label teks yang dikembalikan API.
  /// Mengembalikan null jika label tidak dikenali.
  static RiskLevel? fromLabel(String label) {
    final normalized = label.trim().toLowerCase();
    if (normalized.contains('aman') ||
        normalized.contains('legit') ||
        normalized.contains('safe')) {
      return RiskLevel.aman;
    }
    if (normalized.contains('waspada') ||
        normalized.contains('suspicious') ||
        normalized.contains('mencurigakan')) {
      return RiskLevel.waspada;
    }
    if (normalized.contains('berbahaya') ||
        normalized.contains('phish') ||
        normalized.contains('danger')) {
      return RiskLevel.berbahaya;
    }
    return null;
  }
}

/// Hasil pengecekan satu URL.
class CheckResult {
  /// URL yang diperiksa (sudah dinormalisasi, dengan skema).
  final String url;

  /// Tingkat risiko hasil pemeriksaan.
  final RiskLevel riskLevel;

  /// Tingkat risiko 4 tingkat dari API (`risk_level`:
  /// Rendah / Sedang / Tinggi / Berbahaya). Disimpan apa adanya untuk
  /// ditampilkan; [riskLevel] tetap 3 tingkat (Aman/Waspada/Berbahaya)
  /// untuk warna dan ikon.
  final String riskLevelText;

  /// Probabilitas phishing menurut model/heuristic (0.0 – 1.0).
  /// Nilai mendekati 1.0 berarti semakin besar kemungkinan phishing.
  final double probability;

  /// Daftar alasan/penjelasan hasil (ciri yang ditemukan).
  final List<String> reasons;

  /// true jika hasil berasal dari Mode Demo lokal (tanpa server),
  /// BUKAN dari model Machine Learning.
  final bool isDemo;

  /// Sumber hasil: 'Online — Server' atau 'Offline — Model Lokal di HP'.
  /// Kosong ('') untuk hasil lama dari riwayat sebelum v1.4.0.
  final String source;

  /// Waktu pemeriksaan dilakukan.
  final DateTime checkedAt;

  const CheckResult({
    required this.url,
    required this.riskLevel,
    this.riskLevelText = '',
    required this.probability,
    required this.reasons,
    required this.isDemo,
    this.source = '',
    required this.checkedAt,
  });

  /// Membuat [CheckResult] dari JSON respons API (`POST /predict/url`).
  ///
  /// Respons Fase 1:
  /// ```json
  /// {
  ///   "url": "https://contoh.com",
  ///   "prediction": "phishing" | "legitimate",
  ///   "label": "Aman" | "Waspada" | "Berbahaya",
  ///   "risk_level": "Rendah" | "Sedang" | "Tinggi" | "Berbahaya",
  ///   "probability": 0.87,
  ///   "reasons": ["..."]
  /// }
  /// ```
  /// Parser ini toleran terhadap variasi nama field agar tetap bekerja
  /// walau backend memakai nama yang sedikit berbeda. `label` (3 tingkat)
  /// dipakai untuk [riskLevel]; `risk_level` (4 tingkat) disimpan apa
  /// adanya di [riskLevelText] untuk ditampilkan di layar hasil.
  factory CheckResult.fromApiJson(Map<String, dynamic> json, String url) {
    final rawProbability = json['probability'] ??
        json['phishing_probability'] ??
        json['score'] ??
        json['phishing_score'];
    final double probability = rawProbability is num
        ? rawProbability.toDouble().clamp(0.0, 1.0).toDouble()
        : 0.5;

    final rawLabel = json['label'] ?? json['prediction'] ?? json['result'];
    final RiskLevel level = rawLabel is String
        ? (RiskLevel.fromLabel(rawLabel) ??
            RiskLevel.fromProbability(probability))
        : RiskLevel.fromProbability(probability);

    final rawRiskLevel = json['risk_level'] ?? json['riskLevel'];
    final String riskLevelText = rawRiskLevel is String &&
            rawRiskLevel.trim().isNotEmpty
        ? rawRiskLevel.trim()
        : level.label;

    final rawReasons = json['reasons'] ?? json['explanation'] ?? json['features'];
    final List<String> reasons = rawReasons is List
        ? rawReasons.map((e) => e.toString()).toList()
        : <String>[];

    return CheckResult(
      url: url,
      riskLevel: level,
      riskLevelText: riskLevelText,
      probability: probability,
      reasons: reasons.isEmpty
          ? <String>['Penilaian diberikan oleh model Machine Learning.']
          : reasons,
      isDemo: false,
      checkedAt: DateTime.now(),
    );
  }

  /// Serialisasi untuk penyimpanan riwayat lokal.
  Map<String, dynamic> toJson() => <String, dynamic>{
        'url': url,
        'riskLevel': riskLevel.name,
        'riskLevelText': riskLevelText,
        'probability': probability,
        'reasons': reasons,
        'isDemo': isDemo,
        'source': source,
        'checkedAt': checkedAt.toIso8601String(),
      };

  /// Deserialisasi dari riwayat lokal.
  factory CheckResult.fromJson(Map<String, dynamic> json) {
    final levelName = json['riskLevel'] as String? ?? 'waspada';
    final level = RiskLevel.values.firstWhere(
      (e) => e.name == levelName,
      orElse: () => RiskLevel.waspada,
    );
    final rawReasons = json['reasons'];
    return CheckResult(
      url: json['url'] as String? ?? '',
      riskLevel: level,
      riskLevelText: json['riskLevelText'] as String? ?? level.label,
      probability: (json['probability'] as num?)?.toDouble() ?? 0.5,
      reasons: rawReasons is List
          ? rawReasons.map((e) => e.toString()).toList()
          : <String>[],
      isDemo: json['isDemo'] as bool? ?? false,
      source: json['source'] as String? ?? '',
      checkedAt: DateTime.tryParse(json['checkedAt'] as String? ?? '') ??
          DateTime.now(),
    );
  }
}
