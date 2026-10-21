#!/usr/bin/env python3
"""Analisis statistik mengikuti metodologi Ahsan & Fatwanto (JOIV 2026).

Menulis data/Analisis-Statistik_program.xlsx dengan lima sheet:
    Rumus           - rumus dan kegunaan tiap istilah
    Deskriptif      - Mean, Standard Deviation, Margin of Error       (Tabel II)
    Normalitas      - Uji normalitas Shapiro-Wilk                     (Tabel III)
    Boxplot         - ringkasan lima angka dan pencilan               (Gambar 4-6)
    Uji Berpasangan - uji t berpasangan atau Wilcoxon, ukuran efek    (Tabel V)

Berkas keluaran sengaja dipisah dari data/Analisis-Statistik.xlsx, yaitu
workbook yang sudah disunting manual dan diverifikasi dengan SPSS, supaya
menjalankan skrip ini tidak menimpanya.

Uji berpasangan dipilih per pasangan dari hasil Shapiro-Wilk, sama dengan
sheet "Uji Berpasangan" yang telah diverifikasi silang dengan SPSS:
  - kedua kelompok normal (P)  -> uji t berpasangan, ukuran efek Cohen's d_z
    (rata-rata selisih / SD selisih), statistical power;
  - salah satu tidak normal (NP) -> Wilcoxon signed-rank, Z asimtotik dengan
    koreksi ties dan tanpa koreksi kontinuitas, ukuran efek r = |Z| / akar(N).
Korelasi tidak dihitung lagi (Revisi 5: korelasi tidak dibutuhkan).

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

from tulis_xlsx import Sheet, tulis_xlsx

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


def t_kritis(df, alpha=ALPHA):
    """Nilai t dua sisi (mis. t 0,975 untuk alpha 0,05), dicari dengan bisection."""
    lo, hi = 0.0, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_p_dua_sisi(mid, df) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def selisih_berpasangan(a, b):
    """Rata-rata, SD, dan selang kepercayaan 95% selisih (Flutter - React Native)."""
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    md = sum(d) / n
    sd = math.sqrt(sum((v - md) ** 2 for v in d) / (n - 1))
    tk = t_kritis(n - 1)
    return md, sd, md - tk * sd / math.sqrt(n), md + tk * sd / math.sqrt(n)


def wilcoxon(a, b):
    """Wilcoxon signed-rank sama dengan SPSS: Z asimtotik, koreksi ties, tanpa koreksi kontinuitas.

    Selisih nol dibuang. Selisih dibulatkan ke 10 desimal agar nilai kembar (ties) tidak
    luput karena galat pembulatan floating point (mis. 4,64 - 1,08 vs 5,12 - 1,56).
    Kembalikan (T, Z, p dua sisi, N pasangan yang dipakai)."""
    d = [round(x - y, 10) for x, y in zip(a, b)]
    d = [v for v in d if v != 0]
    n = len(d)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), 0
    r, kembar = peringkat([abs(v) for v in d])
    wp = sum(ri for ri, di in zip(r, d) if di > 0)
    wn = sum(ri for ri, di in zip(r, d) if di < 0)
    T = min(wp, wn)
    mu = n * (n + 1) / 4.0
    var = n * (n + 1) * (2 * n + 1) / 24.0 - sum(t ** 3 - t for t in kembar) / 48.0
    if var <= 0:
        return T, float("nan"), float("nan"), n
    z = (T - mu) / math.sqrt(var)
    return T, z, 2.0 * norm_cdf(-abs(z)), n


def cohens_dz(a, b):
    """Cohen's d_z untuk data berpasangan: rata-rata selisih dibagi SD selisih (Lakens, 2013)."""
    md, sd, _, _ = selisih_berpasangan(a, b)
    return md / sd if sd else float("nan")


def kategori_efek(nilai, jenis):
    """Kategori Cohen (1988): d -> 0,2/0,5/0,8; r -> 0,1/0,3/0,5. '-' bila di bawah kecil."""
    x = abs(nilai)
    batas = (0.2, 0.5, 0.8) if jenis == "d" else (0.1, 0.3, 0.5)
    if x >= batas[2]:
        return "L"
    if x >= batas[1]:
        return "M"
    return "S" if x >= batas[0] else "-"


