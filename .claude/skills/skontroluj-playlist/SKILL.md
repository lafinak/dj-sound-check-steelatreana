---
name: skontroluj-playlist
description: Skontroluje DJ playlist pred hraním na veľkom PA (CDJ-3000, rekordbox) - hlasitosť v LUFS, true peak, clipping, basy v protifáze, poškodené súbory, falošný bitrate (128 kbps prekonvertované na 320 alebo WAV) a formáty, ktoré CDJ-3000 neprehrá - a voliteľne vyrobí hlasitostne vyrovnané kópie. Použi, keď používateľ povie "skontroluj môj playlist", "sú tie tracky ok", "check my playlist", "sú to fake 320", "vyrovnaj hlasitosť" alebo /skontroluj-playlist.
argument-hint: "<priečinok s playlistom>"
license: MIT
compatibility: Python 3 a FFmpeg (ffmpeg + ffprobe v PATH). Windows, macOS, Linux. Bez internetu.
---

# Skontroluj playlist

Kontrola DJ playlistu pred gigom. Skripty potrebujú iba Python 3 a FFmpeg (`ffmpeg` + `ffprobe`). Súbory nikdy nemenia.

`S=${CLAUDE_SKILL_DIR}/scripts` (ak tvoj agent premennú `CLAUDE_SKILL_DIR` nepozná, je to priečinok, v ktorom leží tento SKILL.md)

## 0. Priprav sa

1. Zisti priečinok s playlistom. Ak ho používateľ nedal, spýtaj sa raz. Musí to byť priečinok s hudbou v počítači, **nie exportované USB pre CDJ** (skript doň zapíše CSV).
2. Over nástroje: `ffmpeg -version` a `ffprobe -version`. Ak chýbajú, povedz ako ich nainštalovať a skonči:
   - Windows: `winget install ffmpeg`, potom nové okno terminálu
   - Mac: `brew install ffmpeg`
   - Linux: `sudo apt install ffmpeg`

## 1. Kontrola

```
python3 "$S/skontroluj.py" "<priečinok>"
```

(Windows: `python` namiesto `python3`.) Trvá cca 10 s na track (jedno dekódovanie na track). Výsledok je v termináli a v `<priečinok>/kontrola_playlistu.csv` (oddeľovač `;`).

## 2. Vysvetli výsledok

Výsledok zhrň po slovensky (alebo v jazyku používateľa), od najvážnejšieho. Význam stĺpcov a hraníc je v `references/vysledky.md`, prečítaj si ho pred prvým vysvetľovaním.

1. **`!!! CDJ:`** – súbor CDJ-3000 neprehrá. Toto je blokujúce, povedz čo s tým (prekonvertovať na 16/24-bit WAV/AIFF 44,1 kHz, M4P s DRM sa nedá).
2. **`!!! POŠKODENÝ?`** – pri dekódovaní boli chyby (odrezaný alebo poškodený súbor). Na CDJ môže preskočiť alebo stíchnuť. Odporuč track vymeniť alebo ho celý prehrať.
3. **`!!! FÁZA`** – basy sú v protifáze. Na veľkom PA sú suby mono, takže basy zmiznú. Odporuč track vymeniť. `POZOR FÁZA` je slabšie varovanie: prehraj ho v mono.
4. **`clipping`** – vrcholy sú odrezané už v súbore (typicky zlý rip, „remaster“ alebo WAV dekódovaný z hlasného MP3). Trim to neopraví. Odporuč inú verziu; ak nie je, aspoň trim nižšie.
5. **`PODOZRIVÉ: ~128 kbps zdroj`** – falošná kvalita. Odporuč kúpiť WAV/AIFF/320 verziu alebo track vyradiť. Navrhni overenie v Speku.
6. **`POZOR: ~192 kbps`** – slabšia kvalita. Pri AAC z iTunes/Apple Music to môže byť falošný poplach.
7. **`trim!`** – hlasná časť tracku (95. percentil short-term LUFS, teda refrén/drop, nie tiché intro) sa líši o 3+ LU od mediánu playlistu. Povedz o koľko a ktorým smerom pohnúť trim pri tom tracku.
8. **`peak>0`** – hlasný master, trim radšej nižšie.

Pri starých masteroch (90s, vinylové ripy) môže byť menej výšok prirodzene, takže `NEVIEM` alebo `POZOR` nemusí znamenať fake. Pri takom tracku navrhni Spek a uši.

Skonči jednou vetou, či je playlist pripravený na import do rekordboxu, a pripomeň: USB pre CDJ-3000 musí byť FAT32, exFAT alebo HFS+ (nie NTFS ani APFS) a po exporte treba aspoň raz pustiť každý track z USB v rekordboxe alebo na CDJ.

## 3. Voliteľne: vyrovnané kópie

Iba ak o to používateľ požiada alebo súhlasí. Najprv povedz, že na CDJ to väčšinou netreba (stačí trim, alebo Auto Gain v rekordboxe), a že kópie zaberú miesto.

```
python3 "$S/vyrovnaj.py" "<priečinok>"            # cieľ = medián playlistu
python3 "$S/vyrovnaj.py" "<priečinok>" --ciel -9  # pevný cieľ v LUFS
```

Vyrobí kópie v `<priečinok>/_vyrovnane` (aj z podpriečinkov, so zachovanou štruktúrou), iba čistým gainom (žiadny limiter), true peak max. -1 dBTP. Predvolene vyrovnáva hlasnú časť tracku, rovnako ako kontrola (`--podla integrovana` = integrovaný LUFS). FLAC ostane 24-bit FLAC, všetko ostatné uloží ako 24-bit AIFF s tagmi a obalom (rekordbox z AIFF číta tagy a obal, z WAV často nie). Ak bol track obmedzený stropom, povedz to. Potom pusti kontrolu znova na `_vyrovnane` a ukáž, že rozdiely sú pod 3 LU.

## Pevné pravidlá

- Nikdy nemaž, neprepisuj ani nepremenúvaj originálne súbory. Nové súbory iba do `_vyrovnane`.
- Nepúšťaj skript na USB pripravené pre CDJ.
- Nesťahuj hudbu z internetu a nedávaj hudbu do gitu.
- Výsledok „OK“ neznamená 100 % istotu. Pri dôležitom tracku navrhni overenie v Speku a ušami.

## Zdroje

- `scripts/skontroluj.py` – kontrola (LUFS, true peak, clipping, fáza basov, chyby dekódovania, kvalita, CDJ formáty)
- `scripts/vyrovnaj.py` – vyrovnané kópie
- `references/vysledky.md` – ako čítať výsledky, hranice a ako boli otestované
