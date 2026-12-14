# Letter statistics of Macedonian and frequency-based keyboard layouts

Data, code and candidate layouts for the paper *Letter statistics of Macedonian and
frequency-based keyboard layouts* (`paper/paper.tex`).

The standard Macedonian layout copies the QWERTY positions of the Latin letters. This project
measures the letter statistics of Macedonian, scores the standard layout against them, and
derives candidate layouts that rearrange only the 31 letters.

## Candidate layouts

| Name | File | Idea |
|---|---|---|
| Standard | `layouts/mk-standard.txt` | the current layout, for comparison |
| BDS-based | `layouts/candidate-bds-v3.txt` | the Bulgarian BDS layout with the Macedonian-only letters where a BDS typist would look for them: ќ on the key of щ, ј on й, њ on ь, љ on я, џ on ю, ѓ on э; the key of ъ gives ` (Shift: ;) and ѕ sits right of ц |
| BDS-adjusted | `layouts/candidate-bds-adjusted-v3.txt` | BDS-based with six shared letters moved (и о с з в т) and the Macedonian-only letters placed by cost |
| Alternation | `layouts/candidate-alternation-v2.txt` | optimised from scratch, rewards changing hands |
| Rolls | `layouts/candidate-rolls-v2.txt` | optimised from scratch, rewards same-hand rolls |

These are candidates for discussion and testing. None has been tested with typists.

<p align="center">
  <img src="paper/figures/layouts.png" width="560"
       alt="The standard Macedonian layout and the four candidate layouts">
</p>

The standard layout (a) and the four candidates (b to e). The small figure on each key is the
letter's share in per cent. Colours mark the finger: red for the little finger, orange for the
ring finger, green for the middle finger and blue for the index finger; the stronger the colour,
the larger the share of the letter. A heavy outline marks the eight resting keys, and grey keys
hold punctuation.

For phones the analysis is separate (`results/phone.tsv`, `results/phone-thumbs.tsv`): the
desktop candidates are not meant for touch screens. The phone layouts of the paper are in
`layouts/heliboard/` (see below).

## Trying a layout on Linux (X11)

`xkb/symbols/mkopt` holds X Keyboard Extension definitions of the four candidates.
`./try-layout.sh alternation` (or `bds`, `bdsplus`, `rolls`) loads one for the current session
without installing anything; `./try-layout.sh off` restores the normal layouts. The script
assumes the layout list `us,bg,mk,cn`; edit the two `NORMAL_` lines at its top to match yours.

## Installing a layout (Linux; Windows and macOS untested)

`installers/` holds the same four layouts for the three desktop systems. The files are
generated from the XKB definitions by `scripts/make_installers.py`, so every key gives the same
characters on each system (plain, Shift, AltGr or Option, and both together). **The Windows and
macOS files were produced on Linux and have not been tried on those systems.** Reports are welcome.

| Layout | Linux | Windows | macOS |
|---|---|---|---|
| Alternation | `installers/linux/mkalt.sh` | `installers/windows/mkalt.klc` | `installers/macos/mkalt.keylayout` |
| Rolls | `installers/linux/mkrolls.sh` | `installers/windows/mkrolls.klc` | `installers/macos/mkrolls.keylayout` |
| BDS-based | `installers/linux/mkbds.sh` | `installers/windows/mkbds.klc` | `installers/macos/mkbds.keylayout` |
| BDS-adjusted | `installers/linux/mkbdsadj.sh` | `installers/windows/mkbdsadj.klc` | `installers/macos/mkbdsadj.keylayout` |

- Linux: run the script with `sudo sh`, for example `sudo sh installers/linux/mkbds.sh`, and
  choose the layout in the keyboard settings of the desktop (it is listed under Macedonian; log
  out and in if it does not show). Each script is a single file that needs nothing else from
  this project. It adds the layout to the system Macedonian layout `mk` as a variant (`alt`,
  `rolls`, `bds` or `bdsadj`) and lists it for the keyboard settings; the standard Macedonian
  layout stays as it is, and several of the four can be installed side by side.
  `sudo sh installers/linux/mkbds.sh --remove` takes the layout out again and leaves the system
  files as they were. An update of the system package `xkb-data` (xkeyboard-config) also puts
  the original files back, so the script has to be run again after it. Where IBus is installed,
  the script also adds the layout to the keyboard layouts that IBus lists (run `ibus restart`
  and add it in the IBus preferences). The BDS-based layout is
  installed this way on Debian 13 (Cinnamon, X11); the other three scripts were run only on a
  copy of the system files, where the layouts compile to the same keys as the definitions in
  `xkb/symbols/mkopt`.
- Windows: open the `.klc` file in Microsoft Keyboard Layout Creator 1.4, choose
  *Project → Build DLL and Setup Package*, run the `setup.exe` it writes, and add the layout
  under the Macedonian language in the system settings. Uninstall it under *Apps* like any program.
- macOS: copy the `.keylayout` file to `~/Library/Keyboard Layouts/`, log out and in, and add it
  under *System Settings → Keyboard → Input Sources* (it is listed under *Others* or
  *Macedonian*). With Command or Control held, the keys give the US letters, so shortcuts stay
  where they are.
- The alternation and rolls layouts keep the punctuation of the standard Macedonian layout,
  with № on Shift+7 and & on AltGr+7. The two BDS layouts keep the punctuation of BDS, except
  that the key of ъ gives ` (Shift: ; and AltGr+Shift: §), because the semicolon key holds a letter.

