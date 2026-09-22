#!/usr/bin/env python3
"""Boxplot perbandingan Flutter vs React Native, digambar langsung sebagai SVG.

Menghasilkan empat berkas di figur/ — satu per kombinasi platform dan metrik,
supaya skala sumbu Y tetap sebanding di dalam tiap gambar:

  figur/boxplot-android-cpu.svg     figur/boxplot-android-memori.svg
  figur/boxplot-ios-cpu.svg         figur/boxplot-ios-memori.svg

SVG dipilih karena tajam pada perbesaran berapa pun dan dapat disisipkan
langsung ke Word. Tidak memerlukan pustaka luar.

Pakai: ./boxplot.py
"""
import csv
import math
import os
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
SUMBER = os.path.join(BASE, "data", "rekap.csv")
KELUAR = os.path.join(BASE, "figur")

W, H = 720, 460
KIRI, KANAN, ATAS, BAWAH = 92, 28, 58, 96
WARNA = {"Flutter": "#2E5FA3", "React Native": "#C1741B"}
ISI = {"Flutter": "#DCE6F5", "React Native": "#F7E7D0"}


def kuartil(v, q):
    x = sorted(v)
    if len(x) == 1:
        return x[0]
    pos = (len(x) - 1) * q
    b = int(math.floor(pos))
    a = min(b + 1, len(x) - 1)
    return x[b] + (pos - b) * (x[a] - x[b])


def ringkas(v):
    q1, q2, q3 = kuartil(v, .25), kuartil(v, .50), kuartil(v, .75)
    iqr = q3 - q1
    bb, ba = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    dalam = [x for x in v if bb <= x <= ba]
    return {"q1": q1, "med": q2, "q3": q3,
            "lo": min(dalam) if dalam else min(v),
            "hi": max(dalam) if dalam else max(v),
            "out": [x for x in v if x < bb or x > ba]}


def skala_bagus(lo, hi, target=6):
    """Pilih jarak tick yang bulat (1, 2, 2.5, 5 x 10^k)."""
    rentang = hi - lo or 1.0
    kasar = rentang / target
    pangkat = 10 ** math.floor(math.log10(kasar))
    for k in (1, 2, 2.5, 5, 10):
        if kasar <= k * pangkat:
            langkah = k * pangkat
            break
    else:
        langkah = 10 * pangkat
    mulai = math.floor(lo / langkah) * langkah
    selesai = math.ceil(hi / langkah) * langkah
    tick, x = [], mulai
    while x <= selesai + langkah * 1e-9:
        tick.append(round(x, 10))
        x += langkah
    return mulai, selesai, tick