def power_berpasangan(d, n):
    """Statistical power uji t berpasangan (post hoc), sama dengan rumus Excel:
    NORM.S.DIST(|d_z| * akar(n) - NORM.S.INV(0,975))."""
    return norm_cdf(abs(d) * math.sqrt(n) - norm_ppf(1 - ALPHA / 2))


def margin_of_error(v):
    """MoE = z * SD / sqrt(n), mengikuti rumus (3) pada paper rujukan."""
    n = len(v)
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    return m, sd, Z95 * sd / math.sqrt(n)


# ===================================================================
# Ringkasan lima angka
# ===================================================================
def kuartil(v, q):
    """Persentil dengan interpolasi linear, sama dengan QUARTILE.INC Excel."""
    x = sorted(v)
    if len(x) == 1:
        return x[0]
    pos = (len(x) - 1) * q
    bawah = int(math.floor(pos))
    atas = min(bawah + 1, len(x) - 1)
    return x[bawah] + (pos - bawah) * (x[atas] - x[bawah])


def lima_angka(v):
    """Kembalikan (min, Q1, median, Q3, max, IQR, batas bawah, batas atas, pencilan)."""
    q1, q2, q3 = kuartil(v, 0.25), kuartil(v, 0.50), kuartil(v, 0.75)
    iqr = q3 - q1
    bb, ba = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    pencilan = [x for x in v if x < bb or x > ba]
    return min(v), q1, q2, q3, max(v), iqr, bb, ba, pencilan


