#!/usr/bin/env python3
"""Sensitivity of the optimised layouts to the choices made in the cost model.

Usage: python3 sensitivity.py STATS OUT.tsv [--restarts 8] [--steps 500000]

For each style (alternation, rolls) every weight is halved and doubled in turn,
and the assumed finger capacities and the effort of the four extrapolated keys
are varied. For each variant the search is repeated and three things are
recorded:

  moved   letters of the re-optimised layout that are on a different key than
          in the layout reported for the unchanged model
  regret  (C(reported) - C(best)) / (C(standard) - C(best)) under the variant's
          cost: the part of the possible improvement over the standard layout
          that the reported layout gives up if the variant is the "true" model
  metrics of the re-optimised layout, measured with the unchanged key model
"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km
from optimize import STYLES

REPORTED = {"alternation": "layouts/candidate-alternation-v2.txt",
            "rolls": "layouts/candidate-rolls-v2.txt"}
STANDARD = "layouts/mk-standard.txt"
EXTRA_KEYS = [10, 11, 12, 23]          # [ ] \ and ' : effort values extrapolated by us


def variants(style):
    """Yield (label, weights, effort, capacity)."""
    base = STYLES[style]
    yield "baseline", dict(base), km.EFFORT, km.FINGER_CAP
    names = ["sfb", "skip", "scissor", "redirect", "load"]
    names += ["alt"] if style == "alternation" else ["roll"]
    for name in names:
        for factor in (0.5, 2.0):
            w = dict(base)
            if name == "roll":
                w["roll_in"] *= factor
                w["roll_out"] *= factor
            else:
                w[name] *= factor
            yield f"{name} x{factor:g}", w, km.EFFORT, km.FINGER_CAP
    for label, value in (("extra keys = 4", 4.0), ("extra keys +50%", None)):
        effort = km.EFFORT.copy()
        effort[EXTRA_KEYS] = value if value else effort[EXTRA_KEYS] * 1.5
        yield label, dict(base), effort, km.FINGER_CAP
    for label, pinky, ring in (("little finger 0.35", 0.35, 0.8), ("little finger 0.65", 0.65, 0.8),
                               ("all fingers equal", 1.0, 1.0)):
        cap = np.array([pinky, ring, 1.0, 1.0, 1.0, 1.0, ring, pinky])
        yield label, dict(base), km.EFFORT, cap


def make_cost(stats, w, effort, cap):
    letters, bigrams, trigrams = stats
    skip = trigrams.sum(axis=1)
    pair_cost = (w["sfb"] * km.SFB_W + w["scissor"] * km.SCISSOR - w["alt"] * km.ALT
                 - w["roll_in"] * km.ROLL_IN - w["roll_out"] * km.ROLL_OUT)
    skip_cost = w["skip"] * km.SFB
    tri_cost = w["redirect"] * km.REDIRECT

    def cost(perm):
        ix2 = np.ix_(perm, perm)
        load = km.FINGER_ONEHOT[perm].T @ letters
        return (float(letters @ effort[perm])
                + float((bigrams * pair_cost[ix2]).sum())
                + float((skip * skip_cost[ix2]).sum())
                + float((trigrams * tri_cost[np.ix_(perm, perm, perm)]).sum())
                + w["load"] * float((load ** 2 / cap).sum()))
    return cost


def polish(cost, perm):
    perm = perm.copy()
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
        perm[move[0]], perm[move[1]] = perm[move[1]], perm[move[0]]
        cur = best


def run(job):
    spec, style, index, steps, seed = job
    label, w, effort, cap = list(variants(style))[index]
    cost = make_cost(km.load_stats(spec), w, effort, cap)
    if seed < 0:                       # local search from the reported layout
        return (style, index) + polish(cost, km.read_layout(REPORTED[style]))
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
    return (style, index) + polish(cost, best_perm)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("out")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--steps", type=int, default=500_000)
    args = ap.parse_args()

    stats = km.load_stats(args.stats)
    jobs = []
    for style in STYLES:
        for index, _ in enumerate(variants(style)):
            jobs += [(args.stats, style, index, args.steps, seed)
                     for seed in [-1] + [7000 + 100 * index + r for r in range(args.restarts)]]
    with Pool() as pool:
        results = pool.map(run, jobs, chunksize=1)

    best = {}
    for style, index, cost, perm in results:
        if (style, index) not in best or cost < best[style, index][0]:
            best[style, index] = (cost, perm)

    standard = km.read_layout(STANDARD)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("style\tvariant\tmoved\tregret\tresting\tsame_finger\talternation\trolls\t"
                "redirects\teffort\tmax_finger\ttop\thome\tbottom\n")
        for style in STYLES:
            reported = km.read_layout(REPORTED[style])
            for index, (label, w, effort, cap) in enumerate(variants(style)):
                cost = make_cost(stats, w, effort, cap)
                c_best, perm = best[style, index]
                regret = (cost(reported) - c_best) / (cost(standard) - c_best)
                m = km.metrics(perm, *stats)
                load = km.finger_loads(perm, stats[0]).max()
                f.write("\t".join([
                    style, label, str(int((perm != reported).sum())), f"{regret:.4f}",
                    f"{m['resting keys (8)']:.4f}", f"{m['same-finger pairs']:.4f}",
                    f"{m['hand alternation']:.4f}", f"{m['same-hand rolls']:.4f}",
                    f"{m['redirects']:.4f}", f"{m['mean key effort']:.4f}", f"{load:.4f}",
                    *km.layout_rows(perm)]) + "\n")
                print(style, label, "moved", int((perm != reported).sum()), f"regret {regret:.3f}")


if __name__ == "__main__":
    main()
