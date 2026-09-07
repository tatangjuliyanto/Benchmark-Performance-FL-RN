#!/usr/bin/env python3
"""Rata-rata CPU & memori satu proses dari file .trace Instruments (template Activity Monitor).

Pakai:
  ./trace-average.py FL-IOS-SEARCH-R1.trace --process Runner --cores 6 --csv FL-IOS-SEARCH-R1.csv
"""
import argparse
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

SCHEMA = "sysmon-process"
TRACE_PATH = [""]


def available_schemas(trace: str) -> list:
    proc = subprocess.run(
        ["xcrun", "xctrace", "export", "--input", trace, "--toc"],
        capture_output=True,
    )
    return sorted(set(re.findall(r'schema="([a-z0-9-]+)"', proc.stdout.decode(errors="replace"))))


def wrong_template(trace: str) -> str:
    found = available_schemas(trace)
    return (
        f"Tabel '{SCHEMA}' tidak ada di {trace}.\n\n"
        f"Tabel yang ada: {', '.join(found) if found else '(tidak terbaca)'}\n\n"
        "Penyebabnya trace ini direkam dengan template lain. Hanya template\n"
        "\"Activity Monitor\" yang menghasilkan %CPU dan Memory per proses.\n"
        "Rekam ulang dengan:\n\n"
        "  xcrun xctrace record --template \"Activity Monitor\" \\\n"
        "    --device <UDID> --attach <NamaProses> \\\n"
        "    --time-limit 8m --output raw/<KODE-SESI>.trace"
    )


def export_table(trace: str, run: int) -> bytes:
    xpath = f'/trace-toc/run[@number="{run}"]/data/table[@schema="{SCHEMA}"]'
    proc = subprocess.run(
        ["xcrun", "xctrace", "export", "--input", trace, "--xpath", xpath],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        sys.exit(wrong_template(trace))
    return proc.stdout


def parse(xml: bytes):
    """Kembalikan list baris {kolom: (teks, fmt)}.

    Instruments memakai id/ref: nilai pertama membawa id, kemunculan berikutnya
    hanya ref. <sentinel/> berarti nilai kosong tapi tetap memakai satu kolom.
    """
    root = ET.fromstring(xml)
    schema = root.find(".//schema")
    if schema is None:
        sys.exit(wrong_template(TRACE_PATH[0]))
    cols = [c.findtext("mnemonic") for c in schema.findall("col")]

    # id unik secara global dan ref selalu menunjuk ke belakang, termasuk ke
    # elemen bersarang seperti <pid> di dalam <process>. Kumpulkan sekali di awal.
    cache = {e.get("id"): e for e in root.iter() if e.get("id") is not None}

    rows = []
    for row in root.iter("row"):
        cells = list(row)
        if len(cells) != len(cols):
            continue
        rec = {}
        for name, cell in zip(cols, cells):
            if cell.tag == "sentinel":
                rec[name] = (None, None)
                continue
            ref = cell.get("ref")
            if ref is not None:
                cell = cache.get(ref)
                if cell is None:
                    rec[name] = (None, None)
                    continue
            rec[name] = (cell.text, cell.get("fmt"))
        rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--process", required=True, help='Nama proses, mis. "Runner" (Flutter iOS)')
    ap.add_argument("--cores", type=int, default=1,
                    help="Bagi %%CPU dengan jumlah core agar skalanya 0-100%% seperti Android Studio "
                         "(iPhone XR: 6). Default 1 = apa adanya dari Instruments.")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--csv", help="Tulis sampel mentah ke file CSV")
    args = ap.parse_args()

    TRACE_PATH[0] = args.trace
    rows = parse(export_table(args.trace, args.run))
    target = args.process.lower()

    samples = []
    for r in rows:
        fmt = (r.get("process", (None, None))[1] or "")
        if target not in fmt.lower():
            continue
        cpu, mem, t = r.get("cpu-percent")[0], r.get("memory-physical-footprint")[0], r.get("time")[0]
        if cpu is None or mem is None or t is None:
            continue
        samples.append((int(t) / 1e9, float(cpu) / args.cores, int(mem) / 1024 / 1024))

    if not samples:
        names = sorted({(r.get("process", (None, None))[1] or "").split(" (")[0] for r in rows})
        sys.exit(f"Proses '{args.process}' tidak ada di trace.\nYang tersedia: {', '.join(n for n in names if n)}")

    samples.sort(key=lambda s: s[0])
    t0 = samples[0][0]
    cpu = [s[1] for s in samples]
    mem = [s[2] for s in samples]

    if args.csv:
        with open(args.csv, "w") as f:
            f.write("detik,cpu_persen,mem_mb\n")
            for t, c, m in samples:
                f.write(f"{t - t0:.3f},{c:.2f},{m:.2f}\n")

    print(f"trace         : {args.trace}")
    print(f"proses        : {args.process}   (skala CPU dibagi {args.cores} core)")
    print(f"sampel        : {len(samples)}   durasi {samples[-1][0] - t0:.1f} s\n")
    print(f"cpu_avg       : {sum(cpu) / len(cpu):.2f} %")
    print(f"cpu_max       : {max(cpu):.2f} %")
    print(f"cpu_awal      : {cpu[0]:.2f} %")
    print(f"cpu_akhir     : {cpu[-1]:.2f} %\n")
    print(f"mem_avg       : {sum(mem) / len(mem):.2f} MB")
    print(f"mem_max       : {max(mem):.2f} MB")
    print(f"mem_awal      : {mem[0]:.2f} MB")
    print(f"mem_akhir     : {mem[-1]:.2f} MB")
    print(f"mem_growth    : {mem[-1] - mem[0]:.2f} MB")
    if args.csv:
        print(f"\nCSV sampel    : {args.csv}")


if __name__ == "__main__":
    main()
