#!/usr/bin/env python3
"""Analisis statistik mengikuti metodologi Ahsan & Fatwanto (JOIV 2026).

Menghasilkan tiga tabel yang sepadan dengan paper rujukan:
  data/deskriptif.csv      - Mean, Standard Deviation, Margin of Error   (Tabel II)
  data/normalitas.csv      - Uji normalitas Shapiro-Wilk                 (Tabel III)
  data/uji-berpasangan.csv - Paired t-test, Wilcoxon, Cohen's d, power   (Tabel V-VII)

Data Flutter dan React Native dipasangkan berdasarkan nomor ulangan, karena
ulangan ke-NN pada kedua framework memakai kata kunci yang sama. Pemasangan ini
menghilangkan pengaruh tingkat kesulitan kata kunci dari perbandingan.

Seluruh perhitungan statistik ditulis sendiri tanpa pustaka luar.

Pakai: ./uji-statistik.py
"""
import csv
import math
import os
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
SUMBER = os.path.join(BASE, "data", "rekap.csv")
METRIK = [("cpu_avg", "CPU", "%"), ("mem_avg", "Memori", "MB")]
Z95 = 1.959964            # z untuk tingkat kepercayaan 95%
ALPHA = 0.05


# ===================================================================
# Fungsi distribusi dasar
# ===================================================================
def norm_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def norm_ppf(p):
    """Invers CDF normal baku (algoritma Acklam, galat < 1.15e-9)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p harus di antara 0 dan 1")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl, ph = 0.02425, 1 - 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        x = (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    elif p <= ph:
        q = p - 0.5
        r = q * q
        x = (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / \
            (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
    else:
        q = math.sqrt(-2 * math.log(1 - p))
        x = -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    # satu langkah penghalusan Halley
    e = norm_cdf(x) - p
    u = e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)
    return x - u / (1 + x * u / 2)


def _betacf(a, b, x, itmax=300, eps=3e-16):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d, c = (tiny if abs(d) < tiny else d), (tiny if abs(c) < tiny else c)
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        c = 1.0 + aa / c
        d, c = (tiny if abs(d) < tiny else d), (tiny if abs(c) < tiny else c)
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a, b, x):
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
    if df <= 0:
        return float("nan")
    return betainc(df / 2.0, 0.5, df / (df + t * t))


# ===================================================================
# Uji normalitas Shapiro-Wilk (Royston 1995, AS R94)
# ===================================================================
def _poly(c, x):
    return sum(k * x ** i for i, k in enumerate(c))


def shapiro_wilk(data):
    """Kembalikan (W, p). Berlaku untuk 3 <= n <= 5000."""
    x = sorted(float(v) for v in data)
    n = len(x)
    if n < 3:
        raise ValueError("Shapiro-Wilk butuh minimal 3 data")

    m = [norm_ppf((i - 0.375) / (n + 0.25)) for i in range(1, n + 1)]
    summ2 = sum(v * v for v in m)
    ssumm2 = math.sqrt(summ2)
    rsn = 1.0 / math.sqrt(n)

    c1 = [0.0, 0.221157, -0.147981, -2.071190, 4.434685, -2.706056]
    c2 = [0.0, 0.042981, -0.293762, -1.752461, 5.682633, -3.582633]

    a = [0.0] * n
    an = m[n - 1] / ssumm2 + _poly(c1, rsn)
    if n > 5:
        an1 = m[n - 2] / ssumm2 + _poly(c2, rsn)
        phi = ((summ2 - 2.0 * m[n - 1] ** 2 - 2.0 * m[n - 2] ** 2)
               / (1.0 - 2.0 * an ** 2 - 2.0 * an1 ** 2))
        a[n - 1], a[n - 2] = an, an1
        a[0], a[1] = -an, -an1
        lo, hi = 2, n - 2
    else:
        phi = (summ2 - 2.0 * m[n - 1] ** 2) / (1.0 - 2.0 * an ** 2)
        a[n - 1], a[0] = an, -an
        lo, hi = 1, n - 1
    sp = math.sqrt(phi)
    for i in range(lo, hi):
        a[i] = m[i] / sp

    rata = sum(x) / n
    ss = sum((v - rata) ** 2 for v in x)
    if ss == 0:
        return float("nan"), float("nan")
    W = sum(ai * xi for ai, xi in zip(a, x)) ** 2 / ss
    W = min(W, 1.0)

    if n == 3:
        pi6, stqr = 1.909859, 1.047198
        p = pi6 * (math.asin(math.sqrt(W)) - stqr)
        return W, min(max(p, 0.0), 1.0)

    if n <= 11:
        gma = _poly([-2.273, 0.459], n)
        w1 = -math.log(gma - math.log(1.0 - W))
        mu = _poly([0.5440, -0.39978, 0.025054, -6.714e-4], n)
        sig = math.exp(_poly([1.3822, -0.77857, 0.062767, -0.0020322], n))
    else:
        ln = math.log(n)
        w1 = math.log(1.0 - W)
        mu = _poly([-1.5861, -0.31082, -0.083751, 0.0038915], ln)
        sig = math.exp(_poly([-0.4803, -0.082676, 0.0030302], ln))

    return W, 1.0 - norm_cdf((w1 - mu) / sig)


# ===================================================================
# Uji berpasangan
# ===================================================================
def paired_t(a, b):
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    md = sum(d) / n
    sd = math.sqrt(sum((v - md) ** 2 for v in d) / (n - 1))
    if sd == 0:
        return float("nan"), n - 1, float("nan")
    t = md / (sd / math.sqrt(n))
    return t, n - 1, t_p_dua_sisi(t, n - 1)


def peringkat(v):
    """Peringkat dengan rata-rata untuk nilai kembar."""
    urut = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    kembar = []
    while i < len(urut):
        j = i
        while j + 1 < len(urut) and v[urut[j + 1]] == v[urut[i]]:
            j += 1
        rata = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[urut[k]] = rata
        if j > i:
            kembar.append(j - i + 1)
        i = j + 1
    return r, kembar


def wilcoxon(a, b):
    """Wilcoxon signed-rank, pendekatan normal dengan koreksi kontinuitas."""
    d = [x - y for x, y in zip(a, b) if x != y]
    n = len(d)
    if n == 0:
        return float("nan"), float("nan")
    r, kembar = peringkat([abs(v) for v in d])
    wp = sum(ri for ri, di in zip(r, d) if di > 0)
    wn = sum(ri for ri, di in zip(r, d) if di < 0)
    T = min(wp, wn)
    mu = n * (n + 1) / 4.0
    var = n * (n + 1) * (2 * n + 1) / 24.0 - sum(t ** 3 - t for t in kembar) / 48.0
    if var <= 0:
        return T, float("nan")
    z = (T - mu + 0.5) / math.sqrt(var)
    return T, 2.0 * norm_cdf(-abs(z))


def cohens_d(a, b):
    """Cohen's d dengan simpangan baku gabungan kedua kelompok (rumus paper)."""
    n1, n2 = len(a), len(b)
    m1, m2 = sum(a) / n1, sum(b) / n2
    s1 = math.sqrt(sum((v - m1) ** 2 for v in a) / (n1 - 1))
    s2 = math.sqrt(sum((v - m2) ** 2 for v in b) / (n2 - 1))
    sp = math.sqrt((s1 ** 2 + s2 ** 2) / 2.0)
    return (m1 - m2) / sp if sp else float("nan")


