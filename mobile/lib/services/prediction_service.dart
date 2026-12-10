import 'dart:async';

import '../config.dart';
import '../models/check_result.dart';
import '../models/message_result.dart';
import 'api_service.dart';
import 'local_ml_service.dart';

/// Pembungkus prediksi: coba server dulu, fallback ke model lokal di HP.
///
/// Alur (sama untuk URL dan pesan):
/// 0. Kalau [AppConfig.hasServerUrl] false (tidak ada `API_BASE_URL`
///    dari --dart-define), server TIDAK dicoba sama sekali — langsung
///    model lokal. Aplikasi tetap jalan penuh secara offline.
/// 1. Kalau URL server ada, coba server ([ApiService]) dengan timeout
///    PENDEK (5 detik). Kalau sukses, kembalikan hasil dengan
///    `source = 'Online — Server'` (server bisa cloud Render atau
///    laptop dev — keduanya sama di sini).
/// 2. Kalau server gagal APAPUN (timeout, socket error, status bukan 200,
///    respons tidak dikenali), langsung fallback ke [LocalMlService]
///    (model JSON offline di HP, v3 sejak v1.5.0) dengan
///    `source = 'Offline — Model Lokal di HP'`.
/// 2. Kalau server gagal APAPUN (timeout, socket error, status bukan 200,
///    respons tidak dikenali), langsung fallback ke [LocalMlService]
///    (model JSON offline di HP) dengan
///    `source = 'Offline — Model Lokal di HP'`.
/// 3. Baru lempar [ApiException] kalau model lokal JUGA gagal
///    (mis. file model tidak ada di assets). Wrapper ini tidak pernah
///    menggantung: server dibatasi timeout 5 detik, dan inferensi lokal
///    murni komputasi di HP tanpa jaringan.
///
/// Layar cukup memakai wrapper ini dan membaca `result.source` untuk
/// tahu apakah hasil dari server atau dari model lokal — tidak ada lagi
/// dialog yang memblokir saat server tidak terjangkau.
class PredictionService {
  /// Teks sumber untuk hasil server, ditampilkan sebagai badge di UI.
  static const String onlineSource = 'Online — Server';

  /// Timeout server di wrapper ini: sengaja pendek supaya fallback
  /// offline cepat terjadi saat backend mati (default server 30 detik
  /// terlalu lama untuk ditunggu pengguna).
  static const Duration serverTimeout = Duration(seconds: 5);

  final ApiService api;
  final LocalMlService local;

  PredictionService({ApiService? api, LocalMlService? local})
      : api = api ?? ApiService(),
        local = local ?? LocalMlService();

  /// Periksa URL: server dulu (5 detik), fallback model lokal.
  /// Tanpa URL server yang dikonfigurasi, langsung model lokal.
  Future<CheckResult> predictUrl(String url) async {
    if (!AppConfig.hasServerUrl) {
      return _predictUrlLocalOrThrow(url);
    }
    try {
      final result = await api.predictUrl(url, timeout: serverTimeout);
      return CheckResult(
        url: result.url,
        riskLevel: result.riskLevel,
        riskLevelText: result.riskLevelText,
        probability: result.probability,
        reasons: result.reasons,
        isDemo: result.isDemo,
        source: onlineSource,
        checkedAt: result.checkedAt,
      );
    } catch (_) {
      return _predictUrlLocalOrThrow(url);
    }
  }

  /// Periksa pesan: server dulu (5 detik), fallback model lokal.
  /// Tanpa URL server yang dikonfigurasi, langsung model lokal.
  Future<MessageResult> predictMessage(String text) async {
    if (!AppConfig.hasServerUrl) {
      return _predictMessageLocalOrThrow(text);
    }
    try {
      final result =
          await api.predictMessage(text, timeout: serverTimeout);
      return MessageResult(
        text: result.text,
        label: result.label,
        riskLevelText: result.riskLevelText,
        probability: result.probability,
        probabilities: result.probabilities,
        reasons: result.reasons,
        triggerWords: result.triggerWords,
        isFallback: result.isFallback,
        source: onlineSource,
        checkedAt: result.checkedAt,
      );
    } catch (_) {
      return _predictMessageLocalOrThrow(text);
    }
  }

  Future<CheckResult> _predictUrlLocalOrThrow(String url) async {
    try {
      await local.ensureLoaded();
      return await local.predictUrlLocal(url);
    } catch (e) {
      throw ApiException(
        'Server tidak terjangkau dan model lokal di HP gagal dipakai ($e). '
        'Periksa backend di pengaturan, lalu coba lagi.',
      );
    }
  }

  Future<MessageResult> _predictMessageLocalOrThrow(String text) async {
    try {
      await local.ensureLoaded();
      return await local.predictMessageLocal(text);
    } catch (e) {
      throw ApiException(
        'Server tidak terjangkau dan model lokal di HP gagal dipakai ($e). '
        'Periksa backend di pengaturan, lalu coba lagi.',
      );
    }
  }

  void dispose() => api.dispose();
}
