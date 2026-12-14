#!/usr/bin/env python3
"""Relate the key model to measured typing times and score the layouts with the result.

Usage: python3 keystroke_fit.py STATS OUT_PREFIX [--group touch] [--restarts 8] [--steps 300000]
       (run from the project root, after keystroke_classes.py and keystroke_stats.py)

1. Regression. The mean relative inter-key interval of each QWERTY letter pair
   (results/keystrokes-bigrams.tsv) is regressed on the terms of the cost
   function: effort of the second key, same-finger weight, scissor, hand
   alternation, inward and outward roll, plus a dummy for a repeated key and
   the log frequency of the pair in English, which controls for practice.
2. Time model. The fitted geometric terms (everything except frequency) give a
   predicted relative interval for any pair of keys. Its average over the
   Macedonian pair statistics is a predicted typing time per pair for a layout.
3. The time model is minimised by simulated annealing, and the regret of the
   reported layouts under it is computed.
"""
import argparse
import json
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km

EN = "abcdefghijklmnopqrstuvwxyz"
TERMS = ["effort_second", "sfb_w", "scissor", "alt", "roll_in", "roll_out"]
LAYOUTS = [("Standard", "layouts/mk-standard.txt"), ("BDS-based", "layouts/candidate-bds-v3.txt"),
           ("BDS-adjusted", "layouts/candidate-bds-adjusted-v3.txt"),
           ("Alternation", "layouts/candidate-alternation-v2.txt"),
           ("Rolls", "layouts/candidate-rolls-v2.txt")]
MIN_N = 2000


def fit(group):
    feats = json.load(open("results/qwerty-pair-classes.json", encoding="utf-8"))
    _, en_bigrams, _ = km._load_one("data/reference-en-subtitles", EN)
    rows = []
    with open("results/keystrokes-bigrams.tsv", encoding="utf-8") as f:
        next(f)
        for line in f:
            g, pair, n, rel, ms = line.rstrip("\n").split("\t")
            share = en_bigrams[EN.index(pair[0]), EN.index(pair[1])]
            if g == group and int(n) >= MIN_N and share > 0:
                x = feats[pair]
                rows.append((pair, int(n), float(rel), [1.0, math.log10(share), float(x["class"] == "repeat")]
                             + [x[t] for t in TERMS]))
    names = ["intercept", "log10_frequency", "repeat"] + TERMS
    X = np.array([r[3] for r in rows])
    y = np.array([r[2] for r in rows])
    w = np.sqrt(np.array([r[1] for r in rows], dtype=float))
    Xw, yw = X * w[:, None], y * w
    beta, *_ = np.linalg.lstsq(Xw, yw, rcond=None)
    resid = yw - Xw @ beta
    dof = len(y) - len(beta)
    cov = np.linalg.inv(Xw.T @ Xw) * (resid @ resid) / dof
    ybar = (w * w * y).sum() / (w * w).sum()
    r2 = 1 - (resid @ resid) / ((w * (y - ybar)) ** 2).sum()
    return names, beta, np.sqrt(np.diag(cov)), r2, len(y)


def time_matrices(names, beta):
    b = dict(zip(names, beta))
    pair = (b["sfb_w"] * km.SFB_W + b["scissor"] * km.SCISSOR + b["alt"] * km.ALT
            + b["roll_in"] * km.ROLL_IN + b["roll_out"] * km.ROLL_OUT)
    return b["effort_second"] * km.EFFORT, pair


def make_time(stats, names, beta):
    """Predicted relative interval per within-word pair, up to a constant."""
    _, bigrams, _ = stats
    second = bigrams.sum(axis=0)                  # share of pairs in which a letter is the second
    effort, pair = time_matrices(names, beta)

    def cost(perm):
        return float(second @ effort[perm]) + float((bigrams * pair[np.ix_(perm, perm)]).sum())
    return cost