# ===================================================================
# Sheet panduan rumus
# ===================================================================
def sheet_rumus(c):
    """c = contoh angka nyata dari sel Flutter / Android / Search."""
    baris = [
        ["Deskriptif", "n", "n", "banyaknya ulangan dalam satu sel",
         "Jumlah pengukuran independen yang dirata-ratakan.", f"{c['n']}"],
        ["Deskriptif", "Mean", "x̄", "x̄ = Σxᵢ / n",
         "Nilai rata-rata; inilah angka utama yang dilaporkan.", f"{c['mean']:.4f} %"],
        ["Deskriptif", "Standard Deviation", "SD",
         "SD = √( Σ(xᵢ − x̄)² / (n − 1) )",
         "Seberapa tersebar hasil antar ulangan; kecil berarti pengukuran konsisten.",
         f"{c['sd']:.4f} %"],
        ["Deskriptif", "Margin of Error", "MoE",
         "MoE = z × SD / √n,  z = 1,959964 untuk 95%",
         "Seberapa presisi rata-ratanya; ditulis sebagai Mean ± MoE.",
         f"{c['moe']:.4f} %  →  {c['mean']:.2f} ± {c['moe']:.2f} %"],
        ["Deskriptif", "Maximum / Minimum", "maks / min",
         "nilai terbesar dan terkecil di antara n ulangan",
         "Kondisi terberat dan teringan yang benar-benar terjadi.",
         f"{c['maks']:.2f} % / {c['min']:.2f} %"],

        ["Normalitas", "Statistik Shapiro-Wilk", "W",
         "W = (Σ aᵢ·x₍ᵢ₎)² / Σ(xᵢ − x̄)²",
         "Seberapa dekat sebaran data dengan kurva normal; makin dekat 1 makin normal.",
         f"{c['W']:.4f}"],
        ["Normalitas", "Nilai p", "p", "peluang memperoleh W sekecil itu bila data normal",
         "Penentu keputusan: p > 0,05 normal (N), p < 0,05 tidak normal (NN).",
         f"{c['pW']:.4f} → NN"],

        ["Boxplot", "Kuartil", "Q1, Median, Q3",
         "nilai pada persentil ke-25, ke-50, dan ke-75",
         "Membagi data jadi empat bagian sama banyak untuk melihat bentuk sebaran.",
         f"{c['q1']:.2f} / {c['med']:.2f} / {c['q3']:.2f} %"],
        ["Boxplot", "Jangkauan antar-kuartil", "IQR", "IQR = Q3 − Q1",
         "Rentang tengah 50% data; ukuran sebaran yang tidak terganggu pencilan.",
         f"{c['iqr']:.2f} %"],
        ["Boxplot", "Batas pencilan", "—",
         "Bawah = Q1 − 1,5×IQR ; Atas = Q3 + 1,5×IQR",
         "Garis pemisah; nilai di luarnya dihitung sebagai pencilan (kriteria Tukey).",
         f"{c['bb']:.2f} % s/d {c['ba']:.2f} %"],

        ["Uji Berpasangan", "Selisih pasangan", "dᵢ", "dᵢ = xᵢ − yᵢ (Flutter − React Native)",
         "Selisih Flutter dan React Native pada kata kunci yang sama.",
         "dihitung untuk 33 pasangan"],
        ["Uji Berpasangan", "Pemilihan uji", "P / NP",
         "P bila kedua kelompok normal (Shapiro-Wilk p > 0,05); selain itu NP",
         "P diuji dengan uji t berpasangan; NP diuji dengan Wilcoxon signed-rank.",
         f"{c['kelompok']} → {c['uji']}"],
        ["Uji Berpasangan", "Statistik t", "t", "t = d̄ / (SD_d / √n),  df = n − 1",
         "Besarnya rata-rata selisih dibanding sebarannya (dipakai untuk kelompok P).",
         f"t({c['df']}) = {c['t']:.3f}"],
        ["Uji Berpasangan", "Selang kepercayaan 95%", "CI",
         "d̄ ± t₀,₉₇₅;df × SD_d / √n",
         "Rentang yang memuat rata-rata selisih populasi; signifikan bila tidak memuat nol.",
         f"{c['ci_bawah']:.3f} s/d {c['ci_atas']:.3f} %"],
        ["Uji Berpasangan", "Wilcoxon signed-rank", "Z",
         "Z = (T − n(n+1)/4) / √(n(n+1)(2n+1)/24 − Σ(t³ − t)/48),  T = min(W⁺, W⁻)",
         "Uji tanpa syarat normal (dipakai untuk kelompok NP); asimtotik, koreksi ties, "
         "tanpa koreksi kontinuitas, sama dengan SPSS.",
         f"Z = {c['z']:.3f}; p = {c['pw']:.3E}"],
        ["Uji Berpasangan", "Cohen's d_z", "d_z", "d_z = d̄ / SD_d",
         "Ukuran efek uji t berpasangan: 0,2 kecil · 0,5 sedang · 0,8 besar (Cohen, 1988).",
         f"{c['dz']:.3f}"],
        ["Uji Berpasangan", "Ukuran efek r", "r", "r = |Z| / √N,  N = jumlah pasangan",
         "Ukuran efek uji Wilcoxon: 0,1 kecil · 0,3 sedang · 0,5 besar (Fritz dkk., 2012).",
         f"{c['r']:.3f} → {kategori_efek(c['r'], 'r')}"],
        ["Uji Berpasangan", "Statistical Power", "1 − β",
         "Power = Φ(|d_z|·√n − z₀,₉₇₅)",
         "Peluang uji t mendeteksi perbedaan sebesar yang teramati (post hoc); "
         "hanya untuk kelompok P.",
         f"{c['power']:.3f}"],
    ]
    return Sheet(
        "Rumus",
        ["Sheet", "Istilah", "Simbol", "Rumus", "Kegunaan",
         "Contoh (Flutter / Android / Search — CPU)"],
        baris, [16, 22, 14, 62, 62, 34],
        ["Kolom Contoh memakai satu sel yang sama supaya mudah ditelusuri: Flutter, Android, "
         "skenario Search, metrik CPU, n = 33 ulangan.",
         "Baris Uji Berpasangan memakai sel tersebut dipasangkan dengan React Native pada "
         "kondisi yang sama; baris uji t dihitung sebagai ilustrasi rumus walaupun pasangan ini "
         "masuk kelompok NP (diuji dengan Wilcoxon).",
         "Sd = significantly different (p < 0,05) · NS = not significant · "
         "N = normal · NN = tidak normal.",
         "Seluruh rumus mengikuti Ahsan & Fatwanto (JOIV 2026); kategori efek mengikuti Cohen (1988)."],
        "Panduan Rumus dan Kegunaan")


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
    sheets = []
    contoh = {}
    normal = {}               # (app, platform, skenario, metrik) -> True bila p > alpha

    # ---------------- Tabel II: Mean, StDev, MoE, CV ----------------
    baris = []
    print("TABEL II — Mean, Standard Deviation, dan Margin of Error")
    print(f"  {'Sel':<34}{'Metrik':<8}{'n':>4}{'Mean':>10}{'StDev':>9}{'MoE':>9}"
          f"{'Mean ± MoE':>22}")
    print("  " + "-" * 96)
    for p, s in kondisi:
        for app in apps:
            for m, label, sat in METRIK:
                v = list(sel[(app, p, s)][m].values())
                mean, sd, moe = margin_of_error(v)
                if (app, p, s, m) == ("Flutter", "Android", "Search", "cpu_avg"):
                    contoh.update(n=len(v), mean=mean, sd=sd, moe=moe,
                                  maks=max(v), min=min(v))
                baris.append([app, p, s, label, sat, len(v),
                              round(mean, 4), round(sd, 4), round(moe, 4)])
                print(f"  {app+' / '+p+' / '+s:<34}{label:<8}{len(v):>4}{mean:>10.2f}"
                      f"{sd:>9.2f}{moe:>9.2f}{f'{mean:.2f} ± {moe:.2f} {sat}':>22}")
    sheets.append(Sheet(
        "Deskriptif",
        ["Framework", "Platform", "Skenario", "Metrik", "Satuan", "n",
         "Mean", "Standard Deviation", "Margin of Error"],
        baris, [14, 11, 11, 9, 8, 6, 12, 17, 16],
        ["MoE = 1,959964 x SD / akar(n) pada tingkat kepercayaan 95%, mengikuti rumus (3) paper rujukan.",
         "Pelaporan di naskah: Mean ± MoE. Rumus lengkap tiap istilah ada di sheet Rumus.",
         "Nilai %CPU dinormalisasi terhadap jumlah core perangkat (Realme 6 Pro 8 core, iPhone XR 6 core).",
         "Skenario Sorting memuat satu siklus tiga opsi urutan per ulangan; Search memuat satu pencarian."],
        "Tabel II — Mean, Standard Deviation, dan Margin of Error"))

    # ---------------- Tabel III: normalitas ----------------
    baris = []
    print("\n\nTABEL III — Uji Normalitas Shapiro-Wilk")
    print(f"  {'Sel':<34}{'Metrik':<8}{'W':>9}{'p-value':>13}   keterangan")
    print("  " + "-" * 82)
    for p, s in kondisi:
        for app in apps:
            for m, label, _ in METRIK:
                v = list(sel[(app, p, s)][m].values())
                W, pv = shapiro_wilk(v)
                normal[(app, p, s, m)] = pv > ALPHA
                if (app, p, s, m) == ("Flutter", "Android", "Search", "cpu_avg"):
                    contoh.update(W=W, pW=pv)
                tag = "N" if pv > ALPHA else "NN"
                baris.append([app, p, s, label, round(W, 4), pv,
                              "N (normal)" if tag == "N" else "NN (tidak normal)"])
                print(f"  {app+' / '+p+' / '+s:<34}{label:<8}{W:>9.4f}{pv:>13.4E}   "
                      f"{tag} ({'normal' if tag == 'N' else 'tidak normal'})")
    jml_nn = sum(1 for b in baris if b[6].startswith("NN"))
    sheets.append(Sheet(
        "Normalitas",
        ["Framework", "Platform", "Skenario", "Metrik", "W", "p-value", "Keterangan"],
        baris, [14, 11, 11, 9, 11, 14, 20],
        ["p > 0,05 berarti data berdistribusi normal (N); p < 0,05 berarti tidak normal (NN).",
         "Uji Shapiro-Wilk dipilih karena sesuai untuk sampel kecil (n < 50); di sini n = 33.",
         f"{jml_nn} dari {len(baris)} sel tidak berdistribusi normal. Hasil ini menentukan uji "
         "berpasangan: pasangan yang kedua kelompoknya normal diuji dengan uji t berpasangan, "
         "selebihnya dengan Wilcoxon signed-rank."],
        "Tabel III — Uji Normalitas Shapiro-Wilk"))

    # ---------------- Boxplot: ringkasan lima angka ----------------
    baris = []
    print("\n\nRINGKASAN LIMA ANGKA (bahan boxplot)")
    print(f"  {'Sel':<34}{'Metrik':<8}{'Min':>9}{'Q1':>9}{'Median':>9}{'Q3':>9}{'Maks':>9}"
          f"{'IQR':>8}{'Pencilan':>10}")
    print("  " + "-" * 105)
    for p, s in kondisi:
        for app in apps:
            for m, label, sat in METRIK:
                v = list(sel[(app, p, s)][m].values())
                mn, q1, q2, q3, mx, iqr, bb, ba, out = lima_angka(v)
                if (app, p, s, m) == ("Flutter", "Android", "Search", "cpu_avg"):
                    contoh.update(q1=q1, med=q2, q3=q3, iqr=iqr, bb=bb, ba=ba)
                baris.append([app, p, s, label, sat, round(mn, 4), round(q1, 4), round(q2, 4),
                              round(q3, 4), round(mx, 4), round(iqr, 4),
                              round(bb, 4), round(ba, 4), len(out)])
                print(f"  {app+' / '+p+' / '+s:<34}{label:<8}{mn:>9.2f}{q1:>9.2f}{q2:>9.2f}"
                      f"{q3:>9.2f}{mx:>9.2f}{iqr:>8.2f}{len(out):>10}")
    sheets.append(Sheet(
        "Boxplot",
        ["Framework", "Platform", "Skenario", "Metrik", "Satuan", "Minimum", "Q1",
         "Median", "Q3", "Maksimum", "IQR", "Batas Bawah", "Batas Atas", "Jumlah Pencilan"],
        baris, [14, 11, 11, 9, 8, 10, 10, 10, 10, 10, 9, 12, 12, 14],
        ["Lima angka ini adalah bahan pembuat boxplot: garis kotak pada Q1, Median, dan Q3, "
         "dengan whisker sampai nilai terjauh yang masih di dalam batas.",
         "Batas Bawah = Q1 - 1,5 x IQR dan Batas Atas = Q3 + 1,5 x IQR (kriteria Tukey).",
         "Titik di luar batas dihitung sebagai pencilan. Gambar boxplotnya dihasilkan oleh boxplot.py."],
        "Ringkasan Lima Angka — Bahan Boxplot"))

    # ---------------- Tabel V: uji berpasangan ----------------
    baris = []
    print("\n\nTABEL V — Uji berpasangan (uji t atau Wilcoxon sesuai normalitas) dan ukuran efek")
    print(f"  {'Kondisi':<18}{'Metrik':<8}{'Norm FL/RN':>11}{'Uji':>10}{'Statistik':>18}"
          f"{'p':>12}{'Efek':>12}{'Power':>7}{'FL<RN':>7}")
    print("  " + "-" * 103)
    for p, s in kondisi:
        for m, label, sat in METRIK:
            fl_d, rn_d = sel[("Flutter", p, s)][m], sel[("React Native", p, s)][m]
            nomor = sorted(set(fl_d) & set(rn_d))
            fl = [fl_d[i] for i in nomor]
            rn = [rn_d[i] for i in nomor]
            n = len(nomor)
            nf, nr = normal[("Flutter", p, s, m)], normal[("React Native", p, s, m)]
            kelompok = "P" if nf and nr else "NP"
            t, df, pt = paired_t(fl, rn)
            md, sdd, ci_b, ci_a = selisih_berpasangan(fl, rn)
            T, z, pw, n_w = wilcoxon(fl, rn)
            dz = cohens_dz(fl, rn)
            r_efek = abs(z) / math.sqrt(n_w)
            fl_lebih_rendah = sum(1 for x, y in zip(fl, rn) if x < y)
            if kelompok == "P":
                uji, stat, pv = "Paired t", f"t({df}) = {t:.4f}", pt
                efek, jenis, pwr = dz, "d", power_berpasangan(dz, n)
            else:
                uji, stat, pv = "Wilcoxon", f"Z = {z:.3f}", pw
                efek, jenis, pwr = r_efek, "r", None
            if (p, s, m) == ("Android", "Search", "cpu_avg"):
                contoh.update(kelompok=kelompok, uji=uji, t=t, df=df, pt=pt, z=z, pw=pw,
                              dz=dz, r=r_efek, power=power_berpasangan(dz, n),
                              ci_bawah=ci_b, ci_atas=ci_a)
            tag = "Sd" if pv < ALPHA else "NS"
            baris.append([p, s, label, sat, n,
                          f"{'N' if nf else 'NN'} / {'N' if nr else 'NN'}", kelompok, uji,
                          round(sum(fl) / n, 4), round(sum(rn) / n, 4), stat, pv,
                          round(efek, 4), kategori_efek(efek, jenis),
                          round(pwr, 4) if pwr is not None else "-", tag,
                          "Ya" if pv < ALPHA / 8 else "Tidak",
                          round(md, 4), round(sdd, 4), round(ci_b, 4), round(ci_a, 4),
                          f"{fl_lebih_rendah}/{n}"])
            print(f"  {p+' '+s:<18}{label:<8}{baris[-1][5]:>11}{uji:>10}{stat:>18}{pv:>12.3E}"
                  f"{f'{jenis} = {efek:.3f}':>12}{(f'{pwr:.3f}' if pwr is not None else '-'):>7}"
                  f"{f'{fl_lebih_rendah}/{n}':>7}")
    sheets.append(Sheet(
        "Uji Berpasangan",
        ["Platform", "Skenario", "Metrik", "Satuan", "n", "Normalitas (FL / RN)", "Kelompok",
         "Uji", "Mean Flutter", "Mean React Native", "Statistik uji", "p-value",
         "Efek (d atau r)", "Kategori efek", "Statistical Power", "Keterangan",
         "Signifikan Bonferroni", "Rata-rata selisih", "SD selisih", "CI 95% bawah",
         "CI 95% atas", "Flutter lebih rendah"],
        baris, [11, 11, 9, 8, 5, 18, 10, 10, 13, 16, 18, 14, 14, 13, 15, 11, 18, 16, 11, 13, 12, 18],
        ["H0: tidak ada perbedaan antara kedua kelompok berpasangan. H1: ada perbedaan.",
         "Pemilihan uji: kedua kelompok normal (Shapiro-Wilk) -> P, uji t berpasangan; "
         "salah satu tidak normal -> NP, Wilcoxon signed-rank.",
         "Wilcoxon: Z asimtotik dengan koreksi ties, tanpa koreksi kontinuitas (sama dengan SPSS); "
         "selisih nol tidak diikutkan.",
         "Efek: uji t -> Cohen's d_z = rata-rata selisih / SD selisih (S >= 0,2; M >= 0,5; L >= 0,8); "
         "Wilcoxon -> r = |Z| / akar(N), N = jumlah pasangan (S >= 0,1; M >= 0,3; L >= 0,5).",
         "Statistical power (post hoc) hanya untuk uji t: NORM.S.DIST(|d_z| x akar(n) - 1,96).",
         "Selisih dihitung Flutter - React Native. Signifikan Bonferroni: p < 0,05 / 8 = 0,00625.",
         "Kolom Flutter lebih rendah = jumlah pasangan kata kunci dengan nilai Flutter < React Native."],
        "Tabel V — Uji Berpasangan dan Ukuran Efek"))

    sheets.insert(0, sheet_rumus(contoh))

    keluar = os.path.join(BASE, "data", "Analisis-Statistik_program.xlsx")
    tulis_xlsx(keluar, sheets)
    print("\n\nKeterangan: Sd = significantly different (p < 0,05) · NS = not significant")
    print("            S = small · M = medium · L = large (Cohen, 1988)")
    print(f"\nTersimpan: {keluar}")
    print("           5 sheet: Rumus, Deskriptif, Normalitas, Boxplot, Uji Berpasangan")
    print("           (data/Analisis-Statistik.xlsx yang diverifikasi SPSS tidak disentuh)")

if __name__ == "__main__":
    main()
