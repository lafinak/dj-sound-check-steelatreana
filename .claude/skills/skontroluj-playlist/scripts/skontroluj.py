#!/usr/bin/env python3
"""Kontrola DJ playlistu pred hraním: hlasitosť (LUFS), true peak, clipping,
fáza basov, poškodené súbory, falošný bitrate a formáty pre CDJ-3000.

Potrebuje iba Python 3 a FFmpeg (ffmpeg + ffprobe v PATH). Súbory nemení.
Použitie:  python3 skontroluj.py "cesta/k/playlistu"
"""
import csv
import math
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

TRIM_LU = 3.0  # rozdiel hlasnej časti od mediánu, od ktorého hlásime "trim!"
CLIP_FLAT = 1.0  # astats "Flat factor" nad touto hodnotou = odrezané vrcholy
FAZA_PROBLEM = 0.0  # priemerná korelácia basov pod 150 Hz: pod 0 = basy sa v mono subwooferoch rušia
FAZA_POZOR = 0.5

# PCM kodeky, ktoré CDJ-3000 prehrá (WAV/AIFF 16 a 24 bit)
PCM_OK = {"pcm_s16le", "pcm_s16be", "pcm_s24le", "pcm_s24be"}


def spusti(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace")


def _cislo(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def percentil(hodnoty, p):
    if not hodnoty:
        return None
    h = sorted(hodnoty)
    k = (len(h) - 1) * p / 100
    d = int(k)
    return h[d] + (h[min(d + 1, len(h) - 1)] - h[d]) * (k - d)


def _pasmo_filter(lo, hi, meno):
    expr = f"between(b*sr/(2*nb)\\,{lo}\\,{hi})"
    return (f"aformat=sample_fmts=fltp,afftfilt=real='re*{expr}':imag='im*{expr}':win_size=4096,"
            f"astats@{meno}=measure_perchannel=none,anullsink")


def kanaly(subor):
    out = spusti(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                  "stream=channels", "-of", "default=nw=1:nk=1", subor]).stdout.strip()
    return int(_cislo(out) or 0)


def analyzuj(subor, pasma=True):
    """Jedno dekódovanie súboru: hlasitosť, true peak, clipping, fáza basov,
    chyby dekódovania a (voliteľne) energia vo výškach."""
    vetvy = 5 if pasma else 2
    # mono súbor hrá CDJ na oba kanály, preto ho meriame ako dual mono (inak by bol o 3 LU "tichší")
    dualmono = ":dualmono=true" if kanaly(subor) == 1 else ""
    graf = [f"[0:a]asplit={vetvy}" + "".join(f"[v{i}]" for i in range(vetvy)),
            f"[v0]ebur128@l=peak=true{dualmono}:framelog=info,astats@c=measure_perchannel=none[out]",
            "[v1]lowpass=f=150,astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,"
            "aphasemeter=video=0,ametadata=print:file=-,anullsink"]
    if pasma:
        graf += [f"[v2]{_pasmo_filter(*PASMO_REF, 'ref')}",
                 f"[v3]{_pasmo_filter(*PASMO_128, 'b128')}",
                 f"[v4]{_pasmo_filter(*PASMO_192, 'b192')}"]
    r = spusti(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "level+info", "-i", subor,
                "-filter_complex", ";".join(graf), "-map", "[out]", "-f", "null", "-"])
    err, out = r.stderr, r.stdout
    v = {}

    # chyby dekódovania (poškodený / odrezaný súbor)
    chyby = [l for l in err.splitlines() if "[error]" in l or "[fatal]" in l]
    v["chyby_dekodovania"] = len(chyby)
    v["prva_chyba"] = re.sub(r"^\[[^\]]*\]\s*\[(error|fatal)\]\s*", "", chyby[0]).strip()[:120] if chyby else ""

    # hlasitosť
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    i = re.search(r"I:\s+(-?[\d.]+|-inf|nan) LUFS", summary)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf|nan) dBFS", summary)
    v["lufs"] = _cislo(i.group(1)) if i else None
    v["true_peak"] = _cislo(p.group(1)) if p else None
    st = [_cislo(m) for m in re.findall(r"ebur128@l.*?\sS:\s*(-?[\d.]+|-inf|nan)", err)]
    st = [x for x in st if x is not None and x > -70]
    hl = percentil(st, 95)
    v["hlasna_cast_lufs"] = round(hl, 1) if hl is not None else None

    # clipping
    ff = re.findall(r"astats@c.*Flat factor:\s*(-?[\d.]+|-?inf|nan)", err)
    v["flat_factor"] = _cislo(ff[-1]) if ff else None

    # fáza basov: priemer korelácie len z hlasnejších rámcov
    rms, faza, akt = [], [], None
    for riadok in out.splitlines():
        if riadok.startswith("lavfi.astats.Overall.RMS_level="):
            akt = _cislo(riadok.split("=", 1)[1])
        elif riadok.startswith("lavfi.aphasemeter.phase="):
            f = _cislo(riadok.split("=", 1)[1])
            if akt is not None and f is not None:
                rms.append(akt)
                faza.append(f)
    if rms:
        prah = max(rms) - 30
        vyber = [f for r_, f in zip(rms, faza) if r_ >= prah]
        v["faza_basov"] = round(statistics.mean(vyber), 2) if vyber else None
    else:
        v["faza_basov"] = None

    # výšky
    if pasma:
        def pasmo(meno):
            m = re.findall(rf"astats@{meno}.*RMS level dB:\s+(-?[\d.]+|-inf)", err)
            return -150.0 if not m or m[-1] == "-inf" else float(m[-1])
        ref = pasmo("ref")
        v["ref"], v["b128"], v["b192"] = ref, pasmo("b128") - ref, pasmo("b192") - ref
    return v


