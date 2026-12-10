import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../config.dart';
import '../models/check_result.dart';
import '../models/message_result.dart';

/// Error saat berkomunikasi dengan backend.
/// [message] ditampilkan langsung ke pengguna, jadi gunakan Bahasa Indonesia.
class ApiException implements Exception {
  final String message;
  const ApiException(this.message);

  @override
  String toString() => message;
}

/// Layanan komunikasi dengan backend FastAPI.
///
/// Fase 1: URL Detection (`POST /predict/url`).
/// Fase 2: Message Detection (`POST /predict/message`).
class ApiService {
  final http.Client _client;

  ApiService({http.Client? client}) : _client = client ?? http.Client();

  /// Menormalisasi URL yang dimasukkan pengguna:
  /// - memangkas spasi,
  /// - menambahkan `https://` jika tidak ada skema.
  /// Mengembalikan null jika input kosong.
  static String? normalizeUrl(String input) {
    final trimmed = input.trim();
    if (trimmed.isEmpty) return null;
    if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
      return trimmed;
    }
    return 'https://$trimmed';
  }

  /// Memeriksa apakah sebuah string adalah URL yang valid secara dasar.
  static bool isValidUrl(String url) {
    final uri = Uri.tryParse(url);
    if (uri == null) return false;
    if (!uri.hasScheme || uri.host.isEmpty) return false;
    if (uri.scheme != 'http' && uri.scheme != 'https') return false;
    // Host minimal harus mengandung titik (domain) atau berupa alamat IP.
    return uri.host.contains('.') || InternetAddress.tryParse(uri.host) != null;
  }

  /// Memanggil `POST {baseUrl}/predict/url` dengan body `{"url": ...}`.
  ///
  /// [timeout] opsional: batas waktu tunggu request ini. Default-nya
  /// [AppConfig.requestTimeout]. [PredictionService] memanggil dengan
  /// timeout pendek (5 detik) supaya fallback offline cepat terjadi.
  ///
  /// Melempar [ApiException] dengan pesan yang jelas jika:
  /// - server tidak dapat dijangkau (mis. backend belum dijalankan),
  /// - koneksi timeout,
  /// - server mengembalikan status bukan 200,
  /// - respons tidak dapat dipahami.
  Future<CheckResult> predictUrl(String url, {Duration? timeout}) async {
    final uri = Uri.parse('${AppConfig.baseUrl}/predict/url');
    final effectiveTimeout = timeout ?? AppConfig.requestTimeout;
    http.Response response;
    try {
      response = await _client
          .post(
            uri,
            headers: <String, String>{'Content-Type': 'application/json'},
            body: jsonEncode(<String, String>{'url': url}),
          )
          .timeout(effectiveTimeout);
    } on TimeoutException {
      throw ApiException(
        'Server tidak merespons dalam ${effectiveTimeout.inSeconds} detik. '
        'Periksa apakah backend sudah berjalan dan coba lagi.',
      );
    } on SocketException {
      throw ApiException(
        'Tidak dapat terhubung ke server di ${AppConfig.baseUrl}. '
        'Pastikan backend FastAPI sudah dijalankan dan alamat server benar.',
      );
    } on HttpException {
      throw ApiException(
        'Gagal terhubung ke server di ${AppConfig.baseUrl}. '
        'Periksa koneksi dan alamat server.',
      );
    }

    if (response.statusCode != 200) {
      throw ApiException(
        'Server mengembalikan kesalahan (kode ${response.statusCode}). '
        'Coba lagi nanti.',
      );
    }

    try {
      final decoded = jsonDecode(response.body);
      if (decoded is! Map<String, dynamic>) {
        throw const ApiException(
          'Respons server tidak dikenali. Coba lagi nanti.',
        );
      }
      return CheckResult.fromApiJson(decoded, url);
    } on FormatException {
      throw const ApiException(
        'Respons server tidak dapat dibaca. Coba lagi nanti.',
      );
    }
  }

  /// Alias dari [predictUrl] (kompatibilitas dengan kode lama).
  Future<CheckResult> predict(String url) => predictUrl(url);

  /// Memanggil `POST {baseUrl}/predict/message` dengan body
  /// `{"message": ...}` (Bahasa Indonesia, Fase 2).
  ///
  /// [timeout] opsional, sama seperti [predictUrl]: default-nya
  /// [AppConfig.requestTimeout]; [PredictionService] memakai 5 detik.
  ///
  /// Melempar [ApiException] dengan pesan yang jelas jika server tidak
  /// dapat dijangkau, timeout, atau respons tidak dapat dipahami.
  Future<MessageResult> predictMessage(String message,
      {Duration? timeout}) async {
    final uri = Uri.parse('${AppConfig.baseUrl}/predict/message');
    final effectiveTimeout = timeout ?? AppConfig.requestTimeout;
    http.Response response;
    try {
      response = await _client
          .post(
            uri,
            headers: <String, String>{'Content-Type': 'application/json'},
            body: jsonEncode(<String, String>{'message': message}),
          )
          .timeout(effectiveTimeout);
    } on TimeoutException {
      throw ApiException(
        'Server tidak merespons dalam ${effectiveTimeout.inSeconds} detik. '
        'Periksa apakah backend sudah berjalan dan coba lagi.',
      );
    } on SocketException {
      throw ApiException(
        'Tidak dapat terhubung ke server di ${AppConfig.baseUrl}. '
        'Pastikan backend FastAPI sudah dijalankan dan alamat server benar.',
      );
    } on HttpException {
      throw ApiException(
        'Gagal terhubung ke server di ${AppConfig.baseUrl}. '
        'Periksa koneksi dan alamat server.',
      );
    }

    if (response.statusCode != 200) {
      throw ApiException(
        'Server mengembalikan kesalahan (kode ${response.statusCode}). '
        'Coba lagi nanti.',
      );
    }

    try {
      final decoded = jsonDecode(response.body);
      if (decoded is! Map<String, dynamic>) {
        throw const ApiException(
          'Respons server tidak dikenali. Coba lagi nanti.',
        );
      }
      return MessageResult.fromApiJson(decoded, message);
    } on FormatException {
      throw const ApiException(
        'Respons server tidak dapat dibaca. Coba lagi nanti.',
      );
    }
  }

  /// Memeriksa apakah backend hidup (`GET /health`).
  /// Mengembalikan true jika status 200, false jika tidak terjangkau.
  Future<bool> checkHealth() async {
    try {
      final response = await _client
          .get(Uri.parse('${AppConfig.baseUrl}/health'))
          .timeout(const Duration(seconds: 5));
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  void dispose() => _client.close();
}
