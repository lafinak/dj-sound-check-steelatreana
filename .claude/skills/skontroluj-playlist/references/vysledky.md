# Ako čítať výsledky

## Stĺpce v CSV

| Stĺpec | Význam |
| --- | --- |
| `lufs` | Integrovaná hlasitosť (EBU R128 / ITU-R BS.1770) |
| `rozdiel_od_medianu_LU` | Rozdiel od mediánu playlistu. 3+ LU = `trim!` |
| `true_peak` | True peak v dBTP. Nad 0 = `peak>0` |
| `kbps_v_subore` | Bitrate zapísaný v súbore. Falošné 320 tu ukáže 320, preto rozhoduje `kvalita` |
| `kvalita` | Verdikt z merania výšok, pozri nižšie |
| `vysky_17k_dB`, `vysky_19k_dB` | Energia v pásme 17–18,5 kHz a 19,2–20 kHz voči pásmu 14,5–16,2 kHz |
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

Neprehrá: `.ogg`, `.m4p` (DRM), 32/64-bit float WAV, vzorkovanie nad 96 kHz, MP3/AAC nad 48 kHz.
Prehrá: MP3, AAC/M4A, WAV a AIFF 16/24-bit, FLAC, ALAC, do 96 kHz.

## Ako to bolo otestované (18. 12. 2026)

- 21 súborov z 3 skladieb (CC BY-SA, Adhesion – It's Really Hot Outside!, archive.org): originály, MP3 320, MP3 192, MP3 128→320, WAV z MP3 128, o 8 dB tichšie a hlasnejšie verzie. Výsledok 21/21.
- 10 súborov na CDJ formáty (OGG, M4P, float WAV, 192 kHz WAV, AAC 96 kHz + 5 v poriadku). Výsledok 10/10.
