#!/usr/bin/env python3
"""Two-thumb typing model for a Macedonian phone layout.

Usage: python3 phone_thumbs.py OUT.tsv [--restarts 8] [--steps 30000]   (run from the project root,
       after phone_model.py, whose geometry, vocabulary and ambiguity measure are reused)

The model is that of MacKenzie and Soukoreff (2002), "A model of two-thumb text entry":
  * thumb movement time (ms) = 176 + 64 * log2(A / W + 1) (Silfverberg et al., 2000);
  * same thumb as the previous key:      t_n = t_(n-1) + t_Fitts(previous key -> key);
  * opposite thumb:                      t_n = max(t_(n-1) + T_MIN, t_recent + t_Fitts(own previous key -> key)),
    with T_MIN = 88 ms and t_recent the time at which that thumb last pressed a key;
  * the space is pressed by the thumb that did not type the last letter;
  * a thumb that has not been used since before the preceding space is taken to be ready
    (its key press follows the previous one after T_MIN), as in their treatment of the first letter.
Each thumb takes the keys of its hand in touch typing: the first five keys of each row belong
to the left thumb. Every word of the vocabulary is typed as letters plus the following space,
once for each thumb that may have pressed the preceding space, weighted by how often words end
on each side. The result is the mean time per character and the rate in words per minute
(five characters per word). The rates are upper bounds for experts, not forecasts.
"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km
import phone_model as pm

T_MIN, A_MS, B_MS = 88.0, 176.0, 64.0
SEARCH_WORDS, MAX_LEN = 5000, 16
N, SP = 31, 31
LEFT = np.zeros(32, dtype=bool)
LEFT[[0, 1, 2, 3, 4, 11, 12, 13, 14, 15, 22, 23, 24, 25, 26]] = True
NEG = -1e9


def fitts_matrix():
    d, ds, _, _, width = pm.geometry()
    f = np.full((32, 32), A_MS)
    f[:N, :N] = A_MS + B_MS * np.log2(d / width[None, :] + 1)
    f[SP, :N] = A_MS + B_MS * np.log2(ds / width + 1)
    f[:N, SP] = A_MS + B_MS * np.log2(ds + 1)
    return f


class Vocab:
    def __init__(self, words, top=None):
        items = sorted(((p, w) for w, p in words.items() if len(w) <= MAX_LEN), reverse=True)[:top]
        self.p = np.array([p for p, _ in items])
        self.len = np.array([len(w) for _, w in items])
        self.w = np.full((len(items), MAX_LEN), -1)
        for i, (_, w) in enumerate(items):
            self.w[i, :len(w)] = [km.MK.index(c) for c in w]
        self.steps = int(self.len.max())


def thumb_time(perm, v, f):
    """Mean time per character in ms, and the share of letter pairs typed by different thumbs."""
    n = len(v.p)
    ext = np.append(perm, SP)
    k1 = ext[v.w]                                     # padded positions map to SP and are masked
    k = np.vstack([k1, k1])
    lens = np.concatenate([v.len, v.len])
    space_left = np.arange(2 * n) < n                 # first half: preceding space pressed by the left thumb
    t = np.zeros(2 * n)
    lt_l, lt_r = np.where(space_left, 0.0, NEG), np.where(space_left, NEG, 0.0)
    lp_l = np.full(2 * n, SP)
    lp_r = np.full(2 * n, SP)
    prev_left, prev_key = space_left.copy(), np.full(2 * n, SP)
    for i in range(v.steps):
        active = lens > i
        ki = k[:, i]
        hl = LEFT[ki]
        own_t, own_p = np.where(hl, lt_l, lt_r), np.where(hl, lp_l, lp_r)
        tn = np.where(hl == prev_left, t + f[prev_key, ki], np.maximum(t + T_MIN, own_t + f[own_p, ki]))
        t = np.where(active, tn, t)
        ul, ur = active & hl, active & ~hl
        lt_l, lp_l = np.where(ul, tn, lt_l), np.where(ul, ki, lp_l)
        lt_r, lp_r = np.where(ur, tn, lt_r), np.where(ur, ki, lp_r)
        prev_left, prev_key = np.where(active, hl, prev_left), np.where(active, ki, prev_key)
    own_t, own_p = np.where(prev_left, lt_r, lt_l), np.where(prev_left, lp_r, lp_l)
    end = np.maximum(t + T_MIN, own_t + f[own_p, SP])
    last_left = LEFT[k1[np.arange(n), v.len - 1]]
    p_right_space = float((v.p * last_left).sum() / v.p.sum())      # a word ending on the left -> right thumb on space
    word_time = p_right_space * end[n:] + (1 - p_right_space) * end[:n]
    return float((v.p * word_time).sum() / (v.p * (v.len + 1)).sum())


CTX = None


def anneal(job):
    w_time, w_amb, w_move, steps, seed, start = job
    m, v, f, t0, a0 = CTX

    def cost(perm):
        c = w_time * thumb_time(perm, v, f) / t0
        if w_amb:
            c += w_amb * m.ambiguity(perm) / a0
        if w_move:
            c += w_move * float((perm != pm.AOSP_PERM).sum())
        return c

    rng = np.random.default_rng(seed)
    perm = pm.AOSP_PERM.copy() if start else rng.permutation(N)
    cur = best = cost(perm)
    best_perm = perm.copy()
    hot, cold = 0.01, 0.0001
    for step in range(steps):
        temp = hot * (cold / hot) ** (step / steps)
        a, b = rng.integers(N, size=2)
        if a == b:
            continue
        perm[a], perm[b] = perm[b], perm[a]
        new = cost(perm)
        if new <= cur or rng.random() < math.exp((cur - new) / temp):
            cur = new
            if cur < best:
                best, best_perm = cur, perm.copy()
        else:
            perm[a], perm[b] = perm[b], perm[a]
    improved = True
    while improved:
        improved = False
        for a in range(N):
            for b in range(a + 1, N):
                best_perm[a], best_perm[b] = best_perm[b], best_perm[a]
                c = cost(best_perm)
                if c < best - 1e-12:
                    best, improved = c, True
                else:
                    best_perm[a], best_perm[b] = best_perm[b], best_perm[a]
    return best, best_perm


def main():
    global CTX
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--steps", type=int, default=30_000)
    args = ap.parse_args()
    m = pm.Model()
    f = fitts_matrix()
    full, small = Vocab(m.words), Vocab(m.words, SEARCH_WORDS)
    print(f"search vocabulary {len(small.p)} words, {small.p.sum() / m.total_words:.3f} of the tokens of the full one",
          flush=True)
    CTX = (m, small, f, thumb_time(pm.AOSP_PERM, small, f), m.ambiguity(pm.AOSP_PERM))

    def search(w_time, w_amb, w_move=0.0):
        jobs = [(w_time, w_amb, w_move, args.steps, 700 + i, i % 2 == 1 or w_move > 0) for i in range(args.restarts)]
        with Pool() as pool:
            return min(pool.map(anneal, jobs), key=lambda r: r[0])[1]

    layouts = [("AOSP", pm.AOSP_PERM)]
    with open("results/phone.tsv", encoding="utf-8") as fh:          # layouts of the one-finger analysis
        header = next(fh).rstrip("\n").split("\t")
        for line in fh:
            r = dict(zip(header, line.rstrip("\n").split("\t")))
            if r["layout"] in ("Fastest", "Clearest"):
                flat = r["rows"].replace("/", " ").split()
                layouts.append((r["layout"] + " (one finger)" if r["layout"] == "Fastest" else "Clearest",
                                np.array([flat.index(c) for c in km.MK])))
    layouts.append(("Fastest (two thumbs)", search(1, 0)))
    layouts.append(("Balanced", search(1, 1)))
    seen = {}
    for w_move in (0.05, 0.03, 0.02, 0.012, 0.008, 0.005, 0.003, 0.0015):
        perm = search(1, 1, w_move)
        k = int((perm != pm.AOSP_PERM).sum())
        c = thumb_time(perm, small, f) / CTX[3] + m.ambiguity(perm) / CTX[4]
        if k and (k not in seen or c < seen[k][0]):
            seen[k] = (c, perm)
    layouts += [(f"Balanced, {k} moved", seen[k][1]) for k in sorted(seen)]

    t0, id0 = thumb_time(pm.AOSP_PERM, full, f), m.fitts(pm.AOSP_PERM)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write("layout\tmoved\tms_per_char\twpm\ttime_change\tthumb_alternation\tone_finger_change\t"
                 "ambiguous_tokens\tambiguous_tokens_loose\trows\n")
        for name, perm in layouts:
            t = thumb_time(perm, full, f)
            left = LEFT[perm]
            alt = float((m.p_ll * (left[:, None] != left[None, :])).sum() / m.p_ll.sum())
            row = [name, str(int((perm != pm.AOSP_PERM).sum())), f"{t:.2f}", f"{60000 / (5 * t):.2f}",
                   f"{t / t0 - 1:.4f}", f"{alt:.4f}", f"{m.fitts(perm) / id0 - 1:.4f}",
                   f"{m.ambiguous_tokens(perm):.4f}", f"{m.ambiguous_tokens(perm, False):.4f}",
                   " / ".join(pm.rows(perm))]
            fh.write("\t".join(row) + "\n")
            print("  ".join(row), flush=True)


if __name__ == "__main__":
    main()
