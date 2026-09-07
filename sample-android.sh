#!/usr/bin/env bash
# Rekam CPU & memori aplikasi Android tiap 1 detik ke data/<sesi>.csv
#
# Pakai: ./sample-android.sh <package> <kode-sesi> [durasi-detik]
# Contoh: ./sample-android.sh com.example.thesis_app FL-AND-SEARCH-R1 480
set -euo pipefail

PKG="${1:?package wajib diisi, mis. com.example.thesis_app}"
SESI="${2:?kode sesi wajib diisi, mis. FL-AND-SEARCH-R1}"
DUR="${3:-480}"

mkdir -p data
OUT="data/${SESI}.csv"
CORES=$(adb shell nproc | tr -d '\r')

PID=$(adb shell pidof "$PKG" | tr -d '\r' | awk '{print $1}')
[ -n "$PID" ] || { echo "Aplikasi $PKG belum jalan. Buka dulu dari ikon di HP."; exit 1; }

echo "detik,cpu_persen,mem_mb" > "$OUT"
echo "Merekam $PKG (pid $PID, $CORES core) -> $OUT selama ${DUR}s"
echo "Mulai jalankan 33 iterasi sekarang. Ctrl-C untuk berhenti lebih awal."

for ((t = 1; t <= DUR; t++)); do
  raw=$(adb shell "top -n 1 -b -p $PID -o %CPU" 2>/dev/null | tail -1 | tr -d '\r' | awk '{print $1}')
  pss=$(adb shell dumpsys meminfo "$PID" 2>/dev/null | awk '/TOTAL PSS:/{print $3; exit}' | tr -d '\r')
  # top melaporkan 0-800% pada 8 core; dibagi jumlah core agar skalanya
  # 0-100% seperti grafik Android Studio Profiler.
  cpu=$(awk -v c="${raw:-0}" -v n="$CORES" 'BEGIN{printf "%.2f", (c+0)/n}')
  mem=$(awk -v k="${pss:-0}" 'BEGIN{printf "%.2f", (k+0)/1024}')
  printf '%d,%s,%s\n' "$t" "$cpu" "$mem" >> "$OUT"
  printf '\r  detik %4d/%d   cpu %6s%%   mem %8s MB' "$t" "$DUR" "$cpu" "$mem"
  sleep 1
done

printf '\n\nSelesai. Hitung rata-rata: ./summarize.sh %s\n' "$OUT"
