"""Perluas dataset pesan v1 (286) -> v2 (>=900) dengan template baru.
Sumber: kurasi/sintetis Indonesia, seed 42, Bahasa Indonesia saja.
Kategori baru: judol/slot, pinjol ilegal, paket tertahan (varian baru),
lowongan palsu, bansos, plus AMAN dengan kata selamat/transfer/OTP
dalam konteks aman supaya model tidak false positive.
Menulis message_detection/data/messages_id_v2.csv (dedup persis).
"""
from __future__ import annotations
import csv, random
from pathlib import Path
from collections import Counter
SEED=42
BASE=Path(__file__).resolve().parent/"messages_id.csv"
OUT=Path(__file__).resolve().parent/"messages_id_v2.csv"
NAMES=["Budi","Sari","Andi","Dewi","Rina","Agus","Putri","Joko","Maya","Rizky","Fajar","Lina"]
BANKS=["BCA","BRI","Mandiri","BNI","CIMB Niaga","Danamon"]
AMOUNTS=["250.000","500.000","1.000.000","2.500.000","5.000.000","10.000.000","25.000.000"]
FEES=["150.000","200.000","250.000","350.000","500.000"]
PHONES=["081234567890","085678901234","087812345678","089512345678","081356789012","082112345678","081298765432","085712345678","087745678901","089612345678"]
ACCOUNTS=["1234567890","0987654321","1122334455","5566778899"]
DOMAINS=["slot-gacor-maxwin.xyz","togel-online-terpercaya.top","bca-verifikasi-aman.xyz","bri-update-data.tk","slot-deposit-pulsa.click","togel-singapore-hari-ini.live","maxwin-slot-88.live","rtp-gacor-hari-ini.site","togel-4d-terpercaya.club","casino-jackpot-terbesar.win","slot-pragmatic-gacor99.top","gacor-slot-malam-ini.online","mandiri-login-aman.top","bank-bni-aman.site","danamon-verifikasi.xyz","cimb-aman-login.top"]
SLOTS={"nama":NAMES,"bank":BANKS,"jumlah":AMOUNTS,"biaya":FEES,"nomor":PHONES,
 "rekening":ACCOUNTS,"domain":DOMAINS,"kota":["Jakarta","Bandung","Surabaya","Yogyakarta","Medan"],"hari":["Senin","Selasa","Rabu","Kamis","Jumat","Sabtu"],"jam":["08.00","09.00","10.00","13.00","15.00","19.00"]}
def variants(t,c,rng):
    out=[]; seen=set(); tries=0
    while len(out)<c and tries<c*30:
        tries+=1; txt=t
        for k,v in SLOTS.items():
            txt=txt.replace("{"+k+"}",rng.choice(v))
        if txt not in seen: seen.add(txt); out.append(txt)
    return out

