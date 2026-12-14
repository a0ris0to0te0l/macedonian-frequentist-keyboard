#!/usr/bin/env python3
"""Score 31-letter Macedonian layouts against corpus statistics.

Usage: python3 score_layout.py STATS LAYOUT.txt [LAYOUT2.txt ...]

STATS is a directory written by corpus_stats.py, or a weighted blend such as
"data/a:0.5,data/b:0.5". Layout files have three rows of space-separated
letters (13, 11 and 7 keys); see keymodel.py.
"""
import sys
from pathlib import Path

import numpy as np

import keymodel as km


def main():
    letters, bigrams, trigrams = km.load_stats(sys.argv[1])
    results = []
    for path in sys.argv[2:]:
        perm = km.read_layout(path)
        m = km.metrics(perm, letters, bigrams, trigrams)
        sfb = bigrams * km.SFB[np.ix_(perm, perm)]
        worst = sorted(((sfb[a, b], km.MK[a] + km.MK[b]) for a in range(31) for b in range(31)
                        if sfb[a, b] > 0), reverse=True)[:8]
        results.append((Path(path).stem, m, worst, km.finger_loads(perm, letters)))

    w = max(len(k) for k in results[0][1])
    cw = max(len(r[0]) for r in results) + 2
    print(" " * w + "".join(f"{r[0]:>{cw}}" for r in results))
    for k in results[0][1]:
        fmt = (lambda v: f"{v:>{cw}.3f}") if k == "mean key effort" else (lambda v: f"{v:>{cw}.2%}")
        print(f"{k:<{w}}" + "".join(fmt(r[1][k]) for r in results))
    print()
    for i, f in enumerate(km.FINGER_NAMES):
        print(f"{'finger ' + f:<{w}}" + "".join(f"{r[3][i]:>{cw}.2%}" for r in results))
    for name, _, worst, _ in results:
        print(f"\n{name}: worst same-finger pairs: " + ", ".join(f"{bg} {s:.2%}" for s, bg in worst))


if __name__ == "__main__":
    main()
