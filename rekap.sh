#!/usr/bin/env bash
# Gabungkan seluruh ulangan di data/ menjadi satu tabel, satu baris per ulangan.
# Pakai: ./rekap.sh   -> tulis data/rekap.csv lalu tampilkan jumlah ulangan per sel
set -euo pipefail

OUT="data/rekap.csv"
TMP="$(mktemp)"
echo "sesi,app,platform,skenario,sampel,cpu_avg,cpu_max,cpu_min,mem_avg,mem_max,mem_min,mem_awal,mem_akhir,mem_growth" > "$TMP"

shopt -s nullglob
found=0
for f in data/*.csv; do
  case "$(basename "$f")" in
    rekap.csv|agregat.csv|uji-t.csv) continue ;;
  esac
  ./summarize.sh "$f" --row >> "$TMP"
  found=1
done
[ "$found" = 1 ] || { rm -f "$TMP"; echo "Belum ada CSV ulangan di data/"; exit 1; }

mv "$TMP" "$OUT"
echo "Tersimpan: $OUT  ($(($(wc -l < "$OUT") - 1)) ulangan)"
echo
echo "Jumlah ulangan per sel (target 33):"
awk -F, 'NR>1 {n[$2" / "$3" / "$4]++} END {for (k in n) printf "  %-38s %3d%s\n", k, n[k], (n[k]==33 ? "" : "   <- belum lengkap")}' "$OUT" | sort
echo
echo "Lanjutkan dengan: ./agregat.py"