# (label, pattern, template, jumlah varian)
NEW=[
 # --- JUDOL / SLOT (scam) ---
 ("scam","judol-slot","SELAMAT! Anda menang slot gacor Rp{jumlah}, klaim hadiah di {domain} dengan deposit Rp{biaya}",10),
 ("scam","judol-slot","Situs slot gacor hari ini, deposit Rp{biaya} dapat bonus 100 persen, daftar di {domain} sekarang",10),
 ("scam","judol-slot","RTP slot gacor 98 persen, main di {domain}, depo pulsa Rp{biaya} langsung maxwin",10),
 ("scam","judol-slot","Togel online terpercaya, pasang angka di {domain}, hadiah Rp{jumlah} menanti Anda",10),
 ("scam","judol-slot","Scatter hitam slot pragmatic, klaim free spin di {domain}, hubungi {nomor}",10),
 ("scam","judol-slot","Main slot deposit 10 ribu bisa menang Rp{jumlah}, daftar sekarang di {domain}",10),
 ("scam","judol-slot","Prediksi togel hari ini akurat 99 persen, beli angka di {domain}, hubungi {nomor}",10),
 ("scam","judol-slot","Bonus new member slot 200 persen, depo Rp{biaya} di {domain}, maxwin dijamin",10),
 ("scam","judol-slot","Jackpot casino online Rp{jumlah}, main di {domain} dan raih kemenangan besar hari ini",10),
 ("scam","judol-slot","Situs judol resmi, deposit via pulsa dan dana, daftar di {domain} sekarang juga",10),
 ("scam","judol-slot","Slot gacor malam ini, pola gacor di {domain}, depo Rp{biaya} dapat scatter gratis",8),
 ("scam","judol-slot","Togel 4D hadiah Rp{jumlah}, pasang di {domain}, diskon 66 persen hari ini",8),
 # --- PINJOL ILEGAL (scam) ---
 ("scam","pinjol-ilegal","Pinjaman online ilegal tanpa jaminan, cair Rp{jumlah} dalam 10 menit, hubungi WA {nomor}",10),
 ("scam","pinjol-ilegal","Butuh uang cepat? Pinjol bunga 0 persen, limit Rp{jumlah}, syarat hanya KTP, hubungi {nomor}",10),
 ("scam","pinjol-ilegal","Dana pinjaman Rp{jumlah} cair hari ini tanpa BI checking, daftar lewat {nomor}",10),
 ("scam","pinjol-ilegal","Pinjaman dana tunai tanpa survey, foto KTP saja, hubungi {nomor} untuk pencairan",10),
 ("scam","pinjol-ilegal","Pinjol cepat cair, tenor 7 hari bunga rendah, cair Rp{jumlah}, hubungi {nomor} sekarang",8),
 ("scam","pinjol-ilegal","Anda terpilih dapat pinjaman Rp{jumlah} tanpa jaminan, kirim KTP ke {nomor} untuk proses",8),
 # --- PAKET / KURIR (scam, varian baru) ---
 ("scam","paket-tertahan","Paket Anda tertahan di gudang, bayar biaya pengiriman Rp{biaya} ke rekening {rekening} agar dikirim",10),
 ("scam","paket-tertahan","Barang kiriman Anda ditahan karena ongkir belum lunas Rp{biaya}, transfer ke {rekening} sekarang",10),
 ("scam","paket-tertahan","Paket dari luar negeri tertahan di bea cukai, bayar pajak Rp{biaya} via transfer ke {rekening}",8),
 # --- LOWONGAN / BANSOS (scam) ---
 ("scam","lowongan-palsu","Lowongan kerja gaji Rp{jumlah} per bulan, kerja dari rumah, bayar biaya pendaftaran Rp{biaya} ke {nomor}",10),
 ("scam","lowongan-palsu","Dibutuhkan admin online gaji Rp{jumlah}, tanpa pengalaman, kirim KTP dan biaya Rp{biaya} ke {nomor}",10),
 ("scam","lowongan-palsu","Kerja paruh waktu 2 jam sehari gaji Rp{jumlah} per minggu, daftar dengan bayar Rp{biaya}",8),
 ("scam","bansos-palsu","Anda terdaftar penerima bantuan Rp{jumlah}, klaim dengan kirim KTP dan nomor rekening ke {nomor}",10),
 ("scam","bansos-palsu","Bantuan sosial tunai Rp{jumlah} untuk Anda, daftar sekarang dengan mengirim data diri ke {nomor}",10),
 ("scam","bansos-palsu","Selamat! Anda dapat bantuan pemerintah Rp{jumlah}, hubungi {nomor} untuk pencairan dana",8),
 # --- HADIAH / INVESTASI (scam, varian baru) ---
 ("scam","hadiah-undian","SELAMAT! Nomor Anda menang undian Rp{jumlah}, hubungi {nomor} dan bayar pajak hadiah Rp{biaya}",10),
 ("scam","hadiah-undian","Anda memenangkan hadiah Rp{jumlah} dari undian, segera klaim dengan transfer biaya admin Rp{biaya}",10),
 ("scam","investasi-bodong","Investasi crypto profit 30 persen per hari, modal Rp{biaya} untung Rp{jumlah}, daftar di {nomor}",10),
 ("scam","investasi-bodong","Trading dijamin profit, deposit Rp{biaya} dapat Rp{jumlah} dalam seminggu, hubungi {nomor}",8),
 # --- PHISHING (varian baru) ---
 ("phishing","blokir-bank","Akun {bank} Anda akan diblokir hari ini, segera verifikasi di {domain} dan masukkan kode OTP Anda",10),
 ("phishing","blokir-bank","Peringatan! Akun {bank} terdeteksi login tidak dikenal, amankan akun di {domain} sebelum diblokir",10),
 ("phishing","otp-bank","Mohon masukkan kode OTP {bank} Anda di {domain} untuk melanjutkan transaksi, akun akan diblokir jika tidak diverifikasi",10),
 ("phishing","update-data","Perbarui data rekening {bank} Anda di {domain}, data lama akan dihapus jika tidak diperbarui hari ini",10),
 ("phishing","login-palsu","Login ke akun {bank} Anda di {domain} untuk menerima dana Rp{jumlah} yang masuk",10),
 ("phishing","dana-masuk","Dana Rp{jumlah} sudah masuk, login di {domain} untuk memeriksa dan memasukkan kode OTP Anda",10),
 ("phishing","ewallet","Saldo e-wallet Anda akan hangus, segera verifikasi akun di {domain} dengan memasukkan PIN Anda",8),
 ("phishing","tagihan-palsu","Tagihan listrik Anda belum dibayar Rp{biaya}, segera bayar melalui {domain} agar tidak diputus",8),
 # --- SPAM (promo, tidak menipu) ---
 ("spam","promo-toko","PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera, kunjungi toko kami di Jl Merdeka No 10",8),
 ("spam","promo-toko","Diskon besar! Semua baju di toko kami diskon 30 persen minggu ini, stok terbatas",8),
 ("spam","voucher","Voucher belanja Rp50.000 untuk pelanggan setia, tukar di kasir dengan menunjukkan pesan ini",8),
 ("spam","restoran","Restoran Sederhana buka cabang baru, ada promo beli satu gratis satu minggu ini",8),
 ("spam","travel","Paket liburan tiga hari dua malam, harga sudah termasuk hotel dan makan, pesan sekarang",8),
 # --- AMAN dengan kata pemicu (anti false-positive) ---
 ("aman","selamat-aman","Selamat ulang tahun {nama}, semoga panjang umur dan sehat selalu",8),
 ("aman","selamat-aman","Selamat pagi {nama}, semoga harimu menyenangkan dan sehat selalu",8),
 ("aman","selamat-aman","Selamat! Kamu lulus ujian dengan nilai bagus, kami bangga padamu {nama}",8),
 ("aman","transfer-aman","Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya",8),
 ("aman","transfer-aman","Uang patungan makan kemarin sudah aku transfer, terima kasih {nama}",8),
 ("aman","transfer-aman","Tolong cek rekening kamu, aku sudah kirim uang kos bulan ini",8),
 ("aman","transfer-aman","Pembayaran iuran RT bulan ini bisa transfer ke bendahara, terima kasih",8),
 ("aman","transfer-aman","Aku transfer uang jajan adik Rp{biaya} tadi pagi, tolong sampaikan ke ibu",8),
 ("aman","otp-edukasi","Jangan pernah membagikan kode OTP kepada siapa pun, termasuk yang mengaku dari bank",8),
 ("aman","otp-edukasi","Kode OTP hanya untuk kamu sendiri, bank tidak pernah meminta kode itu lewat telepon",8),
 ("aman","link-aman","Ini link zoom rapat kita, silakan bergabung lima menit sebelum mulai",8),
 ("aman","link-aman","Link drive untuk tugas kelompok sudah aku bagikan di grup, silakan dicek",8),
 ("aman","kerja-aman","Laporan sudah saya kirim ke email bapak, mohon dicek dan beri masukan",8),
 ("aman","keluarga-aman","Halo {nama}, besok kita kumpul di rumah ibu jam 9 ya, jangan lupa bawa buah",8),
 ("aman","kuliah-aman","Tugas praktikum dikumpulkan hari Kamis sebelum jam 9, link pengumpulan ada di grup kelas",8),
 ("aman","hadiah-aman","Selamat! Kamu dapat hadiah lomba membaca di sekolah, ambil hadiahmu di ruang guru besok",8),

 ("spam","promo-toko","Diskon akhir pekan 40 persen di Toko Maju {kota}, semua produk kecuali elektronik, berlaku sampai {hari}",8),
 ("spam","promo-toko","Beli dua gratis satu untuk semua sabun dan sampo di Supermarket Segar {kota} minggu ini",8),
 ("spam","voucher","Dapatkan voucher makan Rp50.000 dengan minimal belanja 200 ribu di restoran kami di {kota}",8),
 ("spam","restoran","Menu baru ayam geprek level pedas, datang dan coba di restoran kami di {kota} hari {hari}",8),
 ("spam","laundry","Laundry Kilat cuci kering 2 hari selesai, antar jemput gratis untuk wilayah {kota}",8),
 ("spam","salon","Salon Cantik {kota} potong rambut plus creambath hanya 75 ribu hari {hari}, booking sekarang",8),
 ("spam","kursus","Kursus bahasa Inggris untuk pemula di {kota}, daftar hari {hari} dan dapatkan modul gratis",8),
 ("spam","internet","Paket internet rumah promo di {kota} kecepatan 50 Mbps harga spesial bulan pertama",8),
 ("spam","fashion","Koleksi baju terbaru sudah datang di toko kami {kota}, cek katalog hari {hari}",8),
 ("spam","travel","Paket liburan ke {kota} tiga hari dua malam, harga sudah termasuk hotel dan makan",8),
 ("aman","rapat-aman","Halo tim, rapat besok {hari} jam 9 di ruang 301, mohon hadir tepat waktu",8),
 ("aman","kuliah-aman","Jadwal ujian {nama} sudah keluar, silakan cek di papan pengumuman kampus",8),
 ("aman","makanan-aman","Mau pesan makan siang apa hari {hari}, nasi goreng atau mie ayam",8),
 ("aman","keluarga-aman","Ayah dan ibu baik-baik saja di rumah {kota}, jangan khawatir, kabari kalau sudah sampai",8),
 ("aman","kerja-aman","Terima kasih atas kerja samanya hari {hari}, besok kita lanjutkan proyeknya {nama}",8),
 ("aman","transport-aman","Aku sudah sampai di stasiun {kota}, keretanya berangkat jam 9",8),
 ("aman","belanja-aman","Aku beli beras dan minyak di pasar {kota} tadi pagi, harganya masih sama",8),
 ("aman","kesehatan-aman","Jangan lupa minum obat tiga kali sehari dan istirahat yang cukup ya {nama}",8),
 ("aman","olahraga-aman","Besok pagi kita lari bersama di taman {kota} jam 7, jangan lupa bawa air minum",8),
 ("aman","cuaca-aman","Hujan deras di {kota} sore ini, hati-hati di jalan dan bawa payung",8),
 ("aman","selamat-aman","Selamat datang di kelas baru {nama}, semoga betah belajar bersama kami",8),
 ("aman","transfer-aman","Uang kas kelas sudah aku transfer ke bendahara {nama}, tolong dicek ya",8),
]
def main():
    rng=random.Random(SEED)
    rows=list(csv.DictReader(BASE.open(encoding="utf-8")))
    seen={r["text"] for r in rows}
    added=0
    for label,pattern,tmpl,count in NEW:
        for txt in variants(tmpl,count,rng):
            if txt not in seen:
                seen.add(txt); rows.append({"text":txt,"label":label,"pattern":pattern,"source":"kurasi-sintetis-id-v2"}); added+=1
    rng.shuffle(rows)
    with OUT.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["text","label","pattern","source"]); w.writeheader(); w.writerows(rows)
    print(f"v1 {len(list(csv.DictReader(BASE.open(encoding='utf-8'))))} + {added} baru = {len(rows)} baris -> {OUT}")
    print(Counter(r["label"] for r in rows))
if __name__=="__main__": main()
