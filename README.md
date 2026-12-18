# DJ sound check

Rýchla kontrola playlistu pred hraním na veľkom PA. Pre každý track zistí:

- **hlasitosť (LUFS)** celého tracku aj jeho hlasnej časti (refrén/drop) a o koľko je track tichší/hlasnejší ako zvyšok playlistu (koľko treba dorovnať trimom),
- **true peak** (hlasné mastery nad 0 dB) a **clipping** (vrcholy odrezané už v súbore),
- **basy v protifáze** (na veľkom PA sú suby mono, takéto basy zmiznú),
- **poškodené súbory** (chyby pri dekódovaní, odrezaný koniec),
- **falošný bitrate**: MP3 „320“ prekonvertované zo 128 kbps, 192 kbps súbory a WAV/FLAC vyrobené z MP3,
- **súbory, ktoré CDJ-3000 / rekordbox neprehrá**: `.ogg`, `.m4p` (DRM), WAV/AIFF inej hĺbky ako 16/24-bit (8-bit, 32-bit, float), viac ako 96 kHz, MP3/AAC nad 48 kHz, viac ako 2 kanály.

Súbory nemení. Výsledok vypíše do okna a uloží do `kontrola_playlistu.csv` v priečinku s playlistom (otvoríš v Exceli).

## Čo treba nainštalovať (raz)

**Windows**
1. Python: https://www.python.org/downloads/ (pri inštalácii zaškrtni *Add python.exe to PATH*).
2. FFmpeg: otvor *Príkazový riadok* a zadaj `winget install ffmpeg`. Potom príkazový riadok zatvor a otvor znova.

**Mac**
1. Homebrew: https://brew.sh
2. V Termináli: `brew install ffmpeg python`

## Spustenie

1. Stiahni repo: zelené tlačidlo **Code → Download ZIP** a rozbaľ ho (alebo `git clone`).
2. **Windows:** pretiahni priečinok s playlistom myšou na `skontroluj-windows.bat`.
   **Mac:** dvojklik na `skontroluj-mac.command` a pretiahni do okna priečinok s playlistom. Ak ho Mac zablokuje (macOS Sequoia už nepustí cez pravý klik → Otvoriť): *Nastavenia systému → Súkromie a bezpečnosť → Aj tak otvoriť*. Alebo ho obíď úplne a spusti v Termináli `python3 skontroluj.py "/cesta/k/playlistu"`.
3. Alebo z terminálu: `python3 skontroluj.py "/cesta/k/playlistu"` (Windows: `python skontroluj.py "C:\cesta\k\playlistu"`).

Na 10 trackov to trvá cca 1 až 2 minúty.

**Kedy to spustiť:** na priečinku s hudbou v počítači **pred importom do rekordboxu**, nie na exportovanom USB. Skript do priečinka zapíše `kontrola_playlistu.csv` a na USB pre CDJ tam nemá čo robiť. Postup: kontrola → oprav/vymeň označené súbory → import do rekordboxu → analýza → export na USB.

## S Claude Code (skill)

