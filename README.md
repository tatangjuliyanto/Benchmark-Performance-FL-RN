# Pengukuran CPU & Memori — Flutter vs React Native

Perangkat pengukuran untuk skripsi perbandingan performa dua aplikasi artikel
lintas platform.

## Desain eksperimen

Setiap **ulangan** adalah satu pengukuran independen: perangkat di-restart, tool
profiling dibuka ulang, aplikasi dibuka, lalu **satu operasi** dijalankan dan
direkam. Restart penuh memastikan tidak ada sisa cache, memori, atau panas dari
ulangan sebelumnya yang terbawa.

Satu sel = kombinasi framework × platform × skenario, diisi **33 ulangan**.

```
2 framework x 2 platform x 2 skenario = 8 sel
8 sel x 33 ulangan                    = 264 pengukuran
```

Karena tiap ulangan saling bebas, rata-rata 33 ulangan dapat diberi simpangan
baku, selang kepercayaan, dan uji t — sesuatu yang tidak mungkin dilakukan pada
desain sesi panjang.

```
benchmark/
  sample-android.sh    rekam satu ulangan Android  -> data/<kode>.csv
  trace-average.py     olah .trace iOS             -> data/<kode>.csv
  summarize.sh         ringkasan satu ulangan      (Android & iOS)
  rekap.sh             gabung semua ulangan        -> data/rekap.csv + data/Rekap.xlsx
  uji-statistik.py     analisis statistik lengkap  -> data/Analisis-Statistik_program.xlsx
  boxplot.py           gambar boxplot              -> figur/*.svg
  tulis_xlsx.py        penulis .xlsx tanpa pustaka luar (dipakai uji-statistik.py)
  data/                CSV per ulangan + workbook hasil
  figur/               boxplot SVG
  raw/                 file .trace Instruments
  screenshot/          bukti visual profiler
```

## Penamaan

Format `<APP>-<PLATFORM>-<SKENARIO>-<NN>`, dengan `NN` nomor ulangan `01`–`33`.
Pola ini dibaca `rekap.sh` untuk mengisi kolom app/platform/skenario, jadi jangan
diubah.

```
FL-AND-SEARCH-01 ... FL-AND-SEARCH-33      RN-AND-SEARCH-01 ... RN-AND-SEARCH-33
FL-AND-SORT-01   ... FL-AND-SORT-33        RN-AND-SORT-01   ... RN-AND-SORT-33
FL-IOS-SEARCH-01 ... FL-IOS-SEARCH-33      RN-IOS-SEARCH-01 ... RN-IOS-SEARCH-33
FL-IOS-SORT-01   ... FL-IOS-SORT-33        RN-IOS-SORT-01   ... RN-IOS-SORT-33
```

Identitas aplikasi:

|  | package Android | proses iOS |
|---|---|---|
| Flutter | `com.example.thesis_app` | `Runner` |
| React Native | `com.thesis_react_native` | `thesis_react_native` |

## Daftar 33 kata kunci

Urutannya tetap dan dipakai identik di seluruh sel. Nomor kata kunci = nomor ulangan.

```
01 olahraga           12 wisata               23 pariwisata
02 budaya             13 keuangan             24 musik
03 teknologi          14 sepak bola           25 film
04 ekonomi            15 bulu tangkis         26 sains
05 politik            16 startup              27 penelitian
06 kesehatan          17 investasi            28 universitas
07 pendidikan         18 saham                29 transportasi
08 lingkungan         19 kecerdasan buatan    30 properti
09 hiburan            20 energi terbarukan    31 perbankan
10 otomotif           21 pemilu               32 gaya hidup
11 kuliner            22 inflasi              33 media sosial
```

## Skenario

**Search** — ulangan ke-`NN` memakai kata kunci nomor `NN`. Jendela pengukuran
memuat satu pencarian.

**Sorting** — ulangan ke-`NN` memakai kata kunci nomor `NN` sebagai penyiapan.
Pencarian penyiapan dilakukan **sebelum** perekaman dimulai. Setelah hasil tampil
dan perekaman berjalan, ketiga opsi urutan diputar satu kali berurutan:

```
Paling relevan -> Terbaru -> Terlama
```

Jadi setiap ulangan memuat siklus lengkap ketiga opsi, dan ketiganya sama-sama
mendapat 33 pengamatan. Alasan memilih cara ini dibanding satu opsi per ulangan:

- Satu operasi pengurutan hanya berlangsung 1-2 detik. Dengan sampling 1 Hz,
  mengukur satu opsi saja hanya menghasilkan 2-3 sampel per ulangan — terlalu
  sedikit untuk rata-rata yang stabil. Siklus tiga opsi memperpanjang jendela
  menjadi sekitar 10-13 detik.
- Ketiga opsi berada dalam ulangan yang sama, sehingga kondisi perangkat untuk
  ketiganya identik. Tidak ada opsi yang kebetulan mendapat ulangan berkondisi
  lebih baik.
- Lebih sederhana dijalankan, tidak ada tabel rotasi yang harus dilacak.

