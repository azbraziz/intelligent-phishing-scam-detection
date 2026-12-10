import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Layar edukasi: mengenal phishing, ciri-ciri URL phishing,
/// contoh nyata, tips aman, dan langkah darurat.
class EducationScreen extends StatelessWidget {
  const EducationScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Edukasi Phishing'),
        centerTitle: true,
      ),
      body: ListView(
        // Padding bawah 110 supaya konten tidak tertutup bottom nav kaca
        // mengambang (extendBody: true di MainNavigation).
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 110),
        children: [
          _SectionCard(
            icon: Icons.phishing_outlined,
            iconColor: Colors.red,
            title: 'Apa itu phishing?',
            body: 'Phishing adalah penipuan digital yang menyamar sebagai '
                'pihak tepercaya — bank, marketplace, atau layanan populer — '
                'untuk mencuri data pribadi, kata sandi, dan kode OTP. '
                'Biasanya disebar lewat tautan di SMS, WhatsApp, email, atau '
                'iklan yang mengarah ke situs tiruan.',
          ),
          const SizedBox(height: 12),
          _SectionCard(
            icon: Icons.search,
            iconColor: Colors.orange,
            title: 'Ciri-ciri URL phishing',
            body: '',
            bullets: const [
              'Domain meniru merek terkenal dengan ejaan aneh, mis. g00gle.com, faceb00k-login.net, atau bca-secure.xyz.',
              'Alamat memakai angka IP, mis. http://192.168.0.1/login.',
              'Tidak memakai HTTPS (hanya http://) pada halaman login atau pembayaran.',
              'Ada karakter "@" di tengah URL, mis. bank.com@penipu.com.',
              'Terlalu banyak subdomain, mis. login.bank.aman.update-gratis.com.',
              'Memakai pemendek URL (bit.ly, s.id) untuk menyembunyikan tujuan asli.',
              'Nama domain sangat panjang atau penuh tanda hubung.',
              'Akhiran domain yang jarang dipakai situs resmi, mis. .tk, .xyz, .top.',
            ],
          ),
          const SizedBox(height: 12),
          _SectionCard(
            icon: Icons.compare_arrows,
            iconColor: Colors.blue,
            title: 'Contoh: asli vs palsu',
            body: '',
            examples: const [
              ('https://www.bca.co.id', 'Asli — domain resmi bank', true),
              ('https://bca-verifikasi-aman.xyz/login', 'Palsu — domain tiruan + akhiran mencurigakan', false),
              ('https://www.tokopedia.com', 'Asli — domain resmi marketplace', true),
              ('http://tokopedia-promo-gratis.tk/claim', 'Palsu — tanpa HTTPS, akhiran .tk, iming-iming hadiah', false),
            ],
          ),
          const SizedBox(height: 12),
          _SectionCard(
            icon: Icons.verified_user_outlined,
            iconColor: Colors.green,
            title: 'Tips aman berinternet',
            body: '',
            bullets: const [
              'Selalu periksa URL sebelum memasukkan kata sandi atau OTP.',
              'Ketik alamat situs penting secara manual, jangan dari tautan chat.',
              'Jangan pernah membagikan kode OTP ke siapa pun, termasuk yang mengaku dari bank.',
              'Aktifkan verifikasi dua langkah (2FA) di akun penting.',
              'Waspada terhadap pesan mendesak: "Akun akan diblokir!", "Klaim hadiah sekarang!" — itu taktik umum penipu.',
              'Perbarui aplikasi dan sistem operasi secara berkala.',
              'Gunakan aplikasi Detektor Phishing ini untuk memeriksa tautan mencurigakan sebelum dibuka.',
            ],
          ),
          const SizedBox(height: 12),
          _SectionCard(
            icon: Icons.emergency_outlined,
            iconColor: Colors.red,
            title: 'Terlanjur klik / isi data? Lakukan ini:',
            body: '',
            bullets: const [
              'Segera ganti kata sandi akun yang datanya dimasukkan.',
              'Hubungi bank jika sempat memasukkan data rekening/kartu — minta pemblokiran.',
              'Laporkan tautan phishing melalui fitur laporan di aplikasi pesan atau ke situs resmi terkait.',
              'Periksa riwayat transaksi dan aktifkan notifikasi transaksi bank.',
              'Jangan panik — tindakan cepat jauh lebih penting daripada rasa malu.',
            ],
          ),
          const SizedBox(height: 16),
          Text(
            'Materi ini bersifat edukasi umum. Untuk penilaian sebuah URL, '
            'gunakan fitur Periksa di tab Beranda.',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}

class _SectionCard extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final String title;
  final String body;
  final List<String> bullets;
  final List<(String, String, bool)> examples;

  const _SectionCard({
    required this.icon,
    required this.iconColor,
    required this.title,
    required this.body,
    this.bullets = const [],
    this.examples = const [],
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return GlassCard(
      child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, color: iconColor),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(title, style: theme.textTheme.titleMedium),
                ),
              ],
            ),
            if (body.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(body, style: theme.textTheme.bodyMedium),
            ],
            if (bullets.isNotEmpty) ...[
              const SizedBox(height: 8),
              ...bullets.map(
                (item) => Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('•  '),
                      Expanded(child: Text(item)),
                    ],
                  ),
                ),
              ),
            ],
            if (examples.isNotEmpty) ...[
              const SizedBox(height: 8),
              ...examples.map(
                (example) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: example.$3
                          ? Colors.green.withAlpha(20)
                          : Colors.red.withAlpha(20),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(
                        color: example.$3 ? Colors.green : Colors.red,
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Icon(
                              example.$3 ? Icons.check_circle : Icons.cancel,
                              size: 18,
                              color: example.$3 ? Colors.green : Colors.red,
                            ),
                            const SizedBox(width: 6),
                            Expanded(
                              child: Text(
                                example.$1,
                                style: const TextStyle(
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(example.$2),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ],
        ),
    );
  }
}