def verdikt(v):
    if v["ref"] < TICHE_PASMO_DB:
        return "NEVIEM (málo výšok)"
    if v["b128"] < LIMIT_DB:
        return "PODOZRIVÉ: ~128 kbps zdroj"
    if v["b192"] < LIMIT_DB:
        return "POZOR: ~192 kbps alebo menej"
    return "OK"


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
                  "stream=codec_name,profile,sample_rate,channels,bits_per_raw_sample",
                  "-of", "default=nw=1", subor]).stdout
    info = dict(r.split("=", 1) for r in out.splitlines() if "=" in r)
    if not info:
        return problemy + ["súbor sa nedá prečítať"]
    kodek = info.get("codec_name", "")
    sr = int(_cislo(info.get("sample_rate")) or 0)
    kanaly = int(_cislo(info.get("channels")) or 0)
    bity = int(_cislo(info.get("bits_per_raw_sample")) or 0)

    if kodek.startswith("pcm_f"):
        problemy.append("32/64-bit float WAV/AIFF, CDJ neprehrá, prekonvertuj na 16/24-bit")
    elif kodek.startswith("pcm_") and kodek not in PCM_OK:
        hlbka = {"u8": "8-bit", "s8": "8-bit", "s32": "32-bit", "s64": "64-bit"}
        typ = next((t for k, t in hlbka.items() if k in kodek), kodek)
        problemy.append(f"{typ} WAV/AIFF, CDJ prehrá iba 16/24-bit, prekonvertuj")
    elif kodek.startswith(("adpcm", "pcm_mulaw", "pcm_alaw")):
        problemy.append(f"kodek {kodek} CDJ neprehrá")
    if kodek in ("flac", "alac") and bity > 24:
        problemy.append(f"{kodek.upper()} {bity}-bit, CDJ prehrá max. 24-bit")
    if sr > 96000:
        problemy.append(f"{sr // 1000} kHz > 96 kHz, CDJ neprehrá")
    if kodek in ("mp3", "aac") and sr > 48000:
        problemy.append(f"{kodek.upper()} {sr // 1000} kHz > 48 kHz, CDJ neprehrá")
    if kodek == "aac" and "HE" in info.get("profile", ""):
        problemy.append(f"AAC profil {info.get('profile')}, CDJ pravdepodobne neprehrá (iba AAC-LC)")
    if kodek in ("vorbis", "opus") and pripona != ".ogg":
        problemy.append(f"kodek {kodek} CDJ neprehrá")
    if pripona in (".m4a", ".mp4", ".aac", ".alac") and kodek not in ("aac", "alac"):
        problemy.append(f"kodek {kodek} v {pripona} CDJ neprehrá")
    if kanaly > 2:
        problemy.append(f"{kanaly} kanály, CDJ prehrá iba mono/stereo")
    return problemy


