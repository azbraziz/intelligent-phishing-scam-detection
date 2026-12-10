# Tema UI Glass — iPhone Modern Minimalis

Disetujui user 2026-12-08 23:13 WIB dari mockup final
(`workspace/imagine_media/media-generation-the-first-image-is-the-glass-s-0-95cf24b8-e698-4f67-b387-f5bcc697d55a.webp`).
Diterapkan ke kode Flutter 2026-12-08 malam, versi app 1.3.0.

## Prinsip yang disetujui

- Glassmorphism ala iPhone modern minimalis, fungsional saja.
- **Tanpa** sapaan/nama ("Stay Safe, Azzabar" dihapus), **tanpa** dashboard
  statistik, **tanpa** robot/maskot, **tanpa** fitur karangan.
- Isi hanya fungsi asli app: URL Detection, Message Detection, Hasil
  Pemeriksaan, Riwayat, Edukasi, Tentang. Gambar referensi Mindflow hanya
  dipakai komposisi 3 layarnya, bukan isinya.
- 5 tab bawah tetap seperti kode asli: URL, Pesan, Riwayat, Edukasi, Tentang.

## Token

| Token | Nilai | Pakai di |
| --- | --- | --- |
| Aksen utama | teal `#0F766E` | tombol utama, ikon aktif nav, badge |
| Teal terang | `#14B8A6` | gradasi badge, blob latar |
| Latar | gradasi `#E8F6F3` → `#F8FAFC` + blob teal/biru lembut | `GlassBackground` |
| Kartu kaca | putih 55%, blur 18, border putih 70%, radius 24, bayangan hitam 6% | `GlassCard` |
| Teks | hitam `#0F172A`, subtext `#64748B` | judul hero 28 bold, body |
| Aman | hijau `#16A34A` | label + badge hasil |
| Waspada / Spam | oranye `#EA580C` | label + badge hasil |
| Berbahaya / Phishing | merah `#DC2626` | label + badge hasil |
| Tombol utama | pill teal, tinggi 56, radius 28 | `FilledButton` (tema) |
| Input | isi putih 60%, radius 20, border putih | `InputDecorationTheme` |
| Bottom nav | pill kaca mengambang, margin 16, radius 28, blur 18 | `MainNavigation` |

## File yang diubah (v1.3.0)

- **Baru:** `mobile/lib/theme/app_theme.dart` — `AppColors`, `AppTheme.lightTheme()`,
  `GlassBackground`, `GlassCard`, `GlassIconBadge`. Semua token dan widget
  kaca tinggal di sini, jadi ganti tema cukup edit satu file.
- `mobile/lib/main.dart` — pakai `AppTheme.lightTheme()`, latar
  `GlassBackground`, bottom nav kaca mengambang (`extendBody: true`).
  Sengaja **tanpa** `darkTheme`: mockup yang disetujui adalah tema terang,
  supaya hasil di HP sama seperti mockup.
- `mobile/lib/screens/home_screen.dart` — badge perisai kaca, kartu info
  kaca, kartu error kaca merah, padding bawah 110 (konten tidak tertutup
  nav mengambang).
- `mobile/lib/screens/message_screen.dart` — sama, badge pesan kaca.
- `mobile/lib/screens/result_screen.dart` — `GlassBackground` sendiri
  (route push), kartu hasil kaca berwarna sesuai risiko + badge warna
  risiko, kartu detail + alasan kaca.
- `mobile/lib/screens/message_result_screen.dart` — sama, plus kartu
  kata pemicu tetap `Chip`.
- `mobile/lib/screens/history_screen.dart` — item riwayat `GlassCard`
  dengan `onTap`, padding bawah 110.
- `mobile/lib/screens/education_screen.dart` — seksi jadi `GlassCard`.
- `mobile/lib/screens/about_screen.dart` — semua kartu jadi `GlassCard`,
  kartu error/waiting kaca berwarna.
- `mobile/pubspec.yaml` + teks About: versi 1.2.0 → **1.3.0**.

Tidak ada perubahan logika, endpoint, model, atau dataset. Backend tetap v1.2.0.

## Cara verifikasi di laptop (belum bisa di VM — tidak ada Flutter SDK)

```powershell
cd <folder-proyek>\mobile
flutter create .          # kalau folder android/ belum ada
flutter pub get
flutter analyze           # harus 0 error sebelum build
flutter run               # bandingkan dengan mockup di atas
flutter build apk --release
```

Yang dicek saat `flutter run`: gradasi + blob terlihat di balik kartu,
blur kaca benar-benar blur latar (bukan putih solid), nav bawah mengambang
dan konten tab tidak tertutup nav saat scroll sampai bawah, kartu hasil
"Berbahaya" merah muda seperti mockup, dan tidak ada teks sapaan/dashboard
di layar mana pun.

## Batasan yang masih berlaku

- `flutter analyze` / `flutter run` tema ini belum pernah jalan (tidak ada
  Flutter SDK di VM). Kode ditulis hati-hati dan kurungnya sudah dicek
  seimbang, tapi verifikasi pertama tetap di laptop.
- `CardTheme` / `TabBarTheme` dipakai (bukan `CardThemeData` /
  `TabBarThemeData`) supaya kompatibel dengan Flutter 3.22, versi minimum
  di `pubspec.yaml`. Di Flutter 3.27+ keduanya deprecated tapi tetap jalan.
