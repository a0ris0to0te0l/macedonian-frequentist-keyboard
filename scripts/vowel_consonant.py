#!/usr/bin/env python3
"""Vowel-consonant structure of letter pairs, and what it implies for hand alternation.

Usage: python3 scripts/vowel_consonant.py OUT.tsv   (run from the project root)

For each language the within-word letter pairs are divided into vowel-vowel,
vowel-consonant, consonant-vowel and consonant-consonant pairs. The share of
mixed pairs is compared with the share expected if the two letters of a pair
were independent, given how often vowels occupy the first and the second place.
A layout that puts all vowels on one hand and all consonants on the other would
alternate hands on exactly the mixed pairs, so their share is the alternation
that the language offers to such a split. The last columns give, for the
Macedonian layouts, the hand alternation actually reached and how much of it
comes from mixed pairs.

Vowels: Macedonian а е и о у; Bulgarian а е и о у ъ ю я; English a e i o u.
"""
import sys

import numpy as np

import keymodel as km

BLEND = "data/classla-web-mk-sample:0.5,data/opensubtitles-mk:0.5"
BG = "абвгдежзийклмнопрстуфхцчшщъьюя"
EN = "abcdefghijklmnopqrstuvwxyz"
LANGUAGES = [
    ("Macedonian", "blend", lambda: km.load_stats(BLEND), km.MK, "аеиоу"),
    ("Macedonian", "Wikipedia", lambda: km._load_one("data/wikipedia-mk"), km.MK, "аеиоу"),
    ("Bulgarian", "subtitles", lambda: km._load_one("data/reference-bg-subtitles", BG), BG, "аеиоуъюя"),
    ("English", "subtitles", lambda: km._load_one("data/reference-en-subtitles", EN), EN, "aeiou"),
]
LAYOUTS = [("Standard", "layouts/mk-standard.txt"), ("BDS-based", "layouts/candidate-bds-v3.txt"),
           ("BDS-adjusted", "layouts/candidate-bds-adjusted-v3.txt"),
           ("Alternation", "layouts/candidate-alternation-v2.txt"), ("Rolls", "layouts/candidate-rolls-v2.txt")]


def main(out):
    with open(out, "w", encoding="utf-8") as f:
        f.write("kind\tlanguage\tsource\tvowel_letters\tVV\tVC\tCV\tCC\tmixed\tmixed_if_independent\tratio\n")
        for language, source, load, alphabet, vowels in LANGUAGES:
            letters, bigrams, _ = load()
            v = np.array([c in vowels for c in alphabet])
            vv, vc = bigrams[np.ix_(v, v)].sum(), bigrams[np.ix_(v, ~v)].sum()
            cv, cc = bigrams[np.ix_(~v, v)].sum(), bigrams[np.ix_(~v, ~v)].sum()
            first, second = vv + vc, vv + cv                       # vowel in first / second place
            independent = first * (1 - second) + (1 - first) * second
            row = [letters[v].sum(), vv, vc, cv, cc, vc + cv, independent, (vc + cv) / independent]
            f.write(f"language\t{language}\t{source}\t" + "\t".join(f"{x:.4f}" for x in row) + "\n")
            print(language, source, " ".join(f"{x:.3f}" for x in row))
        f.write("kind\tlayout\tvowels_left\tvowels_right\talternation\talternation_mixed\tmixed_alternating\n")
        letters, bigrams, _ = km.load_stats(BLEND)
        v = np.array([c in "аеиоу" for c in km.MK])
        mixed = np.logical_xor.outer(v, v)
        for name, path in LAYOUTS:
            perm = km.read_layout(path)
            left = km.LEFT[perm]
            alt = np.logical_xor.outer(left, left)
            a, am = bigrams[alt].sum(), bigrams[alt & mixed].sum()
            vl = "".join(c for c, x, l in zip(km.MK, v, left) if x and l)
            vr = "".join(c for c, x, l in zip(km.MK, v, left) if x and not l)
            f.write(f"layout\t{name}\t{vl}\t{vr}\t{a:.4f}\t{am:.4f}\t{am / bigrams[mixed].sum():.4f}\n")
            print(name, vl, vr, f"{a:.3f} {am:.3f} {am / bigrams[mixed].sum():.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
