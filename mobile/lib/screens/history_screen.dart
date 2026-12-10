import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/check_result.dart';
import '../models/message_result.dart';
import '../services/history_service.dart';
import '../theme/app_theme.dart';
import 'message_result_screen.dart';
import 'result_screen.dart';

/// Layar riwayat: daftar pengecekan URL (Fase 1) dan pesan (Fase 2)
/// yang tersimpan di perangkat. Ketuk entri untuk melihat lagi hasil
/// lengkapnya.
class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen>
    with SingleTickerProviderStateMixin {
  final HistoryService _historyService = HistoryService();
  late final TabController _tabController;
  List<CheckResult> _urlHistory = <CheckResult>[];
  List<MessageResult> _messageHistory = <MessageResult>[];
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 2, vsync: this);
    _loadHistory();
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  Future<void> _loadHistory() async {
    final urlHistory = await _historyService.getHistory();
    final messageHistory = await _historyService.getMessageHistory();
    if (!mounted) return;
    setState(() {
      _urlHistory = urlHistory;
      _messageHistory = messageHistory;
      _isLoading = false;
    });
  }

  Future<void> _clearCurrentTab() async {
    final isUrlTab = _tabController.index == 0;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Hapus semua riwayat?'),
        content: Text(
          isUrlTab
              ? 'Semua riwayat pengecekan URL di perangkat ini akan dihapus. '
                  'Tindakan ini tidak dapat dibatalkan.'
              : 'Semua riwayat pengecekan pesan di perangkat ini akan dihapus. '
                  'Tindakan ini tidak dapat dibatalkan.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Batal'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Hapus'),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      if (isUrlTab) {
        await _historyService.clearHistory();
      } else {
        await _historyService.clearMessageHistory();
      }
      await _loadHistory();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Riwayat berhasil dihapus.')),
        );
      }
    }
  }

  String _formatTime(DateTime time) =>
      DateFormat('dd MMM yyyy, HH:mm', 'id_ID').format(time);

  @override
  Widget build(BuildContext context) {
    final hasEntries =
        _tabController.index == 0 ? _urlHistory.isNotEmpty : _messageHistory.isNotEmpty;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Riwayat Pengecekan'),
        centerTitle: true,
        actions: [
          if (!_isLoading && hasEntries)
            IconButton(
              icon: const Icon(Icons.delete_outline),
              tooltip: 'Hapus semua riwayat',
              onPressed: _clearCurrentTab,
            ),
        ],
        bottom: TabBar(
          controller: _tabController,
          onTap: (_) => setState(() {}),
          tabs: const [
            Tab(icon: Icon(Icons.link_outlined), text: 'URL'),
            Tab(icon: Icon(Icons.message_outlined), text: 'Pesan'),
          ],
        ),
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : TabBarView(
              controller: _tabController,
              children: [
                _UrlHistoryList(
                  history: _urlHistory,
                  formatTime: _formatTime,
                  onRefresh: _loadHistory,
                ),
                _MessageHistoryList(
                  history: _messageHistory,
                  formatTime: _formatTime,
                  onRefresh: _loadHistory,
                ),
              ],
            ),
    );
  }
}

class _UrlHistoryList extends StatelessWidget {
  final List<CheckResult> history;
  final String Function(DateTime) formatTime;
  final Future<void> Function() onRefresh;

  const _UrlHistoryList({
    required this.history,
    required this.formatTime,
    required this.onRefresh,
  });

  @override
  Widget build(BuildContext context) {
    if (history.isEmpty) {
      return const _EmptyState(
        text: 'URL yang kamu periksa akan tersimpan di sini, '
            'hanya di perangkat ini.',
      );
    }
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView.separated(
        // Padding bawah 110 supaya konten tidak tertutup bottom nav kaca
        // mengambang (extendBody: true di MainNavigation).
        padding: const EdgeInsets.fromLTRB(12, 12, 12, 110),
        itemCount: history.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final item = history[index];
          final level = item.riskLevel;
          return GlassCard(
            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
            onTap: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => ResultScreen(result: item),
                ),
              );
            },
            child: ListTile(
              leading: CircleAvatar(
                backgroundColor: level.color.withAlpha(32),
                child: Icon(level.icon, color: level.color),
              ),
              title: Text(
                item.url,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
              subtitle: Text(
                '${level.label} • '
                '${(item.probability * 100).toStringAsFixed(0)}% phishing'
                '${item.isDemo ? ' • Demo' : ''}\n'
                '${formatTime(item.checkedAt)}',
              ),
              isThreeLine: true,
              trailing: const Icon(Icons.chevron_right),
            ),
          );
        },
      ),
    );
  }
}

class _MessageHistoryList extends StatelessWidget {
  final List<MessageResult> history;
  final String Function(DateTime) formatTime;
  final Future<void> Function() onRefresh;

  const _MessageHistoryList({
    required this.history,
    required this.formatTime,
    required this.onRefresh,
  });

  @override
  Widget build(BuildContext context) {
    if (history.isEmpty) {
      return const _EmptyState(
        text: 'Pesan yang kamu periksa akan tersimpan di sini, '
            'hanya di perangkat ini.',
      );
    }
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView.separated(
        // Padding bawah 110 supaya konten tidak tertutup bottom nav kaca
        // mengambang (extendBody: true di MainNavigation).
        padding: const EdgeInsets.fromLTRB(12, 12, 12, 110),
        itemCount: history.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, index) {
          final item = history[index];
          final level = item.riskLevel;
          return GlassCard(
            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
            onTap: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => MessageResultScreen(result: item),
                ),
              );
            },
            child: ListTile(
              leading: CircleAvatar(
                backgroundColor: level.color.withAlpha(32),
                child: Icon(level.icon, color: level.color),
              ),
              title: Text(
                item.text,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
              subtitle: Text(
                '${item.label} • '
                '${(item.probability * 100).toStringAsFixed(0)}% mencurigakan'
                '${item.isFallback ? ' • Fallback' : ''}\n'
                '${formatTime(item.checkedAt)}',
              ),
              isThreeLine: true,
              trailing: const Icon(Icons.chevron_right),
            ),
          );
        },
      ),
    );
  }
}

class _EmptyState extends StatelessWidget {
  final String text;

  const _EmptyState({required this.text});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.history,
              size: 64,
              color: theme.colorScheme.onSurfaceVariant,
            ),
            const SizedBox(height: 16),
            Text(
              'Belum ada riwayat',
              style: theme.textTheme.titleMedium,
            ),
            const SizedBox(height: 8),
            Text(
              text,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