Repo obsahuje Claude Code skill `skontroluj-playlist` v `.claude/skills/`. Otvor priečinok repa v [Claude Code](https://claude.com/claude-code) a napíš napr. *„skontroluj môj playlist v C:\Hudba\Steel“* alebo `/skontroluj-playlist "cesta"`. Claude spustí kontrolu, vysvetlí výsledky po slovensky a na požiadanie vyrobí hlasitostne vyrovnané kópie do podpriečinka `_vyrovnane` (iba čistý gain, true peak max. -1 dBTP, 24-bit AIFF s tagmi a obalom, originály sa nemenia).

Vyrovnané kópie aj bez Claude: `python3 .claude/skills/skontroluj-playlist/scripts/vyrovnaj.py "/cesta/k/playlistu"`. Na CDJ to väčšinou netreba, stačí trim.

## Ako čítať výsledok

| Stĺpec / značka | Čo znamená | Čo spraviť |
| --- | --- | --- |
| `LUFS` | Priemerná hlasitosť tracku | |
| `ROZDIEL` | O koľko LU je track hlasnejší (+) alebo tichší (−) ako medián playlistu | |
| `HLASNÁ` | Hlasitosť hlasnej časti tracku (refrén/drop), podľa nej sa ráta trim | |
| `trim!` | Rozdiel 3 LU a viac | Pri tomto tracku uber/pridaj trim o približne túto hodnotu |
| `peak>0` | True peak nad 0 dB, hlasný master | Trim radšej o kúsok nižšie, sleduj meter |
| `clipping` | Vrcholy sú odrezané už v súbore | Trim to neopraví, hľadaj inú verziu |
| `!!! FÁZA` | Basy v protifáze, na suboch zmiznú | Vymeň track |
| `!!! POŠKODENÝ?` | Chyby pri dekódovaní | Prehraj celý alebo vymeň |
| `OK` | Výšky sú tam, kde majú byť | |
| `POZOR: ~192 kbps` | Výšky končia okolo 19 kHz | Ak môžeš, vymeň za 320/WAV |
| `PODOZRIVÉ: ~128 kbps zdroj` | Výšky odrezané okolo 16–17 kHz, aj keď súbor tvrdí 320 alebo WAV | Vymeň za kúpenú verziu alebo vyhoď zo setu |
| `NEVIEM` | Track nemá dosť výšok na posúdenie | Over v [Spek](https://www.spek.cc/) a ušami |
| `!!! CDJ: ...` | Formát, ktorý CDJ-3000 neprehrá | Prekonvertuj (napr. na 16/24-bit WAV/AIFF 44,1 kHz) alebo kúp inú verziu. M4P s DRM sa prekonvertovať nedá |

**Pozor na AAC z iTunes/Apple Music (256 kbps):** Apple kodek môže orezávať výšky trochu nižšie, takže kúpený AAC súbor môže ukázať `POZOR: ~192 kbps` aj keď je v poriadku. Na veľké PA je AAC 256 použiteľné.

Stĺpec `KBPS` je bitrate zapísaný v súbore. Falošné 320 tu ukáže 320, preto rozhoduje stĺpec `KVALITA`.

## Ako to funguje

- Hlasitosť a true peak: filter FFmpeg `ebur128` (EBU R128 / ITU-R BS.1770).
- Kvalita: FFT filter zmeria energiu v pásmach 14,5–16,2 kHz, 17–18,5 kHz a 19,2–20 kHz. Ak je vyššie pásmo o viac ako 18 dB pod spodným, výšky boli odrezané kodekom (MP3 128 kbps končí ~16–17 kHz, 192 kbps ~19 kHz, 320 kbps ~20 kHz).

**USB pre CDJ-3000:** FAT32, exFAT alebo HFS+, nie NTFS. Po exporte pusti každý track z USB aspoň raz.

**Otestované** 18. 12. 2026 (druhé kolo s fázou, clippingom a chybami: pozri `.claude/skills/skontroluj-playlist/references/vysledky.md`) na 21 súboroch z 3 skladieb (WAV, CC BY-SA, [Adhesion – It's Really Hot Outside!](https://archive.org/details/ItsReallyHotOutside)): originály, poctivé 320, 192, falošné 128→320, WAV vyrobené zo 128 kbps MP3, tiché a hlasné mastery. Výsledok: 21/21 správne. Kontrola CDJ formátov otestovaná na 10 súboroch (OGG, M4P, 32-bit float WAV, 192 kHz WAV, AAC 96 kHz, plus WAV/AIFF/FLAC/AAC, ktoré prejsť majú): 10/10 správne. Nie je to 100 % test: dobre urobený fake alebo nahrávka bez výšok ho môže oklamať, preto podozrivé súbory pozri aj v Speku.

## Ďalšie nástroje

- [Spek](https://www.spek.cc/): spektrogram, na overenie podozrivých súborov očami.
- [Fakin' The Funk](https://www.digitaldjtips.com/2017/02/exclusive-fakin-the-funk-app-weeds-out-crap-music-files/) (Windows): hromadná kontrola bitrate.
- [LoudScan](https://github.com/Blaztekk/LoudScan): HTML report hlasitosti celého priečinka.

Celý zvukový checklist na večer (gain staging, soundcheck, otázky pre zvukára, záložný plán) je v [CHECKLIST.md](CHECKLIST.md).

## Licencia

MIT. V repe nie je žiadna hudba a ani sem nepatrí.
