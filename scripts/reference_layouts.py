#!/usr/bin/env python3
"""Score well-known layouts of other languages with the same key model.

Usage: python3 reference_layouts.py OUT.tsv   (run from the project root)

This is a check of the model, not of those layouts: if the metrics are
meaningful they should reproduce what is generally reported, for example that
Dvorak and Colemak have far fewer same-finger pairs than QWERTY. Statistics
come from data/reference-*-subtitles (see ngram_counts.py).
"""
import sys

import numpy as np

import keymodel as km

EN = "abcdefghijklmnopqrstuvwxyz"
BG = "абвгдежзийклмнопрстуфхцчшщъьюя"

# Rows: Q..\ (13 keys), A..' (11 keys), Z../ (10 keys); "_" = no letter on that key.
LAYOUTS = [
    ("English", "QWERTY", EN, "data/reference-en-subtitles",
     ["q w e r t y u i o p _ _ _", "a s d f g h j k l _ _", "z x c v b n m _ _ _"]),
    ("English", "Dvorak", EN, "data/reference-en-subtitles",
     ["_ _ _ p y f g c r l _ _ _", "a o e u i d h t n s _", "_ q j k x b m w v z"]),
    ("English", "Colemak", EN, "data/reference-en-subtitles",
     ["q w f p g j l u y _ _ _ _", "a r s t d h n e i o _", "z x c v b k m _ _ _"]),
    ("Bulgarian", "BDS", BG, "data/reference-bg-subtitles",
     ["_ у е и ш щ к с д з ц _ _", "ь я а о ж г т н в м ч", "ю й ъ _ ф х п р л б"]),
]


def main(out):
    with open(out, "w", encoding="utf-8") as f:
        f.write("language\tlayout\tresting\thome\tsame_finger\talternation\trolls\tredirects\teffort\n")
        for language, name, alphabet, stats_dir, rows in LAYOUTS:
            flat = " ".join(rows).split()
            assert len(flat) == km.NPOS and sorted(c for c in flat if c != "_") == sorted(alphabet), name
            perm = np.array([flat.index(c) for c in alphabet])
            m = km.metrics(perm, *km._load_one(stats_dir, alphabet))
            cells = [m["resting keys (8)"], m["home row"], m["same-finger pairs"], m["hand alternation"],
                     m["same-hand rolls"], m["redirects"], m["mean key effort"]]
            f.write("\t".join([language, name] + [f"{x:.4f}" for x in cells]) + "\n")
            print(language, name, " ".join(f"{x:.4f}" for x in cells))


if __name__ == "__main__":
    main(sys.argv[1])
