#!/usr/bin/env python3
"""Search for a 31-letter Macedonian layout by simulated annealing.

Usage: python3 optimize.py STATS STYLE OUT.txt [--restarts N] [--steps N] [--seed S]

STATS is a statistics directory or a weighted blend ("dirA:0.5,dirB:0.5").
STYLE is "alternation" (BDS/Dvorak idea: reward changing hands) or "rolls"
(modern idea: reward comfortable same-hand rolls). Both styles penalise key
effort, same-finger pairs, scissors, redirects and uneven finger load.
"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km

# Weights. Key effort is roughly 1.5-2.7 per letter; pair and triple terms are shares (0-1).
COMMON = dict(sfb=30.0, skip=6.0, scissor=10.0, redirect=3.0, load=8.0)
STYLES = {
    "alternation": dict(COMMON, alt=2.0, roll_in=0.0, roll_out=0.0),
    "rolls":       dict(COMMON, alt=0.0, roll_in=2.5, roll_out=1.5),
}


def make_cost(stats, w):
    letters, bigrams, trigrams = stats
    skip = trigrams.sum(axis=1)
    pair_cost = (w["sfb"] * km.SFB_W + w["scissor"] * km.SCISSOR - w["alt"] * km.ALT
                 - w["roll_in"] * km.ROLL_IN - w["roll_out"] * km.ROLL_OUT)
    skip_cost = w["skip"] * km.SFB
    tri_cost = w["redirect"] * km.REDIRECT

    def cost(perm):
        ix2 = np.ix_(perm, perm)
        load = km.FINGER_ONEHOT[perm].T @ letters
        return (float(letters @ km.EFFORT[perm])
                + float((bigrams * pair_cost[ix2]).sum())
                + float((skip * skip_cost[ix2]).sum())
                + float((trigrams * tri_cost[np.ix_(perm, perm, perm)]).sum())
                + w["load"] * float((load ** 2 / km.FINGER_CAP).sum()))
    return cost


def polish(cost, perm):
    """Take the best single swap until no swap improves the cost."""
    cur = cost(perm)
    while True:
        best, move = cur, None
        for a in range(km.N):
            for b in range(a + 1, km.N):
                perm[a], perm[b] = perm[b], perm[a]
                c = cost(perm)
                perm[a], perm[b] = perm[b], perm[a]
                if c < best - 1e-12:
                    best, move = c, (a, b)
        if move is None:
            return cur, perm
        a, b = move
        perm[a], perm[b] = perm[b], perm[a]
        cur = best


def run(job):
    spec, style, steps, seed = job
    cost = make_cost(km.load_stats(spec), STYLES[style])
    rng = np.random.default_rng(seed)
    perm = rng.permutation(km.N)
    cur = best = cost(perm)
    best_perm = perm.copy()
    t0, t1 = 0.05, 0.0005
    for step in range(steps):
        t = t0 * (t1 / t0) ** (step / steps)
        a, b = rng.integers(km.N, size=2)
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
    best, best_perm = polish(cost, best_perm)
    return best, best_perm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("style", choices=STYLES)
    ap.add_argument("out")
    ap.add_argument("--restarts", type=int, default=24)
    ap.add_argument("--steps", type=int, default=300_000)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    jobs = [(args.stats, args.style, args.steps, args.seed * 1000 + i) for i in range(args.restarts)]
    with Pool() as pool:
        runs = sorted(pool.map(run, jobs), key=lambda r: r[0])
    best, perm = runs[0]
    print("costs per restart:", " ".join(f"{c:.4f}" for c, _ in runs))
    same = sum(1 for c, p in runs if np.array_equal(p, perm))
    print(f"restarts ending on the best layout: {same} of {len(runs)}")

    rows = km.layout_rows(perm)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(f"# Candidate, style={args.style}, stats={args.stats}, seed={args.seed}, cost={best:.4f}\n")
        f.write("# Rows: Q..\\ (13 keys), A..' (11 keys), Z..M (7 keys)\n")
        f.write("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
