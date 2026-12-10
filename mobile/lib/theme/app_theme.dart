import 'dart:ui';

import 'package:flutter/material.dart';

/// Tema glassmorphism ala iPhone modern minimalis.
///
/// Disetujui user 2026-12-08 dari mockup final (3 layar: URL Detection,
/// Message Detection, Hasil Pemeriksaan). Prinsip yang disetujui:
/// fungsional saja — tanpa sapaan/nama, tanpa dashboard statistik,
/// tanpa maskot/robot. Warna hanya teal sebagai aksen, dan hijau /
/// oranye / merah hanya untuk menunjukkan tingkat risiko.
///
/// Token warna diambil dari mockup:
/// - Latar: gradasi putih ke mint-biru muda (#E8F6F3 → #F8FAFC)
///   dengan blob teal/biru lembut.
/// - Aksen utama teal #0F766E, tombol pill radius 28.
/// - Kartu kaca: putih 55%, blur 18, border putih 70%, radius 24,
///   bayangan lembut.
/// - Risiko: Aman #16A34A, Waspada #EA580C, Berbahaya #DC2626.
///
/// CATATAN VERIFIKASI: tidak ada Flutter SDK di VM ini, jadi
/// `flutter analyze` / `flutter run` belum pernah dijalankan untuk tema
/// ini. Langkah verifikasi di laptop: `flutter analyze` di folder
/// mobile/, lalu `flutter run` dan bandingkan dengan mockup
/// `workspace/imagine_media/media-generation-the-first-image-is-the-glass-s-0-95cf24b8-e698-4f67-b387-f5bcc697d55a.webp`.
class AppColors {
  static const Color teal = Color(0xFF0F766E);
  static const Color tealLight = Color(0xFF14B8A6);
  static const Color tealDark = Color(0xFF0B5E57);
  static const Color sky = Color(0xFF7DD3FC);
  static const Color backgroundTop = Color(0xFFE8F6F3);
  static const Color backgroundBottom = Color(0xFFF8FAFC);
  static const Color ink = Color(0xFF0F172A);
  static const Color subtext = Color(0xFF64748B);
  static const Color safe = Color(0xFF16A34A);
  static const Color warning = Color(0xFFEA580C);
  static const Color danger = Color(0xFFDC2626);

  /// Isi kartu kaca: putih 55%.
  static const Color glassFill = Color(0x8CFFFFFF);

  /// Garis tepi kartu kaca: putih 70%.
  static const Color glassBorder = Color(0xB3FFFFFF);
}

class AppTheme {
  static ThemeData lightTheme() {
    const seed = AppColors.teal;
    final colorScheme = ColorScheme.fromSeed(
      seedColor: seed,
      brightness: Brightness.light,
    );

    return ThemeData(
      colorScheme: colorScheme,
      useMaterial3: true,
      // Latar transparan supaya gradasi + blob GlassBackground terlihat
      // di semua layar. Jangan isi warna solid di sini.
      scaffoldBackgroundColor: Colors.transparent,
      textTheme: const TextTheme(
        // Judul hero tiap layar, seperti "Periksa URL sebelum kamu klik".
        titleLarge: TextStyle(
          fontSize: 28,
          fontWeight: FontWeight.bold,
          color: AppColors.ink,
          height: 1.2,
        ),
        titleMedium: TextStyle(
          fontWeight: FontWeight.w600,
          color: AppColors.ink,
        ),
        titleSmall: TextStyle(
          fontWeight: FontWeight.w600,
          color: AppColors.ink,
        ),
        bodyMedium: TextStyle(color: AppColors.ink),
        bodySmall: TextStyle(color: AppColors.subtext),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: true,
        titleTextStyle: TextStyle(
          fontSize: 20,
          fontWeight: FontWeight.bold,
          color: AppColors.ink,
        ),
        iconTheme: IconThemeData(color: AppColors.ink),
      ),
      // Tombol utama pill teal, seperti "Periksa URL" di mockup.
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: AppColors.teal,
          foregroundColor: Colors.white,
          minimumSize: const Size.fromHeight(56),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(28),
          ),
          textStyle: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
      // Kolom input kaca: isi putih 60%, sudut 20, border putih.
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white.withOpacity(0.6),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 20,
          vertical: 16,
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(20),
          borderSide: const BorderSide(color: AppColors.glassBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(20),
          borderSide: const BorderSide(color: AppColors.glassBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(20),
          borderSide: const BorderSide(color: AppColors.teal, width: 1.5),
        ),
        labelStyle: const TextStyle(color: AppColors.subtext),
        hintStyle: const TextStyle(color: AppColors.subtext),
        prefixIconColor: AppColors.teal,
      ),
      chipTheme: ChipThemeData(
        backgroundColor: Colors.white.withOpacity(0.6),
        side: const BorderSide(color: AppColors.glassBorder),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
        ),
        labelStyle: const TextStyle(
          fontSize: 13,
          color: AppColors.ink,
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: Colors.transparent,
        elevation: 0,
        indicatorColor: AppColors.teal.withOpacity(0.12),
        iconTheme: WidgetStateProperty.resolveWith<IconThemeData>(
          (states) => IconThemeData(
            color: states.contains(WidgetState.selected)
                ? AppColors.teal
                : AppColors.subtext,
          ),
        ),
        labelTextStyle: WidgetStateProperty.resolveWith<TextStyle>(
          (states) => TextStyle(
            fontSize: 12,
            fontWeight: states.contains(WidgetState.selected)
                ? FontWeight.w600
                : FontWeight.normal,
            color: states.contains(WidgetState.selected)
                ? AppColors.teal
                : AppColors.subtext,
          ),
        ),
      ),
      // CardTheme (bukan CardThemeData) supaya kompatibel dengan Flutter
      // 3.22, versi minimum di pubspec.
      cardTheme: CardThemeData(
        color: Colors.white.withOpacity(0.6),
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: const BorderSide(color: AppColors.glassBorder),
        ),
      ),
      // TabBarTheme (bukan TabBarThemeData) — alasan yang sama.
      tabBarTheme: const TabBarThemeData(
        labelColor: AppColors.teal,
        unselectedLabelColor: AppColors.subtext,
        indicatorColor: AppColors.teal,
      ),
      progressIndicatorTheme: const ProgressIndicatorThemeData(
        color: AppColors.teal,
      ),
      dividerColor: AppColors.glassBorder,
    );
  }
}

