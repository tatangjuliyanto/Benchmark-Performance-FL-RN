# Pengukuran CPU & Memori — Flutter vs React Native

Perangkat pengukuran untuk skripsi perbandingan performa dua aplikasi artikel
lintas platform. Semua angka rata-rata dihitung dari sampling 1 detik, dan
Android maupun iOS memakai `summarize.sh` yang sama sehingga rumus rata-ratanya
identik di kedua platform.

```
benchmark/
  sample-android.sh    rekam sesi Android    -> data/<sesi>.csv
  trace-average.py     olah .trace iOS       -> data/<sesi>.csv
  summarize.sh         rata-rata satu sesi   (Android & iOS)
  rekap.sh             gabung semua sesi     -> data/rekap.csv
  data/                CSV hasil
  raw/                 file .trace Instruments
  screenshot/          bukti visual profiler
```

## Kode sesi

Format `<APP>-<PLATFORM>-<SKENARIO>-R<n>`. Nama ini dipakai `rekap.sh` untuk
mengisi kolom app/platform/skenario, jadi jangan diubah polanya.

| Kode | Aplikasi | Perangkat | Skenario |
|---|---|---|---|
| `FL-AND-SEARCH-R1` | Flutter | Realme 6 Pro | 33x search |
| `FL-AND-SORT-R1`   | Flutter | Realme 6 Pro | 33x sorting |
| `RN-AND-SEARCH-R1` | React Native | Realme 6 Pro | 33x search |
| `RN-AND-SORT-R1`   | React Native | Realme 6 Pro | 33x sorting |
| `FL-IOS-SEARCH-R1` | Flutter | iPhone XR | 33x search |
| `FL-IOS-SORT-R1`   | Flutter | iPhone XR | 33x sorting |
| `RN-IOS-SEARCH-R1` | React Native | iPhone XR | 33x search |
| `RN-IOS-SORT-R1`   | React Native | iPhone XR | 33x sorting |

Identitas aplikasi:

|  | package Android | proses iOS |
|---|---|---|
| Flutter | `com.example.thesis_app` | `Runner` |
| React Native | `com.thesis_react_native` | `thesis_react_native` |

## Syarat sebelum mengukur

- Aplikasi yang terpasang di kedua perangkat harus **build release**, bukan debug.
- Backend jalan, perangkat dan Mac di jaringan yang sama. Alamat backend
  dideteksi otomatis oleh aplikasi, jadi tidak perlu build ulang saat IP berubah.
- Kecerahan layar tetap, hemat baterai mati, aplikasi latar ditutup, tidak sedang mengecas.

## Sesi Android

```bash
# 1. buka aplikasi dari ikon di HP

# 2. Android Studio > Profiler > Home > refresh
#    package muncul dengan PID dan status "Profileable"
#    klik > Profile with low overhead > View live telemetry (untuk screenshot)

# 3. pemanasan: 3 pencarian dummy di luar daftar 33, lalu diam 30 detik

# 4. mulai sampling (240 = batas atas, bukan target)
./sample-android.sh com.example.thesis_app FL-AND-SEARCH-R1 240

# 5. jalankan 33 iterasi (lihat bagian Ritme iterasi)

# 6. Ctrl-C SEGERA setelah iterasi ke-33 selesai

# 7. hitung rata-rata
./summarize.sh data/FL-AND-SEARCH-R1.csv
```

## Sesi iOS

Rekam dengan template **Activity Monitor**. Template lain (Time Profiler,
Allocations) tidak menghasilkan tabel `sysmon-process` yang berisi `% CPU` dan
`Memory` per proses. Boleh lewat GUI Instruments, asalkan template-nya sama.

```bash
# 1. buka aplikasi dari ikon di iPhone

# 2. pemanasan: 3 pencarian dummy, diam 30 detik

# 3. rekam (jalankan 33 iterasi selama perekaman berlangsung)
xcrun xctrace record --template "Activity Monitor" \
  --device 00008020-001C682911E2002E --attach Runner \
  --time-limit 5m --output raw/FL-IOS-SEARCH-R1.trace

# Ctrl-C SEGERA setelah iterasi ke-33 selesai, jangan tunggu batas waktu habis

# 4. olah jadi CSV, lalu hitung rata-rata dengan script yang sama
./trace-average.py raw/FL-IOS-SEARCH-R1.trace --process Runner \
  --csv data/FL-IOS-SEARCH-R1.csv
./summarize.sh data/FL-IOS-SEARCH-R1.csv
```

Kalau `--attach` gagal, ganti dengan `--all-processes`; parser tetap memfilter
berdasarkan nama proses.

## Ritme iterasi

`cpu_avg` dihitung atas seluruh jendela perekaman termasuk waktu diam, jadi
setiap detik idle menekan angkanya ke bawah. Ritme yang seragam antar sesi
lebih penting daripada ritme yang lambat.

Untuk tiap kata kunci:

```
kosongkan kolom -> ketik kata kunci -> Enter -> TUNGGU hasil tampil -> jeda 2 detik
```

