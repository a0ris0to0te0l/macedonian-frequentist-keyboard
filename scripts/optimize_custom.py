#!/usr/bin/env python3
"""Search for the custom proposal layout: Macedonian letters on the BDS keys with BDS punctuation.

Usage: python3 scripts/optimize_custom.py STATS OUT.txt [--restarts N] [--steps N] [--seed S]
       (from the project root; STATS is a blend such as "dirA:0.5,dirB:0.5")

The layout follows decisions the author took on 2026-12-13 after typing on the alternation
candidate, whose right hand he found awkward (little finger overloaded, consonants on the vowel
hand, jumps between rows, edge keys hard to reach):

  * punctuation as in BDS: the comma on the Q key and the full stop at the right end of the digit
    row; the letters use the BDS letter keys, which include the bottom-row keys  , . /  and leave
    out the two keys at the right end of the top row;
  * the five vowels under the left hand, as in BDS;
  * the two edge keys that remain for letters ([ and ') take only letters with a share of at most
    EDGE_MAX.

The cost is that of the alternation style (optimize.py) with the comma and the full stop counted:
their shares are added to the load of the little fingers that type them, and a letter followed by
the comma or the full stop counts as a same-finger pair when that finger types the letter.
"""
import argparse
import math
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import keymodel as km
import optimize

VOWELS = "аеиоу"
EDGE_KEYS = (10, 23)                 # [ and '
EDGE_MAX = 0.005
KEYS = np.array(list(range(1, 11)) + list(range(13, 24)) + list(range(24, 34)))    # the 31 BDS letter keys
COMMA_KEY, COMMA_FINGER = 0, "LP"    # Q
STOP_FINGER, STOP_ROW = "RP", -1     # right end of the digit row
PENALTY = 10.0


def punctuation(spec):
    """Shares of the comma and the full stop relative to all letters, and of letter->comma and
    letter->full stop pairs relative to all pairs of letters inside words (the scales of load_stats)."""
    parts = [(p.partition(":")[0], float(p.partition(":")[2] or 1)) for p in spec.split(",")]
    total = sum(w for _, w in parts)
    share, pairs = {",": 0.0, ".": 0.0}, {",": np.zeros(31), ".": np.zeros(31)}
    for path, w in parts:
        chars, letters = {}, 0
        with open(Path(path) / "chars_all.tsv", encoding="utf-8") as f:
            next(f)
            for line in f:
                item, count, _ = line.rstrip("\n").rsplit("\t", 2)
                chars[item] = int(count)
                letters += int(count) if item in km.MK else 0
        inside, one = 0, {",": np.zeros(31), ".": np.zeros(31)}
        with open(Path(path) / "bigrams.tsv", encoding="utf-8") as f:
            next(f)
            for line in f:
                item, count, _ = line.rstrip("\n").rsplit("\t", 2)
                if len(item) != 2:
                    continue
                if item[0] in km.MK and item[1] in km.MK:
                    inside += int(count)
                elif item[0] in km.MK and item[1] in one:
                    one[item[1]][km.MK.index(item[0])] += int(count)
        for p in share:
            share[p] += w / total * chars[p] / letters
            pairs[p] += w / total * one[p] / inside
    return share, pairs


def neighbour_matrices():
    """Ordered pairs of keys typed by neighbouring fingers of one hand, and those of them typed by
    a ring finger and a little finger."""
    order = np.array([km._FINGER_ORDER[f[1]] for f in km.FINGER])
    near = (km.LEFT[:, None] == km.LEFT[None, :]) & (np.abs(order[:, None] - order[None, :]) == 1)
    return near.astype(float), (near & (np.minimum(order[:, None], order[None, :]) == 0)).astype(float)


NEIGHBOUR, RING_LITTLE = neighbour_matrices()
WEIGHTS = dict(neighbour=0.0, ring_little=0.0)      # set by the command line


