import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/message_result.dart';
import '../theme/app_theme.dart';

/// Layar hasil Message Detection: label Aman / Spam / Scam / Phishing,
/// skor probabilitas mencurigakan, kata pemicu yang di-highlight di
/// dalam teks pesan asli, dan daftar alasan.
class MessageResultScreen extends StatelessWidget {
  final MessageResult result;

  const MessageResultScreen({super.key, required this.result});

  String _formatPercent(double value) =>
      '${(value * 100).toStringAsFixed(1)}%';

  String _formatTime(DateTime time) =>
      DateFormat('dd MMM yyyy, HH:mm', 'id_ID').format(time);

  /// Membangun teks pesan dengan kata pemicu yang di-highlight.
  List<TextSpan> _highlightedSpans(
    BuildContext context,
    String text,
    List<String> triggers,
  ) {
    final theme = Theme.of(context);
    if (triggers.isEmpty) {
      return <TextSpan>[TextSpan(text: text)];
    }
    final pattern = RegExp(
      triggers.map(RegExp.escape).join('|'),
      caseSensitive: false,
    );
    final spans = <TextSpan>[];
    var last = 0;
    for (final match in pattern.allMatches(text)) {
      if (match.start > last) {
        spans.add(TextSpan(text: text.substring(last, match.start)));
      }
      spans.add(
        TextSpan(
          text: text.substring(match.start, match.end),
          style: TextStyle(
            backgroundColor: theme.colorScheme.errorContainer,
            color: theme.colorScheme.onErrorContainer,
            fontWeight: FontWeight.bold,
          ),
        ),
      );
      last = match.end;
    }
    if (last < text.length) {
      spans.add(TextSpan(text: text.substring(last)));
    }
    return spans;
  }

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
          title: const Text('Hasil Pemeriksaan Pesan'),
        ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (result.isFallback)
              GlassCard(
                tint: Colors.amber.withOpacity(0.15),
                borderColor: Colors.amber.withOpacity(0.5),
                child: const Row(
                  children: [
                    Icon(Icons.science_outlined),
                    SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Mode fallback (tanpa model ML) — hasil dari aturan '
                        'sederhana, BUKAN dari model Machine Learning.',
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
            // Kartu hasil utama: kaca berwarna sesuai risiko.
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
                    result.label,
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
                    Text('Pesan yang diperiksa', style: theme.textTheme.titleSmall),
                    const SizedBox(height: 8),
                    SelectableText.rich(
                      TextSpan(
                        style: theme.textTheme.bodyMedium,
                        children: _highlightedSpans(
                          context,
                          result.text,
                          result.triggerWords,
                        ),
                      ),
                    ),
                    if (result.triggerWords.isNotEmpty) ...[
                      const SizedBox(height: 8),
                      Text(
                        'Bagian yang di-highlight adalah kata pemicu yang terdeteksi.',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Probabilitas mencurigakan',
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
                        backgroundColor:
                            theme.colorScheme.surfaceContainerHighest,
                        valueColor: AlwaysStoppedAnimation<Color>(color),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Semakin tinggi nilainya, semakin besar kemungkinan pesan '
                      'tersebut penipuan.',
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
                            result.riskLevelText,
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
                      'Aman = Rendah • Spam = Sedang • Scam = Tinggi • '
                      'Phishing = Berbahaya.',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurfaceVariant,
                      ),
                    ),
                    if (result.probabilities.isNotEmpty) ...[
                      const SizedBox(height: 16),
                      Text('Probabilitas per kelas',
                          style: theme.textTheme.titleSmall),
                      const SizedBox(height: 8),
                      ...result.probabilities.entries.map(
                        (entry) => Padding(
                          padding: const EdgeInsets.only(bottom: 6),
                          child: Row(
                            children: [
                              SizedBox(
                                width: 72,
                                child: Text(
                                  entry.key,
                                  style: theme.textTheme.bodyMedium,
                                ),
                              ),
                              Expanded(
                                child: ClipRRect(
                                  borderRadius: BorderRadius.circular(6),
                                  child: LinearProgressIndicator(
                                    value: entry.value,
                                    minHeight: 8,
                                    backgroundColor: theme.colorScheme
                                        .surfaceContainerHighest,
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              SizedBox(
                                width: 48,
                                child: Text(
                                  _formatPercent(entry.value),
                                  textAlign: TextAlign.right,
                                  style: theme.textTheme.bodyMedium,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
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
            if (result.triggerWords.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text('Kata pemicu', style: theme.textTheme.titleMedium),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: result.triggerWords
                    .map((w) => Chip(label: Text(w)))
                    .toList(),
              ),
            ],
            const SizedBox(height: 24),
            FilledButton.icon(
              onPressed: () => Navigator.of(context).pop(),
              icon: const Icon(Icons.search),
              label: const Text('Periksa pesan lain'),
            ),
          ],
        ),
      ),
      ),
    );
  }
}
