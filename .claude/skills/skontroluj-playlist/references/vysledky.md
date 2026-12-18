# Ako čítať výsledky

## Stĺpce v CSV

| Stĺpec | Význam |
| --- | --- |
| `lufs` | Integrovaná hlasitosť celého tracku (EBU R128 / ITU-R BS.1770). Mono súbory sa merajú ako dual mono, tak ako ich hrá CDJ |
| `hlasna_cast_lufs` | 95. percentil short-term (3 s) hlasitosti = hlasitosť refrénu/dropu. Tiché intro ju neovplyvní, preto podľa nej rátame trim |
| `rozdiel_od_medianu_LU` | Rozdiel `hlasna_cast_lufs` od mediánu playlistu. 3+ LU = `trim!` |
| `true_peak` | True peak v dBTP. Nad 0 = `peak>0` |
| `kbps_v_subore` | Bitrate zapísaný v súbore. Falošné 320 tu ukáže 320, preto rozhoduje `kvalita` |
| `kvalita` | Verdikt z merania výšok, pozri nižšie |
| `vysky_17k_dB`, `vysky_19k_dB` | Energia v pásme 17–18,5 kHz a 19,2–20 kHz voči pásmu 14,5–16,2 kHz |
| `clipping_flat` | astats „Flat factor“: koľko po sebe idúcich vzoriek sedí na maxime. Nad 1 = `clipping` |
| `faza_basov` | Priemerná korelácia ľavého a pravého kanála pod 150 Hz (+1 = mono basy, 0 = nesúvisia, −1 = protifáza). Pod 0 = `!!! FÁZA`, pod 0,5 = `POZOR FÁZA` |
| `chyby_dekodovania`, `prva_chyba` | Počet chýb, ktoré FFmpeg hlásil pri dekódovaní celého súboru. Viac ako 0 = `!!! POŠKODENÝ?` |
| `cdj_problem` | Prečo CDJ-3000 súbor neprehrá (prázdne = OK) |

## Verdikt kvality

| Verdikt | Pravidlo | Typicky |
| --- | --- | --- |
| `OK` | Obe vyššie pásma nad -18 dB | WAV/AIFF/FLAC, poctivé MP3 320 (~20 kHz) |
| `POZOR: ~192 kbps alebo menej` | 19,2–20 kHz pod -18 dB | MP3 192 (~18,8 kHz), niekedy AAC 256 z iTunes |
| `PODOZRIVÉ: ~128 kbps zdroj` | 17–18,5 kHz pod -18 dB | MP3 128 prekonvertované na 320 alebo WAV (~16,7 kHz) |
| `NEVIEM (málo výšok)` | Pásmo 14,5–16,2 kHz pod -75 dBFS | Tiché intro, nahrávka bez výšok |

Namerané hodnoty pri teste: poctivé súbory -1 až -11 dB, falošné -30 až -90 dB. Hranica -18 dB je medzi nimi.

## Formáty pre CDJ-3000

Neprehrá: `.ogg`, `.m4p` (DRM), WAV/AIFF inej hĺbky ako 16/24-bit (8-bit, 32-bit integer, 32/64-bit float), FLAC/ALAC nad 24 bit, vzorkovanie nad 96 kHz, MP3/AAC nad 48 kHz, viac ako 2 kanály, iný kodek v `.m4a` než AAC/ALAC. HE-AAC hlásime ako „pravdepodobne neprehrá“.
Prehrá: MP3, AAC/M4A, WAV a AIFF 16/24-bit, FLAC, ALAC, do 96 kHz.

Zdroje: [špecifikácie Pioneer DJ](https://www.pioneerdj.com/en-us/product/player/cdj-3000/white/specifications/), [tabuľka z manuálov](https://github.com/joeselway/Pioneer-DJ-File-Formats). USB: FAT32, exFAT, HFS+ (nie NTFS).

Neoverené na reálnom CDJ: WAV s hlavičkou WAVE_EXTENSIBLE (FFmpeg ju píše do každého 24-bit WAV) robila podľa používateľov problémy najmä na starom firmvéri. Skript ju nehlási, lebo ju má veľa kúpených WAV. `vyrovnaj.py` preto píše AIFF.

## Obmedzenia

- Falošný WAV/FLAC vyrobený z MP3 320 skript neodhalí (výšky idú do ~20 kHz ako pri poctivom súbore). Spoľahlivo to nevie žiadny nástroj; druhý názor dá Fakin' The Funk alebo FLAD.
- Clipping v MP3/AAC sa nedá spoľahlivo zistiť (kodek vrcholy rozmaže), tam ostáva iba `peak>0`.
- Square-wave syntezátory (chiptune) môžu dať `clipping` aj bez skreslenia. Over ušami.
- Staré mastery a vinylové ripy majú prirodzene menej výšok: `NEVIEM`/`POZOR` nemusí byť fake.

## Ako to bolo otestované (18. 12. 2026)

Druhé kolo (po pridaní fázy, clippingu, chýb a hlasnej časti):
- Tých istých 21 variantov z 3 skladieb Adhesion znova: kvalita 21/21 správne, hodnoty výšok zhodné s prvou verziou skriptu.
- 18 syntetických súborov: 32-bit integer WAV, 8-bit WAV, 5.1 WAV (všetky `!!! CDJ`), basy v protifáze (`!!! FÁZA`, −1,00), nekorelované kanály (`POZOR FÁZA`), odrezané MP3 s poškodenými dátami (`!!! POŠKODENÝ?`, 10 chýb), tvrdo clipnutý WAV aj clipnutý a stíšený o 0,5 dB (`clipping`, flat 12,9) vs. limiter bez clippingu (flat 0,02, bez značky), mono WAV (meraný ako dual mono, rozdiel 0,0), 24-bit AIFF, 24-bit FLAC, AAC a ALAC (bez problému). Všetko správne.
- Reálne mastery: 02 (flat 29,7, vrcholy na 0 dBFS v 210 000 vzorkách) má `clipping`, 01 a 03 nie (flat 0,03 a 0). Fáza basov 0,68 až 0,93.
- `vyrovnaj.py`: MP3 s obalom → 24-bit AIFF s tagmi aj obalom, podpriečinky zachované, kontrola na `_vyrovnane` ukázala rozdiel 0,0 LU (okrem tracku obmedzeného stropom).

Prvé kolo:

- 21 súborov z 3 skladieb (CC BY-SA, Adhesion – It's Really Hot Outside!, archive.org): originály, MP3 320, MP3 192, MP3 128→320, WAV z MP3 128, o 8 dB tichšie a hlasnejšie verzie. Výsledok 21/21.
- 10 súborov na CDJ formáty (OGG, M4P, float WAV, 192 kHz WAV, AAC 96 kHz + 5 v poriadku). Výsledok 10/10.
