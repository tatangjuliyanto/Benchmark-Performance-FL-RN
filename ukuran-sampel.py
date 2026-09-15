#!/usr/bin/env python3
"""Pembenaran jumlah ulangan (n = 33) untuk desain eksperimen.

Formula Yamane n = N/(1+Ne^2) tidak dapat dipakai di sini karena menuntut
populasi terhingga N yang dapat didaftar, sedangkan pengukuran performa adalah
proses yang dapat diulang tanpa batas. Padanannya untuk data kontinu adalah
pendekatan presisi: berapa ulangan yang dibutuhkan agar rata-rata memiliki
margin of error tertentu.

Menghasilkan:
  data/ukuran-sampel.csv  - presisi tercapai dan kebutuhan n per sel

Pakai: ./ukuran-sampel.py
"""
import csv
import math
import os
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import agregat  # noqa: E402  - pakai ulang distribusi t yang sudah diverifikasi

SUMBER = os.path.join(BASE, "data", "rekap.csv")

# Parameter baku penelitian
KEYAKINAN = 0.95
ALPHA = 0.05
DAYA = 0.80


def z_kuantil(p):
    """Kuantil sebaran normal baku, dicari dengan bagi dua atas fungsi galat."""
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def margin_of_error(sd, n):
    """Setengah lebar selang kepercayaan 95% untuk rata-rata."""
    return agregat.t_kritis(n - 1, KEYAKINAN) * sd / math.sqrt(n)


def n_untuk_presisi(sd, mean, presisi_relatif):
    """Ulangan minimum agar margin of error <= presisi_relatif x rata-rata.

    Diiterasi karena nilai t kritis bergantung pada n itu sendiri.
    """
    if mean == 0:
        return float("nan")
    target = abs(presisi_relatif * mean)
    n = 2
    for _ in range(100):
        n_baru = max(2, math.ceil((agregat.t_kritis(n - 1, KEYAKINAN) * sd / target) ** 2))
        if n_baru == n:
            return n
        n = n_baru
    return n


def n_untuk_daya(d):
    """Ulangan per kelompok agar uji t dua sampel mencapai daya 80%.

    Pendekatan normal baku: n = 2 (z_alpha/2 + z_beta)^2 / d^2.
    """
    if not d or math.isnan(d):
        return float("nan")
    z_a = z_kuantil(1 - ALPHA / 2)
    z_b = z_kuantil(DAYA)
    return max(2, math.ceil(2 * (z_a + z_b) ** 2 / d ** 2))


def main():
    if not os.path.exists(SUMBER):
        sys.exit(f"{SUMBER} belum ada. Jalankan ./rekap.sh dulu.")

    sel = defaultdict(lambda: {"cpu_avg": [], "mem_avg": []})
    for row in csv.DictReader(open(SUMBER)):
        kunci = (row["app"], row["platform"], row["skenario"])
        for m in ("cpu_avg", "mem_avg"):
            sel[kunci][m].append(float(row[m]))

    if not sel:
        sys.exit("rekap.csv kosong.")

    baris = []
    print("PRESISI YANG DICAPAI DENGAN JUMLAH ULANGAN SAAT INI")
    print("-" * 100)
    print(f"{'Sel':<34} {'Metrik':<8} {'n':>3} {'rata-rata':>10} {'SD':>8} "
          f"{'margin of error':>17} {'presisi relatif':>16}")
    for kunci in sorted(sel):
        app, plat, skn = kunci
        for metrik, satuan in (("cpu_avg", "%"), ("mem_avg", "MB")):
            nilai = sel[kunci][metrik]
            n = len(nilai)
            if n < 2:
                continue
            mean = sum(nilai) / n
            sd = math.sqrt(sum((v - mean) ** 2 for v in nilai) / (n - 1))
            e = margin_of_error(sd, n)
            rel = e / mean if mean else float("nan")
            n10 = n_untuk_presisi(sd, mean, 0.10)
            n05 = n_untuk_presisi(sd, mean, 0.05)
            baris.append([app, plat, skn, metrik, satuan, n,
                          f"{mean:.2f}", f"{sd:.2f}", f"{e:.3f}", f"{rel * 100:.1f}",
                          n10, n05])
            label = f"{app} / {plat} / {skn}"
            print(f"{label:<34} {metrik:<8} {n:>3} {mean:>10.2f} {sd:>8.2f} "
                  f"{'±' + format(e, '.3f') + ' ' + satuan:>17} {'±' + format(rel * 100, '.1f') + '%':>16}")

    print()
    print("ULANGAN MINIMUM YANG DIBUTUHKAN UNTUK PRESISI TERTENTU")
    print("-" * 100)
    print(f"{'Sel':<34} {'Metrik':<8} {'untuk ±10%':>12} {'untuk ±5%':>12} {'dipakai':>9} {'status':<12}")
    for r in baris:
        label = f"{r[0]} / {r[1]} / {r[2]}"
        cukup = "memadai" if r[5] >= r[11] else ("memadai ±10%" if r[5] >= r[10] else "kurang")
        print(f"{label:<34} {r[3]:<8} {r[10]:>12} {r[11]:>12} {r[5]:>9} {cukup:<12}")

    # ---- daya uji untuk perbandingan antar framework ----
    print()
    print("DAYA UJI PERBANDINGAN FLUTTER vs REACT NATIVE")
    print("-" * 100)
    print(f"{'Platform':<10} {'Skenario':<9} {'Metrik':<8} {'Cohen d':>9} "
          f"{'n minimum daya 80%':>20} {'n dipakai':>10} {'status':<12}")
    daya_baris = []
    for plat in ("Android", "iOS"):
        for skn in ("Search", "Sorting"):
            fl = sel.get(("Flutter", plat, skn))
            rn = sel.get(("React Native", plat, skn))
            if not fl or not rn:
                continue
            for metrik in ("cpu_avg", "mem_avg"):
                a, b = fl[metrik], rn[metrik]
                if len(a) < 2 or len(b) < 2:
                    continue
                _, _, _, d = agregat.welch(a, b)
                perlu = n_untuk_daya(d)
                status = "memadai" if len(a) >= perlu else "kurang"
                daya_baris.append([plat, skn, metrik, f"{d:.2f}", perlu, len(a), status])
                print(f"{plat:<10} {skn:<9} {metrik:<8} {d:>9.2f} "
                      f"{perlu:>20} {len(a):>10} {status:<12}")

    out = os.path.join(BASE, "data", "ukuran-sampel.csv")
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "metrik", "satuan", "n",
                    "mean", "sd", "margin_of_error", "presisi_relatif_persen",
                    "n_untuk_presisi_10persen", "n_untuk_presisi_5persen"])
        w.writerows(baris)
        if daya_baris:
            w.writerow([])
            w.writerow(["platform", "skenario", "metrik", "cohens_d",
                        "n_minimum_daya80", "n_dipakai", "status"])
            w.writerows(daya_baris)

    print(f"\nTersimpan: {out}")


if __name__ == "__main__":
    main()
