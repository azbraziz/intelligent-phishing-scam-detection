import 'package:flutter/material.dart';

import 'check_result.dart';

/// Hasil pengecekan satu pesan Bahasa Indonesia (Fase 2).
///
/// Label 4 kelas dari API (`POST /predict/message`):
/// Aman / Spam / Scam / Phishing. `probability` adalah probabilitas
/// mencurigakan = 1 - P(aman), sejajar dengan probabilitas phishing
/// di hasil URL.
class MessageResult {
  /// Isi pesan yang diperiksa (apa adanya dari pengguna).
  final String text;

  /// Label 4 kelas: "Aman" | "Spam" | "Scam" | "Phishing".
  final String label;

  /// Tingkat risiko 4 tingkat dari API: Rendah / Sedang / Tinggi / Berbahaya.
  final String riskLevelText;

  /// Probabilitas mencurigakan (0.0 – 1.0).
  final double probability;

  /// Probabilitas per kelas dari API.
  final Map<String, double> probabilities;

  /// Daftar alasan/penjelasan hasil.
  final List<String> reasons;

  /// Kata pemicu yang terdeteksi (di-highlight di layar hasil).
  final List<String> triggerWords;

  /// true jika hasil dari fallback rule-based (bukan model ML).
  final bool isFallback;

  /// Sumber hasil: 'Online — Server' atau 'Offline — Model Lokal di HP'.
  /// Kosong ('') untuk hasil lama dari riwayat sebelum v1.4.0.
  final String source;

  /// Waktu pemeriksaan dilakukan.
  final DateTime checkedAt;

  const MessageResult({
    required this.text,
    required this.label,
    required this.riskLevelText,
    required this.probability,
    this.probabilities = const <String, double>{},
    required this.reasons,
    this.triggerWords = const <String>[],
    this.isFallback = false,
    this.source = '',
    required this.checkedAt,
  });

  /// Warna dan ikon berdasarkan label (dipetakan ke [RiskLevel]).
  RiskLevel get riskLevel {
    switch (label.toLowerCase()) {
      case 'aman':
        return RiskLevel.aman;
      case 'spam':
        return RiskLevel.waspada;
      case 'scam':
      case 'phishing':
        return RiskLevel.berbahaya;
      default:
        return RiskLevel.fromProbability(probability);
    }
  }

  /// Membuat [MessageResult] dari JSON respons API (`POST /predict/message`).
  factory MessageResult.fromApiJson(Map<String, dynamic> json, String text) {
    final rawProbability = json['probability'];
    final double probability = rawProbability is num
        ? rawProbability.toDouble().clamp(0.0, 1.0).toDouble()
        : 0.5;

    final rawLabel = json['label'] ?? json['prediction'] ?? 'Waspada';
    final String label = rawLabel is String && rawLabel.trim().isNotEmpty
        ? rawLabel.trim()
        : 'Waspada';

    final rawRiskLevel = json['risk_level'] ?? json['riskLevel'];
    final String riskLevelText =
        rawRiskLevel is String && rawRiskLevel.trim().isNotEmpty
            ? rawRiskLevel.trim()
            : label;

    final rawProbs = json['probabilities'];
    final Map<String, double> probabilities = <String, double>{};
    if (rawProbs is Map) {
      rawProbs.forEach((key, value) {
        if (value is num) probabilities[key.toString()] = value.toDouble();
      });
    }

    final rawReasons = json['reasons'];
    final List<String> reasons = rawReasons is List
        ? rawReasons.map((e) => e.toString()).toList()
        : <String>['Penilaian diberikan oleh model Machine Learning.'];

    final rawTriggers = json['trigger_words'];
    final List<String> triggerWords = rawTriggers is List
        ? rawTriggers.map((e) => e.toString()).toList()
        : <String>[];

    return MessageResult(
      text: text,
      label: label,
      riskLevelText: riskLevelText,
      probability: probability,
      probabilities: probabilities,
      reasons: reasons,
      triggerWords: triggerWords,
      isFallback: json['fallback'] == true,
      checkedAt: DateTime.now(),
    );
  }

  /// Serialisasi untuk penyimpanan riwayat lokal.
  Map<String, dynamic> toJson() => <String, dynamic>{
        'text': text,
        'label': label,
        'riskLevelText': riskLevelText,
        'probability': probability,
        'probabilities': probabilities,
        'reasons': reasons,
        'triggerWords': triggerWords,
        'isFallback': isFallback,
        'source': source,
        'checkedAt': checkedAt.toIso8601String(),
      };

  /// Deserialisasi dari riwayat lokal.
  factory MessageResult.fromJson(Map<String, dynamic> json) {
    final rawProbs = json['probabilities'];
    final Map<String, double> probabilities = <String, double>{};
    if (rawProbs is Map) {
      rawProbs.forEach((key, value) {
        if (value is num) probabilities[key.toString()] = value.toDouble();
      });
    }
    final rawReasons = json['reasons'];
    final rawTriggers = json['triggerWords'];
    return MessageResult(
      text: json['text'] as String? ?? '',
      label: json['label'] as String? ?? 'Waspada',
      riskLevelText: json['riskLevelText'] as String? ?? 'Waspada',
      probability: (json['probability'] as num?)?.toDouble() ?? 0.5,
      probabilities: probabilities,
      reasons: rawReasons is List
          ? rawReasons.map((e) => e.toString()).toList()
          : <String>[],
      triggerWords: rawTriggers is List
          ? rawTriggers.map((e) => e.toString()).toList()
          : <String>[],
      isFallback: json['isFallback'] as bool? ?? false,
      source: json['source'] as String? ?? '',
      checkedAt: DateTime.tryParse(json['checkedAt'] as String? ?? '') ??
          DateTime.now(),
    );
  }
}
