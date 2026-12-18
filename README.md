# Dashboard Haoxing Mandarin Center (Data Science)

Dashboard analisis data akademik, administrasi, dan keuangan untuk **Haoxing Mandarin Center Pare**, dibangun dengan Streamlit. Pengguna utamanya adalah admin dan pemilik lembaga.

- **Aplikasi online:** https://dashboard-haoxing-mandarin-center.streamlit.app/
- **Notebook analisis:** https://colab.research.google.com/drive/13f-gYuZN4Sm7oTiFBUwoP64yAI4fAA_J
- **Kamus data:** https://docs.google.com/spreadsheets/d/e/2PACX-1vQJxeRdiNk6hlGamEm-tf2rFYbjPeWFbIlYZjwAUL7k0NHvJVwJfjW1Fx47dnD6VQ/pub?output=xlsx

> **Catatan penting:** seluruh data pada proyek ini adalah **data dummy buatan tim** (kolom `label_data` = `DUMMY`). Hasil analisis belum menggambarkan kondisi operasional Haoxing yang sebenarnya.

## Daftar isi

1. [Masalah dan pertanyaan bisnis](#1-masalah-dan-pertanyaan-bisnis)
2. [Data yang digunakan](#2-data-yang-digunakan)
3. [Pembersihan data](#3-pembersihan-data)
4. [Temuan analisis](#4-temuan-analisis)
5. [Fitur dashboard dan cara memakainya](#5-fitur-dashboard-dan-cara-memakainya)
6. [Menjalankan dan deploy](#6-menjalankan-dan-deploy)
7. [Pengujian](#7-pengujian)
8. [Struktur repositori](#8-struktur-repositori)
9. [Keterbatasan dan rencana lanjutan](#9-keterbatasan-dan-rencana-lanjutan)

## 1. Masalah dan pertanyaan bisnis

Haoxing mencatat pendaftaran, hasil pre-test, pembayaran, dan keuangan secara manual di buku fisik dan buku kas. Akibatnya data sulit dianalisis, siswa membatalkan pendaftaran, dan muncul permintaan refund akibat ketidaksesuaian level meskipun kebijakan lembaga tidak memperbolehkan refund.

Dashboard ini menjawab lima pertanyaan bisnis, lalu ditambah laporan keuangan bulanan atas permintaan Haoxing:

| No | Pertanyaan | Halaman |
|---|---|---|
| 1 | Bagaimana gambaran status pendaftaran siswa? | Pendaftaran Siswa |
| 2 | Apa faktor penyebab pembatalan dan refund? | Analisis Pembatalan |
| 3 | Pada tahap apa pembatalan paling sering terjadi? | Analisis Pembatalan |
| 4 | Apakah skor penilaian berhubungan dengan kesesuaian level? | Evaluasi Akademik |
| 5 | Bagaimana status pembayaran pada tiap status pendaftaran? | Administrasi Pembayaran |
| Tambahan | Berapa pemasukan, pengeluaran, dan laba bersih per bulan? | Keuangan Bulanan |

## 2. Data yang digunakan

| Item | Keterangan |
|---|---|
| Jenis data | Dummy / sintetis, dibuat tim Data Science. [ISI: ringkas cara pembuatan atau tautan skrip] |
| Isi | 16 tabel: registrations, students, status_history, refunds, assessments, payments, registration_payment_summary, ledger, reviews, dan lainnya |
| Periode | Pendaftaran 17 Mei sampai 18 November 2026; 1.467 registrasi setelah pembersihan |
| Data pribadi | Nama dan kontak siswa fiktif. Ekspor "Unduh data bersih" dari dashboard tidak menyertakan nama, kontak, dan email |
| Kamus data | https://docs.google.com/spreadsheets/d/e/2PACX-1vQJxeRdiNk6hlGamEm-tf2rFYbjPeWFbIlYZjwAUL7k0NHvJVwJfjW1Fx47dnD6VQ/pub?output=xlsx : 145 kolom di 16 tabel, plus daftar aturan pembersihan |

Tabel `assessments` (enam skor rubrik 0 sampai 100, `level_diminta`, `level_final_laoshi`) juga menjadi sumber data untuk model rekomendasi level yang dibuat tim Gen AI.

## 3. Pembersihan data

Pembersihan ada di `Cleaning.py` dan berjalan **otomatis saat data diunggah**, sehingga admin dapat mengunggah data mentah. Ringkasan aturannya:

| Masalah di data mentah | Penanganan |
|---|---|
| Format uang (`Rp150.000`, `500.000,00`) | Diubah menjadi angka |
| Tanggal dengan tiga format | Distandarkan; `dd/mm/yyyy` dibaca hari-dulu |
| Label tidak seragam (`cancel`, `dibatalkan`, `lulus`, `daring`, `TF`, `IN`, `POS`) | Diseragamkan lewat kamus sinonim (mis. `cancel` menjadi `batal`) |
| Boolean bertipe teks, usia dan rating tidak wajar | Diubah menjadi benar/salah; nilai di luar rentang dikosongkan |
| Penilaian: skor di luar 0 sampai 100, level tidak valid, duplikat | Dikosongkan dan diberi `flag_data`; level jadi `Shuo 1` sampai `Shuo 5`; duplikat dipertahankan yang terbaru; skor total dihitung ulang (bobot 20/20/20/20/10/10) |
| ID ganda dan sel kosong | ID ganda dihapus; sel kosong menjadi NaN |
| Registrasi tanpa ringkasan pembayaran | Dikeluarkan bila ringkasan mencakup minimal 90% registrasi |

Hasil pembersihan tiap tabel (baris awal, baris akhir, dan catatan) ditampilkan di halaman **Dashboard Utama**, bagian "Laporan kualitas data". Aturan lengkap ada di sheet "Aturan Cleaning" pada kamus data.

> Kamus sinonim label (mis. `lulus` dianggap `selesai`) adalah asumsi tim dan dapat diubah di `Cleaning.py`.

## 4. Temuan analisis

Semua angka berasal dari data dummy dan sudah dicocokkan dengan notebook serta perhitungan terpisah.

- **Status pendaftaran:** dari 1.467 registrasi, 198 (13,5%) batal.
- **Penyebab pembatalan:** biaya 62 kasus (31,3%), jadwal bentrok 57 (28,8%), level tidak sesuai 51 (25,8%), lainnya 28 (14,1%).
- **Tahap pembatalan:** 140 kasus (70,7%) terjadi sebelum kelas dimulai, 58 (29,3%) saat program berjalan.
- **Refund:** 49 pengajuan; alasan terbanyak level tidak sesuai (38,8%), lalu jadwal tidak cocok (26,5%).
- **Skor dan level:** pada pretest, siswa dengan level sesuai rata-rata 81,6 dan yang disesuaikan pengajar 59,8. Pada nilai akhir kelas, kelompok yang disesuaikan justru lebih tinggi (median 73,60 berbanding 59,15).
- **Pembayaran:** 1.236 registrasi (84,25%) lunas dan 231 (15,75%) belum lunas, terkonsentrasi pada status calon, terdaftar, dan batal.
- **Keuangan (17 Mei sampai 18 Nov 2026):** pemasukan Rp967.000.000, pengeluaran Rp519.350.000, laba bersih Rp447.650.000. Gaji pengajar 86,9% dari pengeluaran.

**Rekomendasi:** perkuat pre-test sebelum pelunasan, sediakan skema cicilan dan publikasikan jadwal lebih awal, lakukan penagihan berkala dan tetapkan batas waktu pembayaran.

**Pemeriksaan ketepatan:** jumlah per status, alasan, tahap, dan total jurnal sama dengan penjumlahan langsung dari data. Total pembayaran per registrasi cocok dengan ringkasan pada 1.457 dari 1.467 registrasi; sepuluh selisih dicatat sebagai temuan kualitas data.

Detail analisis: https://colab.research.google.com/drive/13f-gYuZN4Sm7oTiFBUwoP64yAI4fAA_J

## 5. Fitur dashboard dan cara memakainya

**Halaman:** Dashboard Utama (indikator dan sorotan temuan), Pendaftaran Siswa, Analisis Pembatalan, Evaluasi Akademik (filter jenis penilaian), Administrasi Pembayaran, dan Keuangan Bulanan (filter rentang bulan, laporan bulanan, unduh CSV).

**Langkah penggunaan**

1. Buka aplikasi. Sebelum data dimasukkan, dashboard menampilkan kartu **"Silakan input data"**.
2. Di sidebar, buka **Perbarui Data**, lalu unggah file **ZIP, Excel (.xlsx), atau CSV**.
   - ZIP: berisi satu CSV per tabel (mentah maupun bersih).
   - Excel: satu sheet per tabel; nama sheet = nama tabel.
   - CSV: satu file per tabel. Nama file boleh bebas selama memuat nama tabelnya (mis. `laporan-ledger-all.csv` dikenali sebagai `ledger`), dan nama kolom berbahasa Inggris dari sistem web diseragamkan otomatis untuk tabel `ledger` dan `payments`.
3. Data dibersihkan otomatis, lalu pilih halaman di menu **Pilih Halaman**.
4. Klik **Unduh data bersih (ZIP)** untuk menyimpan hasil pembersihan, atau **Unduh laporan bulanan (CSV)** di halaman Keuangan Bulanan.

**Arti pesan yang mungkin muncul**

| Pesan | Artinya |
|---|---|
| Catatan data | Ada tabel atau kolom yang belum ada atau kosong. Angkanya ditampilkan 0 dan dashboard tetap berjalan |
| Laporan kualitas data | Daftar perubahan pembersihan (duplikat dihapus, label diseragamkan, dan lainnya) |
| Pembayaran belum tercatat di jurnal | Ada pembayaran di tabel pembayaran yang belum ada di jurnal keuangan, jadi belum masuk hitungan pemasukan |
| Catatan bulan belum lengkap | Data bulan terakhir belum sampai akhir bulan, jadi angkanya belum penuh |

**Tabel yang dipakai:** `registrations`, `status_history`, `refunds`, `assessments`, `registration_payment_summary`, `ledger`, `payments`, `reviews`. Tabel yang tidak ada dianggap kosong (nilai 0).

## 6. Menjalankan dan deploy

**Menjalankan di komputer**

```
python -m venv .venv
.venv\Scripts\activate        # Windows (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run DASHBOARD.py
```

**Deploy ke Streamlit Community Cloud**

1. Pastikan `requirements.txt` memuat `streamlit`, `pandas`, `numpy`, `plotly`, dan `openpyxl` (untuk membaca Excel).
2. Di share.streamlit.io, pilih repositori ini, branch `main`, dan *Main file path* `DASHBOARD.py`.
3. Jika repositori Private, beri akses Streamlit ke repositori private di pengaturan akun.

**Pengaturan di bagian atas `DASHBOARD.py` dan `Cleaning.py`**

| Pengaturan | Fungsi |
|---|---|
| `GUNAKAN_DATA_BAWAAN` | `False` (default): kosong sampai ada unggahan. `True`: memuat file data dari repositori (mode demo) |
| `LOGO_MODE`, `LOGO_DI_BANNER` | Logo di sidebar/banner: `logo.png` (penuh) atau `icon.png` (ikon saja) |
| `DROP_REG_TANPA_RINGKASAN`, `MIN_CAKUPAN_RINGKASAN` | Aturan mengeluarkan registrasi tanpa ringkasan pembayaran |

## 7. Pengujian

| Skenario | Hasil yang diharapkan | Hasil |
|---|---|---|
| Unggah data mentah lengkap (16 tabel) | Angka sama dengan notebook: 1.467 registrasi, 198 batal, 49 refund, 1.236 lunas | Lulus |
| Data tidak seragam (label, Rupiah, tanggal) | Dibersihkan otomatis dan tercatat di laporan kualitas data | Lulus |
| Tabel kosong atau belum ada (mis. belum ada refund) | Dashboard tetap tampil, nilai 0, ada catatan | Lulus pada uji skrip (19 skenario di 6 halaman). Uji di aplikasi: [ISI] |
| Unggah CSV jurnal keuangan dari sistem web | Halaman Keuangan Bulanan terisi | Lulus pada uji dengan file asli (1.931 transaksi). Uji di aplikasi: [ISI] |
| Unduh data bersih | Nama, kontak, dan email tidak ikut | Lulus |
| Belum ada data | Kartu "Silakan input data", tanpa analisis | Lulus |

Perbaikan yang dilakukan dari hasil uji: pembagian dengan nol saat tabel kosong, tanggal `dd/mm/yyyy` yang terbaca tertukar bulan dan hari, serta file unduhan dari web yang tidak terbaca karena nama file dan kolom berbahasa Inggris.

## 8. Struktur repositori

```
.
├── DASHBOARD.py                 # aplikasi Streamlit (halaman dan tampilan)
├── Cleaning.py                  # pembersihan data otomatis
├── requirements.txt             # paket yang dibutuhkan
├── logo.png, icon.png           # logo Haoxing dan ikon tab browser
├── kamus_data_haoxing.xlsx      # kamus data dan aturan pembersihan
├── secrets.toml.example         # contoh pengaturan sinkronisasi web (belum diaktifkan)
├── *.csv                        # data dummy (mentah dan bersih)
└── [ISI nama file notebook].ipynb   # analisis lima pertanyaan bisnis
```

## 9. Keterbatasan dan rencana lanjutan

- **Data dummy:** hasil belum menggambarkan kondisi usaha. Skala data (sekitar 220 sampai 280 registrasi per bulan) lebih besar dari kondisi Haoxing (sekitar 100 siswa per bulan).
- **Pembaruan data masih manual:** admin mengunduh data dari sistem web lalu mengunggahnya ke dashboard. Baru jurnal keuangan yang bisa diunduh dari web; tabel lain menyusul.
- **Aturan sinonim label** adalah asumsi tim dan perlu dikonfirmasi pihak Haoxing.
- **Nominal refund** tidak ada di data, sehingga pengembalian dana belum dihitung sebagai pengeluaran.
- **Dampak bisnis** (misalnya penghematan waktu administrasi) belum diukur pada operasional Haoxing.

**Rencana lanjutan:** sinkronisasi otomatis dengan data di web lewat endpoint dari tim Full-stack. Sisi dashboard sudah disiapkan (lihat `secrets.toml.example`) dan akan diaktifkan setelah demo ke UMKM.
