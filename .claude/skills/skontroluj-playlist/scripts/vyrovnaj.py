#!/usr/bin/env python3
"""Vyrobí hlasitostne vyrovnané KÓPIE trackov. Originály nikdy nemení.

Použitie:  python3 vyrovnaj.py "cesta/k/playlistu" [--ciel -9] [--strop -1] [--podla hlasna|integrovana]

Iba posunie hlasitosť (čistý gain, žiadny limiter ani kompresor), takže dynamika
tracku ostane rovnaká. Ak by track po zosilnení prekročil strop true peaku,
zosilní ho len po strop a povie to. Výstup: podpriečinok "_vyrovnane" s rovnakou
štruktúrou podpriečinkov ako originál.

Formát kópií: FLAC ostane 24-bit FLAC, všetko ostatné (WAV, AIFF, MP3, AAC) sa
uloží ako 24-bit AIFF s tagmi a obalom. AIFF: rekordbox z neho číta tagy aj obal
(z WAV často nie) a nemá problém s hlavičkou WAVE_EXTENSIBLE, ktorú FFmpeg
zapisuje do 24-bit WAV a s ktorou mali niektoré CDJ problém. MP3/AAC sa nekódujú
znova stratovo.
"""
import argparse
import os
import statistics
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skontroluj import analyzuj, cdj_kompatibilita, najdi_subory  # noqa: E402

PRIPONY = {".mp3", ".wav", ".aif", ".aiff", ".flac", ".m4a", ".aac", ".ogg", ".alac", ".mp4"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("priecinok")
    ap.add_argument("--ciel", type=float, default=None,
                    help="cieľová hlasitosť v LUFS (predvolené: medián playlistu)")
    ap.add_argument("--strop", type=float, default=-1.0, help="max. true peak v dBTP (predvolené -1)")
    ap.add_argument("--podla", choices=("hlasna", "integrovana"), default="hlasna",
                    help="čo vyrovnať: hlasnú časť tracku (predvolené, ako kontrola) alebo integrovaný LUFS")
    a = ap.parse_args()

    vystup = os.path.join(a.priecinok, "_vyrovnane")
    subory = najdi_subory(a.priecinok, PRIPONY)
    if not subory:
        print("Nenašiel som žiadne audio súbory.")
        sys.exit(1)

    kluc = "hlasna_cast_lufs" if a.podla == "hlasna" else "lufs"
    data = []
    for s in subory:
        print(f"Meriam {os.path.relpath(s, a.priecinok)}", flush=True)
        if any(p.startswith("M4P") for p in cdj_kompatibilita(s)):
            print("   preskakujem: M4P s DRM sa nedá spracovať")
            continue
        m = analyzuj(s, pasma=False)
        if m[kluc] is None or m["true_peak"] is None:
            print("   preskakujem: nepodarilo sa zmerať hlasitosť")
            continue
        if m["chyby_dekodovania"]:
            print(f"   POZOR: {m['chyby_dekodovania']} chýb pri dekódovaní, kópia bude mať rovnaké chyby")
        data.append((s, m[kluc], m["true_peak"]))
    if not data:
        print("Žiadny track sa nepodarilo zmerať.")
        sys.exit(1)
    ciel = a.ciel if a.ciel is not None else statistics.median(d[1] for d in data)
    print(f"\nCieľ: {ciel:.1f} LUFS ({'hlasná časť' if a.podla == 'hlasna' else 'integrovaný'}), "
          f"strop true peak {a.strop:.1f} dBTP\n")

    chyby = 0
    for s, lufs, peak in data:
        gain = ciel - lufs
        pozn = ""
        if peak + gain > a.strop:
            gain = a.strop - peak
            pozn = f" (obmedzené stropom, výsledok {lufs + gain:.1f} LUFS)"
        rel = os.path.relpath(s, a.priecinok)
        meno = os.path.splitext(rel)[0]
        if os.path.splitext(s)[1].lower() == ".flac":
            ciel_rel, kodek = meno + ".flac", ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"]
        else:
            ciel_rel, kodek = meno + ".aiff", ["-c:a", "pcm_s24be", "-write_id3v2", "1"]
        cesta = os.path.join(vystup, ciel_rel)
        os.makedirs(os.path.dirname(cesta), exist_ok=True)
        # audio + obal (ak je), metadáta z originálu
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", s, "-map", "0:a:0", "-map", "0:v:0?",
                            "-c:v", "copy", "-disposition:v", "attached_pic", "-map_metadata", "0",
                            "-af", f"volume={gain:.2f}dB"] + kodek + [cesta],
                           capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            # niektoré obaly sa do výstupu nedajú skopírovať: skús bez obalu
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", s, "-map", "0:a:0", "-map_metadata", "0",
                                "-af", f"volume={gain:.2f}dB"] + kodek + [cesta],
                               capture_output=True, text=True, errors="replace")
            if r.returncode == 0:
                pozn += " (bez obalu)"
        stav = "OK" if r.returncode == 0 else "CHYBA: " + r.stderr.strip()[:200]
        chyby += r.returncode != 0
        print(f"{rel[:40]:40} {lufs:6.1f} LUFS  {gain:+5.1f} dB  -> {ciel_rel}  {stav}{pozn}")

    print(f"\nKópie sú v: {vystup}\nOriginály ostali nezmenené.")
    if chyby:
        sys.exit(1)


if __name__ == "__main__":
    main()