def anneal(job):
    spec, names, beta, steps, seed, start = job
    cost = make_time(km.load_stats(spec), names, beta)
    rng = np.random.default_rng(seed)
    perm = np.array(start) if start is not None else rng.permutation(km.N)
    cur = best = cost(perm)
    best_perm = perm.copy()
    t0, t1 = (0.002, 0.00002) if start is None else (0.0002, 0.00002)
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
    improved = True
    while improved:                                # best-swap polish
        improved = False
        for a in range(km.N):
            for b in range(a + 1, km.N):
                best_perm[a], best_perm[b] = best_perm[b], best_perm[a]
                c = cost(best_perm)
                if c < best - 1e-12:
                    best, improved = c, True
                else:
                    best_perm[a], best_perm[b] = best_perm[b], best_perm[a]
    return best, best_perm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stats")
    ap.add_argument("out_prefix")
    ap.add_argument("--group", default="touch")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--steps", type=int, default=300_000)
    args = ap.parse_args()

    names, beta, se, r2, n = fit(args.group)
    with open(args.out_prefix + "-regression.tsv", "w", encoding="utf-8") as f:
        f.write("term\tcoefficient\tse\n")
        for name, b, s in zip(names, beta, se):
            f.write(f"{name}\t{b:.6f}\t{s:.6f}\n")
            print(f"{name:16s} {b:+.4f} +- {s:.4f}")
        f.write(f"r2\t{r2:.4f}\t\nn_pairs\t{n}\t\n")
    print("R2", round(r2, 3), "pairs", n)

    stats = km.load_stats(args.stats)
    cost = make_time(stats, names, beta)
    perms = {name: km.read_layout(path) for name, path in LAYOUTS}
    standard_keys = [name for name, p in perms.items() if p.max() < km.N]
    jobs = [(args.stats, names, beta, args.steps, 9000 + i, None) for i in range(args.restarts)]
    jobs += [(args.stats, names, beta, args.steps // 3, 9900 + i, perms[name].tolist())
             for i, name in enumerate(standard_keys)]
    with Pool() as pool:
        runs = sorted(pool.map(anneal, jobs), key=lambda r: r[0])
    best, best_perm = runs[0]
    # The model is "relative interval = constant + cost": express everything relative to
    # the standard layout, with the constant chosen so that the mean interval on QWERTY is 1.
    b = dict(zip(names, beta))
    base = 1.0 - cost_qwerty_offset(names, beta)
    t_std = base + cost(perms["Standard"])
    with open(args.out_prefix + "-layouts.tsv", "w", encoding="utf-8") as f:
        f.write("layout\tpredicted_interval\tchange_from_standard\tregret\n")
        for name, perm in list(perms.items()) + [("Best under time model", best_perm)]:
            t = base + cost(perm)
            regret = (cost(perm) - best) / (cost(perms["Standard"]) - best)
            f.write(f"{name}\t{t:.4f}\t{t / t_std - 1:.4f}\t{regret:.4f}\n")
            print(f"{name:22s} interval {t:.4f}  vs standard {100 * (t / t_std - 1):+.1f}%  regret {regret:.3f}")
    # English reference layouts under the same time model (QWERTY is 1 by construction).
    import reference_layouts
    with open(args.out_prefix + "-english.tsv", "w", encoding="utf-8") as f:
        f.write("layout\tpredicted_interval\tchange_from_qwerty\n")
        for language, name, alphabet, stats_dir, rows in reference_layouts.LAYOUTS:
            if language != "English":
                continue
            flat = " ".join(rows).split()
            perm = np.array([flat.index(c) for c in alphabet])
            t = base + make_time(km._load_one(stats_dir, alphabet), names, beta)(perm)
            f.write(f"{name}\t{t:.4f}\t{t - 1:.4f}\n")
            print(f"English {name:8s} interval {t:.4f}  vs QWERTY {100 * (t - 1):+.1f}%")
    with open(args.out_prefix + "-best-time.txt", "w", encoding="utf-8") as f:
        f.write("# Layout that minimises the fitted time model (not a candidate; see keystroke_fit.py)\n")
        f.write("\n".join(km.layout_rows(best_perm)) + "\n")
    print("\n".join(km.layout_rows(best_perm)))
    m = km.metrics(best_perm, *stats)
    print({k: round(v, 4) for k, v in m.items() if k in ("resting keys (8)", "same-finger pairs",
                                                          "hand alternation", "same-hand rolls")})
    print("letters of the time-optimal layout on other keys than the alternation candidate:",
          int((best_perm != perms["Alternation"]).sum()))


def cost_qwerty_offset(names, beta):
    """Mean of the geometric terms over English pairs typed on QWERTY (so that the mean interval is 1)."""
    flat = " ".join(["q w e r t y u i o p _ _ _", "a s d f g h j k l _ _", "z x c v b n m"]).split()
    perm = np.array([flat.index(c) for c in EN])
    stats = km._load_one("data/reference-en-subtitles", EN)
    return make_time(stats, names, beta)(perm)


if __name__ == "__main__":
    main()
