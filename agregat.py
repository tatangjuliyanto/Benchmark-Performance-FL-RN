#!/usr/bin/env python3
"""Agregasi 33 ulangan per sel menjadi statistik siap laporan.

Membaca data/rekap.csv (satu baris per ulangan) lalu menghasilkan:
  data/agregat.csv  - rata-rata, simpangan baku, dan selang kepercayaan 95% per sel
  data/uji-t.csv    - uji t Welch Flutter vs React Native per platform & skenario

Pakai: ./agregat.py
"""
import csv
import math
import os
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
SUMBER = os.path.join(BASE, "data", "rekap.csv")


# --------------------------------------------------------------------------
# Distribusi t tanpa dependensi eksternal (fungsi beta tak lengkap,
# pecahan berlanjut Numerical Recipes).
# --------------------------------------------------------------------------
def _betacf(a, b, x, itmax=300, eps=3e-16):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        if abs(d) < tiny:
            d = tiny
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        if abs(d) < tiny:
            d = tiny
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a, b, x):
    """Fungsi beta tak lengkap ter-regularisasi I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lb = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
          + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1.0 - x) / b


def t_p_dua_sisi(t, df):
    """Nilai p dua sisi untuk statistik t dengan derajat bebas df."""
    if df <= 0:
        return float("nan")
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def t_kritis(df, keyakinan=0.95):
    """Nilai t kritis dua sisi, dicari dengan bagi dua."""
    target = 1.0 - keyakinan
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if t_p_dua_sisi(mid, df) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --------------------------------------------------------------------------
def ringkas(nilai):
    n = len(nilai)
    mean = sum(nilai) / n
    if n < 2:
        return n, mean, 0.0, mean, mean
    var = sum((v - mean) ** 2 for v in nilai) / (n - 1)
    sd = math.sqrt(var)
    margin = t_kritis(n - 1) * sd / math.sqrt(n)
    return n, mean, sd, mean - margin, mean + margin


def welch(a, b):
    """Uji t Welch. Kembalikan (t, df, p, cohens_d)."""
    n1, n2 = len(a), len(b)
    m1, m2 = sum(a) / n1, sum(b) / n2
    v1 = sum((v - m1) ** 2 for v in a) / (n1 - 1)
    v2 = sum((v - m2) ** 2 for v in b) / (n2 - 1)
    se = math.sqrt(v1 / n1 + v2 / n2)
    if se == 0:
        return float("nan"), float("nan"), float("nan"), float("nan")
    t = (m1 - m2) / se
    df = (v1 / n1 + v2 / n2) ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    sp = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
    d = (m1 - m2) / sp if sp else float("nan")
    return t, df, t_p_dua_sisi(t, df), d


def besar_efek(d):
    d = abs(d)
    if d < 0.2:
        return "diabaikan"
    if d < 0.5:
        return "kecil"
    if d < 0.8:
        return "sedang"
    return "besar"


# --------------------------------------------------------------------------
def main():
    if not os.path.exists(SUMBER):
        sys.exit(f"{SUMBER} belum ada. Jalankan ./rekap.sh dulu.")

    sel = defaultdict(lambda: {"cpu_avg": [], "cpu_max": [], "mem_avg": [], "mem_max": []})
    for row in csv.DictReader(open(SUMBER)):
        kunci = (row["app"], row["platform"], row["skenario"])
        for m in ("cpu_avg", "cpu_max", "mem_avg", "mem_max"):
            sel[kunci][m].append(float(row[m]))

    if not sel:
        sys.exit("rekap.csv kosong.")

    # ---- agregat per sel ----
    out_ag = os.path.join(BASE, "data", "agregat.csv")
    with open(out_ag, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "n",
                    "cpu_mean", "cpu_sd", "cpu_ci95_bawah", "cpu_ci95_atas",
                    "mem_mean", "mem_sd", "mem_ci95_bawah", "mem_ci95_atas"])
        print(f"{'Sel':<38} {'n':>3} {'CPU rata-rata (%)':>26} {'Memori rata-rata (MB)':>28}")
        print("-" * 98)
        for kunci in sorted(sel):
            app, plat, skn = kunci
            nc, mc, sc, lc, hc = ringkas(sel[kunci]["cpu_avg"])
            nm, mm, sm, lm, hm = ringkas(sel[kunci]["mem_avg"])
            _, mxc, _, _, _ = ringkas(sel[kunci]["cpu_max"])
            _, mxm, _, _, _ = ringkas(sel[kunci]["mem_max"])
            w.writerow([app, plat, skn, nc,
                        f"{mc:.2f}", f"{sc:.2f}", f"{lc:.2f}", f"{hc:.2f}",
                        f"{mm:.2f}", f"{sm:.2f}", f"{lm:.2f}", f"{hm:.2f}"])
            label = f"{app} / {plat} / {skn}"
            print(f"{label:<38} {nc:>3} "
                  f"{mc:>8.2f} ± {sc:<5.2f} [{lc:5.2f}, {hc:5.2f}] "
                  f"{mm:>9.2f} ± {sm:<6.2f} [{lm:6.2f}, {hm:6.2f}]")

    # ---- uji t Flutter vs React Native ----
    out_t = os.path.join(BASE, "data", "uji-t.csv")
    baris = []
    for plat in ("Android", "iOS"):
        for skn in ("Search", "Sorting"):
            fl = sel.get(("Flutter", plat, skn))
            rn = sel.get(("React Native", plat, skn))
            if not fl or not rn or len(fl["cpu_avg"]) < 2 or len(rn["cpu_avg"]) < 2:
                continue
            for metrik, satuan in (("cpu_avg", "%"), ("mem_avg", "MB")):
                a, b = fl[metrik], rn[metrik]
                t, df, p, d = welch(a, b)
                ma, mb = sum(a) / len(a), sum(b) / len(b)
                baris.append([plat, skn, metrik, satuan, len(a), len(b),
                              f"{ma:.2f}", f"{mb:.2f}", f"{mb - ma:+.2f}",
                              f"{t:.3f}", f"{df:.1f}",
                              "<0.001" if p < 0.001 else f"{p:.4f}",
                              f"{d:.2f}", besar_efek(d),
                              "ya" if p < 0.05 else "tidak"])

    if baris:
        with open(out_t, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["platform", "skenario", "metrik", "satuan", "n_flutter", "n_rn",
                        "mean_flutter", "mean_rn", "selisih", "t", "df", "p",
                        "cohens_d", "besar_efek", "signifikan_p05"])
            w.writerows(baris)

        print(f"\n{'Uji t Welch — Flutter vs React Native':<98}")
        print("-" * 98)
        print(f"{'Platform':<10} {'Skenario':<9} {'Metrik':<9} {'Flutter':>9} {'RN':>9} "
              f"{'t':>8} {'df':>7} {'p':>9} {'d':>7} {'efek':<10} {'signifikan':<10}")
        for r in baris:
            print(f"{r[0]:<10} {r[1]:<9} {r[2]:<9} {r[6]:>9} {r[7]:>9} "
                  f"{r[9]:>8} {r[10]:>7} {r[11]:>9} {r[12]:>7} {r[13]:<10} {r[14]:<10}")
        print(f"\nTersimpan: {out_ag}\n           {out_t}")
    else:
        print(f"\nTersimpan: {out_ag}")
        print("Uji t dilewati: tiap sel butuh minimal 2 ulangan pada kedua framework.")


if __name__ == "__main__":
    main()
