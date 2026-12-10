import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/services.dart';

import '../models/check_result.dart';
import '../models/message_result.dart';

/// Inferensi Machine Learning 100% offline di HP (tanpa server/backend).
///
/// Model dimuat dari JSON (aman — `jsonDecode` tidak mengeksekusi kode,
/// tidak seperti pickle). Versi aktif adalah **v3** (v1.5.0); **v2
/// dipertahankan sebagai fallback** bila file v3 gagal dimuat
/// (mis. asset corrupt / gagal parse) — lihat [_load].
///
/// - URL v3: `assets/models/url_model_v3.json` — **RandomForest 30 pohon,
///   depth 8** (4.102 node) + `trusted_domains` (4.975 domain) +
///   `trusted_rule` + rule boost judol. BUKAN lagi koefisien LR.
///   Pipeline persis `scripts/verify_offline_json.py`:
///   1. skor model = rata-rata probabilitas 30 pohon (traversal dari
///      node 0; `feature[node] == -2` berarti daun; ke kiri bila
///      fitur <= threshold, bila tidak ke kanan;
///      `p_pohon = value[daun][1] / (value[daun][0] + value[daun][1])`);
///   2. trusted cap: host (huruf kecil, tanpa awalan `www.`) yang SAMA
///      PERSIS dengan daftar `trusted_domains` -> p maks 0,10
///      (subdomain TIDAK ikut tepercaya);
///   3. rule boost judol: URL mengandung kata judol DAN (TLD
///      mencurigakan ATAU skema http) -> p minimal 0,78.
///   Fitur leksikal (26) disalin persis dari
///   `url_lexical/url_lexical_features.py` (`lexical_features` +
///   `reasons_for`).
/// - URL v2 (fallback): `assets/models/url_model_v2.json` —
///   LogisticRegression, 26 fitur leksikal yang sama + rule boost judol
///   (cek kata judol di host). Dipakai HANYA bila v3 gagal load.
/// - Pesan v3: `assets/models/message_model_v3.json` — **LinearSVC
///   terkalibrasi** (`weight_kind=coef_calibrated_svc`), TF-IDF 1-2 gram
///   (vocab 3.000) + 12 fitur buatan. Rumusnya SAMA dengan v2
///   (skor linear per kelas = sum(W.x) + b, lalu softmax), karena bobot
///   yang diekspor memang bobot linear per kelas; untuk SVC
///   terkalibrasi, softmax atas skor linear adalah aproksimasi
///   probabilitas kalibrasi (didokumentasikan di `note` JSON, sama
///   seperti v2 yang memakai log_prob NB). Preprocessing disalin persis
///   dari `message_detection/text_features.py` (`clean_text` +
///   `handcrafted_features_one` + `find_trigger_words`). PENTING:
///   TF-IDF memakai `clean_text`, BUKAN stemming Sastrawi.
/// - Pesan v2 (fallback): `assets/models/message_model_v2.json` —
///   MultinomialNB (`weight_kind=log_prob`), vocab 1.569. Dipakai HANYA
///   bila v3 gagal load.
///
/// CATATAN PENTING — urutan kelas pesan mengikuti JSON apa adanya
/// (alfabetis sklearn: aman, phishing, scam, spam). JANGAN diurut ulang:
/// baris bobot dan bias sejajar dengan urutan itu.
class LocalMlService {
  /// Teks sumber untuk hasil lokal, ditampilkan sebagai badge di UI.
  static const String offlineSource = 'Offline — Model Lokal di HP';

  static const String _urlModelV3Path = 'assets/models/url_model_v3.json';
  static const String _urlModelV2Path = 'assets/models/url_model_v2.json';
  static const String _messageModelV3Path =
      'assets/models/message_model_v3.json';
  static const String _messageModelV2Path =
      'assets/models/message_model_v2.json';

  LocalMlService._internal();

  static final LocalMlService instance = LocalMlService._internal();

  factory LocalMlService() => instance;

  bool _loaded = false;
  Future<void>? _loading;

  /// Versi model URL yang berhasil dimuat ('v3' atau 'v2' fallback).
  String urlModelVersion = 'v2';

  /// Versi model pesan yang berhasil dimuat ('v3' atau 'v2' fallback).
  String messageModelVersion = 'v2';

  /// true bila model URL v3 (RandomForest + trusted cap) aktif.
  bool get isUrlV3 => urlModelVersion == 'v3';

  /// true bila model pesan v3 (LinearSVC terkalibrasi) aktif.
  bool get isMessageV3 => messageModelVersion == 'v3';

  // ----- Model URL v3 (RandomForest) -----
  List<_RfTree> _urlTrees = const <_RfTree>[];
  Set<String> _urlTrustedDomains = const <String>{};
  double _urlTrustedMaxProbability = 0.10;

  // ----- Model URL v2 (LogisticRegression, fallback) -----
  List<double> _urlCoefficients = const <double>[];
  double _urlIntercept = 0.0;

