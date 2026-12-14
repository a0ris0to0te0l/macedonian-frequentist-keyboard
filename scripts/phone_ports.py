#!/usr/bin/env python3
"""Carry the desktop candidates over to the phone and score them with the two-thumb model.

Usage: python3 scripts/phone_ports.py OUT.tsv        (from the project root; results/phone-ports.tsv)

The phone keyboard has rows of 11, 11 and 9 keys.

  * The Macedonian phone layout moves the two last letters of the top row of the desktop layout
    (ѓ ж) to the end of the bottom row; this rule is used for the candidates on the standard
    keys (alternation, rolls).
  * The two BDS candidates need no rule (the author's choice of 2026-12-13): on the desktop the
    key of ъ holds a punctuation sign and one letter sits right of ц, so their rows already have
    11, 11 and 9 letters and are carried over as they are. The phone then has exactly the desktop
    arrangement. It differs from the Bulgarian BDS phone layout, which moves the last letter of
    the bottom row (б) to the end of the top row: the letters right of the key of ъ sit one key
    further left, and б ends the bottom row.

The output has the columns of results/phone-thumbs.tsv that apply.
"""
import sys
from pathlib import Path

import numpy as np

import keymodel as km

ROOT = Path(__file__).resolve().parent.parent
AOSP_MK = ["љ њ е р т ѕ у и о п ш", "а с д ф г х ј к л ч ќ", "з џ ц в б н м ѓ ж"]       # Macedonian phone layout
BDS_BG = ["у е и ш щ к с д з ц б", "ь я а о ж г т н в м ч", "ю й ъ э ф х п р л"]       # Bulgarian BDS phone layout
BDS_DESKTOP = ["у е и ш щ к с д з ц", "ь я а о ж г т н в м ч", "ю й ъ э ф х п р л б"]  # BDS letter rows on a desktop
CANDIDATES = [("Alternation", "candidate-alternation-v2.txt", "standard"), ("Rolls", "candidate-rolls-v2.txt", "standard"),
              ("BDS-based", "candidate-bds-v3.txt", "bds"), ("BDS-adjusted", "candidate-bds-adjusted-v3.txt", "bds")]


def desktop_rows(name):
    path = ROOT / "layouts" / name
    return [line.split() for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and line[0] != "#"]


def port_standard(rows):
    top, mid, bottom = rows
    return [top[:11], mid, bottom + top[11:]]


def port_bds_bulgarian(rows):
    """The rule of the Bulgarian BDS phone layout; used only to check that we read it correctly."""
    top, mid, bottom = ([k for k in row if k != "_"] for row in rows)
    return [top + bottom[-1:], mid, bottom[:-1]]


def port_bds(rows):
    return [[k for k in row if k != "_"] for row in rows]


def ports():
    """(name, rows) of the four desktop candidates on the phone; rows are three lists of letters."""
    # the rule for the standard keys reproduces the Macedonian phone layout, and the Bulgarian BDS phone layout is read correctly
    assert port_standard(desktop_rows("mk-standard.txt")) == [r.split() for r in AOSP_MK]
    assert port_bds_bulgarian([r.split() for r in BDS_DESKTOP]) == [r.split() for r in BDS_BG]
    out = []
    for name, path, rule in CANDIDATES:
        rows = (port_standard if rule == "standard" else port_bds)(desktop_rows(path))
        assert [len(r) for r in rows] == [11, 11, 9] and sorted(c for r in rows for c in r) == sorted(km.MK), name
        out.append((name, rows))
    return out


def main(out_path):
    import phone_model as pm
    import phone_thumbs as pt
    m, f = pm.Model(), pt.fitts_matrix()
    full = pt.Vocab(m.words)
    t0 = pt.thumb_time(pm.AOSP_PERM, full, f)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("layout\tmoved\tms_per_char\twpm\ttime_change\tthumb_alternation\tambiguous_tokens\trows\n")
        for name, rows in ports():
            flat = [c for r in rows for c in r]
            perm = np.array([flat.index(c) for c in km.MK])
            t, left = pt.thumb_time(perm, full, f), pt.LEFT[perm]
            alt = float((m.p_ll * (left[:, None] != left[None, :])).sum() / m.p_ll.sum())
            row = [name, str(int((perm != pm.AOSP_PERM).sum())), f"{t:.2f}", f"{60000 / (5 * t):.2f}", f"{t / t0 - 1:.4f}",
                   f"{alt:.4f}", f"{m.ambiguous_tokens(perm):.4f}", " / ".join(" ".join(r) for r in rows)]
            fh.write("\t".join(row) + "\n")
            print("  ".join(row), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
