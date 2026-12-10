import 'package:flutter/material.dart';

import '../config.dart';
import '../models/check_result.dart';
import '../services/api_service.dart';
import '../services/history_service.dart';
import '../services/prediction_service.dart';
import '../theme/app_theme.dart';
import 'result_screen.dart';

/// Layar utama: memasukkan URL dan memeriksanya.
/// Prediksi lewat [PredictionService]: server dulu (timeout 5 detik),
/// otomatis fallback ke model Machine Learning lokal di HP bila server
/// tidak terjangkau — hasil tetap ditampilkan, tanpa dialog pemblokir.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final TextEditingController _urlController = TextEditingController();
  final PredictionService _predictionService = PredictionService();
  final HistoryService _historyService = HistoryService();
  bool _isLoading = false;
  // Tanpa URL server yang dikonfigurasi, kartu Mode Offline tampil
  // sejak layar dibuka (bukan baru setelah pengecekan pertama).
  bool _serverReachable = AppConfig.hasServerUrl;

  @override
  void dispose() {
    _urlController.dispose();
    _predictionService.dispose();
    super.dispose();
  }

  Future<void> _checkUrl() async {
    final normalized = ApiService.normalizeUrl(_urlController.text);
    if (normalized == null) {
      _showSnackBar('Masukkan URL terlebih dahulu.');
      return;
    }
    if (!ApiService.isValidUrl(normalized)) {
      _showSnackBar(
        'URL tidak valid. Contoh URL yang benar: https://www.google.com',
      );
      return;
    }

    setState(() => _isLoading = true);
    try {
      final result = await _predictionService.predictUrl(normalized);
      if (!mounted) return;
      await _historyService.addResult(result);
      setState(
        () => _serverReachable = result.source.contains('Online'),
      );
      _openResult(result);
    } on ApiException catch (e) {
      // Hanya terjadi bila server DAN model lokal sama-sama gagal.
      if (!mounted) return;
      setState(() => _serverReachable = false);
      _showSnackBar(e.message);
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  void _openResult(CheckResult result) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ResultScreen(result: result),
      ),
    );
  }

  void _showSnackBar(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  void _fillExample(String url) {
    _urlController.text = url;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('URL Detection'),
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
              child: GlassIconBadge(icon: Icons.shield_outlined),
            ),
            const SizedBox(height: 12),
            Text(
              'Periksa URL sebelum kamu klik',
              textAlign: TextAlign.center,
              style: theme.textTheme.titleLarge,
            ),
            const SizedBox(height: 8),
            Text(
              'Tempel alamat tautan yang mencurigakan. Model Machine Learning '
              '(RandomForest, 30 ciri URL) akan menilai apakah tautan itu '
              'phishing atau aman, lengkap dengan tingkat risiko dan alasannya.',
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 24),
            TextField(
              controller: _urlController,
              keyboardType: TextInputType.url,
              textInputAction: TextInputAction.done,
              onSubmitted: (_) => _checkUrl(),
              decoration: const InputDecoration(
                labelText: 'Alamat URL',
                hintText: 'https://contoh-situs.com/login',
                prefixIcon: Icon(Icons.link),
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: _isLoading ? null : _checkUrl,
              icon: _isLoading
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.search),
              label: Text(_isLoading ? 'Memeriksa...' : 'Periksa URL'),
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
              'Coba contoh URL:',
              style: theme.textTheme.titleSmall,
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _ExampleChip(
                  label: 'google.com',
                  onTap: () => _fillExample('https://www.google.com'),
                ),
                _ExampleChip(
                  label: 'Login bank palsu',
                  onTap: () => _fillExample(
                    'http://192.168.0.1/login-bank-aman-gratis.xyz',
                  ),
                ),
                _ExampleChip(
                  label: 'Hadiah gratis',
                  onTap: () => _fillExample(
                    'http://hadiah-gratis-2026.tk/claim?user=admin@bank',
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
            const _InfoCard(
              icon: Icons.info_outline,
              title: 'Bagaimana cara kerjanya?',
              body: 'URL dianalisis dari 30 ciri (panjang URL, penggunaan IP, '
                  'subdomain, HTTPS, umur domain, DNS, SSL, dan isi halaman) '
                  'oleh model Machine Learning yang dilatih pada dataset UCI '
                  'Phishing Websites (11.055 situs, akurasi 97,69%). Hasilnya: '
                  'label Aman / Waspada / Berbahaya dan tingkat risiko '
                  'Rendah / Sedang / Tinggi / Berbahaya.',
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