  // ----- Bersama URL v2 & v3 -----
  List<String> _urlJudolKeywords = const <String>[];
  List<String> _urlSuspiciousTlds = const <String>[];
  double _urlRuleBoostMinProbability = 0.78;
  double _urlAmanMax = 0.40;
  double _urlBerbahayaMin = 0.70;
  double _urlRendahMax = 0.30;
  double _urlSedangMax = 0.50;
  double _urlTinggiMax = 0.70;

  // ----- Model pesan (v3 LinearSVC / v2 MultinomialNB, rumus sama) -----
  List<String> _msgClasses = const <String>[];
  Map<String, int> _msgVocabulary = const <String, int>{};
  List<double> _msgIdf = const <double>[];
  List<List<double>> _msgWeights = const <List<double>>[];
  List<double> _msgBias = const <double>[];
  Set<String> _msgStopwords = const <String>{};
  Map<String, List<String>> _msgTriggerGroups =
      const <String, List<String>>{};

  bool get isLoaded => _loaded;

  /// Memuat model dari assets (sekali saja, lalu di-cache).
  /// Aman dipanggil berkali-kali dan dari beberapa tempat bersamaan.
  /// Untuk tiap model (URL / pesan): coba v3 dulu, bila gagal pakai v2.
  /// Baru melempar bila v3 DAN v2 sama-sama gagal dimuat.
  Future<void> ensureLoaded() async {
    if (_loaded) return;
    try {
      await (_loading ??= _load());
    } catch (_) {
      // Supaya percobaan berikutnya bisa mencoba memuat ulang.
      _loading = null;
      rethrow;
    }
  }

