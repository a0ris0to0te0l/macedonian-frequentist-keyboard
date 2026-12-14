#!/usr/bin/env python3
"""Trade-off between layout quality and the number of letters moved from a layout
the typist already knows.

Usage: python3 frontier.py STATS ANCHOR.txt STYLE OUT.tsv [--free LETTERS]

Starting from the anchor layout, simulated annealing swaps letters among the
anchor's own keys while a penalty is charged for every letter that is not on its
anchor key. The penalty is swept over a range of values, and for every number of
moved letters k the cheapest layout seen in any run is kept. Letters listed in
--free can move without being counted (for example Macedonian-only letters when
the anchor is derived from the Bulgarian BDS layout). At the end the free letters
of every kept layout are put on the keys they occupy in the cheapest of all
possible orders, so the row for k = 0 is the anchor with its free letters placed
by cost alone.
"""
import argparse
import itertools
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km
import optimize

PENALTIES = [0.4, 0.25, 0.15, 0.1, 0.07, 0.05, 0.035, 0.025, 0.015, 0.008, 0.003, 0.0]


def run(job):
    spec, anchor_path, style, free, lam, seed, steps = job
    cost = optimize.make_cost(km.load_stats(spec), optimize.STYLES[style])
    anchor = km.read_layout(anchor_path)
    counted = np.array([c not in free for c in km.MK])
    rng = np.random.default_rng(seed)

    perm = anchor.copy()
    base = cost(perm)
    moved = 0
    cur = base
    best = {0: (base, perm.copy())}
    t0, t1 = 0.03, 0.0005
    for step in range(steps):
        t = t0 * (t1 / t0) ** (step / steps)
        a, b = rng.integers(len(perm), size=2)
        if a == b:
            continue
        perm[a], perm[b] = perm[b], perm[a]
        new_base = cost(perm)
        new_moved = int(((perm != anchor) & counted).sum())
        new = new_base + lam * new_moved
        if new <= cur or rng.random() < math.exp((cur - new) / t):
            cur, base, moved = new, new_base, new_moved
            if moved not in best or base < best[moved][0]:
                best[moved] = (base, perm.copy())
        else:
            perm[a], perm[b] = perm[b], perm[a]
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("anchor")
    ap.add_argument("style", choices=optimize.STYLES)
    ap.add_argument("out")
    ap.add_argument("--free", default="")
    ap.add_argument("--steps", type=int, default=250_000)
    ap.add_argument("--seeds", type=int, default=2)
    args = ap.parse_args()

    jobs = [(args.stats, args.anchor, args.style, args.free, lam, 100 * s + i, args.steps)
            for i, lam in enumerate(PENALTIES) for s in range(args.seeds)]
    with Pool() as pool:
        results = pool.map(run, jobs)
    best = {}
    for res in results:
        for k, (c, p) in res.items():
            if k not in best or c < best[k][0]:
                best[k] = (c, p)
    stats = km.load_stats(args.stats)
    if args.free:
        cost = optimize.make_cost(stats, optimize.STYLES[args.style])
        ids = [km.MK.index(c) for c in args.free]
        for k, (c, p) in list(best.items()):
            for order in itertools.permutations(p[ids]):
                q = p.copy()
                q[ids] = order
                cq = cost(q)
                if cq < c - 1e-12:
                    c, p = cq, q
            best[k] = (c, p)
    # a layout with fewer moves is also a valid answer for a larger budget
    rows, running = [], None
    for k in sorted(best):
        if running is None or best[k][0] < running[0]:
            running = best[k]
            m = km.metrics(running[1], *stats)
            rows.append((k, running[0], m, km.layout_rows(running[1])))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("moved\tcost\tresting\tsame_finger\talternation\trolls\teffort\ttop\thome\tbottom\n")
        for k, c, m, lr in rows:
            f.write(f"{k}\t{c:.4f}\t{m['resting keys (8)']:.4f}\t{m['same-finger pairs']:.4f}\t"
                    f"{m['hand alternation']:.4f}\t{m['same-hand rolls']:.4f}\t{m['mean key effort']:.4f}\t"
                    + "\t".join(lr) + "\n")
    for k, c, m, lr in rows:
        print(f"moved {k:2d}  cost {c:.3f}  resting {m['resting keys (8)']:.1%}  "
              f"same-finger {m['same-finger pairs']:.2%}  effort {m['mean key effort']:.3f}")


if __name__ == "__main__":
    main()