/// Latar gradasi mint-biru muda dengan blob teal/biru lembut,
/// seperti latar mockup. Dipasang sekali di balik Scaffold utama
/// (MainNavigation) dan di balik layar hasil yang di-push.
class GlassBackground extends StatelessWidget {
  final Widget child;

  const GlassBackground({super.key, required this.child});

  Widget _blob(double size, Color color, double opacity) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: color.withOpacity(opacity),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            AppColors.backgroundTop,
            AppColors.backgroundBottom,
          ],
        ),
      ),
      child: Stack(
        children: [
          Positioned(
            top: -80,
            left: -60,
            child: _blob(280, AppColors.tealLight, 0.25),
          ),
          Positioned(
            top: 140,
            right: -100,
            child: _blob(320, AppColors.sky, 0.22),
          ),
          Positioned(
            bottom: -60,
            left: 60,
            child: _blob(260, AppColors.tealLight, 0.18),
          ),
          child,
        ],
      ),
    );
  }
}

/// Kartu kaca: putih transparan + blur latar + border putih tipis +
/// sudut 24 + bayangan lembut. Pengganti Card di semua layar.
class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;

  /// Warna isi tambahan, mis. merah muda transparan untuk kartu bahaya.
  /// Kalau null, dipakai putih 55%.
  final Color? tint;

  /// Warna garis tepi. Kalau null, dipakai putih 70%.
  final Color? borderColor;
  final double radius;
  final VoidCallback? onTap;

  const GlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.tint,
    this.borderColor,
    this.radius = 24,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final card = ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
        child: Container(
          padding: padding,
          decoration: BoxDecoration(
            color: tint ?? AppColors.glassFill,
            borderRadius: BorderRadius.circular(radius),
            border: Border.all(
              color: borderColor ?? AppColors.glassBorder,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withOpacity(0.06),
                blurRadius: 24,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: child,
        ),
      ),
    );
    if (onTap == null) return card;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(radius),
        onTap: onTap,
        child: card,
      ),
    );
  }
}

/// Lencana ikon bulat dengan gradasi teal, seperti ikon perisai di
/// layar URL Detection mockup. Untuk layar hasil, isi [color] dengan
/// warna risiko (hijau / oranye / merah).
class GlassIconBadge extends StatelessWidget {
  final IconData icon;
  final double size;

  /// Kalau null, dipakai gradasi teal.
  final Color? color;

  const GlassIconBadge({
    super.key,
    required this.icon,
    this.size = 96,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    final base = color ?? AppColors.teal;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [base.withOpacity(0.85), base],
        ),
        border: Border.all(
          color: Colors.white.withOpacity(0.6),
          width: 2,
        ),
        boxShadow: [
          BoxShadow(
            color: base.withOpacity(0.35),
            blurRadius: 24,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: Icon(icon, size: size * 0.45, color: Colors.white),
    );
  }
}