def besar_efek(d):
    d = abs(d)
    return "L" if d >= 0.8 else "M" if d >= 0.5 else "S"


def power_berpasangan(d, n):
    """Kekuatan statistik uji t berpasangan, pendekatan normal."""
    ncp = abs(d) * math.sqrt(n)
    zc = norm_ppf(1 - ALPHA / 2)
    return norm_cdf(ncp - zc) + norm_cdf(-ncp - zc)


def margin_of_error(v):
    """MoE = z * SD / sqrt(n), mengikuti rumus (3) pada paper rujukan."""
    n = len(v)
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    return m, sd, Z95 * sd / math.sqrt(n)


# ===================================================================
def main():
    if not os.path.exists(SUMBER):
        sys.exit(f"{SUMBER} belum ada. Jalankan ./rekap.sh dulu.")

    sel = defaultdict(dict)
    for r in csv.DictReader(open(SUMBER)):
        kunci = (r["app"], r["platform"], r["skenario"])
        no = int(r["sesi"].rsplit("-", 1)[1])
        for m, _, _ in METRIK:
            sel[kunci].setdefault(m, {})[no] = float(r[m])

    apps = ["Flutter", "React Native"]
    kondisi = [(p, s) for p in ("Android", "iOS") for s in ("Search", "Sorting")]

    # ---------------- Tabel II: Mean, StDev, MoE ----------------
    baris_d = []
    print("TABEL II — Mean, Standard Deviation, dan Margin of Error")
    print(f"  {'Sel':<34}{'Metrik':<8}{'n':>4}{'Mean':>10}{'StDev':>9}{'MoE':>9}"
          f"{'Mean ± MoE':>22}")
    print("  " + "-" * 96)
    for p, s in kondisi:
        for app in apps:
            for m, label, sat in METRIK:
                v = list(sel[(app, p, s)][m].values())
                mean, sd, moe = margin_of_error(v)
                baris_d.append([app, p, s, label, sat, len(v),
                                f"{mean:.4f}", f"{sd:.4f}", f"{moe:.4f}"])
                print(f"  {app+' / '+p+' / '+s:<34}{label:<8}{len(v):>4}{mean:>10.2f}"
                      f"{sd:>9.2f}{moe:>9.2f}{f'{mean:.2f} ± {moe:.2f} {sat}':>22}")
    with open(os.path.join(BASE, "data", "deskriptif.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "metrik", "satuan", "n", "mean", "stdev", "moe"])
        w.writerows(baris_d)

    # ---------------- Tabel III: normalitas ----------------
    baris_n = []
    print("\n\nTABEL III — Uji Normalitas Shapiro-Wilk")
    print("  p > 0,05 berarti data berdistribusi normal (N); p < 0,05 tidak normal (NN)")
    print(f"  {'Sel':<34}{'Metrik':<8}{'W':>9}{'p-value':>13}   keterangan")
    print("  " + "-" * 82)
    for p, s in kondisi:
        for app in apps:
            for m, label, _ in METRIK:
                v = list(sel[(app, p, s)][m].values())
                W, pv = shapiro_wilk(v)
                tag = "N" if pv > ALPHA else "NN"
                baris_n.append([app, p, s, label, f"{W:.4f}", f"{pv:.4E}", tag])
                print(f"  {app+' / '+p+' / '+s:<34}{label:<8}{W:>9.4f}{pv:>13.4E}   "
                      f"{tag} ({'normal' if tag == 'N' else 'tidak normal'})")
    with open(os.path.join(BASE, "data", "normalitas.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["app", "platform", "skenario", "metrik", "W", "p_value", "keterangan"])
        w.writerows(baris_n)

    # ---------------- Tabel V: uji berpasangan ----------------
    baris_u = []
    print("\n\nTABEL V — Paired T Test, Wilcoxon Test, Cohen's d, dan Statistical Power")
    print("  Flutter vs React Native, dipasangkan berdasarkan nomor ulangan (kata kunci sama)")
    print(f"  {'Kondisi':<20}{'Metrik':<8}{'Paired t':>12}{'p (t)':>12}{'p (Wilcoxon)':>14}"
          f"{'Cohen d':>10}{'Power':>8}   ket")
    print("  " + "-" * 96)
    for p, s in kondisi:
        for m, label, sat in METRIK:
            fl_d, rn_d = sel[("Flutter", p, s)][m], sel[("React Native", p, s)][m]
            nomor = sorted(set(fl_d) & set(rn_d))
            fl = [fl_d[i] for i in nomor]
            rn = [rn_d[i] for i in nomor]
            t, df, pt = paired_t(fl, rn)
            _, pw = wilcoxon(fl, rn)
            d = cohens_d(fl, rn)
            pwr = power_berpasangan(d, len(nomor))
            tag = "Sd" if pt < ALPHA else "NS"
            baris_u.append([p, s, label, sat, len(nomor),
                            f"{sum(fl)/len(fl):.4f}", f"{sum(rn)/len(rn):.4f}",
                            f"{t:.4f}", df, f"{pt:.4E}", f"{pw:.4E}",
                            f"{d:.4f}", besar_efek(d), f"{pwr:.4f}", tag])
            print(f"  {p+' '+s:<20}{label:<8}{t:>12.3f}{pt:>12.2E}{pw:>14.2E}"
                  f"{d:>10.2f}{pwr:>8.3f}   {tag} ({besar_efek(d)})")
    with open(os.path.join(BASE, "data", "uji-berpasangan.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["platform", "skenario", "metrik", "satuan", "n",
                    "mean_flutter", "mean_rn", "t", "df", "p_paired_t",
                    "p_wilcoxon", "cohens_d", "besar_efek", "statistical_power", "keterangan"])
        w.writerows(baris_u)

    print("\n\nKeterangan: Sd = significantly different (p < 0,05) · NS = not significant")
    print("            S = small · M = medium · L = large (Cohen, 1988)")
    print(f"\nTersimpan: data/deskriptif.csv\n           data/normalitas.csv\n"
          f"           data/uji-berpasangan.csv")


if __name__ == "__main__":
    main()
