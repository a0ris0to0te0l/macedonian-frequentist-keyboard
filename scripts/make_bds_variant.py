#!/usr/bin/env python3
"""Build a Macedonian layout on top of the Bulgarian BDS layout.

Usage: python3 make_bds_variant.py STATS OUT.txt

The 24 letters that Bulgarian and Macedonian share keep their BDS keys. The
Macedonian-only letters take the keys of the related Bulgarian-only letters, so
that a BDS typist finds them where the corresponding Bulgarian letter is (the
author's choice of 2026-12-13):

    щ -> ќ   ще / ќе, нощ / ноќ          й -> ј   the same sound
    ь -> њ   нь is њ                      я -> љ   beside њ, the other soft consonant
    ъ -> `   the sign typed for the dark vowel; Shift gives the semicolon
    ю -> џ, э -> ѓ                        no correspondence

The key of ъ therefore holds no letter, and ѕ, the rarest letter, takes the key
right of ц, where BDS has the semicolon.

For comparison, all 5040 orders of the seven Macedonian-only letters on the seven
keys they occupy are scored with the alternation cost function, and the distance
of the chosen layout from the cheapest is reported.
"""
import itertools
import sys

import numpy as np

import keymodel as km
import optimize

# BDS letter rows as shipped in xkeyboard-config bg(bds); "_" marks a key that BDS uses for punctuation.
BDS_BG = ["_ у е и ш щ к с д з ц _ _", "ь я а о ж г т н в м ч", "ю й ъ э ф х п р л б"]
# Bulgarian-only letter -> what its key gives in the Macedonian layout ("_" = no letter)
CHOSEN = {"щ": "ќ", "ь": "њ", "я": "љ", "ю": "џ", "й": "ј", "ъ": "_", "э": "ѓ"}
EXTRA = {11: "ѕ"}           # position in the flat list of keys -> letter: the key right of ц
MK_ONLY = "ѓѕјљњќџ"


def main(stats_spec, out_path):
    bg_flat = " ".join(BDS_BG).split()
    cost = optimize.make_cost(km.load_stats(stats_spec), optimize.STYLES["alternation"])

    flat = [CHOSEN.get(ch, ch) for ch in bg_flat]
    for pos, letter in EXTRA.items():
        assert flat[pos] == "_"
        flat[pos] = letter
    assert sorted(ch for ch in flat if ch != "_") == sorted(km.MK)
    perm = np.array([flat.index(c) for c in km.MK])
    chosen = cost(perm)

    ids = [km.MK.index(c) for c in MK_ONLY]
    trial, costs = perm.copy(), []
    for order in itertools.permutations(perm[ids]):
        trial[ids] = order
        costs.append(cost(trial))
    cheapest = min(costs)

    rows = km.layout_rows(perm)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# Macedonian on the BDS skeleton: shared letters keep their BDS keys, Macedonian-only letters take\n")
        f.write("# the keys of the related Bulgarian-only letters (щ>ќ ь>њ я>љ ю>џ й>ј э>ѓ). The key of ъ gives the\n")
        f.write("# grave accent (Shift: semicolon), and ѕ takes the semicolon key right of ц.\n")
        f.write(f"# cost={chosen:.4f}; cheapest order of the seven letters on the same keys={cheapest:.4f}\n")
        f.write("# Rows: Q..\\ (13 keys), A..' (11 keys), Z../ (10 keys); _ = punctuation\n")
        f.write("\n".join(rows) + "\n")
    print("\n".join(rows))
    print(f"cost {chosen:.4f}, cheapest of the {len(costs)} orders on the same seven keys {cheapest:.4f} "
          f"(chosen: {100 * (chosen / cheapest - 1):.1f}% above it), dearest {max(costs):.4f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
