import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../config.dart';
import '../theme/app_theme.dart';

/// Layar Tentang Model: membaca metrik dari `assets/metrics.json`.
/// File tersebut adalah salinan `results/metrics.json` dari folder proyek
/// (metrik asli RandomForest Fase 1). File metrik pesan Fase 2
/// (`results/message_metrics.json`) belum ditampilkan di layar ini.
class AboutScreen extends StatefulWidget {
  const AboutScreen({super.key});

  @override
  State<AboutScreen> createState() => _AboutScreenState();
}

class _AboutScreenState extends State<AboutScreen> {
  Map<String, dynamic>? _metricsData;
  bool _isLoading = true;
  String? _loadError;

  @override
  void initState() {
    super.initState();
    _loadMetrics();
  }

  Future<void> _loadMetrics() async {
    try {
      final raw = await rootBundle.loadString('assets/metrics.json');
      final decoded = jsonDecode(raw);
      if (!mounted) return;
      setState(() {
        _metricsData = decoded is Map<String, dynamic> ? decoded : null;
        _isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loadError = 'File metrik tidak dapat dibaca.';
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Tentang Model'),
        centerTitle: true,
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              // Padding bawah 110 supaya konten tidak tertutup bottom nav
              // kaca mengambang (extendBody: true di MainNavigation).
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 110),
              children: [
                GlassCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                        Row(
                          children: [
                            Icon(
                              Icons.psychology_outlined,
                              color: theme.colorScheme.primary,
                            ),
                            const SizedBox(width: 8),
                            Text(
                              'Model Deteksi URL',
                              style: theme.textTheme.titleMedium,
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        const Text(
                          'Model Machine Learning yang dilatih untuk membedakan '
                          'situs phishing dari situs legitimate berdasarkan '
                          '30 ciri URL dan halaman web.',
                        ),
                        const SizedBox(height: 12),
                        _InfoRow(label: 'Dataset', value: 'UCI Phishing Websites'),
                        _InfoRow(
                          label: 'Jumlah data',
                          value: _datasetRowsText(),
                        ),
                        _InfoRow(label: 'Jumlah fitur', value: '30 fitur'),
                        _InfoRow(
                          label: 'Model terbaik',
                          value: _bestModelText(),
                        ),
                      ],
                    ),
                ),
                const SizedBox(height: 12),
                GlassCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Model Offline v1.5.0 & Mode Online',
                        style: theme.textTheme.titleMedium,
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Model lokal di HP (v3): URL — RandomForest 30 pohon '
                        'dari dataset user 101.218 URL + trusted-domain '
                        '(4.975 domain, probabilitas maks 0,10) + rule boost '
                        'judol; Pesan — LinearSVC terkalibrasi, TF-IDF '
                        'Bahasa Indonesia + 12 fitur buatan. Model v2 tetap '
                        'tersimpan sebagai fallback bila v3 gagal dimuat.',
                      ),
                      const SizedBox(height: 8),
                      Text(AppConfig.serverStatusText),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                if (_loadError != null)
                  GlassCard(
                    tint: AppColors.danger.withOpacity(0.08),
                    borderColor: AppColors.danger.withOpacity(0.4),
                    child: Text(_loadError!),
                  )
                else if (_isMetricsReady())
                  _MetricsCard(metrics: _metricsData!['metrics'])
                else
                  GlassCard(
                    tint: Colors.amber.withOpacity(0.15),
                    borderColor: Colors.amber.withOpacity(0.5),
                    child: const Row(
                      children: [
                        Icon(Icons.hourglass_top),
                        SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            'Metrik akan diisi setelah training selesai. '
                            'Model terbaik dan skor akurasinya belum '
                            'tersedia saat ini.',
                            style: TextStyle(fontWeight: FontWeight.w600),
                          ),
                        ),
                      ],
                    ),
                  ),
                const SizedBox(height: 12),
                GlassCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Tentang aplikasi',
                        style: theme.textTheme.titleMedium,
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Aplikasi ini adalah bagian dari Intelligent '
                        'Phishing & Scam Detection System. Fase 1: URL '
                        'Detection (selesai). Fase 2: Message Detection '
                        'dengan NLP Bahasa Indonesia (selesai). v1.5.0: '
                        'model offline v3 dilatih dari dataset pengguna '
                        '(101.218 URL + 1.772 pesan) — lihat '
                        'docs/training-v150-user-datasets.md.',
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Versi 1.5.0 • Dibangun dengan Flutter (Material 3). '
                        'Riwayat pengecekan hanya tersimpan di perangkat ini.',
                      ),
                    ],
                  ),
                ),
              ],
            ),
    );
  }

  bool _isMetricsReady() {
    final data = _metricsData;
    if (data == null) return false;
    return data['status'] == 'ready' && data['metrics'] is Map;
  }

  String _bestModelText() {
    final model = _metricsData?['best_model'];
    if (model is String && model.isNotEmpty) return model;
    return 'Belum ditentukan (training berjalan)';
  }

  String _datasetRowsText() {
    final dataset = _metricsData?['dataset'];
    if (dataset is Map) {
      final rows = dataset['rows'];
      final phishing = dataset['phishing'];
      final legit = dataset['legitimate'];
      if (rows is num) {
        final detail = (phishing is num && legit is num)
            ? ' ($phishing phishing, $legit legitimate)'
            : '';
        return '$rows situs$detail';
      }
    }
    return '11.055 situs';
  }
}

class _MetricsCard extends StatelessWidget {
  final Map<String, dynamic> metrics;

  const _MetricsCard({required this.metrics});

  String _percent(dynamic value) {
    if (value is num) return '${(value * 100).toStringAsFixed(2)}%';
    return '-';
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return GlassCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Performa Model (data uji)',
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: 12),
          _MetricRow(label: 'Accuracy', value: _percent(metrics['accuracy'])),
          _MetricRow(label: 'Precision', value: _percent(metrics['precision'])),
          _MetricRow(label: 'Recall', value: _percent(metrics['recall'])),
          _MetricRow(label: 'F1-Score', value: _percent(metrics['f1'])),
          _MetricRow(label: 'ROC-AUC', value: _percent(metrics['roc_auc'])),
          const SizedBox(height: 8),
          Text(
            'Diukur pada data uji (20% dari dataset) setelah training selesai.',
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricRow extends StatelessWidget {
  final String label;
  final String value;

  const _MetricRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(label),
          Text(value, style: const TextStyle(fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final String label;
  final String value;

  const _InfoRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 130,
            child: Text(
              label,
              style: TextStyle(
                color: Theme.of(context).colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
          ),
        ],
      ),
    );
  }
}