Konsekuensinya: **jangan membandingkan besaran skenario search dengan sorting
secara langsung**, karena jendela sorting memuat tiga operasi sedangkan search
hanya satu. Perbandingan yang sah adalah Flutter lawan React Native di dalam
skenario yang sama.

## Syarat sebelum mengukur

- Aplikasi yang terpasang di kedua perangkat harus **build release**, bukan debug.
- Backend jalan, perangkat dan Mac di jaringan yang sama. Alamat backend
  dideteksi otomatis oleh aplikasi.
- Kecerahan layar tetap, hemat baterai mati, tidak sedang mengecas.

---

## Prosedur satu ulangan — Android

```bash
# 1. restart perangkat, tunggu sampai siap
adb reboot && adb wait-for-device && sleep 45

# 2. buka aplikasi dari ikon di HP, diamkan 5 detik sampai selesai boot

# 3. Android Studio > Profiler > Home > refresh > pilih proses
#    > Profile with low overhead > View live telemetry

# 4. SKENARIO SORTING SAJA: lakukan pencarian penyiapan dulu,
#    tunggu hasil tampil, diamkan 5 detik. Skenario search lewati langkah ini.

# 5. mulai merekam
./sample-android.sh com.example.thesis_app FL-AND-SEARCH-01 60

# 6. jalankan SATU operasi:
#    search  -> ketik kata kunci nomor NN, Enter, tunggu hasil tampil
#    sorting -> ketuk Paling relevan, tunggu render; Terbaru, tunggu render;
#               Terlama, tunggu render

# 7. Ctrl-C segera setelah hasil tampil

# 8. tutup Android Studio, force-close aplikasi
```

## Prosedur satu ulangan — iOS

```bash
# 1. restart iPhone secara manual, tunggu sampai layar kunci muncul

# 2. buka aplikasi dari ikon, diamkan 5 detik

# 3. SKENARIO SORTING SAJA: pencarian penyiapan, tunggu hasil, diamkan 5 detik

# 4. mulai merekam — template WAJIB Activity Monitor
xcrun xctrace record --template "Activity Monitor" \
  --device 00008020-001C682911E2002E --attach Runner \
  --time-limit 2m --output raw/FL-IOS-SEARCH-01.trace

# 5. jalankan SATU operasi, lalu Ctrl-C segera setelah hasil tampil

# 6. olah jadi CSV
./trace-average.py raw/FL-IOS-SEARCH-01.trace --process Runner \
  --csv data/FL-IOS-SEARCH-01.csv

# 7. tutup Instruments, force-close aplikasi
```

Kalau `--attach` gagal, ganti dengan `--all-processes`; parser tetap memfilter
berdasarkan nama proses.

## Aturan yang berlaku di semua ulangan

- Satu ulangan memuat **tepat satu unit pengukuran**: satu pencarian untuk
  skenario search, atau satu siklus tiga opsi urutan untuk skenario sorting.
- Tunggu hasil selesai tampil sebelum menghentikan perekaman. Kedua aplikasi
  membatalkan request yang masih berjalan begitu ada permintaan baru — Flutter
  lewat `CancelToken` Dio, React Native lewat `AbortController` — jadi memotong
  terlalu cepat mengukur perilaku pembatalan, bukan performa penyelesaian tugas.
- Jangan menggulir daftar, jangan membuka detail artikel. Keduanya memuat
  halaman berikutnya saat digulir mendekati akhir daftar, sehingga menggulir
  menambah satu request API yang tidak ada di ulangan lain.
- Kalau salah ketik atau salah opsi, hapus file CSV-nya dan ulangi ulangan itu.
- Restart perangkat wajib di setiap ulangan. Inilah yang membuat 33 ulangan
  saling bebas dan boleh diuji secara statistik.

---

## Setelah ulangan terkumpul

```bash
./rekap.sh          # satu baris per ulangan -> data/rekap.csv + data/Rekap.xlsx
./uji-statistik.py  # analisis statistik     -> data/Analisis-Statistik_program.xlsx
./boxplot.py        # gambar boxplot         -> figur/*.svg
```

`rekap.sh` menampilkan jumlah ulangan tiap sel dan menandai yang belum genap 33,
jadi aman dijalankan kapan saja untuk memantau kemajuan.

`data/Rekap.xlsx` adalah versi Excel dari tabel yang sama, dibuat agar mudah
dibuka tanpa masalah pemisah desimal. `data/rekap.csv` tetap dipertahankan
karena itulah berkas yang dibaca `uji-statistik.py` dan `boxplot.py`.

`uji-statistik.py` menulis `data/Analisis-Statistik_program.xlsx` berisi lima sheet.
Berkasnya sengaja dipisah dari `data/Analisis-Statistik.xlsx`, yaitu workbook yang sudah
disunting manual dan diverifikasi silang dengan SPSS, supaya menjalankan skrip tidak menimpanya.

