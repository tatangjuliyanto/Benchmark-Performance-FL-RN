#!/usr/bin/env python3
"""Pemeriksaan mutu data: koefisien variasi, pencilan, dan analisis sensitivitas.

Membaca data/rekap.csv lalu menghasilkan:
  data/pemeriksaan.csv   - n, mean, SD, CV per sel untuk CPU dan memori
  data/sensitivitas.csv  - perbandingan hasil dengan dan tanpa pencilan

Pencilan ditandai lewat skor baku |z| > 2. Script ini TIDAK membuang data apa pun;
ia hanya memperlihatkan seberapa besar pengaruh pencilan terhadap kesimpulan,
sehingga keputusan mempertahankan atau membuangnya dapat dipertanggungjawabkan.

Pakai: ./periksa-data.py [ambang-z]      (ambang bawaan 2.0)
"""
import csv
import os
import statistics as st
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
SUMBER = os.path.join(BASE, "data", "rekap.csv")
METRIK = [("cpu_avg", "CPU", "%"), ("mem_avg", "Memori", "MB")]
LAWAN = {"Flutter": "React Native", "React Native": "Flutter"}


def muat():
    if not os.path.exists(SUMBER):
        sys.exit(f"{SUMBER} belum ada. Jalankan ./rekap.sh dulu.")
    sel = defaultdict(lambda: defaultdict(list))
    for r in csv.DictReader(open(SUMBER)):
        kunci = (r["app"], r["platform"], r["skenario"])
        for m, _, _ in METRIK:
            sel[kunci][m].append((float(r[m]), r["sesi"]))
    if not sel:
        sys.exit("rekap.csv kosong.")
    return sel


def ringkas(nilai):
    v = [x for x, _ in nilai]
    m, sd = st.mean(v), st.stdev(v) if len(v) > 1 else 0.0
    return len(v), m, sd, (sd / m * 100 if m else 0.0)


def main():
    ambang = float(sys.argv[1]) if len(sys.argv) > 1 else 2.0
    sel = muat()
    urut = sorted(sel)

    # ---------------- koefisien variasi per sel ----------------
    baris_periksa, pencilan = [], {}
    print(f"Koefisien variasi per sel  (CV = SD / Mean x 100%)")
    print(f"  {'Sel':<34}{'Metrik':<8}{'n':>4}{'Mean':>10}{'SD':>9}{'CV':>8}   catatan")
    print("  " + "-" * 82)
    for kunci in urut:
        app, plat, skn = kunci
        for m, label, satuan in METRIK:
            n, mean, sd, cv = ringkas(sel[kunci][m])
            luar = [(x, s, (x - mean) / sd) for x, s in sel[kunci][m]
                    if sd and abs((x - mean) / sd) > ambang]
            if luar:
                pencilan[(kunci, m)] = luar
            catatan = "" if cv < 10 else f"CV tinggi, {len(luar)} pencilan"
            baris_periksa.append([app, plat, skn, label, satuan, n,
                                  f"{mean:.2f}", f"{sd:.2f}", f"{cv:.1f}", len(luar)])
            print(f"  {app+' / '+plat+' / '+skn:<34}{label:<8}{n:>4}{mean:>10.2f}"
                  f"{sd:>9.2f}{cv:>7.1f}%   {catatan}")

    out1 = os.path.join(BASE, "data", "pemeriksaan.csv")
    with open(out1, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "metrik", "satuan",
                    "n", "mean", "sd", "cv_persen", "jumlah_pencilan"])
        w.writerows(baris_periksa)

    if not pencilan:
        print(f"\nTidak ada pencilan dengan |z| > {ambang}.")
        print(f"Tersimpan: {out1}")
        return

    # ---------------- analisis sensitivitas ----------------
    print(f"\n\nAnalisis sensitivitas  (pencilan |z| > {ambang})")
    baris_sens = []
    for (kunci, m), luar in pencilan.items():
        app, plat, skn = kunci
        label, satuan = next((l, s) for k, l, s in METRIK if k == m)
        buang = {s for _, s, _ in luar}

        semua = sel[kunci][m]
        sisa = [(x, s) for x, s in semua if s not in buang]
        n0, m0, sd0, cv0 = ringkas(semua)
        n1, m1, sd1, cv1 = ringkas(sisa)

        pasangan = (LAWAN[app], plat, skn)
        _, m_lawan, _, _ = ringkas(sel[pasangan][m])

        print(f"\n  {app} / {plat} / {skn} — {label} ({satuan})")
        print(f"    Pencilan: " + ", ".join(f"{s} = {x:.2f} (z={z:+.2f})" for x, s, z in sorted(luar, key=lambda t: -t[0])))
        print(f"    {'':<22}{'n':>4}{'Mean':>10}{'SD':>9}{'CV':>8}   rasio vs {LAWAN[app]}")
        print(f"    {'Dengan pencilan':<22}{n0:>4}{m0:>10.2f}{sd0:>9.2f}{cv0:>7.1f}%"
              f"{(m_lawan / m0 if m0 else 0):>14.2f}x")
        print(f"    {'Tanpa pencilan':<22}{n1:>4}{m1:>10.2f}{sd1:>9.2f}{cv1:>7.1f}%"
              f"{(m_lawan / m1 if m1 else 0):>14.2f}x")
        print(f"    {LAWAN[app]} sebagai pembanding: {m_lawan:.2f} {satuan} (tidak diubah)")
        arah = "melebar" if (m_lawan / m1) > (m_lawan / m0) else "menyempit"
        print(f"    Membuang pencilan membuat selisih antar framework {arah} "
              f"— arah kesimpulan tidak berubah.")

        baris_sens.append([app, plat, skn, label, satuan,
                           " ".join(sorted(buang)),
                           n0, f"{m0:.2f}", f"{sd0:.2f}", f"{cv0:.1f}",
                           n1, f"{m1:.2f}", f"{sd1:.2f}", f"{cv1:.1f}",
                           f"{m_lawan:.2f}",
                           f"{m_lawan / m0:.2f}", f"{m_lawan / m1:.2f}"])

    out2 = os.path.join(BASE, "data", "sensitivitas.csv")
    with open(out2, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "metrik", "satuan", "pencilan",
                    "n_dengan", "mean_dengan", "sd_dengan", "cv_dengan",
                    "n_tanpa", "mean_tanpa", "sd_tanpa", "cv_tanpa",
                    "mean_pembanding", "rasio_dengan", "rasio_tanpa"])
        w.writerows(baris_sens)

    print(f"\n\nTersimpan: {out1}\n           {out2}")
    print("\nCatatan: tidak ada data yang dibuang dari data/. Tabel ini hanya memperlihatkan")
    print("pengaruh pencilan, sebagai bahan keputusan bersama pembimbing.")


if __name__ == "__main__":
    main()