def najdi_subory(priecinok, pripony):
    subory = []
    for koren, adresare, mena in os.walk(priecinok):
        adresare[:] = sorted(d for d in adresare if d != "_vyrovnane" and not d.startswith("."))
        for m in sorted(mena):
            if not m.startswith("._") and os.path.splitext(m)[1].lower() in pripony:
                subory.append(os.path.join(koren, m))
    return subory


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    priecinok = sys.argv[1]
    for nastroj in ("ffmpeg", "ffprobe"):
        try:
            ok = spusti([nastroj, "-version"]).returncode == 0
        except FileNotFoundError:
            ok = False
        if not ok:
            print(f"Chýba {nastroj}. Nainštaluj FFmpeg (pozri README).")
            sys.exit(1)
    subory = najdi_subory(priecinok, PRIPONY)
    if not subory:
        print("Nenašiel som žiadne audio súbory.")
        sys.exit(1)

    vysledky = []
    for n, s in enumerate(subory, 1):
        print(f"[{n}/{len(subory)}] {os.path.basename(s)}", flush=True)
        cdj = cdj_kompatibilita(s)
        if cdj and cdj[0].startswith("M4P"):
            a = {"lufs": None, "true_peak": None, "hlasna_cast_lufs": None, "flat_factor": None,
                 "faza_basov": None, "chyby_dekodovania": 0, "prva_chyba": "",
                 "b128": float("nan"), "b192": float("nan")}
            kv = "NEVIEM (DRM)"
        else:
            a = analyzuj(s)
            kv = verdikt(a)
        vysledky.append({"subor": os.path.relpath(s, priecinok), "lufs": a["lufs"],
                         "hlasna_cast_lufs": a["hlasna_cast_lufs"], "true_peak": a["true_peak"],
                         "kbps_v_subore": bitrate(s), "kvalita": kv,
                         "vysky_17k_dB": round(a["b128"], 1), "vysky_19k_dB": round(a["b192"], 1),
                         "clipping_flat": a["flat_factor"], "faza_basov": a["faza_basov"],
                         "chyby_dekodovania": a["chyby_dekodovania"], "prva_chyba": a["prva_chyba"],
                         "cdj_problem": " | ".join(cdj)})

    platne = [r["hlasna_cast_lufs"] for r in vysledky if r["hlasna_cast_lufs"] is not None]
    median = statistics.median(platne) if platne else 0
    for r in vysledky:
        h = r["hlasna_cast_lufs"]
        r["rozdiel_od_medianu_LU"] = round(h - median, 1) if h is not None else None

    print()
    print(f"Medián hlasnej časti playlistu: {median:.1f} LUFS")
    print(f"{'SÚBOR':40} {'LUFS':>6} {'HLASNÁ':>6} {'ROZDIEL':>8} {'PEAK':>6} {'KBPS':>5}  KVALITA")
    for r in vysledky:
        meno = r["subor"][:40]
        f1 = lambda x, fmt="{:.1f}": fmt.format(x) if x is not None else "?"
        roz = r["rozdiel_od_medianu_LU"]
        pozn = []
        if roz is not None and abs(roz) >= TRIM_LU:
            pozn.append("trim!")
        if r["true_peak"] is not None and r["true_peak"] > 0:
            pozn.append("peak>0")
        if r["clipping_flat"] is not None and r["clipping_flat"] > CLIP_FLAT:
            pozn.append("clipping")
        print(f"{meno:40} {f1(r['lufs']):>6} {f1(r['hlasna_cast_lufs']):>6} {f1(roz, '{:+.1f}'):>8} "
              f"{f1(r['true_peak']):>6} {str(r['kbps_v_subore'] or '?'):>5}  {r['kvalita']} {' '.join(pozn)}")
        fz = r["faza_basov"]
        if fz is not None and fz < FAZA_PROBLEM:
            print(f"{'':40} !!! FÁZA: basy sú v protifáze ({fz:+.2f}), na mono suboch zmiznú. Track vymeň.")
        elif fz is not None and fz < FAZA_POZOR:
            print(f"{'':40} POZOR FÁZA: basy sú široké/čiastočne v protifáze ({fz:+.2f}), na suboch môžu byť slabšie.")
        if r["chyby_dekodovania"]:
            print(f"{'':40} !!! POŠKODENÝ?: {r['chyby_dekodovania']} chýb pri dekódovaní ({r['prva_chyba']}). "
                  "Prehraj ho celý alebo vymeň.")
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
    print("\nVysvetlivky: 'trim!' = hlasná časť tracku je o 3+ LU tichšia/hlasnejšia ako zvyšok, dorovnaj trimom.")
    print("'peak>0' = hlasný master, môže clipovať, trim radšej nižšie.")
    print("'clipping' = vrcholy sú odrezané už v súbore (skreslenie), na veľkom PA to bude počuť.")
    zle = [r for r in vysledky if r["cdj_problem"]]
    if zle:
        print(f"\n!!! {len(zle)} súbor(ov) CDJ-3000 neprehrá, oprav ich pred exportom do rekordboxu.")
    else:
        print("\nVšetky súbory majú formát, ktorý CDJ-3000 prehrá.")
    pos = [r for r in vysledky if r["chyby_dekodovania"]]
    if pos:
        print(f"!!! {len(pos)} súbor(ov) môže byť poškodených, prehraj ich celé.")
    faz = [r for r in vysledky if r["faza_basov"] is not None and r["faza_basov"] < FAZA_PROBLEM]
    if faz:
        print(f"!!! {len(faz)} súbor(ov) má basy v protifáze.")
    print("PODOZRIVÉ/POZOR = over v Speku, ideálne vymeň za kúpenú WAV/AIFF/320 verziu.")


if __name__ == "__main__":
    main()
