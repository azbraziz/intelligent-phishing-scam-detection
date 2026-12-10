/// Konfigurasi koneksi ke backend FastAPI (mode online).
///
/// PRIORITAS v1.5.0 — cloud dulu, offline selalu jalan:
///
/// 1. **Cloud (utama untuk mode online):** jalankan aplikasi dengan
///    `--dart-define=API_BASE_URL=https://<nama-app>.onrender.com`
///    (lihat `docs/cloud-deploy.md`). URL cloud HARUS di-set lewat
///    dart-define saat build/run — jangan hardcode URL cloud di sini,
///    karena URL Render baru ada setelah deploy selesai.
/// 2. **Laptop (dev saja):** untuk pengembangan, bisa di-set ke IP LAN
///    laptop, contoh `--dart-define=API_BASE_URL=http://192.168.1.10:8000`
///    (backend `uvicorn ... --host 0.0.0.0`, port 8000). BUKAN syarat
///    aplikasi jalan — hanya opsi dev.
/// 3. **Tidak di-set (default):** `baseUrl` kosong. Aplikasi TIDAK
///    mencoba server sama sekali dan langsung memakai model lokal di HP
///    (offline). Layar utama + Tentang menampilkan dengan jelas bahwa
///    mode online butuh URL cloud, dan hasil tetap dari model ML lokal.
///
/// Emulator Android: dulu default-nya `http://10.0.2.2:8000` (host
/// komputer dari emulator). Sejak v1.5.0 default itu DIHAPUS — emulator
/// tanpa dart-define juga jalan offline, dan untuk dev emulator bisa
/// memakai `--dart-define=API_BASE_URL=http://10.0.2.2:8000`.
class AppConfig {
  /// Base URL backend FastAPI. HANYA diisi lewat --dart-define.
  /// Kosong = tidak ada server yang dikonfigurasi (mode offline penuh).
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: '',
  );

  /// true bila URL server (cloud / laptop dev) sudah dikonfigurasi.
  static bool get hasServerUrl => baseUrl.isNotEmpty;

  /// Teks status server untuk layar utama + Tentang: jelas menyatakan
  /// mode online butuh URL cloud bila belum di-set.
  static String get serverStatusText => hasServerUrl
      ? 'Server online: $baseUrl'
      : 'Mode online belum diatur — set API_BASE_URL (URL cloud, lihat '
          'docs/cloud-deploy.md) saat build/run supaya hasil bisa dari '
          'server. Aplikasi tetap jalan offline dengan model lokal di HP.';

  /// Batas waktu tunggu request prediksi. Ekstraktor v2 butuh fetch +
  /// WHOIS/RDAP + DNS/DoH (anggaran 8 detik di server), jadi 30 detik
  /// memberi ruang untuk jaringan lambat.
  static const Duration requestTimeout = Duration(seconds: 30);

  /// Jumlah maksimum entri riwayat yang disimpan di perangkat.
  static const int maxHistoryEntries = 50;
}
