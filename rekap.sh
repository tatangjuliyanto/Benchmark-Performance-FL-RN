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

# versi Excel agar mudah dibuka tanpa masalah pemisah desimal
python3 - "$OUT" <<'PY'
import csv, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[0])) or ".")
from tulis_xlsx import Sheet, tulis_xlsx

JUDUL = ["Run Code", "Framework", "Platform", "Scenario", "Measurement Duration (s)",
         "CPU Mean (%)", "CPU Max (%)", "CPU Min (%)", "Memory Mean (MB)",
         "Memory Max (MB)", "Memory Min (MB)", "Memory Start (MB)",
         "Memory End (MB)", "Memory Growth (MB)"]
urut_p = {"Android": 0, "iOS": 1}
urut_s = {"Search": 0, "Sorting": 1}
urut_a = {"Flutter": 0, "React Native": 1}

rows = list(csv.reader(open(sys.argv[1])))[1:]
rows.sort(key=lambda r: (urut_p[r[2]], urut_s[r[3]], urut_a[r[1]], int(r[0].rsplit("-", 1)[1])))
isi = [[r[0], r[1], r[2], r[3], int(r[4])] + [float(x) for x in r[5:]] for r in rows]

tulis_xlsx("data/Rekap.xlsx", [Sheet(
    "Rekap", JUDUL, isi,
    [20, 14, 11, 11, 15, 12, 11, 11, 14, 13, 13, 14, 13, 15],
    ["Satu baris = satu ulangan. Measurement Duration adalah panjang jendela perekaman dalam detik,",
     "bukan waktu tanggap pencarian; jendela mencakup periode diam sebelum dan sesudah operasi.",
     "CPU Min bernilai 0 pada sebagian besar ulangan karena aplikasi memang diam pada periode itu.",
     "Nilai %CPU dinormalisasi terhadap jumlah core perangkat (Realme 6 Pro 8 core, iPhone XR 6 core)."],
    "Rekapitulasi 264 Ulangan")])
print("           data/Rekap.xlsx")
PY

echo
echo "Lanjutkan dengan: ./uji-statistik.py"
