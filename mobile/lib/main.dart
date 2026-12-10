import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'screens/about_screen.dart';
import 'screens/education_screen.dart';
import 'screens/history_screen.dart';
import 'screens/home_screen.dart';
import 'screens/message_screen.dart';
import 'theme/app_theme.dart';

void main() {
  runApp(const PhishingDetectorApp());
}

/// Intelligent Phishing & Scam Detection System — Material 3, Bahasa Indonesia.
/// Fase 1: URL Detection. Fase 2: Message Detection (NLP Bahasa Indonesia).
class PhishingDetectorApp extends StatelessWidget {
  const PhishingDetectorApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Intelligent Phishing & Scam Detection',
      debugShowCheckedModeBanner: false,
      // Locale Indonesia agar format tanggal/waktu memakai Bahasa Indonesia.
      locale: const Locale('id', 'ID'),
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: const [Locale('id', 'ID')],
      theme: AppTheme.lightTheme(),
      // Sengaja tanpa darkTheme: desain yang disetujui user (mockup glass,
      // 2026-12-08) adalah tema terang. Mode gelap sistem tidak mengubah
      // tampilan supaya hasil di HP sama seperti mockup.
      home: const MainNavigation(),
    );
  }
}

/// Navigasi utama dengan 5 tab: URL, Pesan (Fase 2), Riwayat, Edukasi, Tentang.
class MainNavigation extends StatefulWidget {
  const MainNavigation({super.key});

  @override
  State<MainNavigation> createState() => _MainNavigationState();
}

class _MainNavigationState extends State<MainNavigation> {
  int _currentIndex = 0;

  static const List<Widget> _screens = <Widget>[
    HomeScreen(),
    MessageScreen(),
    HistoryScreen(),
    EducationScreen(),
    AboutScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return GlassBackground(
      child: Scaffold(
        // Transparan supaya gradasi + blob GlassBackground terlihat.
        backgroundColor: Colors.transparent,
        extendBody: true,
        body: IndexedStack(
          index: _currentIndex,
          children: _screens,
        ),
        // Bottom nav kaca mengambang, seperti di mockup: pill putih
        // transparan dengan blur, ikon aktif teal.
        bottomNavigationBar: Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(28),
            child: BackdropFilter(
              filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
              child: Container(
                decoration: BoxDecoration(
                  color: Colors.white.withOpacity(0.6),
                  borderRadius: BorderRadius.circular(28),
                  border: Border.all(color: AppColors.glassBorder),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.06),
                      blurRadius: 24,
                      offset: const Offset(0, 8),
                    ),
                  ],
                ),
                child: NavigationBar(
                  selectedIndex: _currentIndex,
                  onDestinationSelected: (index) {
                    setState(() => _currentIndex = index);
                  },
                  destinations: const [
                    NavigationDestination(
                      icon: Icon(Icons.link_outlined),
                      selectedIcon: Icon(Icons.link),
                      label: 'URL',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.message_outlined),
                      selectedIcon: Icon(Icons.message),
                      label: 'Pesan',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.history_outlined),
                      selectedIcon: Icon(Icons.history),
                      label: 'Riwayat',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.school_outlined),
                      selectedIcon: Icon(Icons.school),
                      label: 'Edukasi',
                    ),
                    NavigationDestination(
                      icon: Icon(Icons.info_outlined),
                      selectedIcon: Icon(Icons.info),
                      label: 'Tentang',
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