  Future<void> _load() async {
    // --- URL: v3 dulu, fallback v2 ---
    var urlLoaded = false;
    try {
      final raw = await rootBundle.loadString(_urlModelV3Path);
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Model URL v3 JSON tidak dikenali.');
      }
      _parseUrlV3(decoded);
      urlModelVersion = 'v3';
      urlLoaded = true;
    } catch (_) {
      // v3 gagal (asset hilang / format berubah): jangan menyerah,
      // pakai v2 sebagai fallback supaya aplikasi tetap bisa jalan.
      final raw = await rootBundle.loadString(_urlModelV2Path);
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Model URL v2 JSON tidak dikenali.');
      }
      _parseUrlV2(decoded);
      urlModelVersion = 'v2';
      urlLoaded = true;
    }
    if (!urlLoaded) {
      throw const FormatException('Model URL v3 dan v2 sama-sama gagal dimuat.');
    }

    // --- Pesan: v3 dulu, fallback v2 ---
    var msgLoaded = false;
    try {
      final raw = await rootBundle.loadString(_messageModelV3Path);
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Model pesan v3 JSON tidak dikenali.');
      }
      _parseMessageModel(decoded);
      messageModelVersion = 'v3';
      msgLoaded = true;
    } catch (_) {
      final raw = await rootBundle.loadString(_messageModelV2Path);
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('Model pesan v2 JSON tidak dikenali.');
      }
      _parseMessageModel(decoded);
      messageModelVersion = 'v2';
      msgLoaded = true;
    }
    if (!msgLoaded) {
      throw const FormatException(
        'Model pesan v3 dan v2 sama-sama gagal dimuat.',
      );
    }
    _loaded = true;
  }

  /// Parse model URL v3: RandomForest + trusted_domains + trusted_rule.
  void _parseUrlV3(Map<String, dynamic> json) {
    if (json['model'] != 'RandomForest' ||
        json['model_version'] != 'v3') {
      throw FormatException(
        'Model URL v3: model/model_version tidak cocok '
        '(${json['model']}/${json['model_version']}).',
      );
    }
    final treesRaw = json['trees'];
    if (treesRaw is! List || treesRaw.isEmpty) {
      throw const FormatException('Model URL v3: trees kosong/tidak dikenali.');
    }
    final trees = <_RfTree>[];
    for (final rawTree in treesRaw) {
      if (rawTree is! Map<String, dynamic>) {
        throw const FormatException('Model URL v3: satu pohon tidak dikenali.');
      }
      final feature = _toIntList(rawTree['feature']);
      final threshold = _toDoubleList(rawTree['threshold']);
      final left = _toIntList(rawTree['left']);
      final right = _toIntList(rawTree['right']);
      final valueRaw = rawTree['value'];
      if (valueRaw is! List) {
        throw const FormatException('Model URL v3: value pohon tidak dikenali.');
      }
      final value = valueRaw
          .map<List<double>>((row) => _toDoubleList(row))
          .toList(growable: false);
      if (feature.isEmpty ||
          feature.length != threshold.length ||
          feature.length != left.length ||
          feature.length != right.length ||
          feature.length != value.length) {
        throw const FormatException(
          'Model URL v3: panjang array satu pohon tidak konsisten.',
        );
      }
      trees.add(
        _RfTree(
          feature: feature,
          threshold: threshold,
          left: left,
          right: right,
          value: value,
        ),
      );
    }
    _urlTrees = trees;
    _urlTrustedDomains = _toStringList(json['trusted_domains']).toSet();
    final trustedRule = json['trusted_rule'];
    if (trustedRule is Map<String, dynamic>) {
      _urlTrustedMaxProbability =
          _toDouble(trustedRule['max_probability'], fallback: 0.10);
    }
    _parseUrlShared(json);
  }

  /// Parse model URL v2 (fallback): LogisticRegression.
  void _parseUrlV2(Map<String, dynamic> json) {
    _urlCoefficients = _toDoubleList(json['coefficients']);
    _urlIntercept = _toDouble(json['intercept']);
    if (_urlCoefficients.length != 26) {
      throw FormatException(
        'Model URL v2: coefficients harus 26, dapat ${_urlCoefficients.length}.',
      );
    }
    _urlTrees = const <_RfTree>[];
    _urlTrustedDomains = const <String>{};
    _parseUrlShared(json);
  }

  /// Bagian JSON URL yang sama di v2 dan v3: kata judol, TLD
  /// mencurigakan, rule boost, thresholds, risk levels.
  void _parseUrlShared(Map<String, dynamic> json) {
    _urlJudolKeywords = _toStringList(json['judol_keywords']);
    _urlSuspiciousTlds = _toStringList(json['suspicious_tlds']);
    final ruleBoost = json['rule_boost'];
    if (ruleBoost is Map<String, dynamic>) {
      _urlRuleBoostMinProbability =
          _toDouble(ruleBoost['min_probability'], fallback: 0.78);
    }
    final thresholds = json['thresholds'];
    if (thresholds is Map<String, dynamic>) {
      _urlAmanMax = _toDouble(thresholds['aman_max'], fallback: 0.40);
      _urlBerbahayaMin =
          _toDouble(thresholds['berbahaya_min'], fallback: 0.70);
    }
    final riskLevels = json['risk_levels'];
    if (riskLevels is Map<String, dynamic>) {
      _urlRendahMax = _toDouble(riskLevels['rendah_max'], fallback: 0.30);
      _urlSedangMax = _toDouble(riskLevels['sedang_max'], fallback: 0.50);
      _urlTinggiMax = _toDouble(riskLevels['tinggi_max'], fallback: 0.70);
    }
  }

  void _parseMessageModel(Map<String, dynamic> json) {
    _msgClasses = _toStringList(json['classes']);
    final vocabRaw = json['vocabulary'];
    if (vocabRaw is! Map) {
      throw const FormatException('Model pesan: vocabulary tidak dikenali.');
    }
    final vocab = <String, int>{};
    vocabRaw.forEach((key, value) {
      if (value is num) vocab[key.toString()] = value.toInt();
    });
    _msgVocabulary = vocab;
    _msgIdf = _toDoubleList(json['idf']);
    final weightsRaw = json['weights'];
    if (weightsRaw is! List) {
      throw const FormatException('Model pesan: weights tidak dikenali.');
    }
    _msgWeights = weightsRaw
        .map<List<double>>((row) => _toDoubleList(row))
        .toList(growable: false);
    _msgBias = _toDoubleList(json['bias']);
    _msgStopwords = _toStringList(json['stopwords']).toSet();
    final triggerRaw = json['trigger_groups'];
    if (triggerRaw is Map) {
      final groups = <String, List<String>>{};
      triggerRaw.forEach((key, value) {
        groups[key.toString()] = _toStringList(value);
      });
      _msgTriggerGroups = groups;
    }
    if (_msgClasses.isEmpty ||
        _msgWeights.length != _msgClasses.length ||
        _msgBias.length != _msgClasses.length) {
      throw const FormatException(
        'Model pesan: jumlah kelas, weights, dan bias tidak cocok.',
      );
    }
    // Tiap baris bobot = fitur TF-IDF (sepanjang vocabulary) + 12 fitur
    // buatan. v2: 1569 + 12 = 1581; v3: 3000 + 12 = 3012.
    for (final row in _msgWeights) {
      if (row.length != _msgVocabulary.length + 12) {
        throw FormatException(
          'Model pesan: panjang bobot ${row.length} != '
          'vocab ${_msgVocabulary.length} + 12 fitur buatan.',
        );
      }
    }
  }

  static double _toDouble(dynamic value, {double fallback = 0.0}) {
    if (value is num) return value.toDouble();
    return fallback;
  }

  static List<double> _toDoubleList(dynamic value) {
    if (value is! List) return const <double>[];
    return value.map<double>((e) => _toDouble(e)).toList(growable: false);
  }

  static List<int> _toIntList(dynamic value) {
    if (value is! List) return const <int>[];
    return value
        .map<int>((e) => e is num ? e.toInt() : 0)
        .toList(growable: false);
  }

  static List<String> _toStringList(dynamic value) {
    if (value is! List) return const <String>[];
    return value.map<String>((e) => e.toString()).toList(growable: false);
  }

  static double _sigmoid(double z) => 1.0 / (1.0 + math.exp(-z));

  static double _round4(double value) =>
      (value * 10000).round() / 10000;

  static String _capitalize(String word) {
    if (word.isEmpty) return word;
    return word[0].toUpperCase() + word.substring(1);
  }

  /// Tingkat risiko 4 tingkat dari probabilitas (0.0 – 1.0), sama
  /// seperti server (`backend/app.py` `_risk_level`):
  /// Rendah < 0.30, Sedang < 0.50, Tinggi < 0.70, Berbahaya >= 0.70.
  /// Ambang diambil dari JSON model URL bila tersedia.
  String _riskLevelTextFromProbability(double probability) {
    if (probability >= _urlTinggiMax) return 'Berbahaya';
    if (probability >= _urlSedangMax) return 'Tinggi';
    if (probability >= _urlRendahMax) return 'Sedang';
    return 'Rendah';
  }

  // ============================ URL ============================

  /// Probabilitas phishing dari RandomForest v3: rata-rata probabilitas
  /// daun dari semua pohon. Persis `rf_json_proba` di
  /// `scripts/train_v150.py` dan `url_proba_raw` di
  /// `scripts/verify_offline_json.py`.
  double _randomForestProbability(List<double> features) {
    var sum = 0.0;
    for (final tree in _urlTrees) {
      var node = 0;
      // feature[node] == -2 berarti daun; berhenti di situ.
      while (tree.feature[node] != -2) {
        final featureIndex = tree.feature[node];
        node = features[featureIndex] <= tree.threshold[node]
            ? tree.left[node]
            : tree.right[node];
      }
      final leaf = tree.value[node];
      final total = leaf[0] + leaf[1];
      sum += total > 0 ? leaf[1] / total : 0.0;
    }
    return sum / _urlTrees.length;
  }

  /// Host untuk trusted cap: huruf kecil, tanpa awalan `www.`,
  /// persis `trusted_rule.match` di JSON v3 ("exact host, www.
  /// stripped, lowercase"). Subdomain TIDAK dihapus — hanya `www.`.
  String _trustedHostKey(String url) {
    final host = _hostOf(url);
    return host.startsWith('www.') ? host.substring(4) : host;
  }

  /// Memprediksi URL dengan model lokal (v3 RandomForest + trusted cap
  /// + rule boost judol; v2 LogisticRegression bila v3 gagal load).
  Future<CheckResult> predictUrlLocal(String url) async {
    await ensureLoaded();
    final features = _lexicalFeatures(url);
    double probability;
    if (isUrlV3) {
      // --- v3: RandomForest ---
      probability = _randomForestProbability(features);
      // Trusted cap (SEBELUM rule boost judol): host tepercaya ->
      // probabilitas dibatasi maks 0,10.
      if (_urlTrustedDomains.contains(_trustedHostKey(url))) {
        probability = math.min(probability, _urlTrustedMaxProbability);
      }
      // Rule boost judol (sama seperti `verify_offline_json.py`:
      // kata judol dicari di SELURUH URL huruf kecil, bukan hanya host,
      // dan TLD mencurigakan juga dicari di seluruh URL).
      final lower = url.trim().toLowerCase();
      final hasJudolWord =
          _urlJudolKeywords.any((word) => lower.contains(word));
      if (hasJudolWord) {
        final hasSuspiciousTld =
            _urlSuspiciousTlds.any((tld) => lower.contains(tld));
        if (hasSuspiciousTld || lower.startsWith('http://')) {
          probability = math.max(probability, _urlRuleBoostMinProbability);
        }
      }
    } else {
      // --- v2 (fallback): LogisticRegression ---
      var logit = _urlIntercept;
      for (var i = 0; i < _urlCoefficients.length; i++) {
        logit += _urlCoefficients[i] * features[i];
      }
      probability = _sigmoid(logit);
      // Rule boost judol v2 (cek kata judol di host saja, seperti
      // perilaku v2 sebelumnya — dipertahankan apa adanya).
      final host = _hostOf(url.trim().toLowerCase());
      final hasJudolWord =
          _urlJudolKeywords.any((word) => host.contains(word));
      if (hasJudolWord) {
        final hasSuspiciousTld =
            _urlSuspiciousTlds.any((tld) => host.contains(tld));
        if (hasSuspiciousTld || url.trim().toLowerCase().startsWith('http://')) {
          probability = math.max(probability, _urlRuleBoostMinProbability);
        }
      }
    }
    probability = probability.clamp(0.0, 1.0).toDouble();

    // Label 3 tingkat, sama seperti server (`_label` di backend/app.py).
    final String label;
    if (probability >= _urlBerbahayaMin) {
      label = 'Berbahaya';
    } else if (probability >= _urlAmanMax) {
      label = 'Waspada';
    } else {
      label = 'Aman';
    }
    final level =
        RiskLevel.fromLabel(label) ?? RiskLevel.fromProbability(probability);
    return CheckResult(
      url: url,
      riskLevel: level,
      riskLevelText: _riskLevelTextFromProbability(probability),
      probability: probability,
      reasons: _reasonsForUrl(features),
      isDemo: false,
      source: offlineSource,
      checkedAt: DateTime.now(),
    );
  }

  /// Host (huruf kecil) dari sebuah URL, seperti `urlparse(u).hostname`.
  String _hostOf(String url) {
    final normalized = _normalizedUrl(url);
    final uri = Uri.tryParse(normalized);
    return uri?.host.toLowerCase() ?? '';
  }

  /// URL huruf kecil, diawali `https://` bila belum ada skema.
  String _normalizedUrl(String url) {
    final u = url.trim().toLowerCase();
    if (u.startsWith('http://') || u.startsWith('https://')) return u;
    return 'https://$u';
  }

  /// 26 fitur leksikal — salinan persis `lexical_features()` di
  /// `url_lexical/url_lexical_features.py`. URUTAN PENTING: harus sama
  /// dengan `feature_names` di JSON (v2 `coefficients` dan v3 `trees`).
  ///
  /// Indeks: 0 url_len/100 (maks 2), 1 host_len/50 (maks 2), 2 dots,
  /// 3 hyphens, 4 digits/10 (maks 2), 5 has_ip, 6 has_at, 7 is_http,
  /// 8 has_port, 9 subdomains, 10 suspicious_tld, 11 shortener,
  /// 12 punycode, 13 host_long>30, 14 url_long>75, 15 kw_judol,
  /// 16 kw_phishing, 17 brand_mismatch, 18 underscore, 19 percent,
  /// 20 digits_host, 21 host_has_judol, 22 path_has_login,
  /// 23 num_words_host/10, 24 tld_len, 25 query_long/50.
  List<double> _lexicalFeatures(String url) {
    const shorteners = <String>{
      'bit.ly', 'tinyurl.com', 'goo.gl', 't.co', 'ow.ly', 'is.gd',
      'buff.ly', 'adf.ly', 'shorte.st', 'cutt.ly', 'rb.gy', 's.id',
      'shorturl.at',
    };
    const judolWords = <String>[
      'slot', 'gacor', 'togel', 'judol', 'maxwin', 'rtp', 'scatter',
      'depo', 'jackpot', 'casino', 'poker', 'sabung', 'parlay',
    ];
    const phishWords = <String>[
      'login', 'verify', 'verifikasi', 'secure', 'update', 'confirm',
      'account', 'signin', 'free', 'bonus', 'claim', 'hadiah', 'aman',
      'resmi', 'terpercaya',
    ];
    const brands = <String>[
      'bca', 'bri', 'mandiri', 'bni', 'bank', 'google', 'facebook',
      'instagram', 'whatsapp', 'dana', 'ovo', 'gopay', 'shopee',
      'tokopedia', 'paypal', 'netflix', 'apple', 'microsoft', 'doku',
    ];

    final u = _normalizedUrl(url);
    final uri = Uri.tryParse(u);
    final host = uri?.host.toLowerCase() ?? '';
    final path = uri?.path.toLowerCase() ?? '';
    final query = uri?.query.toLowerCase() ?? '';
    final scheme = uri?.scheme.toLowerCase() ?? 'https';
    final dots = '.'.allMatches(host).length;
    final tld = host.contains('.') ? '.${host.split('.').last}' : '';

    final brandHit = brands.any((b) => host.contains(b));
    var official = false;
    if (brandHit) {
      for (final b in brands) {
        if (host == '$b.com' ||
            host.endsWith('.$b.com') ||
            host == '$b.co.id' ||
            host.endsWith('.$b.co.id') ||
            host == '$b.id' ||
            host.endsWith('.$b.id')) {
          official = true;
          break;
        }
      }
    }

    final digitCount = RegExp(r'\d').allMatches(u).length;
    final hasPort = uri != null &&
        uri.hasPort &&
        uri.port != 80 &&
        uri.port != 443;
    return <double>[
      math.min(u.length / 100.0, 2.0),
      math.min(host.length / 50.0, 2.0),
      dots.toDouble(),
      host.split('-').length - 1.0,
      math.min(digitCount / 10.0, 2.0),
      RegExp(r'^\d{1,3}(\.\d{1,3}){3}$').hasMatch(host) ? 1.0 : 0.0,
      u.contains('@') ? 1.0 : 0.0,
      scheme == 'http' ? 1.0 : 0.0,
      hasPort ? 1.0 : 0.0,
      math.max(dots - 1, 0).toDouble(),
      _urlSuspiciousTlds.any((tld) => host.endsWith(tld)) ? 1.0 : 0.0,
      shorteners.any((s) => host == s || host.endsWith('.$s'))
          ? 1.0
          : 0.0,
      host.contains('xn--') ? 1.0 : 0.0,
      host.length > 30 ? 1.0 : 0.0,
      u.length > 75 ? 1.0 : 0.0,
      judolWords.any((w) => u.contains(w)) ? 1.0 : 0.0,
      phishWords.any((w) => u.contains(w)) ? 1.0 : 0.0,
      (brandHit && !official) ? 1.0 : 0.0,
      u.contains('_') ? 1.0 : 0.0,
      RegExp(r'%[0-9a-f]{2}').hasMatch(u) ? 1.0 : 0.0,
      host.contains(RegExp(r'\d')) ? 1.0 : 0.0,
      judolWords.any((w) => host.contains(w)) ? 1.0 : 0.0,
      <String>['login', 'verify', 'secure', 'signin']
              .any((w) => path.contains(w))
          ? 1.0
          : 0.0,
      math.min(host.split(RegExp(r'[-.]')).length / 10.0, 2.0),
      tld.length.toDouble(),
      math.min(query.length / 50.0, 2.0),
    ];
  }

  /// Alasan Bahasa Indonesia — salinan persis `reasons_for()` di
  /// `url_lexical/url_lexical_features.py`.
  List<String> _reasonsForUrl(List<double> feats) {
    final out = <String>[];
    if (feats[5] != 0) {
      out.add('Alamat memakai angka IP, bukan nama domain.');
    }
    if (feats[6] != 0) {
      out.add('Mengandung karakter "@" yang bisa menyembunyikan alamat asli.');
    }
    if (feats[7] != 0) out.add('Tidak menggunakan HTTPS.');
    if (feats[10] != 0) {
      out.add(
        'Menggunakan akhiran domain yang sering disalahgunakan untuk phishing/judol.',
      );
    }
    if (feats[11] != 0) {
      out.add('Memakai layanan pemendek URL — tujuan asli tersembunyi.');
    }
    if (feats[15] != 0 || feats[21] != 0) {
      out.add(
        'Mengandung kata kunci judi online (slot/gacor/togel/maxwin) di alamatnya.',
      );
    }
    if (feats[16] != 0) {
      out.add(
        'Mengandung kata pancingan (login/verify/bonus/hadiah) di alamatnya.',
      );
    }
    if (feats[17] != 0) {
      out.add(
        'Mengandung nama bank/merek terkenal tetapi bukan domain resminya.',
      );
    }
    if (feats[3] >= 3) {
      out.add('Domain mengandung banyak tanda hubung (-).');
    }
    if (feats[2] >= 3) out.add('Memiliki terlalu banyak subdomain.');
    if (feats[13] != 0) out.add('Nama domain sangat panjang.');
    if (feats[14] != 0) out.add('Alamat URL sangat panjang.');
    if (out.isEmpty) {
      out.add(
        'Tidak ditemukan ciri leksikal mencurigakan yang kuat dari alamat URL.',
      );
    }
    return out;
  }

  // ============================ PESAN ============================

  /// Memprediksi pesan Bahasa Indonesia dengan model lokal.
  ///
  /// v3 (LinearSVC terkalibrasi) dan v2 (MultinomialNB) memakai rumus
  /// yang sama: TF-IDF (token hasil [clean_text], n-gram kata 1-2,
  /// tf = jumlah mentah × idf, normalisasi L2 HANYA bagian TF-IDF) +
  /// 12 fitur buatan apa adanya, lalu skor per kelas = sum(W·x) + b
  /// dan softmax. Bedanya hanya isi bobot: v2 `weight_kind=log_prob`
  /// (log-probabilitas NB), v3 `weight_kind=coef_calibrated_svc`
  /// (koefisien SVC dasar; softmax di sini adalah aproksimasi
  /// probabilitas kalibrasi, sesuai `note` di JSON v3).
  /// `probability` = 1 − P(aman), sejajar dengan probabilitas phishing URL.
  Future<MessageResult> predictMessageLocal(String text) async {
    await ensureLoaded();
    final cleaned = _cleanText(text);
    final tokens =
        cleaned.isEmpty ? const <String>[] : cleaned.split(' ');
    final ngrams = <String>[...tokens];
    for (var i = 0; i + 1 < tokens.length; i++) {
      ngrams.add('${tokens[i]} ${tokens[i + 1]}');
    }

    // Vektor TF-IDF (jarang/sparse): hitung mentah × idf, lalu L2.
    final counts = <int, int>{};
    for (final ng in ngrams) {
      final idx = _msgVocabulary[ng];
      if (idx != null) counts[idx] = (counts[idx] ?? 0) + 1;
    }
    final tfidf = List<double>.filled(_msgVocabulary.length, 0.0);
    var normSquared = 0.0;
    counts.forEach((idx, count) {
      final value = count * _msgIdf[idx];
      tfidf[idx] = value;
      normSquared += value * value;
    });
    final norm = math.sqrt(normSquared);
    if (norm > 0) {
      for (var i = 0; i < tfidf.length; i++) {
        tfidf[i] /= norm;
      }
    }

    final handcrafted = _handcraftedFeatures(text);
    final x = <double>[...tfidf, ...handcrafted];

    // Skor linear per kelas + softmax (kurangi maks supaya stabil).
    final logits = <double>[];
    for (var c = 0; c < _msgClasses.length; c++) {
      final row = _msgWeights[c];
      var score = _msgBias[c];
      final limit = math.min(row.length, x.length);
      for (var j = 0; j < limit; j++) {
        score += row[j] * x[j];
      }
      logits.add(score);
    }
    final maxLogit = logits.reduce(math.max);
    final expValues =
        logits.map((v) => math.exp(v - maxLogit)).toList(growable: false);
    final expSum = expValues.fold(0.0, (a, b) => a + b);
    final probs = expValues
        .map((e) => e / expSum)
        .toList(growable: false);

    var bestIdx = 0;
    for (var i = 1; i < probs.length; i++) {
      if (probs[i] > probs[bestIdx]) bestIdx = i;
    }
    final labelKey = _msgClasses[bestIdx];
    final label = _capitalize(labelKey);
    final amanIdx = _msgClasses.indexOf('aman');
    final probAman = amanIdx >= 0 ? probs[amanIdx] : 0.0;
    final probability = (1.0 - probAman).clamp(0.0, 1.0).toDouble();
    final probabilities = <String, double>{};
    for (var i = 0; i < _msgClasses.length; i++) {
      probabilities[_msgClasses[i]] = _round4(probs[i]);
    }

    final triggerWords = _findTriggerWords(text);
    return MessageResult(
      text: text,
      label: label,
      // Tingkat risiko dipetakan dari label, sama seperti server
      // (`_RISK_TEXT` di backend/app.py): Aman->Rendah, Spam->Sedang,
      // Scam->Tinggi, Phishing->Berbahaya.
      riskLevelText: _messageRiskLevelText(labelKey),
      probability: _round4(probability),
      probabilities: probabilities,
      reasons: _messageReasons(labelKey, handcrafted, triggerWords),
      triggerWords: triggerWords,
      isFallback: false,
      source: offlineSource,
      checkedAt: DateTime.now(),
    );
  }

  static String _messageRiskLevelText(String labelKey) {
    switch (labelKey) {
      case 'aman':
        return 'Rendah';
      case 'spam':
        return 'Sedang';
      case 'scam':
        return 'Tinggi';
      case 'phishing':
        return 'Berbahaya';
      default:
        return 'Sedang';
    }
  }

  // Regex dipakai `clean_text` dan `handcrafted_features_one` — sama
  // persis dengan `message_detection/text_features.py`.
  static final RegExp _urlRegExp = RegExp(
    r"https?://\S+|www\.\S+|\b[\w-]+\.(?:xyz|tk|top|site|club|online|link|ly|id|com|net|org)(?:/\S*)?",
    caseSensitive: false,
  );
  static final RegExp _shortenerRegExp = RegExp(
    r'\b(?:bit\.ly|tinyurl\.com|s\.id|goo\.gl|t\.co|cutt\.ly|shorturl\.at)\b',
    caseSensitive: false,
  );
  static final RegExp _phoneRegExp = RegExp(r'(?:\+62|0)8\d{7,11}\b');
  static final RegExp _longDigitsRegExp = RegExp(r'\b\d{10,}\b');
  static final RegExp _digitsRegExp = RegExp(r'\d');
  static final RegExp _punctuationRegExp = RegExp(r'[^a-z0-9\s]');
  static final RegExp _whitespaceRegExp = RegExp(r'\s+');

  /// Normalisasi teks Indonesia untuk TF-IDF — salinan persis
  /// `clean_text()`: lowercase; URL -> 'tautan', nomor HP +62/08 ->
  /// 'nomorhp', deret digit >= 10 -> 'nomorrekening'; hapus tanda baca;
  /// rapatkan spasi; hapus stopwords (dari JSON, 115 kata).
  String _cleanText(String text) {
    var cleaned = text.toLowerCase();
    cleaned = cleaned.replaceAll(_urlRegExp, ' tautan ');
    cleaned = cleaned.replaceAll(_phoneRegExp, ' nomorhp ');
    cleaned = cleaned.replaceAll(_longDigitsRegExp, ' nomorrekening ');
    cleaned = cleaned.replaceAll(_punctuationRegExp, ' ');
    cleaned = cleaned.replaceAll(_whitespaceRegExp, ' ').trim();
    if (cleaned.isEmpty) return '';
    final tokens = cleaned
        .split(' ')
        .where((t) => !_msgStopwords.contains(t))
        .toList(growable: false);
    return tokens.join(' ');
  }

  /// 12 fitur buatan dari teks ASLI (belum dibersihkan) — salinan persis
  /// `handcrafted_features_one()`: has_url, has_shortener, has_phone,
  /// has_long_digits, has_otp, has_transfer, has_hadiah, has_verifikasi,
  /// has_urgency, has_login, has_exclamation, digit_ratio.
  List<double> _handcraftedFeatures(String text) {
    final low = text.toLowerCase();
    final digitCount = _digitsRegExp.allMatches(text).length;
    return <double>[
      _urlRegExp.hasMatch(text) ? 1.0 : 0.0,
      _shortenerRegExp.hasMatch(text) ? 1.0 : 0.0,
      _phoneRegExp.hasMatch(text) ? 1.0 : 0.0,
      _longDigitsRegExp.hasMatch(text) ? 1.0 : 0.0,
      _hasAny(low, _msgTriggerGroups['otp'] ?? const <String>[]) ? 1.0 : 0.0,
      _hasAny(low, _msgTriggerGroups['transfer'] ?? const <String>[])
          ? 1.0
          : 0.0,
      _hasAny(low, _msgTriggerGroups['hadiah'] ?? const <String>[])
          ? 1.0
          : 0.0,
      _hasAny(low, _msgTriggerGroups['verifikasi'] ?? const <String>[])
          ? 1.0
          : 0.0,
      _hasAny(low, _msgTriggerGroups['mendesak'] ?? const <String>[])
          ? 1.0
          : 0.0,
      _hasAny(low, _msgTriggerGroups['login'] ?? const <String>[])
          ? 1.0
          : 0.0,
      text.contains('!') ? 1.0 : 0.0,
      _round4(digitCount / math.max(text.length, 1)),
    ];
  }

  /// true jika salah satu kata cocok dengan batas kata (word boundary),
  /// supaya kata pendek seperti 'pin' tidak tertangkap dari 'pinjaman'.
  static bool _hasAny(String lowText, List<String> words) {
    for (final word in words) {
      final pattern =
          RegExp(r'\b' + RegExp.escape(word) + r'\b', caseSensitive: false);
      if (pattern.hasMatch(lowText)) return true;
    }
    return false;
  }

  /// Kata pemicu dari `trigger_groups` (JSON) dengan word-boundary —
  /// salinan persis `find_trigger_words()`.
  List<String> _findTriggerWords(String text) {
    final low = text.toLowerCase();
    final found = <String>[];
    for (final entry in _msgTriggerGroups.entries) {
      for (final word in entry.value) {
        final pattern =
            RegExp(r'\b' + RegExp.escape(word) + r'\b', caseSensitive: false);
        if (pattern.hasMatch(low) && !found.contains(word)) {
          found.add(word);
        }
      }
    }
    return found;
  }

  /// Alasan singkat — salinan persis `explain()` di
  /// `backend/message_model.py` (tanpa baris peringatan fallback,
  /// karena hasil lokal ini MEMANG dari model ML).
  List<String> _messageReasons(
    String labelKey,
    List<double> handcrafted,
    List<String> triggerWords,
  ) {
    // Urutan handcrafted: 0 has_url, 1 has_shortener, 2 has_phone,
    // 3 has_long_digits, 4 has_otp, 5 has_transfer, 6 has_hadiah,
    // 7 has_verifikasi, 8 has_urgency, 9 has_login.
    final reasons = <String>[];
    if (handcrafted[0] != 0) {
      reasons.add('Pesan mengandung tautan (link).');
    }
    if (handcrafted[1] != 0) {
      reasons.add(
        'Tautan memakai pemendek link (mis. bit.ly) yang menyembunyikan alamat asli.',
      );
    }
    if (handcrafted[2] != 0) {
      reasons.add('Pesan mencantumkan nomor HP untuk dihubungi.');
    }
    if (handcrafted[3] != 0) {
      reasons.add(
        'Pesan mencantumkan deretan angka panjang (kemungkinan nomor rekening).',
      );
    }
    if (handcrafted[4] != 0) {
      reasons.add(
        'Pesan menyebut OTP / kode verifikasi — bank tidak pernah meminta kode ini.',
      );
    }
    if (handcrafted[7] != 0) {
      reasons.add('Pesan meminta verifikasi / aktivasi akun.');
    }
    if (handcrafted[5] != 0) {
      reasons.add('Pesan meminta transfer atau pembayaran biaya.');
    }
    if (handcrafted[6] != 0) {
      reasons.add(
        'Pesan menjanjikan hadiah / kemenangan / sesuatu yang gratis.',
      );
    }
    if (handcrafted[8] != 0) {
      reasons.add(
        'Pesan memakai nada mendesak (segera, hari ini saja, akan diblokir).',
      );
    }
    if (handcrafted[9] != 0) {
      reasons.add('Pesan mengarahkan untuk login / mengklik tautan.');
    }
    for (final word in triggerWords.take(3)) {
      reasons.add('Kata pemicu terdeteksi: “$word”.');
    }
    switch (labelKey) {
      case 'aman':
        if (reasons.isEmpty) {
          reasons.add(
            'Tidak ditemukan pola penipuan yang jelas pada pesan ini.',
          );
        }
        reasons.insert(
          0,
          'Pesan terlihat seperti percakapan normal sehari-hari.',
        );
      case 'spam':
        reasons.insert(
          0,
          'Pesan terdeteksi sebagai promo/iklan (spam), bukan percakapan biasa.',
        );
      case 'scam':
        reasons.insert(
          0,
          'Pesan terdeteksi sebagai penipuan (scam) berdasarkan pola bahasanya.',
        );
      default:
        reasons.insert(
          0,
          'Pesan terdeteksi sebagai phishing: mengarah ke tautan / permintaan data sensitif.',
        );
    }
    return reasons;
  }
}

/// Satu pohon RandomForest dari JSON v3.
///
/// Format di JSON (lihat `export_rf_trees` di `scripts/train_v150.py`):
/// `feature[i]` = indeks fitur yang diuji node `i` (-2 = daun),
/// `threshold[i]` = ambang, `left[i]`/`right[i]` = indeks node anak,
/// `value[i]` = [jumlah legit, jumlah phishing] di node itu
/// (bobot class_weight, dibulatkan 4 desimal).
class _RfTree {
  final List<int> feature;
  final List<double> threshold;
  final List<int> left;
  final List<int> right;
  final List<List<double>> value;

  const _RfTree({
    required this.feature,
    required this.threshold,
    required this.left,
    required this.right,
    required this.value,
  });
}