def make_cost(spec):
    stats = km.load_stats(spec)
    near_cost = WEIGHTS["neighbour"] * NEIGHBOUR + WEIGHTS["ring_little"] * RING_LITTLE
    letters = stats[0]
    base = optimize.make_cost(stats, optimize.STYLES["alternation"])
    w = optimize.STYLES["alternation"]
    share, pairs = punctuation(spec)
    vowel = np.array([c in VOWELS for c in km.MK])
    frequent = letters > EDGE_MAX
    lp, rp = km.FINGER_NAMES.index(COMMA_FINGER), km.FINGER_NAMES.index(STOP_FINGER)
    stop_sfb = np.where(km.FINGER_ID == rp, 1 + 0.5 * (km.ROW - STOP_ROW), 0.0)     # by key of the letter

    def extra(perm):
        load = km.FINGER_ONEHOT[perm].T @ letters
        c = w["load"] * ((2 * load[lp] * share[","] + share[","] ** 2) / km.FINGER_CAP[lp]
                         + (2 * load[rp] * share["."] + share["."] ** 2) / km.FINGER_CAP[rp])
        c += float((stats[1] * near_cost[np.ix_(perm, perm)]).sum())
        c += w["sfb"] * float(pairs[","] @ km.SFB_W[perm, COMMA_KEY]) + w["sfb"] * float(pairs["."] @ stop_sfb[perm])
        return c

    def penalty(perm):
        return PENALTY * (float((vowel & ~km.LEFT[perm]).sum()) + float((frequent & np.isin(perm, EDGE_KEYS)).sum()))

    def cost(perm):
        return base(perm) + extra(perm) + penalty(perm)
    cost.base, cost.extra, cost.penalty, cost.share, cost.pairs = base, extra, penalty, share, pairs
    return cost


def set_pinky_capacity(cap):
    """Relative capacity of the little fingers in the load term (0.5 in the general model)."""
    km.FINGER_CAP = km.FINGER_CAP.copy()
    km.FINGER_CAP[[0, 7]] = cap


def run(job):
    spec, steps, seed, pinky, weights = job
    set_pinky_capacity(pinky)
    WEIGHTS.update(weights)
    cost = make_cost(spec)
    rng = np.random.default_rng(seed)
    perm = KEYS[rng.permutation(31)]
    cur = best = cost(perm)
    best_perm = perm.copy()
    t0, t1 = 0.05, 0.0005
    for step in range(steps):
        t = t0 * (t1 / t0) ** (step / steps)
        a, b = rng.integers(31, size=2)
        if a == b:
            continue
        perm[a], perm[b] = perm[b], perm[a]
        new = cost(perm)
        if new <= cur or rng.random() < math.exp((cur - new) / t):
            cur = new
            if cur < best:
                best, best_perm = cur, perm.copy()
        else:
            perm[a], perm[b] = perm[b], perm[a]
    return optimize.polish(cost, best_perm)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("out")
    ap.add_argument("--restarts", type=int, default=24)
    ap.add_argument("--steps", type=int, default=300_000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--pinky-cap", type=float, default=0.5,
                    help="relative capacity of the little fingers in the load term (default: that of the general model)")
    ap.add_argument("--neighbour", type=float, default=0.0,
                    help="cost of a pair typed by neighbouring fingers of one hand")
    ap.add_argument("--ring-little", type=float, default=0.0,
                    help="further cost of such a pair when the fingers are a ring and a little finger")
    args = ap.parse_args()
    WEIGHTS.update(neighbour=args.neighbour, ring_little=args.ring_little)
    with Pool() as pool:
        runs = sorted(pool.map(run, [(args.stats, args.steps, args.seed * 1000 + i, args.pinky_cap, dict(WEIGHTS))
                                     for i in range(args.restarts)]), key=lambda r: r[0])
    best, perm = runs[0]
    set_pinky_capacity(args.pinky_cap)
    cost = make_cost(args.stats)
    assert cost.penalty(perm) == 0, "no layout found that meets the constraints"
    print("costs per restart:", " ".join(f"{c:.4f}" for c, _ in runs))
    print(f"restarts ending on the best layout: {sum(1 for c, p in runs if np.array_equal(p, perm))} of {len(runs)}")
    rows = km.layout_rows(perm)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("# Custom proposal: BDS keys and BDS punctuation (comma on Q, full stop on the digit row),\n")
        f.write(f"# vowels under the left hand, only rare letters on the edge keys. stats={args.stats},\n")
        f.write(f"# neighbour-finger pairs {args.neighbour:g}, ring and little finger {args.ring_little:g},\n")
        f.write(f"# little-finger capacity {args.pinky_cap}, seed={args.seed}, cost={best:.4f} (alternation cost {cost.base(perm):.4f} + punctuation and neighbours {cost.extra(perm):.4f})\n")
        f.write("# Rows: Q..\\ (13 keys), A..' (11 keys), Z../ (10 keys); _ = punctuation as in BDS\n")
        f.write("\n".join(rows) + "\n")
    print("\n".join(rows))
    print(f"comma {100 * cost.share[',']:.2f}% and full stop {100 * cost.share['.']:.2f}% of the letter count")


if __name__ == "__main__":
    main()
