import '../models/check_result.dart';

/// Detektor demo berbasis heuristik URL — HANYA dipakai saat server tidak
/// terjangkau.
///
/// PENTING: Hasil dari detektor ini BUKAN hasil model Machine Learning.
/// Ini hanya pemeriksaan aturan sederhana (mis. URL memakai IP, tidak ada
/// HTTPS, ada karakter '@') untuk keperluan demo/edukasi. Akurasinya jauh
/// di bawah model ML dan tidak boleh dianggap sebagai vonis akhir.
/// UI selalu menampilkan label "Mode Demo (tanpa server)" untuk hasil ini.
class DemoDetector {
  /// Domain pemendek URL yang umum dipakai untuk menyembunyikan tujuan asli.
  static const List<String> _shorteners = <String>[
    'bit.ly',
    'tinyurl.com',
    'goo.gl',
    't.co',
    'ow.ly',
    'is.gd',
    'buff.ly',
    'adf.ly',
    'shorte.st',
    'cutt.ly',
    'rb.gy',
    's.id',
  ];

  /// TLD yang relatif sering disalahgunakan untuk phishing.
  static const List<String> _suspiciousTlds = <String>[
    '.tk',
    '.ml',
    '.ga',
    '.cf',
    '.gq',
    '.xyz',
    '.top',
    '.club',
    '.online',
    '.buzz',
  ];

  /// Nama merek populer yang sering ditiru di subdomain/domain palsu.
  static const List<String> _brands = <String>[
    'google',
    'facebook',
    'instagram',
    'whatsapp',
    'bank',
    'bca',
    'bri',
    'mandiri',
    'bni',
    'dana',
    'ovo',
    'gopay',
    'shopee',
    'tokopedia',
    'paypal',
    'apple',
    'microsoft',
    'netflix',
  ];

  /// Menilai URL dengan aturan heuristik dan mengembalikan [CheckResult]
  /// dengan [CheckResult.isDemo] = true.
  static CheckResult check(String url) {
    final uri = Uri.tryParse(url);
    final reasons = <String>[];
    double score = 0.0;

    void add(double points, String reason) {
      score += points;
      reasons.add(reason);
    }

    if (uri == null || uri.host.isEmpty) {
      return CheckResult(
        url: url,
        riskLevel: RiskLevel.waspada,
        probability: 0.5,
        reasons: const <String>[
          'URL tidak dapat dipahami. Periksa kembali penulisan alamatnya.',
        ],
        isDemo: true,
        checkedAt: DateTime.now(),
      );
    }

    final host = uri.host.toLowerCase();

    // 1. Tidak memakai HTTPS.
    if (uri.scheme != 'https') {
      add(0.15, 'Tidak menggunakan HTTPS (koneksi tidak terenkripsi).');
    }

    // 2. Host berupa alamat IP, bukan nama domain.
    if (RegExp(r'^\d{1,3}(\.\d{1,3}){3}$').hasMatch(host)) {
      add(0.30, 'Alamat memakai angka IP, bukan nama domain.');
    }

    // 3. Ada karakter '@' — bagian sebelum '@' diabaikan browser.
    if (url.contains('@')) {
      add(0.25, 'Mengandung karakter "@" yang bisa menyembunyikan alamat asli.');
    }

    // 4. Punycode (xn--) — sering dipakai untuk domain tiruan.
    if (host.contains('xn--')) {
      add(0.20, 'Domain memakai karakter khusus (punycode) yang bisa meniru domain asli.');
    }

    // 5. Terlalu banyak subdomain.
    final dotCount = '.'.allMatches(host).length;
    if (dotCount >= 3) {
      add(0.15, 'Memiliki terlalu banyak subdomain ($dotCount titik).');
    }

    // 6. Domain sangat panjang.
    if (host.length > 30) {
      add(0.10, 'Nama domain sangat panjang (${host.length} karakter).');
    }

    // 7. Banyak tanda hubung di domain.
    if ('-'.allMatches(host).length >= 3) {
      add(0.10, 'Domain mengandung banyak tanda hubung (-).');
    }

    // 8. TLD yang sering disalahgunakan.
    for (final tld in _suspiciousTlds) {
      if (host.endsWith(tld)) {
        add(0.10, 'Menggunakan akhiran domain "$tld" yang sering disalahgunakan.');
        break;
      }
    }

    // 9. Pemendek URL.
    for (final shortener in _shorteners) {
      if (host == shortener || host.endsWith('.$shortener')) {
        add(0.15, 'Memakai layanan pemendek URL — tujuan asli tersembunyi.');
        break;
      }
    }

    // 10. Nama merek di subdomain/domain yang bukan milik merek tersebut.
    for (final brand in _brands) {
      if (host.contains(brand) && !host.endsWith('.$brand.com') && host != '$brand.com') {
        // Pengecualian kasar: domain resmi biasanya berakhiran merek.com.
        final isLikelyOfficial = host == '$brand.com' ||
            host.endsWith('.$brand.com') ||
            host.endsWith('.$brand.co.id') ||
            host.endsWith('.$brand.id');
        if (!isLikelyOfficial) {
          add(0.20, 'Mengandung nama "$brand" tetapi bukan domain resmi merek tersebut.');
          break;
        }
      }
    }

    // 11. Ada nomor port yang tidak umum.
    if (uri.hasPort && uri.port != 80 && uri.port != 443) {
      add(0.10, 'Menggunakan nomor port yang tidak umum (${uri.port}).');
    }

    // 12. URL keseluruhan sangat panjang.
    if (url.length > 100) {
      add(0.05, 'Alamat URL sangat panjang (${url.length} karakter).');
    }

    final double clamped = score.clamp(0.0, 0.95).toDouble();
    final level = RiskLevel.fromProbability(clamped);
    if (reasons.isEmpty) {
      reasons.add(
        'Tidak ditemukan ciri mencurigakan yang jelas dari alamat URL. '
        'Ingat: pemeriksaan ini hanya berbasis aturan sederhana.',
      );
    }

    return CheckResult(
      url: url,
      riskLevel: level,
      probability: clamped,
      reasons: reasons,
      isDemo: true,
      checkedAt: DateTime.now(),
    );
  }
}