## Trying a phone layout on Android (HeliBoard, untested)

`layouts/heliboard/` holds phone layouts as custom layouts for the open-source keyboard
[HeliBoard](https://github.com/HeliBorg/HeliBoard): the five layouts of the paper's phone figure
(panels b to f; panel a is the Android layout, which HeliBoard already has) and the four desktop
candidates carried over to the phone (panels g to j). The files are written by `scripts/make_heliboard.py`;
the numbers in the tables below are in `results/phone-thumbs.tsv` and `results/phone-ports.tsv`. **They have not been tried on a phone.**

<p align="center">
  <img src="paper/figures/phones.png" width="640"
       alt="The Android layout, five phone layouts and the four desktop candidates carried over to the phone">
</p>

The percentage in each title is the share of ambiguous word tokens. The small figure on each key
is the letter's share in per cent. Colours mark the thumb of the two-thumb model, blue for the
left and orange for the right, and are stronger for letters with a larger share. In panels b to
d a heavy outline marks a letter moved from the Android layout.

| Panel | File | Letters moved | Ambiguous word tokens | Predicted two-thumb rate |
|---|---|---|---|---|
| a | (Android layout, built in) | 0 | 25.3% | 62.2 words per minute |
| b | `mk-phone-b-4-moved.txt` | 4 (и with г, н with ж) | 7.0% | +0.2% |
| c | `mk-phone-c-9-moved.txt` | 9 | 2.9% | +1.3% |
| d | `mk-phone-d-15-moved.txt` | 15 | 2.1% | +7.4% |
| e | `mk-phone-e-balanced.txt` | 30 | 1.4% | +10.3% |
| f | `mk-phone-f-two-thumbs.txt` | 30 | 32.3% | +17.8% |

A word token counts as ambiguous if a slip to a neighbouring key turns it into another common
word, so a lower share leaves less for automatic correction to guess. Layout f is the fastest in
the model but more ambiguous than the Android layout. The rates are model predictions for an
expert typing with two thumbs, not measurements.

The desktop candidates carried over to the phone, for those who want one arrangement on both
devices, as BDS typists have for Bulgarian. The standard-key candidates are carried over like the
Macedonian phone layout (the two last letters of the top row go to the end of the bottom row) and
the BDS candidates are carried over unchanged: without the ` key their rows already have 11, 11 and
9 letters, so the phone has exactly the desktop arrangement. (The Bulgarian BDS phone layout instead
moves б to the end of the top row, so on these layouts the letters right of the ъ key sit one key
further left than a Bulgarian BDS phone typist is used to.)

| Desktop layout | File | Ambiguous word tokens | Predicted two-thumb rate | Thumbs alternate |
|---|---|---|---|---|
| Alternation | `mk-desktop-alternation.txt` | 40.2% | +10.1% | 78.2% |
| Rolls | `mk-desktop-rolls.txt` | 42.9% | +2.2% | 49.8% |
| BDS-based | `mk-desktop-bds.txt` | 52.0% | +7.8% | 77.5% |
| BDS-adjusted | `mk-desktop-bds-adjusted.txt` | 43.6% | +10.8% | 78.4% |

Carried over, the layouts keep their rhythm and are faster in the model than the Android layout,
but all four are more ambiguous than it (25.3%): a desktop layout puts the most frequent letters
side by side on the middle row, where a slip of the thumb turns one common word into another.

To set one up:

1. Copy the file to the phone.
2. In HeliBoard open *Settings → Languages & Layouts* and switch off *use system languages*.
3. Tap Macedonian, tap the + next to *layout* and choose *add custom layout*.
4. Load the file, or create a layout from scratch and paste the letters in the same form: one
   letter per line and an empty line between the three rows.
5. Select the new layout for Macedonian.

The files hold only the letters. Shift, delete, space and the bottom row come from HeliBoard's
separate functional layout, and the long-press forms of the language apply to custom layouts as
well, according to the HeliBoard documentation
([layouts.md](https://github.com/Helium314/HeliBoard/blob/main/layouts.md),
[wiki](https://github.com/HeliBorg/HeliBoard/wiki/2.-Layouts)). Menu names may differ between
versions of the app.

## Contents

- `data/` – frequency tables of letters, pairs, triples and words:
  - `classla-web-mk-sample`, `opensubtitles-mk`: the two design sources;
  - `wikipedia-mk`: test source, not used in the design;
  - `wikipedia-articles`: letter counts of single Wikipedia articles with at least 10,000 letters
    (Macedonian, Bulgarian, Slovene, and the first part of the Russian, Serbian and Ukrainian dumps),
    for the single-text fits; `mk-pairs.tsv` adds the counts of seven letter pairs per Macedonian
    article, used to respell the texts by Bulgarian conventions;
  - `reference-en-subtitles`, `reference-bg-subtitles`: English and Bulgarian counts for the model check.
- `layouts/` – layout files (three rows of letters); `layouts/heliboard/` – the phone layouts and
  the desktop candidates carried over to the phone, as HeliBoard custom layouts.
- `xkb/`, `installers/` – the candidates as XKB definitions and as installers for Linux, Windows and macOS.
- `scripts/` – everything that produces the numbers. Run from the project root.
  - `corpus_stats.py`, `ngram_counts.py`, `wiki_text.py`, `web_texts.py`: counts from corpora;
  - `keymodel.py`, `score_layout.py`: key model and metrics;
  - `optimize.py`, `frontier.py`, `pick_frontier.py`, `make_bds_variant.py`: searches;
  - `sensitivity.py`, `reference_layouts.py`, `letter_distribution.py`: checks of the model;
  - `letter_distribution.py`, `letter_models.py`, `vowel_consonant.py`: rank-frequency models of the letters
    (pooled corpora, single Wikipedia articles, the same articles cut to their most frequent
    letters, long web texts (`data/web-texts/`), Macedonian against Bulgarian and against Serbian
    on their shared letters, and Macedonian respelled by Bulgarian conventions) and the
    vowel–consonant structure of letter pairs;
  - `plot_k_tail.py`: the parameter K against the share of the five rarest letters in every single
    text (`paper/figures/k-tail.png`, `results/k-tail.tsv`), and the same for Macedonian and
    Bulgarian with the respelled Macedonian texts (`paper/figures/k-respelled.png`);
  - `cognates_bg_mk.py`: Macedonian counterparts of the Bulgarian letters ъ, я and щ in pairs of
    corresponding subtitle word forms (`data/reference-bg-subtitles/words.tsv`,
    `results/cognates-bg-mk.tsv`); `results/cognates-bg-mk-sample.tsv` is the random sample of
    matched pairs that the author checked by hand (column `correct`);
  - `layout_ci.py` (with `corpus_stats.py units`): bootstrap intervals of the layout measures over
    texts, written to `results/layout-ci.tsv`;
  - `keystroke_classes.py`, `keystroke_stats.py`, `keystroke_fit.py`: comparison with typing times;
  - `phone_model.py`, `phone_thumbs.py`: touch-screen models (one finger; two thumbs) and neighbour-key ambiguity;
    `phone_ports.py`: the desktop candidates carried over to the phone and scored with the two-thumb model;
  - `make_xkb.py`: XKB definitions; `make_installers.py`: Linux, Windows and macOS installers from them;
    `make_heliboard.py`: HeliBoard files of the phone layouts and of the desktop candidates;
    `make_paper_tables.py`: every table and number in the paper.
- `results/` – outputs of the scripts that the paper reads.
- `paper/` – LaTeX sources, built inside `paper/` with `latexmk -lualatex FILE.tex`:
  `paper.tex` is the full report with all detail tables, and `paper.pdf` its compiled copy.

Requirements: Python 3 with NumPy and SciPy; LuaLaTeX with biblatex-apa and biber for the paper;
`xkbcomp` and the X11 headers for `make_installers.py`.

## Scoring a layout of your own

    python3 scripts/score_layout.py data/classla-web-mk-sample:0.5,data/opensubtitles-mk:0.5 my-layout.txt

## Sources and licences

- Code: MIT licence (`LICENSE`).
- Layout files, XKB definitions, Windows and macOS sources, paper and the tables in `results/` and `data/`: CC BY 4.0,
  with the exceptions below.
- `data/classla-web-mk-sample` is derived from CLASSLA-web.mk 1.0 (CC0), http://hdl.handle.net/11356/1932.
- `data/opensubtitles-mk` and `data/reference-*-subtitles` are derived from OpenSubtitles v2024
  as distributed by OPUS, https://opus.nlpl.eu/OpenSubtitles/.
- `data/wikipedia-articles` is derived from the Wikipedia dumps of December 2026 (CC BY-SA 4.0).
- `data/wikipedia-mk` is derived from the Macedonian Wikipedia dump of 1 December 2026
  (CC BY-SA 4.0), https://dumps.wikimedia.org/mkwiki/.
- `data/web-texts` (letter counts of web texts with at least 10,000 letters, written by
  `web_texts.py` from the first 300 MB of each corpus file) is derived from CLASSLA-web.mk 1.0,
  CLASSLA-web.bg 1.0 (http://hdl.handle.net/11356/1928) and CLASSLA-web.sr 1.0
  (http://hdl.handle.net/11356/1931), all CC0. The Serbian counts use only paragraphs whose source
  was in Cyrillic, turned back from the Latin script in which the corpus stores them.
- `paper/figures/maps/` holds two maps from Wikimedia Commons, unchanged and under CC BY-SA 3.0, not
  CC BY 4.0: `bulgarian-dialect-atlas-yus.png` ("Bulgarian dialect map-yus", by Jingiby and later
  contributors, https://commons.wikimedia.org/wiki/File:Bulgarian_dialect_map-yus.png) and
  `macedonian-dialects.png` ("Macedonian Slavic dialects", by Fut.Perf.,
  https://commons.wikimedia.org/wiki/File:Macedonian_Slavic_dialects.png).
- `results/keystrokes-*` are derived from the 136M Keystrokes dataset (Dhakal, Feit, Kristensson
  and Oulasvirta, CHI 2018), which is free for non-commercial research with attribution:
  https://userinterfaces.aalto.fi/136Mkeystrokes/. The raw data are not included.

The corpora themselves are not redistributed here; download them from their publishers.
