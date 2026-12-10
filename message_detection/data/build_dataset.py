"""Membangun dataset pesan Bahasa Indonesia (Fase 2).

SUMBER DATASET — BACA DULU, JUJUR:
  Dataset ini adalah dataset KURASI/SINTETIS yang dibuat dari pola-pola
  pesan penipuan yang umum beredar di Indonesia (SMS/WA/Telegram/email):
  hadiah undian, OTP/verifikasi palsu, akun diblokir, pinjaman cepat
  cair, paket tertahan, investasi bodong, lowongan kerja palsu, dll,
  ditambah pesan normal sehari-hari dan pesan promo (spam) yang ditulis
  sebagai contoh tandingan.

  Ini BUKAN korpus SMS asli dan BUKAN dataset publik (misalnya SMS Spam
  Collection UCI — itu berbahasa Inggris dan sengaja TIDAK dipakai,
  karena pengguna meminta Bahasa Indonesia saja). Setiap baris berasal
  dari template di bawah ini yang diisi slot (nama, bank, nominal,
  tautan, nomor) secara deterministik (seed=42).

  Konsekuensi jujur: metrik model di Fase 2 mengukur kemampuan model
  membedakan pola-pola kurasi ini, BUKAN akurasi di dunia nyata.
  Pesan scam asli bisa memakai bahasa gaul, singkatan, typo sengaja,
  atau pola baru yang tidak ada di template ini — model bisa salah di
  sana. Jangan klaim angka Fase 2 sebagai akurasi di SMS asli.

Skema label (4 kelas, Bahasa Indonesia saja):
  aman      — pesan normal sehari-hari, tidak ada ajakan berbahaya.
  spam      — pesan promo/iklan yang mengganggu tapi tidak menipu
              (diskon toko, voucher, membership). Tidak meminta data
              pribadi, OTP, atau transfer ke rekening pribadi.
  scam      — penipuan tanpa tautan login: hadiah undian, pinjaman,
              investasi bodong, paket tertahan, lowongan palsu, dll.
              Biasanya meminta transfer / menghubungi nomor tertentu.
  phishing  — pesan yang mengarahkan korban ke tautan login/verifikasi
              palsu atau meminta OTP/kata sandi (akun diblokir, update
              data, verifikasi rekening, tagihan, dsb).

Kolom CSV: text,label,pattern,source
  pattern: pola template yang dipakai (untuk audit).
  source:  "kurasi-sintetis-id" untuk semua baris.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

SEED = 42
OUT_PATH = Path(__file__).resolve().parent / "messages_id.csv"
SOURCE = "kurasi-sintetis-id"

NAMES = ["Budi", "Sari", "Andi", "Dewi", "Rina", "Agus", "Putri", "Joko",
         "Maya", "Rizky"]
BANKS = ["BCA", "BRI", "Mandiri", "BNI", "CIMB Niaga", "Danamon"]
AMOUNTS = ["250.000", "500.000", "1.000.000", "2.500.000", "5.000.000",
           "10.000.000", "25.000.000", "50.000.000"]
ADMIN_FEES = ["150.000", "250.000", "350.000", "500.000"]
PHONES = ["081234567890", "085678901234", "087812345678", "089512345678",
          "081356789012"]
ACCOUNTS = ["1234567890", "0987654321", "1122334455", "5566778899"]
SHORT_LINKS = ["bit.ly/klaim-hadiah", "tinyurl.com/verifikasi-akun",
               "bit.ly/update-data", "s.id/cek-hadiah",
               "tinyurl.com/aktivasi-akun"]
FAKE_DOMAINS = ["bca-verifikasi-aman.xyz", "bri-update-data.tk",
                "mandiri-login-aman.top", "bank-bni-aman.site",
                "danamon-verifikasi.xyz", "cimb-aman-login.top"]
PLACES = ["Jakarta", "Bandung", "Surabaya", "Yogyakarta", "Medan"]
DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]
TIMES = ["08.00", "09.00", "10.00", "13.00", "15.00", "19.00"]

SLOTS = {
    "nama": NAMES, "bank": BANKS, "jumlah": AMOUNTS,
    "biaya": ADMIN_FEES, "nomor": PHONES, "rekening": ACCOUNTS,
    "tautan": SHORT_LINKS, "domain": FAKE_DOMAINS, "kota": PLACES,
    "hari": DAYS, "jam": TIMES,
}


def _variants(template: str, count: int, rng: random.Random) -> list[str]:
    """Isi slot template sebanyak `count` varian berbeda (deterministik)."""
    out: list[str] = []
    seen: set[str] = set()
    tries = 0
    while len(out) < count and tries < count * 20:
        tries += 1
        text = template
        for key, values in SLOTS.items():
            token = "{" + key + "}"
            if token in text:
                text = text.replace(token, rng.choice(values))
        if text not in seen:
            seen.add(text)
            out.append(text)
    return out


# ---------------------------------------------------------------- AMAN (80)
# Pesan normal sehari-hari. Sengaja ada beberapa yang memakai kata
# "transfer", "OTP", atau "link" dalam konteks aman, supaya model tidak
# belajar "ada kata transfer = pasti scam".
AMAN = [
    ("salam-keluarga", "Halo {nama}, besok kita kumpul di rumah ibu jam {jam} ya, jangan lupa bawa buah"),
    ("salam-keluarga", "Selamat pagi, semoga harimu menyenangkan dan sehat selalu"),
    ("rapat-kerja", "Halo tim, rapat besok {hari} jam {jam} di ruang 301, mohon hadir tepat waktu"),
    ("rapat-kerja", "Jangan lupa bawa laporan keuangan untuk rapat {hari} pagi"),
    ("kuliah", "Tugas praktikum dikumpulkan hari {hari} sebelum jam {jam}, link pengumpulan ada di grup kelas"),
    ("kuliah", "Dosen meminta kita membaca bab tiga sebelum kuliah besok pagi"),
    ("kuliah", "Jadwal ujian sudah keluar, silakan cek di papan pengumuman kampus"),
    ("makanan", "Mau pesan makan siang apa hari ini, nasi goreng atau mie ayam"),
    ("makanan", "Aku sudah beli bahan untuk masak nanti sore, pulang kerja langsung masak ya"),
    ("makanan", "Warung di dekat kos buka sampai jam sembilan malam, makanannya enak"),
    ("keluarga", "Ayah dan ibu baik-baik saja di rumah, jangan khawatir, kabari kalau sudah sampai"),
    ("keluarga", "Adik sudah pulang sekolah dengan selamat, sekarang sedang belajar"),
    ("kerja", "Laporan sudah saya kirim ke email bapak, mohon dicek dan beri masukan"),
    ("kerja", "Terima kasih atas kerja samanya hari ini, besok kita lanjutkan proyeknya"),
    ("kerja", "Mohon maaf, saya izin terlambat karena ada keperluan keluarga pagi ini"),
    ("transport", "Aku sudah sampai di stasiun, keretanya berangkat jam {jam}"),
    ("transport", "Macet di jalan tol, kemungkinan sampai {kota} agak telat"),
    ("transport", "Tolong jemput aku di bandara jam {jam} nanti, terima kasih"),
    ("belanja", "Aku beli beras dan minyak di pasar tadi pagi, harganya masih sama"),
    ("belanja", "Tolong belikan obat di apotek kalau lewat, obatku sudah habis"),
    ("transfer-aman", "Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya"),
    ("transfer-aman", "Uang patungan makan kemarin sudah aku transfer, terima kasih"),
    ("transfer-aman", "Tolong cek rekening kamu, aku sudah kirim uang kos bulan ini"),
    ("transfer-aman", "Pembayaran iuran RT bulan ini bisa transfer ke bendahara, terima kasih"),
    ("otp-edukasi", "Jangan pernah membagikan kode OTP kepada siapa pun, termasuk yang mengaku dari bank"),
    ("otp-edukasi", "Kode OTP hanya untuk kamu sendiri, bank tidak pernah meminta kode itu lewat telepon"),
    ("link-aman", "Ini link zoom rapat kita: silakan bergabung lima menit sebelum mulai"),
    ("link-aman", "Link drive untuk tugas kelompok sudah aku bagikan di grup, silakan dicek"),
    ("link-aman", "Materi kuliah sudah diunggah di e-learning kampus, silakan diunduh"),
    ("sekolah-anak", "Anak-anak libur sekolah hari {hari}, jangan lupa siapkan bekal"),
    ("sekolah-anak", "Wali murid dimohon hadir untuk pembagian rapor hari {hari} jam {jam}"),
    ("kesehatan", "Jangan lupa minum obat tiga kali sehari dan istirahat yang cukup"),
    ("kesehatan", "Jadwal kontrol ke dokter hari {hari} jam {jam}, jangan sampai lupa"),
    ("olahraga", "Besok pagi kita lari bersama di taman jam {jam}, jangan lupa bawa air minum"),
    ("olahraga", "Latihan futsal hari {hari} jam {jam} di lapangan dekat kampus"),
    ("acara", "Undangan pernikahan {nama} dan pasangan sudah dibagikan, acaranya di {kota}"),
    ("acara", "Terima kasih sudah hadir di acara syukuran kami kemarin"),
    ("cuaca", "Hujan deras di {kota} sore ini, hati-hati di jalan dan bawa payung"),
    ("cuaca", "Besok diperkirakan cerah, cocok untuk berangkat pagi"),
    ("hiburan", "Film baru itu bagus sekali, kita nonton bareng akhir pekan ini yuk"),
    ("salam-nama", "Halo {nama}, jangan lupa besok {hari} ada acara keluarga di {kota}"),
    ("salam-nama", "Selamat ulang tahun {nama}, semoga panjang umur dan sehat selalu"),
    ("kabari", "Aku sudah sampai di {kota}, cuacanya bagus hari ini"),
    ("janji", "Besok {hari} kita berangkat jam {jam} dari rumah ya"),
    ("janji", "Tolong ingatkan aku besok {hari} jam {jam} ada janji dengan dokter"),
    ("pinjam", "Buku yang kamu pinjam sudah aku kembalikan ke {nama} kemarin"),
    ("kabari", "Aku lagi di {kota}, nanti malam baru pulang ke rumah"),
    ("cuaca", "Jangan lupa bawa payung, hujan di {kota} dari pagi"),
    ("janji", "Kita ketemu di kafe dekat kampus jam {jam} ya, {nama}"),
    ("kabari", "Aku sudah kirim foto-foto liburan ke {kota} kemarin ke grup"),
    ("salam-nama", "Selamat {hari}, semoga harimu menyenangkan, {nama}"),
    ("belanja", "Ibu minta tolong belikan sayur di pasar {kota} nanti sore"),
    ("sekolah-anak", "Jadwal les {nama} hari {hari} jam {jam}, jangan sampai telat"),
    ("pinjam", "Aku pinjam motor kamu besok {hari} ya, bensinnya nanti aku isi"),
    ("salam-nama", "Terima kasih sudah membantu kemarin, {nama}, kapan-kapan aku traktir makan"),
]

# ---------------------------------------------------------------- SPAM (60)
# Promo/iklan yang mengganggu tapi tidak menipu: tidak meminta OTP,
# kata sandi, atau transfer ke rekening pribadi.
SPAM = [
    ("promo-toko", "PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera, kunjungi toko kami di Jl Merdeka No 10, berlaku sampai Minggu"),
    ("promo-toko", "Diskon besar-besaran! Semua baju di toko kami diskon 30 persen minggu ini"),
    ("promo-toko", "Belanja hemat di Supermarket Segar, beli dua gratis satu untuk semua produk sabun"),
    ("voucher", "Voucher belanja Rp50.000 untuk pelanggan setia kami, tukar di kasir dengan menunjukkan pesan ini"),
    ("voucher", "Dapatkan voucher makan gratis dengan minimal belanja 200 ribu di restoran kami"),
    ("voucher", "Kupon diskon 20 persen untuk pembelian pertama di aplikasi kami"),
    ("membership", "Selamat, Anda terdaftar sebagai member Silver di toko kami, nikmati diskon member setiap bulan"),
    ("membership", "Perpanjang membership Anda dan dapatkan bonus poin belanja"),
    ("membership", "Member Gold mendapatkan potongan harga khusus setiap akhir pekan"),
    ("restoran", "Restoran Sederhana buka cabang baru di {kota}, ada promo beli satu gratis satu minggu ini"),
    ("restoran", "Menu baru! Ayam geprek level pedas, datang dan coba di restoran kami"),
    ("restoran", "Pesan antar makanan kini lebih cepat, gratis ongkir untuk pembelian di atas 100 ribu"),
    ("laundry", "Laundry Kilat: cuci kering 2 hari selesai, antar jemput gratis untuk wilayah {kota}"),
    ("laundry", "Promo laundry bulan ini, cuci 5 kilo gratis 1 kilo"),
    ("salon", "Salon Cantik: potong rambut plus creambath hanya 75 ribu minggu ini"),
    ("salon", "Perawatan wajah promo akhir bulan di salon kami, booking sekarang"),
    ("bengkel", "Bengkel Motor Jaya: ganti oli gratis jasa servis untuk pembelian bulan ini"),
    ("bengkel", "Servis AC mobil diskon 25 persen di bengkel kami sepanjang bulan ini"),
    ("kursus", "Kursus bahasa Inggris untuk pemula, daftar sekarang dan dapatkan modul gratis"),
    ("kursus", "Les privat matematika untuk anak SD dan SMP, guru berpengalaman, jadwal fleksibel"),
    ("internet", "Paket internet rumah promo, kecepatan 50 Mbps harga spesial bulan pertama"),
    ("internet", "Perpanjang langganan internet Anda dan dapatkan bonus kecepatan"),
    ("fashion", "Koleksi baju terbaru sudah datang, cek katalog kami di toko online resmi kami"),
    ("fashion", "Diskon tas dan dompet hingga 40 persen di toko kami"),
    ("elektronik", "Promo TV dan kulkas hemat listrik di toko elektronik kami, cicilan 0 persen"),
    ("elektronik", "Beli HP baru dapat bonus headset, hanya di toko kami minggu ini"),
    ("travel", "Paket liburan ke {kota} tiga hari dua malam, harga sudah termasuk hotel dan makan"),
    ("travel", "Tiket pesawat promo ke {kota}, pesan sekarang sebelum kehabisan"),
    ("obat-herbal", "Suplemen herbal untuk menjaga daya tahan tubuh, tersedia di apotek terdekat"),
    ("obat-herbal", "Madu murni asli dari peternak lokal, pesan langsung ke toko kami"),
    ("promo-toko", "Promo akhir tahun! Diskon 40 persen semua produk di Toko Maju, {kota}"),
    ("restoran", "Beli 1 gratis 1 di Cafe Senja {kota}, berlaku sampai akhir bulan"),
    ("voucher", "Voucher potongan Rp50.000 untuk belanja di Supermarket Hemat {kota}"),
    ("bengkel", "Diskon 25 persen jasa servis motor di Bengkel Cepat {kota} minggu ini"),
    ("restoran", "Gratis ongkir untuk pembelian di atas 150 ribu di toko kami, {kota}"),
    ("membership", "Member baru dapat bonus 100 poin belanja di toko kami"),
    ("promo-toko", "Diskon khusus pelajar 15 persen di toko buku kami, {kota}"),
    ("restoran", "Promo paket keluarga di restoran kami, {kota}, makan berempat bayar bertiga"),
    ("laundry", "Cuci sepatu promo Rp50.000 sepasang di Laundry Sepatu {kota}"),
    ("salon", "Potong rambut gratis keramas di Salon Indah {kota} hari {hari}"),
    ("obat-herbal", "Beli dua botol madu gratis satu di toko herbal kami, {kota}"),
    ("hiburan-promo", "Promo tiket bioskop beli dua gratis satu hari {hari} di {kota}"),
    ("fashion", "Diskon 30 persen semua tas di Toko Fashion {kota}, stok terbatas"),
    ("restoran", "Kopi susu gula aren promo beli satu gratis satu di Kedai Kopi {kota}"),
]

# ---------------------------------------------------------------- SCAM (80)
# Penipuan tanpa tautan login: hadiah, pinjaman, investasi, paket,
# bansos, lowongan, dll. Meminta transfer / hubungi nomor tertentu.
SCAM = [
    ("hadiah-undian", "SELAMAT! Anda memenangkan hadiah Rp{jumlah} dari undian berhadiah, segera klaim dengan transfer biaya admin Rp{biaya} ke rekening {rekening}"),
    ("hadiah-undian", "Selamat! Nomor Anda terpilih sebagai pemenang hadiah utama Rp{jumlah}, hubungi kami di {nomor} untuk klaim hadiah"),
    ("hadiah-undian", "Anda mendapatkan hadiah mobil dari program undian resmi, segera hubungi {nomor} dan bayar pajak hadiah Rp{biaya}"),
    ("hadiah-undian", "Kabar gembira! Anda menang undian berhadiah Rp{jumlah}, kirim data diri dan biaya klaim ke nomor ini"),
    ("pinjaman", "Pinjaman online cepat cair tanpa jaminan, bunga rendah, cair dalam 10 menit, hubungi WA {nomor} sekarang juga"),
    ("pinjaman", "Butuh dana cepat? Pinjaman tanpa ribet, tanpa jaminan, limit hingga Rp{jumlah}, hubungi {nomor}"),
    ("pinjaman", "Pinjaman dana tunai proses cepat, syarat hanya KTP, hubungi kami di {nomor} untuk pencairan hari ini"),
    ("pinjaman", "Dana pinjaman Rp{jumlah} siap cair hari ini juga, tanpa survey, hubungi {nomor} segera"),
    ("investasi", "Investasi crypto profit 30 persen per hari, modal kecil untung besar, daftar sekarang di {nomor}"),
    ("investasi", "Trading forex dijamin profit 100 persen, deposit Rp{biaya} dan raih Rp{jumlah} dalam seminggu"),
    ("investasi", "Investasi bodong? Bukan! Program investasi kami sudah terbukti, deposit sekarang dan terima profit harian"),
    ("investasi", "Ikut grup investasi VIP, modal Rp{biaya} dapat Rp{jumlah} dalam 3 hari, hubungi admin {nomor}"),
    ("paket-tertahan", "Paket Anda tertahan di bea cukai, segera bayar biaya administrasi Rp{biaya} ke rekening {rekening} agar paket dikirim"),
    ("paket-tertahan", "Paket kiriman Anda tertahan karena bea masuk belum dibayar, transfer Rp{biaya} ke {rekening} sekarang"),
    ("paket-tertahan", "Barang Anda ditahan kurir karena ongkir belum lunas, bayar Rp{biaya} via transfer ke nomor ini"),
    ("bansos", "Anda terdaftar sebagai penerima bantuan sosial Rp{jumlah}, segera klaim dengan kirim KTP dan nomor rekening ke {nomor}"),
    ("bansos", "Bantuan pemerintah Rp{jumlah} untuk Anda, daftar sekarang dengan mengirim data diri ke {nomor}"),
    ("bansos", "Selamat! Anda mendapatkan bantuan tunai Rp{jumlah}, hubungi {nomor} untuk pencairan dana"),
    ("lowongan", "Lowongan kerja gaji Rp{jumlah} per bulan, kerja dari rumah, tanpa pengalaman, hubungi {nomor} dan bayar biaya pendaftaran Rp{biaya}"),
    ("lowongan", "Dibutuhkan segera karyawan untuk kerja online, gaji besar, kirim KTP dan biaya administrasi Rp{biaya} ke {nomor}"),
    ("lowongan", "Lowongan kerja luar negeri gaji Rp{jumlah}, berangkat minggu depan, bayar biaya proses Rp{biaya} sekarang"),
    ("pulsa-gratis", "Dapatkan pulsa gratis Rp{jumlah} dengan cara kirim SMS ke nomor ini, berlaku hari ini saja"),
    ("pulsa-gratis", "Pulsa gratis Rp{biaya} untuk semua operator, hubungi {nomor} sekarang juga"),
    ("kuota-gratis", "Kuota internet gratis 50 GB untuk semua pengguna, klaim sekarang dengan menghubungi {nomor}"),
    ("token-gratis", "Token listrik gratis Rp{biaya} untuk pelanggan setia, hubungi {nomor} untuk klaim"),
    ("mama-pulsa", "Nak ini mama, HP mama rusak, tolong kirim pulsa Rp{biaya} ke nomor ini ya, mama butuh segera"),
    ("mama-pulsa", "Ini papa, tolong transfer Rp{biaya} ke rekening {rekening}, papa sedang ada keperluan mendesak"),
    ("jual-murah", "Dijual iPhone murah Rp{biaya} saja, kondisi baru, transfer dulu baru barang dikirim, hubungi {nomor}"),
    ("jual-murah", "Motor bekas murah Rp{jumlah}, surat lengkap, transfer DP Rp{biaya} ke rekening {rekening} untuk booking"),
    ("arisan", "Arisan online hadiah Rp{jumlah}, setor Rp{biaya} per minggu dan menangkan hadiah besar, daftar ke {nomor}"),
    ("donasi-palsu", "Donasi untuk korban bencana, transfer ke rekening {rekening} atas nama yayasan kami, semoga berkah"),
    ("donasi-palsu", "Bantu anak yatim dengan donasi Rp{biaya}, kirim ke rekening {rekening}, terima kasih orang baik"),
    ("undian-sms", "Anda memenangkan undian SMS berhadiah Rp{jumlah}, balas SMS ini dengan data diri Anda untuk klaim"),
    ("undian-sms", "Selamat, nomor HP Anda menang undian Rp{jumlah} dari operator, hubungi {nomor} untuk mengambil hadiah"),
    ("cek-rekening", "Rekening Anda terpilih mendapatkan cashback Rp{jumlah}, kirim nomor rekening dan PIN Anda ke {nomor}"),
    ("cek-rekening", "Untuk pencairan cashback Rp{jumlah}, mohon kirim foto KTP dan nomor rekening ke nomor ini"),
    ("hadiah-hp", "Selamat Anda mendapatkan HP gratis dari program loyalitas, bayar ongkir Rp{biaya} ke rekening {rekening}"),
    ("hadiah-hp", "Anda terpilih menerima laptop gratis, segera hubungi {nomor} dan bayar biaya pengiriman Rp{biaya}"),
    ("kerja-paruh", "Kerja paruh waktu dari rumah, gaji Rp{jumlah} per minggu, tugas mudah, daftar dengan bayar Rp{biaya}"),
    ("kerja-paruh", "Butuh uang tambahan? Kerja online 2 jam sehari gaji Rp{jumlah}, hubungi {nomor} sekarang"),
    ("verifikasi-hadiah", "Untuk verifikasi pemenang hadiah Rp{jumlah}, kirim kode OTP yang masuk ke HP Anda ke nomor ini"),
]

# ------------------------------------------------------------ PHISHING (60)
# Mengarahkan ke tautan login/verifikasi palsu atau meminta OTP/kata sandi.
PHISHING = [
    ("blokir-bank", "Akun {bank} Anda akan diblokir, segera verifikasi data Anda di {domain} dan masukkan kode OTP Anda"),
    ("blokir-bank", "Peringatan! Akun {bank} Anda terdeteksi login tidak dikenal, segera amankan akun di {tautan} sebelum diblokir"),
    ("blokir-bank", "Akun {bank} Anda dibatasi karena aktivitas mencurigakan, klik {domain} untuk verifikasi identitas"),
    ("blokir-bank", "Segera verifikasi rekening {bank} Anda di {tautan}, jika tidak akun akan ditutup hari ini"),
    ("otp-bank", "Kode OTP {bank} Anda adalah 482913, jangan bagikan ke siapa pun. Balas kode ini untuk verifikasi akun Anda"),
    ("otp-bank", "Mohon masukkan kode OTP yang kami kirim ke HP Anda di {domain} untuk melanjutkan transaksi {bank}"),
    ("otp-bank", "Verifikasi OTP {bank} Anda segera di {tautan}, akun Anda akan diblokir jika tidak diverifikasi"),
    ("update-data", "Update data rekening {bank} Anda sekarang di {domain}, data lama akan dihapus jika tidak diperbarui"),
    ("update-data", "Perbarui data nasabah {bank} Anda melalui {tautan}, batas waktu hari ini"),
    ("update-data", "Data {bank} Anda kedaluwarsa, segera perbarui di {domain} dengan memasukkan nomor rekening dan PIN"),
    ("pajak", "Anda memiliki tunggakan pajak Rp{biaya}, segera bayar melalui {domain} sebelum dikenakan denda"),
    ("pajak", "Tagihan pajak Anda belum dibayar, klik {tautan} untuk melihat rincian dan melakukan pembayaran"),
    ("bpjs", "Kartu BPJS Anda akan dinonaktifkan, segera perbarui data di {domain} dengan memasukkan NIK dan kata sandi"),
    ("bpjs", "Verifikasi data BPJS Anda di {tautan}, jika tidak layanan kesehatan Anda akan dihentikan"),
    ("ecommerce", "Pesanan Anda di toko online dibatalkan, segera login kembali di {domain} untuk mengaktifkan akun"),
    ("ecommerce", "Akun belanja online Anda terdeteksi diretas, segera ganti kata sandi di {tautan}"),
    ("ewallet", "Saldo e-wallet Anda akan hangus, segera verifikasi akun di {domain} dengan memasukkan PIN Anda"),
    ("ewallet", "Akun e-wallet Anda dibatasi, klik {tautan} untuk verifikasi dan masukkan kode OTP"),
    ("password-reset", "Permintaan reset kata sandi akun Anda diterima, klik {domain} untuk mengatur ulang kata sandi"),
    ("password-reset", "Kata sandi akun Anda kedaluwarsa, segera ubah melalui {tautan} sebelum akun terkunci"),
    ("tagihan", "Tagihan listrik Anda belum dibayar Rp{biaya}, segera bayar melalui {domain} agar tidak diputus"),
    ("tagihan", "Tagihan internet Anda menunggak, klik {tautan} untuk membayar dan memasukkan data kartu Anda"),
    ("pin-bank", "Untuk keamanan, mohon kirim PIN ATM {bank} Anda ke nomor ini agar akun tidak diblokir"),
    ("pin-bank", "Verifikasi PIN {bank} Anda di {domain}, kegagalan verifikasi akan menutup rekening Anda"),
    ("login-palsu", "Login ke akun {bank} Anda di {domain} untuk menerima dana Rp{jumlah} yang masuk"),
    ("login-palsu", "Segera login di {tautan} untuk mengklaim saldo Rp{jumlah} yang dikirim ke rekening Anda"),
    ("dana-masuk", "Dana Rp{jumlah} sudah masuk, login di {domain} untuk memeriksa dan memasukkan kode OTP Anda"),
    ("dana-masuk", "Ada transfer masuk Rp{jumlah} ke rekening Anda, verifikasi di {tautan} dengan memasukkan PIN"),
    ("aktivasi", "Aktivasi akun {bank} Anda di {tautan}, masukkan nomor rekening, PIN, dan kode OTP untuk aktivasi"),
    ("aktivasi", "Akun Anda belum diaktivasi, segera aktivasi di {domain} sebelum layanan dihentikan"),
]

GROUPS = [
    ("aman", AMAN, 2),
    ("spam", SPAM, 2),
    ("scam", SCAM, 2),
    ("phishing", PHISHING, 2),
]


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for label, templates, per_template in GROUPS:
        for pattern, template in templates:
            for text in _variants(template, per_template, rng):
                rows.append({
                    "text": text,
                    "label": label,
                    "pattern": pattern,
                    "source": SOURCE,
                })
    rng.shuffle(rows)
    with OUT_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "label", "pattern", "source"])
        writer.writeheader()
        writer.writerows(rows)
    from collections import Counter
    print(f"Ditulis {len(rows)} baris -> {OUT_PATH}")
    print(Counter(r["label"] for r in rows))
    print(Counter(r["pattern"] for r in rows).most_common(5))


if __name__ == "__main__":
    main()
