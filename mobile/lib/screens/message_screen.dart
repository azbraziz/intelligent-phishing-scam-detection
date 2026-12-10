import 'dart:async';

import 'package:flutter/material.dart';
import 'package:receive_sharing_intent/receive_sharing_intent.dart';

import '../config.dart';
import '../services/api_service.dart'
    show ApiException; // Hanya untuk tipe error dari PredictionService.
import '../services/history_service.dart';
import '../services/prediction_service.dart';
import '../theme/app_theme.dart';
import 'message_result_screen.dart';

/// Layar Message Detection (Fase 2): memeriksa pesan mencurigakan
/// berbahasa Indonesia (SMS, WhatsApp, Telegram, email) dengan NLP.
///
/// Pengguna bisa menempel pesan, memilih contoh, atau membagikan pesan
/// langsung dari aplikasi lain (Android Share Intent) ke aplikasi ini.
///
/// CATATAN VERIFIKASI: kode Share Intent di layar ini BELUM terverifikasi
/// di HP — tidak ada Flutter SDK di VM ini, jadi `flutter pub get` dan
/// `flutter run` belum pernah dijalankan. Langkah verifikasi di laptop:
/// `flutter create .` di folder mobile/ (untuk folder android/),
/// tambahkan intent-filter ACTION_SEND di AndroidManifest.xml (lihat
/// mobile/README.md), lalu bagikan sebuah pesan dari WhatsApp ke aplikasi.
class MessageScreen extends StatefulWidget {
  const MessageScreen({super.key});

  @override
  State<MessageScreen> createState() => _MessageScreenState();
}

class _MessageScreenState extends State<MessageScreen> {
  final TextEditingController _messageController = TextEditingController();
  final PredictionService _predictionService = PredictionService();
  final HistoryService _historyService = HistoryService();
  StreamSubscription<List<SharedMediaFile>>? _intentMediaSubscription;
  bool _isLoading = false;
  // Tanpa URL server yang dikonfigurasi, kartu Mode Offline tampil
  // sejak layar dibuka (bukan baru setelah pengecekan pertama).
  bool _serverReachable = AppConfig.hasServerUrl;

  @override
  void initState() {
    super.initState();
    _initShareIntent();
  }

  /// Dua jalur penerimaan:
  /// (1) getInitialMedia untuk aplikasi yang dibuka melalui Share Intent.
  /// (2) getMediaStream untuk aplikasi yang sudah berjalan.
  /// Teks atau URL hanya diisi ke kolom input.
  /// Pemeriksaan tetap menunggu tombol Periksa ditekan pengguna.
  Future<void> _initShareIntent() async {
    // Mendengarkan teks atau URL saat aplikasi sudah berjalan.
    _intentMediaSubscription =
        ReceiveSharingIntent.instance.getMediaStream().listen(
      _handleSharedMedia,
      onError: (_) {},
    );

    // Mengambil teks atau URL ketika aplikasi dibuka melalui Share Intent.
    try {
      final initialMedia =
          await ReceiveSharingIntent.instance.getInitialMedia();

      if (mounted) {
        _handleSharedMedia(initialMedia);
      }

      await ReceiveSharingIntent.instance.reset();
    } catch (_) {
      // Fitur tempel manual tetap tersedia jika Share Intent gagal.
    }
  }

  void _handleSharedMedia(List<SharedMediaFile> mediaFiles) {
    for (final media in mediaFiles) {
      if ((media.type == SharedMediaType.text ||
              media.type == SharedMediaType.url) &&
          media.path.isNotEmpty) {
        _fillSharedText(media.path);
        break;
      }
    }
  }

