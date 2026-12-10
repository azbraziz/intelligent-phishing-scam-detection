import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/check_result.dart';
import '../theme/app_theme.dart';

/// Layar hasil: menampilkan label Aman / Waspada / Berbahaya,
/// skor probabilitas phishing, alasan, dan penanda Mode Demo bila berlaku.
class ResultScreen extends StatelessWidget {
  final CheckResult result;

  const ResultScreen({super.key, required this.result});

  String _formatPercent(double value) =>
      '${(value * 100).toStringAsFixed(1)}%';

  String _formatTime(DateTime time) =>
      DateFormat('dd MMM yyyy, HH:mm', 'id_ID').format(time);

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final level = result.riskLevel;
    final color = level.color;

    // GlassBackground sendiri karena layar ini di-push sebagai route baru,
    // bukan tab — gradasi di baliknya bukan dari MainNavigation.
    return GlassBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        appBar: AppBar(
          title: const Text('Hasil Pemeriksaan'),
        ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (result.isDemo)
              GlassCard(
                tint: Colors.amber.withOpacity(0.15),
                borderColor: Colors.amber.withOpacity(0.5),
                child: const Row(
                  children: [
                    Icon(Icons.science_outlined),
                    SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Mode Demo (tanpa server) — hasil dari aturan '
                        'sederhana di perangkat, BUKAN dari model '
                        'Machine Learning.',
                        style: TextStyle(fontWeight: FontWeight.w600),
                      ),
                    ),
                  ],
                ),
              ),
            const SizedBox(height: 8),
            if (result.source.isNotEmpty)
              GlassCard(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 10,
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      result.source.contains('Online')
                          ? Icons.cloud_done
                          : Icons.phone_android,
                      size: 20,
                    ),
                    const SizedBox(width: 8),
                    Flexible(
                      child: Text(
                        result.source,
                        style: theme.textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            if (result.source.isNotEmpty) const SizedBox(height: 8),
            // Kartu hasil utama: kaca berwarna sesuai risiko, seperti
            // kartu merah "Berbahaya" di mockup.
            GlassCard(
              padding: const EdgeInsets.symmetric(
                vertical: 28,
                horizontal: 16,
              ),
              tint: color.withOpacity(0.10),
              borderColor: color.withOpacity(0.5),
              child: Column(
                children: [
                  GlassIconBadge(icon: level.icon, color: color),
                  const SizedBox(height: 12),
                  Text(
                    level.label,
                    style: theme.textTheme.displaySmall?.copyWith(
                      color: color,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    level.description,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodyMedium,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),
            GlassCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                    Text('URL yang diperiksa', style: theme.textTheme.titleSmall),
                    const SizedBox(height: 4),
                    SelectableText(
                      result.url,
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Probabilitas phishing',
                          style: theme.textTheme.titleSmall,
                        ),
                        Text(
                          _formatPercent(result.probability),
                          style: theme.textTheme.titleMedium?.copyWith(
                            color: color,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8),
                      child: LinearProgressIndicator(
                        value: result.probability,
                        minHeight: 12,
                        backgroundColor: theme.colorScheme.surfaceContainerHighest,
                        valueColor: AlwaysStoppedAnimation<Color>(color),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Semakin tinggi nilainya, semakin besar kemungkinan URL '
                      'tersebut phishing.',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Tingkat risiko',
                          style: theme.textTheme.titleSmall,
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 4,
                          ),
                          decoration: BoxDecoration(
                            color: color.withAlpha(24),
                            borderRadius: BorderRadius.circular(20),
                            border: Border.all(color: color),
                          ),
                          child: Text(
                            result.riskLevelText.isEmpty
                                ? level.label
                                : result.riskLevelText,
                            style: theme.textTheme.titleSmall?.copyWith(
                              color: color,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Rendah (<30%) • Sedang (30–50%) • Tinggi (50–70%) • '
                      'Berbahaya (≥70% probabilitas phishing).',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Text(
                      'Diperiksa: ${_formatTime(result.checkedAt)}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ),
            ),
            const SizedBox(height: 20),
            Text('Alasan penilaian', style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            ...result.reasons.map(
              (reason) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  child: ListTile(
                    leading: Icon(
                      Icons.fiber_manual_record,
                      size: 12,
                      color: color,
                    ),
                    title: Text(reason),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: () => Navigator.of(context).pop(),
              icon: const Icon(Icons.search),
              label: const Text('Periksa URL lain'),
            ),
          ],
        ),
      ),
      ),
    );
  }
}
