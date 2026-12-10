import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../config.dart';
import '../models/check_result.dart';
import '../models/message_result.dart';

/// Menyimpan dan membaca riwayat pengecekan URL di penyimpanan lokal
/// perangkat (SharedPreferences). Tidak ada data yang dikirim ke server.
class HistoryService {
  static const String _key = 'check_history';
  static const String _messageKey = 'message_history';

  /// Mengambil seluruh riwayat, terbaru dulu.
  Future<List<CheckResult>> getHistory() async {
    final prefs = await SharedPreferences.getInstance();
    final rawList = prefs.getStringList(_key) ?? <String>[];
    final results = <CheckResult>[];
    for (final raw in rawList) {
      try {
        final decoded = jsonDecode(raw);
        if (decoded is Map<String, dynamic>) {
          results.add(CheckResult.fromJson(decoded));
        }
      } catch (_) {
        // Lewati entri yang rusak tanpa menggagalkan seluruh riwayat.
        continue;
      }
    }
    return results;
  }

  /// Menambahkan satu hasil ke riwayat (terbaru di atas).
  /// Entri lama yang melebihi batas akan dihapus.
  Future<void> addResult(CheckResult result) async {
    final prefs = await SharedPreferences.getInstance();
    final rawList = prefs.getStringList(_key) ?? <String>[];
    rawList.insert(0, jsonEncode(result.toJson()));
    if (rawList.length > AppConfig.maxHistoryEntries) {
      rawList.removeRange(
        AppConfig.maxHistoryEntries,
        rawList.length,
      );
    }
    await prefs.setStringList(_key, rawList);
  }

  /// Menghapus seluruh riwayat.
  Future<void> clearHistory() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_key);
  }

  // ------------------------------------------------- Riwayat pesan (Fase 2)

  /// Mengambil seluruh riwayat pengecekan pesan, terbaru dulu.
  Future<List<MessageResult>> getMessageHistory() async {
    final prefs = await SharedPreferences.getInstance();
    final rawList = prefs.getStringList(_messageKey) ?? <String>[];
    final results = <MessageResult>[];
    for (final raw in rawList) {
      try {
        final decoded = jsonDecode(raw);
        if (decoded is Map<String, dynamic>) {
          results.add(MessageResult.fromJson(decoded));
        }
      } catch (_) {
        continue;
      }
    }
    return results;
  }

  /// Menambahkan satu hasil pengecekan pesan ke riwayat (terbaru di atas).
  Future<void> addMessageResult(MessageResult result) async {
    final prefs = await SharedPreferences.getInstance();
    final rawList = prefs.getStringList(_messageKey) ?? <String>[];
    rawList.insert(0, jsonEncode(result.toJson()));
    if (rawList.length > AppConfig.maxHistoryEntries) {
      rawList.removeRange(
        AppConfig.maxHistoryEntries,
        rawList.length,
      );
    }
    await prefs.setStringList(_messageKey, rawList);
  }

  /// Menghapus seluruh riwayat pesan.
  Future<void> clearMessageHistory() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_messageKey);
  }
}
