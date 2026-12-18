#!/usr/bin/env python3
"""Vyrobí hlasitostne vyrovnané KÓPIE trackov. Originály nikdy nemení.

Použitie:  python3 vyrovnaj.py "cesta/k/playlistu" [--ciel -9] [--strop -1]

Iba posunie hlasitosť (čistý gain, žiadny limiter ani kompresor), takže dynamika
tracku ostane rovnaká. Ak by track po zosilnení prekročil strop true peaku,
zosilní ho len po strop a povie to. Výstup: podpriečinok "_vyrovnane".
WAV/AIFF/FLAC ostanú bezstratové (24-bit), MP3/AAC sa uložia ako WAV 24-bit,
aby sa nepridalo ďalšie stratové kódovanie.
"""
import argparse
import os
import re
import statistics
import subprocess
import sys

PRIPONY = {".mp3", ".wav", ".aif", ".aiff", ".flac", ".m4a", ".aac"}


def merania(subor):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", subor, "-af",
                          "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    summ = out[out.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summ)
    p = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    return (float(i.group(1)) if i else None), (float(p.group(1)) if p else None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("priecinok")
    ap.add_argument("--ciel", type=float, default=None,
                    help="cieľová hlasitosť v LUFS (predvolené: medián playlistu)")
    ap.add_argument("--strop", type=float, default=-1.0, help="max. true peak v dBTP (predvolené -1)")
    a = ap.parse_args()

    vystup = os.path.join(a.priecinok, "_vyrovnane")
    subory = [os.path.join(a.priecinok, f) for f in sorted(os.listdir(a.priecinok))
              if os.path.splitext(f)[1].lower() in PRIPONY]
    if not subory:
        print("Nenašiel som žiadne audio súbory.")
        sys.exit(1)

    data = []
    for s in subory:
        print(f"Meriam {os.path.basename(s)}", flush=True)
        lufs, peak = merania(s)
        if lufs is not None:
            data.append((s, lufs, peak))
    ciel = a.ciel if a.ciel is not None else statistics.median(d[1] for d in data)
    print(f"\nCieľ: {ciel:.1f} LUFS, strop true peak {a.strop:.1f} dBTP\n")
    os.makedirs(vystup, exist_ok=True)

    for s, lufs, peak in data:
        gain = ciel - lufs
        pozn = ""
        if peak is not None and peak + gain > a.strop:
            gain = a.strop - peak
            pozn = f" (obmedzené stropom, výsledok {lufs + gain:.1f} LUFS)"
        meno = os.path.splitext(os.path.basename(s))[0]
        pripona = os.path.splitext(s)[1].lower()
        if pripona in (".aif", ".aiff"):
            ciel_subor, kodek = meno + ".aiff", ["-c:a", "pcm_s24be"]
        elif pripona == ".flac":
            ciel_subor, kodek = meno + ".flac", ["-c:a", "flac", "-sample_fmt", "s32"]
        else:
            ciel_subor, kodek = meno + ".wav", ["-c:a", "pcm_s24le"]
        cesta = os.path.join(vystup, ciel_subor)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", s, "-map_metadata", "0",
                            "-af", f"volume={gain:.2f}dB"] + kodek + [cesta],
                           capture_output=True, text=True)
        stav = "OK" if r.returncode == 0 else "CHYBA: " + r.stderr.strip()[:200]
        print(f"{os.path.basename(s):40} {lufs:6.1f} LUFS  {gain:+5.1f} dB  -> {ciel_subor}  {stav}{pozn}")

    print(f"\nKópie sú v: {vystup}\nOriginály ostali nezmenené.")


if __name__ == "__main__":
    main()