def gambar(judul, satuan, kelompok, path):
    """kelompok: daftar (label, framework, daftar nilai)."""
    semua = [x for _, _, v in kelompok for x in v]
    lo, hi, tick = skala_bagus(min(semua), max(semua))

    def y(v):
        return ATAS + (H - ATAS - BAWAH) * (1 - (v - lo) / (hi - lo or 1))

    n = len(kelompok)
    lebar_plot = W - KIRI - KANAN
    langkah = lebar_plot / n
    kotak = min(72, langkah * 0.46)

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" font-family="Arial, Helvetica, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
         f'<text x="{KIRI}" y="30" font-size="15" font-weight="bold" fill="#141A20">{judul}</text>',
         f'<text x="{KIRI}" y="48" font-size="11" fill="#5C6874">n = 33 ulangan per kelompok · '
         f'kotak = Q1–Q3 · garis tengah = median · titik = pencilan (kriteria Tukey 1,5 × IQR)</text>']

    for t in tick:
        yy = y(t)
        s.append(f'<line x1="{KIRI}" y1="{yy:.1f}" x2="{W-KANAN}" y2="{yy:.1f}" '
                 f'stroke="#E4E8EC" stroke-width="1"/>')
        label = f"{t:,.0f}" if abs(t) >= 100 else f"{t:,.2f}".rstrip("0").rstrip(".")
        s.append(f'<text x="{KIRI-10}" y="{yy+4:.1f}" font-size="11" fill="#5C6874" '
                 f'text-anchor="end">{label}</text>')
    s.append(f'<line x1="{KIRI}" y1="{ATAS}" x2="{KIRI}" y2="{H-BAWAH}" stroke="#141A20" stroke-width="1.2"/>')
    s.append(f'<line x1="{KIRI}" y1="{H-BAWAH}" x2="{W-KANAN}" y2="{H-BAWAH}" stroke="#141A20" stroke-width="1.2"/>')
    s.append(f'<text x="18" y="{(ATAS+H-BAWAH)/2:.0f}" font-size="12" fill="#3B4650" '
             f'text-anchor="middle" transform="rotate(-90 18 {(ATAS+H-BAWAH)/2:.0f})">{satuan}</text>')

    for i, (label, fw, v) in enumerate(kelompok):
        cx = KIRI + langkah * (i + 0.5)
        r = ringkas(v)
        garis, isi = WARNA[fw], ISI[fw]
        x0, x1 = cx - kotak / 2, cx + kotak / 2
        s.append(f'<line x1="{cx:.1f}" y1="{y(r["hi"]):.1f}" x2="{cx:.1f}" y2="{y(r["q3"]):.1f}" '
                 f'stroke="{garis}" stroke-width="1.4"/>')
        s.append(f'<line x1="{cx:.1f}" y1="{y(r["q1"]):.1f}" x2="{cx:.1f}" y2="{y(r["lo"]):.1f}" '
                 f'stroke="{garis}" stroke-width="1.4"/>')
        for v2 in (r["hi"], r["lo"]):
            s.append(f'<line x1="{cx-kotak*0.28:.1f}" y1="{y(v2):.1f}" x2="{cx+kotak*0.28:.1f}" '
                     f'y2="{y(v2):.1f}" stroke="{garis}" stroke-width="1.4"/>')
        s.append(f'<rect x="{x0:.1f}" y="{y(r["q3"]):.1f}" width="{kotak:.1f}" '
                 f'height="{max(y(r["q1"])-y(r["q3"]), 1):.1f}" fill="{isi}" stroke="{garis}" stroke-width="1.4"/>')
        s.append(f'<line x1="{x0:.1f}" y1="{y(r["med"]):.1f}" x2="{x1:.1f}" y2="{y(r["med"]):.1f}" '
                 f'stroke="{garis}" stroke-width="2.6"/>')
        for o in r["out"]:
            s.append(f'<circle cx="{cx:.1f}" cy="{y(o):.1f}" r="2.8" fill="none" '
                     f'stroke="{garis}" stroke-width="1.2"/>')
        med = f'{r["med"]:,.2f}' if r["med"] < 100 else f'{r["med"]:,.1f}'
        s.append(f'<text x="{cx:.1f}" y="{H-BAWAH+20:.0f}" font-size="12" fill="#141A20" '
                 f'text-anchor="middle">{label}</text>')
        s.append(f'<text x="{cx:.1f}" y="{H-BAWAH+38:.0f}" font-size="11" fill="{garis}" '
                 f'text-anchor="middle" font-weight="bold">{fw}</text>')
        s.append(f'<text x="{cx:.1f}" y="{H-BAWAH+56:.0f}" font-size="10" fill="#5C6874" '
                 f'text-anchor="middle">median {med}</text>')

    s.append("</svg>")
    with open(path, "w") as fh:
        fh.write("\n".join(s))


def main():
    if not os.path.exists(SUMBER):
        sys.exit(f"{SUMBER} belum ada. Jalankan ./rekap.sh dulu.")
    os.makedirs(KELUAR, exist_ok=True)

    data = defaultdict(list)
    for r in csv.DictReader(open(SUMBER)):
        for kolom, metrik in (("cpu_avg", "cpu"), ("mem_avg", "memori")):
            data[(r["platform"], metrik, r["skenario"], r["app"])].append(float(r[kolom]))

    judul_metrik = {"cpu": ("Penggunaan CPU", "CPU (%)"),
                    "memori": ("Penggunaan Memori", "Memori (MB)")}
    dibuat = []
    for plat in ("Android", "iOS"):
        for metrik in ("cpu", "memori"):
            nama_metrik, satuan = judul_metrik[metrik]
            kelompok = [(skn, app, data[(plat, metrik, skn, app)])
                        for skn in ("Search", "Sorting")
                        for app in ("Flutter", "React Native")]
            perangkat = "Realme 6 Pro" if plat == "Android" else "iPhone XR"
            path = os.path.join(KELUAR, f"boxplot-{plat.lower()}-{metrik}.svg")
            gambar(f"{nama_metrik} — {plat} ({perangkat})", satuan, kelompok, path)
            jml = sum(len(ringkas(v)["out"]) for _, _, v in kelompok)
            dibuat.append((os.path.relpath(path, BASE), jml))

    print("Boxplot dibuat:")
    for path, jml in dibuat:
        print(f"  {path:<40} {jml} pencilan")
    print("\nSVG dapat disisipkan langsung ke Word (Insert > Pictures) dan tetap tajam saat dicetak.")


if __name__ == "__main__":
    main()
