#!/usr/bin/env bash
# Gabungkan semua sesi di data/ menjadi satu tabel rekap untuk skripsi.
# Pakai: ./rekap.sh   -> tulis data/rekap.csv dan tampilkan sebagai tabel
set -euo pipefail

OUT="data/rekap.csv"
echo "sesi,app,platform,skenario,sampel,cpu_avg,cpu_max,mem_avg,mem_max,mem_awal,mem_akhir,mem_growth" > "$OUT"

shopt -s nullglob
found=0
for f in data/*.csv; do
  [ "$(basename "$f")" = "rekap.csv" ] && continue
  ./summarize.sh "$f" --row >> "$OUT"
  found=1
done
[ "$found" = 1 ] || { echo "Belum ada CSV sesi di data/"; exit 1; }

echo "Tersimpan: $OUT"
echo
column -s, -t < "$OUT"