Menunggu hasil tampil wajib, bukan opsional. Flutter membatalkan request
pencarian yang masih berjalan saat ada pencarian baru sedangkan React Native
tidak, jadi mengetik sebelum hasil muncul mengukur perilaku pembatalan request,
bukan performa framework.

Jeda 2 detik menjaga tiap iterasi tertangkap minimal 2-3 sampel (sampling
berjalan 1 Hz) dan memberi waktu pembacaan memori stabil. Satu sesi jadi
sekitar 130 detik.

Aturan lain:

- Hentikan perekaman segera setelah iterasi ke-33. Idle di ekor rekaman
  mengencerkan `cpu_avg`.
- Jangan menggulir daftar, jangan membuka detail artikel.
- Kalau salah ketik, batalkan sesi dan ulang dari awal, jangan menambal di tengah.
- Sesi berpasangan (Flutter vs React Native pada skenario yang sama) durasinya
  harus mirip. Selisih lebih dari 15% berarti ritmenya tidak konsisten dan
  sebaiknya diulang.

Skenario sorting: cari `teknologi` sekali (tidak dihitung), lalu putar
Paling relevan -> Terbaru -> Terlama sebanyak 11 siklus = 33 iterasi.

## Skala CPU

Android Studio Profiler memakai skala 0-100%, sedangkan `top` dan Instruments
sama-sama melaporkan %CPU per-core (0-800% di Realme 6 Pro, 0-600% di iPhone XR).
Normalisasinya berjalan otomatis di kedua sisi, tidak ada yang perlu diisi manual:

- Android — `sample-android.sh` membaca jumlah core lewat `adb shell nproc`.
- iOS — `trace-average.py` membaca model perangkat dari dalam file `.trace`.

Kalau perangkatnya belum terdaftar, script berhenti dan meminta `--cores` diisi,
bukan diam-diam memakai angka yang keliru.

Untuk bab metodologi: nilai %CPU pada kedua platform dinormalisasi terhadap
jumlah core perangkat agar setara dengan skala 0-100% pada Android Studio Profiler.

## Setelah semua sesi selesai

```bash
./rekap.sh
```

Menghasilkan `data/rekap.csv` berisi 8 baris siap dipindah ke tabel skripsi.
Angka utama: **`cpu_avg`** dan **`mem_avg`**.

## Antar sesi

Tutup total Android Studio / Instruments, force-close aplikasi, istirahat
5 menit agar suhu perangkat kembali normal.

---

## Alur penggunaan

```
                Android                          iOS
                   |                              |
        sample-android.sh                 xctrace record
        (rekam 1 detik/sampel)         (Activity Monitor)
                   |                              |
                   |                     trace-average.py
                   |                    (.trace -> CSV)
                   |                              |
                   +------> data/<sesi>.csv <-----+
                                   |
                            summarize.sh
                        (rata-rata per sesi)
                                   |
                              rekap.sh
                       (8 sesi -> data/rekap.csv)
```

Kedua platform bertemu di format CSV yang sama (`detik,cpu_persen,mem_mb`),
sehingga mulai dari `summarize.sh` perhitungannya benar-benar satu jalur.

## Fungsi tiap file

**`sample-android.sh <package> <kode-sesi> [durasi]`**
Membaca `%CPU` lewat `adb shell top` dan memori PSS lewat `dumpsys meminfo`
setiap 1 detik selama sesi berjalan, lalu menulisnya ke `data/<kode-sesi>.csv`.
Nilai CPU dibagi jumlah core supaya skalanya 0-100% seperti Android Studio
Profiler. Aplikasi harus sudah berjalan sebelum script dijalankan.

**`trace-average.py <file.trace> --process <nama> [--csv <output>] [--cores N]`**
Mengekspor tabel `sysmon-process` dari file `.trace` Instruments, mengambil
kolom `% CPU` dan `Memory` (physical footprint) milik proses yang dipilih, lalu
menulisnya ke CSV dengan format yang sama seperti versi Android. Jumlah core
dibaca otomatis dari model perangkat di dalam trace; `--cores` hanya dipakai
kalau ingin menimpanya. Kalau trace direkam dengan template yang salah, script
menyebutkan tabel apa saja yang ada dan cara merekam ulang.

**`summarize.sh <file.csv> [--row]`**
Menghitung ringkasan satu sesi: `cpu_avg`, `cpu_max`, `mem_avg`, `mem_max`,
`mem_awal`, `mem_akhir`, dan `mem_growth`. Dipakai untuk CSV Android maupun iOS.
Flag `--row` mengeluarkan satu baris CSV, dipakai oleh `rekap.sh`.

**`rekap.sh`**
Menjalankan `summarize.sh --row` untuk semua CSV di `data/`, lalu menggabungkannya
menjadi `data/rekap.csv`. Kolom app, platform, dan skenario diisi otomatis dari
pola nama file, jadi penamaan kode sesi wajib mengikuti format di atas.
