#!/usr/bin/env python3
"""Kontrola DJ playlistu pred hraním: hlasitosť (LUFS), true peak a falošný bitrate.

Potrebuje iba Python 3 a FFmpeg (ffmpeg + ffprobe v PATH). Súbory nemení.
Použitie:  python3 skontroluj.py "cesta/k/playlistu"
"""
import csv
import os
import re
import statistics
import subprocess
import sys

PRIPONY = {".mp3", ".wav", ".aif", ".aiff", ".flac", ".m4a", ".aac", ".ogg", ".m4p", ".alac", ".mp4"}

# Pásma (Hz) na odhalenie falošného bitrate.
# MP3 128 kbps typicky končí ~16-17 kHz, 192 kbps ~18-19 kHz, 320 kbps ~20 kHz.
PASMO_REF = (14500, 16200)
PASMO_128 = (17000, 18500)
PASMO_192 = (19200, 20000)
LIMIT_DB = -18.0  # o koľko dB pod pásmom 14,5-16,2 kHz = pásmo je "odrezané"
TICHE_PASMO_DB = -75.0  # celkovo tichý obsah vo výškach: nevieme posúdiť


def spusti(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace")


def hlasitost(subor):
    out = spusti(["ffmpeg", "-hide_banner", "-nostats", "-i", subor,
                  "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    summary = out[out.rfind("Summary:"):] if "Summary:" in out else out
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summary)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    f = lambda m: float(m.group(1)) if m and m.group(1) != "-inf" else None
    return f(i), f(p)


def bitrate(subor):
    out = spusti(["ffprobe", "-v", "error", "-show_entries", "format=bit_rate",
                  "-of", "default=nw=1:nk=1", subor]).stdout.strip()
    try:
        return round(int(out) / 1000)
    except ValueError:
        return None


def cdj_kompatibilita(subor):
    """Vráti zoznam problémov, pre ktoré CDJ-3000 / rekordbox súbor nemusí prehrať."""
    pripona = os.path.splitext(subor)[1].lower()
    if pripona == ".m4p":
        return ["M4P = chránené DRM, CDJ neprehrá"]
    problemy = []
    if pripona == ".ogg":
        problemy.append("OGG CDJ neprehrá")
    out = spusti(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                  "stream=codec_name,sample_rate,sample_fmt,bits_per_sample",
                  "-of", "default=nw=1", subor]).stdout
    info = dict(r.split("=", 1) for r in out.splitlines() if "=" in r)
    if not info:
        return problemy + ["súbor sa nedá prečítať"]
    kodek = info.get("codec_name", "")
    try:
        sr = int(info.get("sample_rate", "0"))
    except ValueError:
        sr = 0
    if kodek in ("pcm_f32le", "pcm_f32be", "pcm_f64le", "pcm_f64be"):
        problemy.append("32/64-bit float WAV, CDJ neprehrá, prekonvertuj na 16/24-bit")
    if sr > 96000:
        problemy.append(f"{sr // 1000} kHz > 96 kHz, CDJ neprehrá")
    if kodek in ("mp3", "aac") and sr > 48000:
        problemy.append(f"{kodek.upper()} {sr // 1000} kHz > 48 kHz, CDJ neprehrá")
    if kodek in ("vorbis", "opus") and pripona != ".ogg":
        problemy.append(f"kodek {kodek} CDJ neprehrá")
    return problemy


def pasmo_db(subor, lo, hi):
    expr = f"between(b*sr/(2*nb)\\,{lo}\\,{hi})"
    af = (f"aformat=sample_fmts=fltp,afftfilt=real='re*{expr}':imag='im*{expr}':win_size=4096,"
          "astats=measure_perchannel=none")
    out = spusti(["ffmpeg", "-hide_banner", "-nostats", "-i", subor, "-ac", "1",
                  "-af", af, "-f", "null", "-"]).stderr
    m = re.findall(r"RMS level dB:\s+(-?[\d.]+|-inf)", out)
    if not m or m[-1] == "-inf":
        return -150.0
    return float(m[-1])


def verdikt(subor):
    ref = pasmo_db(subor, *PASMO_REF)
    b128 = pasmo_db(subor, *PASMO_128) - ref
    b192 = pasmo_db(subor, *PASMO_192) - ref
    if ref < TICHE_PASMO_DB:
        return "NEVIEM (málo výšok)", b128, b192
    if b128 < LIMIT_DB:
        return "PODOZRIVÉ: ~128 kbps zdroj", b128, b192
    if b192 < LIMIT_DB:
        return "POZOR: ~192 kbps alebo menej", b128, b192
    return "OK", b128, b192


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    priecinok = sys.argv[1]
    for nastroj in ("ffmpeg", "ffprobe"):
        if spusti([nastroj, "-version"]).returncode != 0:
            print(f"Chýba {nastroj}. Nainštaluj FFmpeg (pozri README).")
            sys.exit(1)
    subory = []
    for koren, adresare, mena in os.walk(priecinok):
        adresare[:] = [d for d in adresare if d != "_vyrovnane"]
        for m in sorted(mena):
            if os.path.splitext(m)[1].lower() in PRIPONY:
                subory.append(os.path.join(koren, m))
    if not subory:
        print("Nenašiel som žiadne audio súbory.")
        sys.exit(1)

    vysledky = []
    for n, s in enumerate(subory, 1):
        print(f"[{n}/{len(subory)}] {os.path.basename(s)}", flush=True)
        cdj = cdj_kompatibilita(s)
        if cdj and cdj[0].startswith("M4P"):
            lufs = peak = None
            v, b128, b192 = "NEVIEM (DRM)", float("nan"), float("nan")
        else:
            lufs, peak = hlasitost(s)
            v, b128, b192 = verdikt(s)
        vysledky.append({"subor": os.path.relpath(s, priecinok), "lufs": lufs, "true_peak": peak,
                         "kbps_v_subore": bitrate(s), "kvalita": v,
                         "vysky_17k_dB": round(b128, 1), "vysky_19k_dB": round(b192, 1),
                         "cdj_problem": " | ".join(cdj)})

    platne = [r["lufs"] for r in vysledky if r["lufs"] is not None]
    median = statistics.median(platne) if platne else 0
    for r in vysledky:
        r["rozdiel_od_medianu_LU"] = round(r["lufs"] - median, 1) if r["lufs"] is not None else None

    print()
    print(f"Medián hlasitosti playlistu: {median:.1f} LUFS")
    print(f"{'SÚBOR':40} {'LUFS':>6} {'ROZDIEL':>8} {'PEAK':>6} {'KBPS':>5}  KVALITA")
    for r in vysledky:
        meno = r["subor"][:40]
        lufs = f"{r['lufs']:.1f}" if r["lufs"] is not None else "?"
        roz = r["rozdiel_od_medianu_LU"]
        roz_s = f"{roz:+.1f}" if roz is not None else "?"
        pk = f"{r['true_peak']:.1f}" if r["true_peak"] is not None else "?"
        pozn = []
        if roz is not None and abs(roz) >= 3:
            pozn.append("trim!")
        if r["true_peak"] is not None and r["true_peak"] > 0:
            pozn.append("peak>0")
        print(f"{meno:40} {lufs:>6} {roz_s:>8} {pk:>6} {str(r['kbps_v_subore'] or '?'):>5}  "
              f"{r['kvalita']} {' '.join(pozn)}")
        if r["cdj_problem"]:
            print(f"{'':40} !!! CDJ: {r['cdj_problem']}")

    vystup = os.path.join(priecinok, "kontrola_playlistu.csv")
    try:
        with open(vystup, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(vysledky[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(vysledky)
        print(f"\nCSV uložené: {vystup}")
    except OSError as e:
        print(f"\nCSV sa nepodarilo uložiť: {e}")
    print("\nVysvetlivky: 'trim!' = track je o 3+ LU tichší/hlasnejší ako zvyšok, dorovnaj trimom.")
    print("'peak>0' = hlasný master, môže clipovať, trim radšej nižšie.")
    zle = [r for r in vysledky if r["cdj_problem"]]
    if zle:
        print(f"\n!!! {len(zle)} súbor(ov) CDJ-3000 neprehrá, oprav ich pred exportom do rekordboxu.")
    else:
        print("\nVšetky súbory majú formát, ktorý CDJ-3000 prehrá.")
    print("PODOZRIVÉ/POZOR = over v Speku, ideálne vymeň za kúpenú WAV/AIFF/320 verziu.")


if __name__ == "__main__":
    main()