- **Rumus** — rumus, kegunaan, dan contoh angka nyata untuk tiap istilah
- **Deskriptif** — n, mean, simpangan baku, dan margin of error (z = 1,96) per sel
- **Normalitas** — uji Shapiro-Wilk (algoritma Royston) per kelompok
- **Boxplot** — ringkasan lima angka dan jumlah pencilan (kriteria Tukey)
- **Uji Berpasangan** — uji dipilih per pasangan dari hasil normalitas:
  kedua kelompok normal (P) memakai uji t berpasangan dengan Cohen's d_z dan
  statistical power; selebihnya (NP) memakai Wilcoxon signed-rank (Z asimtotik,
  koreksi ties, tanpa koreksi kontinuitas, sama dengan SPSS) dengan ukuran efek
  r = |Z| / akar(N). Disertai selang kepercayaan 95% selisih, uji Bonferroni
  (alpha 0,05/8), dan jumlah pasangan tempat Flutter lebih rendah.

Korelasi tidak lagi dihitung (Revisi 5). Hasil skrip identik dengan sheet
"Uji Berpasangan" yang telah diverifikasi dengan SPSS.

## Skala CPU

Android Studio Profiler memakai skala 0-100%, sedangkan `top` dan Instruments
sama-sama melaporkan %CPU per-core (0-800% di Realme 6 Pro, 0-600% di iPhone XR).
Normalisasinya berjalan otomatis di kedua sisi:

- Android — `sample-android.sh` membaca jumlah core lewat `adb shell nproc`.
- iOS — `trace-average.py` membaca model perangkat dari dalam file `.trace`.

Kalau perangkatnya belum terdaftar, script berhenti dan meminta `--cores` diisi,
bukan diam-diam memakai angka yang keliru.

Untuk bab metodologi: nilai %CPU pada kedua platform dinormalisasi terhadap
jumlah core perangkat agar setara dengan skala 0-100% pada Android Studio Profiler.

## Arsip

- `arsip-pilot/` — run pendahuluan, protokol dengan jeda 5 detik per iterasi
- `arsip-sesi-panjang/` — run dengan protokol sesi panjang (33 iterasi dalam satu
  rekaman), digantikan oleh desain ulangan independen ini

Keduanya disimpan sebagai jejak pengembangan metodologi, bukan sebagai hasil akhir.

---

## Alur penggunaan

```
                Android                          iOS
                   |                              |
        sample-android.sh                 xctrace record
        (1 ulangan, 1 Hz)              (Activity Monitor)
                   |                              |
                   |                     trace-average.py
                   |                    (.trace -> CSV)
                   |                              |
                   +------> data/<kode>.csv <-----+
                                   |
                            summarize.sh
                      (ringkasan per ulangan)
                                   |
                              rekap.sh
                      (264 ulangan -> rekap.csv)
                                   |
                             agregat.py
                  (statistik per sel + uji t Welch)
```

Kedua platform bertemu di format CSV yang sama (`detik,cpu_persen,mem_mb`),
sehingga mulai dari `summarize.sh` perhitungannya benar-benar satu jalur.

## Fungsi tiap file

**`sample-android.sh <package> <kode-ulangan> [durasi]`**
Membaca `%CPU` lewat `adb shell top` dan memori PSS lewat `dumpsys meminfo`
setiap 1 detik, lalu menulisnya ke `data/<kode-ulangan>.csv`. Nilai CPU dibagi
jumlah core supaya skalanya 0-100% seperti Android Studio Profiler. Aplikasi
harus sudah berjalan sebelum script dipanggil. Hentikan dengan Ctrl-C.

**`trace-average.py <file.trace> --process <nama> [--csv <output>] [--cores N]`**
Mengekspor tabel `sysmon-process` dari file `.trace` Instruments, mengambil
kolom `% CPU` dan `Memory` (physical footprint) milik proses yang dipilih, lalu
menulisnya ke CSV dengan format yang sama seperti versi Android. Jumlah core
dibaca otomatis dari model perangkat di dalam trace. Kalau trace direkam dengan
template yang salah, script menyebutkan tabel apa saja yang ada dan cara
merekam ulang.

**`summarize.sh <file.csv> [--row]`**
Menghitung ringkasan satu ulangan: `cpu_avg`, `cpu_max`, `mem_avg`, `mem_max`,
`mem_awal`, `mem_akhir`, dan `mem_growth`. Dipakai untuk CSV Android maupun iOS.
Flag `--row` mengeluarkan satu baris CSV, dipakai oleh `rekap.sh`.

**`rekap.sh`**
Menjalankan `summarize.sh --row` untuk semua CSV ulangan di `data/`, menulis
`data/rekap.csv`, lalu melaporkan jumlah ulangan per sel beserta tanda untuk sel
yang belum genap 33.

**`agregat.py`**
Membaca `data/rekap.csv`, menghitung rata-rata, simpangan baku, dan selang
kepercayaan 95% per sel, lalu menjalankan uji t Welch antara Flutter dan React
Native untuk tiap platform dan skenario. Distribusi t dihitung sendiri tanpa
pustaka luar, jadi tidak perlu memasang apa pun.