  void _fillSharedText(String text) {
    if (text.isEmpty) return;
    _messageController.text = text;
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Pesan dari aplikasi lain diterima. Tekan Periksa Pesan untuk memeriksa.'),
      ),
    );
  }

  @override
  void dispose() {
    _intentMediaSubscription?.cancel();
    _messageController.dispose();
    _predictionService.dispose();
    super.dispose();
  }

  /// Prediksi lewat [PredictionService]: server dulu (timeout 5 detik),
  /// otomatis fallback ke model NLP lokal di HP bila server tidak
  /// terjangkau — hasil tetap ditampilkan, tanpa dialog pemblokir.
  /// SnackBar hanya muncul bila server DAN model lokal sama-sama gagal.
  Future<void> _checkMessage() async {
    final text = _messageController.text.trim();
    if (text.isEmpty) {
      _showSnackBar('Tempel atau ketik pesan terlebih dahulu.');
      return;
    }
    setState(() => _isLoading = true);
    try {
      final result = await _predictionService.predictMessage(text);
      if (!mounted) return;
      await _historyService.addMessageResult(result);
      setState(
        () => _serverReachable = result.source.contains('Online'),
      );
      Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => MessageResultScreen(result: result),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _serverReachable = false);
      _showSnackBar(e.message);
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  void _showSnackBar(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  void _fillExample(String text) {
    _messageController.text = text;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Message Detection'),
        centerTitle: true,
      ),
      body: SingleChildScrollView(
        // Padding bawah 110 supaya konten tidak tertutup bottom nav kaca
        // mengambang (extendBody: true di MainNavigation).
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 110),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Center(
              child: GlassIconBadge(icon: Icons.message_outlined),
            ),
            const SizedBox(height: 12),
            Text(
              'Periksa pesan sebelum kamu percaya',
              textAlign: TextAlign.center,
              style: theme.textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            Text(
              'Tempel pesan mencurigakan dari SMS, WhatsApp, Telegram, atau '
              'email. Model NLP Bahasa Indonesia (TF-IDF + Logistic '
              'Regression, 286 pesan kurasi) akan menilai apakah pesan itu '
              'Aman, Spam, Scam, atau Phishing, lengkap dengan kata pemicu '
              'dan alasannya.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Atau bagikan langsung pesan dari WhatsApp / Telegram ke '
              'aplikasi ini lewat menu Bagikan.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 24),
            TextField(
              controller: _messageController,
              keyboardType: TextInputType.multiline,
              textInputAction: TextInputAction.newline,
              maxLines: 6,
              minLines: 4,
              decoration: const InputDecoration(
                labelText: 'Isi pesan',
                hintText: 'Tempel pesan yang mencurigakan di sini...',
                prefixIcon: Icon(Icons.message),
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: _isLoading ? null : _checkMessage,
              icon: _isLoading
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.search),
              label: Text(_isLoading ? 'Memeriksa...' : 'Periksa Pesan'),
            ),
            const SizedBox(height: 12),
            if (!_serverReachable)
              GlassCard(
                tint: AppColors.danger.withOpacity(0.08),
                borderColor: AppColors.danger.withOpacity(0.4),
                child: Row(
                  children: [
                    Icon(
                      Icons.cloud_off_outlined,
                      color: theme.colorScheme.onErrorContainer,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Mode Offline — model lokal di HP. '
                        '${AppConfig.serverStatusText} Hasil tetap dari '
                        'model Machine Learning lokal.',
                        style: TextStyle(
                          color: theme.colorScheme.onErrorContainer,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            const SizedBox(height: 24),
            Text(
              'Coba contoh pesan:',
              style: theme.textTheme.titleSmall,
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _ExampleChip(
                  label: 'Pesan biasa',
                  onTap: () => _fillExample(
                    'Selamat pagi, jangan lupa rapat hari Senin jam 9 di ruang 301 ya',
                  ),
                ),
                _ExampleChip(
                  label: 'Hadiah undian',
                  onTap: () => _fillExample(
                    'SELAMAT! Anda memenangkan hadiah Rp25.000.000 dari undian '
                    'berhadiah, segera klaim dengan transfer biaya admin Rp250.000',
                  ),
                ),
                _ExampleChip(
                  label: 'Akun diblokir + OTP',
                  onTap: () => _fillExample(
                    'Akun BCA Anda akan diblokir, segera verifikasi data Anda di '
                    'https://bca-verifikasi-aman.xyz dan masukkan kode OTP Anda',
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            const _InfoCard(
              icon: Icons.info_outline,
              title: 'Bagaimana cara kerjanya?',
              body: 'Pesan dianalisis dari kata dan polanya (TF-IDF 1-2 kata '
                  'plus 12 ciri buatan: ada tautan, pemendek link, nomor HP, '
                  'nomor rekening, kata OTP, transfer, hadiah, dan nada '
                  'mendesak) oleh model yang dilatih pada 286 pesan Bahasa '
                  'Indonesia hasil kurasi pola scam lokal. Akurasi pada data '
                  'uji kurasi: 96,55% (bukan akurasi di SMS asli — lihat '
                  'dokumentasi Fase 2).',
            ),
          ],
        ),
      ),
    );
  }
}

class _ExampleChip extends StatelessWidget {
  final String label;
  final VoidCallback onTap;

  const _ExampleChip({required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return ActionChip(
      label: Text(label),
      onPressed: onTap,
    );
  }
}

class _InfoCard extends StatelessWidget {
  final IconData icon;
  final String title;
  final String body;

  const _InfoCard({
    required this.icon,
    required this.title,
    required this.body,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return GlassCard(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: theme.colorScheme.primary),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: theme.textTheme.titleSmall),
                const SizedBox(height: 4),
                Text(body, style: theme.textTheme.bodyMedium),
              ],
            ),
          ),
        ],
      ),
    );
  }
}