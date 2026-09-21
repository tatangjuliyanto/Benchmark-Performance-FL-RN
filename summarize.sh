#!/usr/bin/env bash
# Hitung rata-rata satu sesi. Dipakai untuk CSV Android maupun iOS,
# supaya cara menghitungnya identik di kedua platform.
#
# Pakai: ./summarize.sh data/FL-AND-SEARCH-R1.csv        -> tampilan terbaca
#        ./summarize.sh data/FL-AND-SEARCH-R1.csv --row   -> satu baris CSV
set -euo pipefail
F="${1:?file csv wajib diisi}"
MODE="${2:-human}"

awk -F, -v mode="$MODE" -v file="$F" '
NR > 1 && NF >= 3 {
  n++; sc += $2; sm += $3
  if (n == 1) { c1 = $2; m1 = $3; cmax = $2; mmax = $3; cmin = $2; mmin = $3 }
  if ($2 > cmax) cmax = $2
  if ($3 > mmax) mmax = $3
  if ($2 < cmin) cmin = $2
  if ($3 < mmin) mmin = $3
  cl = $2; ml = $3
}
END {
  if (n == 0) { print "CSV kosong: " file > "/dev/stderr"; exit 1 }

  sesi = file
  sub(/.*\//, "", sesi); sub(/\.csv$/, "", sesi)

  if (mode == "--row") {
    split(sesi, p, "-")
    app  = (p[1] == "FL") ? "Flutter" : (p[1] == "RN") ? "React Native" : p[1]
    plat = (p[2] == "AND") ? "Android" : (p[2] == "IOS") ? "iOS" : p[2]
    skn  = (p[3] == "SEARCH") ? "Search" : (p[3] == "SORT") ? "Sorting" : p[3]
    printf "%s,%s,%s,%s,%d,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n",
           sesi, app, plat, skn, n, sc/n, cmax, cmin, sm/n, mmax, mmin, m1, ml, ml - m1
  } else {
    printf "sesi        : %s\n", sesi
    printf "sampel      : %d detik\n\n", n
    printf "cpu_avg     : %.2f %%      <- angka utama\n", sc/n
    printf "cpu_max     : %.2f %%\n", cmax
    printf "cpu_min     : %.2f %%\n\n", cmin
    printf "mem_avg     : %.2f MB     <- angka utama\n", sm/n
    printf "mem_max     : %.2f MB\n", mmax
    printf "mem_min     : %.2f MB\n", mmin
    printf "mem_awal    : %.2f MB\n", m1
    printf "mem_akhir   : %.2f MB\n", ml
    printf "mem_growth  : %.2f MB\n", ml - m1
  }
}' "$F"
