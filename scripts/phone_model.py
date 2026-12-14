#!/usr/bin/env python3
"""Touch-screen model: finger travel and neighbour ambiguity of a Macedonian phone layout.

Usage: python3 phone_model.py OUT_PREFIX [--restarts 8] [--steps 200000]   (run from the project root)

Geometry: the portrait phone keyboard of the Android Open Source Project for South Slavic
layouts (rows_south_slavic.xml, row_qwerty4.xml, config.xml): two rows of 11 keys, each
9.091% of the keyboard width; a third row of 9 keys of 8.711% after a shift key of 10.8%;
a space bar from 25% to 75% of the width in the fourth row; keyboard height 205.6 dp for
four rows. The row pitch in key widths depends on the screen; SCREEN_DP = 360 is assumed.
Distances are in widths of a first-row key.

Measures
  travel   mean distance between consecutive keys, over pairs of letters and spaces;
  fitts    mean Fitts index of difficulty log2(D / W + 1) with W = width of the target key. With a
           zero intercept, the movement time of one finger is proportional to it;
  thumbs   share of within-word letter pairs typed by different thumbs when each thumb
           takes its half of the keyboard (middle column to the right thumb);
  ambiguity (additive, used in the search) sum over neighbouring keys of the word-token
           mass that becomes another word when one letter is replaced by the other, where
           the other word must be at least STRICT times as frequent as the word itself:
           the cases in which a frequency-based correction is most likely to err;
  ambiguous tokens (exact) share of word tokens with at least one such neighbour word.
           The loose variant accepts any neighbour word of the vocabulary, however rare.

Layouts: the Android Open Source Project layout, the layout that minimises fitts, the
one that minimises ambiguity, a balanced one (sum of both, each relative to AOSP), and
balanced layouts that move at most a given number of letters from AOSP.
"""
import argparse
import math
from multiprocessing import Pool

import numpy as np

import keymodel as km

SOURCES = ["data/classla-web-mk-sample", "data/opensubtitles-mk"]
AOSP = ["љ њ е р т ѕ у и о п ш", "а с д ф г х ј к л ч ќ", "з џ ц в б н м ѓ ж"]
SCREEN_DP = 360.0
KEY = 9.091                                   # width of a first-row key, % of keyboard width
ROW_PITCH = (205.6 / 4) / (SCREEN_DP * KEY / 100)
SPACE = "␣"
MIN_WORD_SHARE = 1e-6
STRICT = 0.1
N = 31

# key centres (x in first-row key widths, key 0 of row 1 at x = 0) and widths
KEYS = ([(x, 0.0, 1.0) for x in range(11)] + [(x, 1.0, 1.0) for x in range(11)]
        + [((10.8 + 8.711 * (i + 0.5)) / KEY - 0.5, 2.0, 8.711 / KEY) for i in range(9)])
SPACE_X0, SPACE_X1 = 25 / KEY, 75 / KEY - 1.0                # centre line of the space bar, half a key inside


def geometry(row_pitch=ROW_PITCH):
    keys = [(x, r * row_pitch, w) for x, r, w in KEYS]
    d = np.array([[math.hypot(ax - bx, ay - by) for bx, by, _ in keys] for ax, ay, _ in keys])
    ds = np.array([math.hypot(x - min(max(x, SPACE_X0), SPACE_X1), y - 3 * row_pitch) for x, y, _ in keys])
    width = np.array([w for _, _, w in keys])
    adj = np.array([[1.0 if (ar == br and 0 < abs(ax - bx) < 1.01) or (abs(ar - br) == 1 and abs(ax - bx) < 0.5) else 0.0
                     for bx, br, _ in KEYS] for ax, ar, _ in KEYS])
    right = np.array([1.0 if x >= 5 else 0.0 for x, _, _ in keys])
    return d, ds, adj, right, width


def load_pairs():
    """Blend of pair shares over the 31 letters and the space."""
    sym = km.MK + SPACE
    total = np.zeros((32, 32))
    for src in SOURCES:
        m = np.zeros((32, 32))
        with open(f"{src}/bigrams.tsv", encoding="utf-8") as f:
            next(f)
            for line in f:
                item, count, _ = line.rstrip("\n").rsplit("\t", 2)
                if len(item) == 2 and item[0] in sym and item[1] in sym:
                    m[sym.index(item[0]), sym.index(item[1])] += int(count)
        total += 0.5 * m / m.sum()
    return total


def load_words():
    words = {}
    for src in SOURCES:
        rows, tokens = [], 0
        with open(f"{src}/words.tsv", encoding="utf-8") as f:
            next(f)
            for line in f:
                item, count, _ = line.rstrip("\n").rsplit("\t", 2)
                rows.append((item, int(count)))
        tokens = sum(c for _, c in rows)
        for w, c in rows:
            if all(ch in km.MK for ch in w):
                words[w] = words.get(w, 0.0) + 0.5 * c / tokens
    return {w: p for w, p in words.items() if p >= MIN_WORD_SHARE}


def confusion(words):
    """m[a, b]: token mass of words that become another word when one a is replaced by b."""
    m = np.zeros((N, N))
    pairs, strict = {}, {}                        # word -> set of (a, b) that produce a word
    for w in words:
        found, found_strict = set(), set()
        for i, ch in enumerate(w):
            for b in km.MK:
                other = w[:i] + b + w[i + 1:]
                if b != ch and other in words:
                    found.add((km.MK.index(ch), km.MK.index(b)))
                    if words[other] >= STRICT * words[w]:
                        found_strict.add((km.MK.index(ch), km.MK.index(b)))
        pairs[w], strict[w] = found, found_strict
        for a, b in found_strict:
            m[a, b] += words[w]
    return m, pairs, strict


class Model:
    def __init__(self, row_pitch=ROW_PITCH):
        self.d, self.ds, self.adj, self.right, width = geometry(row_pitch)
        p = load_pairs()
        self.p_ll, self.p_ls, self.p_sl, self.p_ss = p[:N, :N], p[:N, N], p[N, :N], p[N, N]
        self.id = np.log2(self.d / width[None, :] + 1)
        self.ids = np.log2(self.ds + 1)
        self.words = load_words()
        m, self.word_pairs, self.word_pairs_strict = confusion(self.words)
        self.msym = m + m.T
        self.total_words = sum(self.words.values())

    def fitts(self, perm):
        return float((self.p_ll * self.id[np.ix_(perm, perm)]).sum() + ((self.p_ls + self.p_sl) * self.ids[perm]).sum())

    def travel(self, perm):
        return float((self.p_ll * self.d[np.ix_(perm, perm)]).sum() + ((self.p_ls + self.p_sl) * self.ds[perm]).sum())

    def ambiguity(self, perm):
        return float((self.msym * self.adj[np.ix_(perm, perm)]).sum() / 2)

    def ambiguous_tokens(self, perm, strict=True):
        adj = self.adj[np.ix_(perm, perm)] > 0
        pairs = self.word_pairs_strict if strict else self.word_pairs
        return sum(p for w, p in self.words.items() if any(adj[a, b] for a, b in pairs[w])) / self.total_words

    def thumbs(self, perm):
        r = self.right[perm]
        diff = np.abs(r[:, None] - r[None, :])
        return float((self.p_ll * diff).sum() / self.p_ll.sum())


MODEL = None
AOSP_PERM = np.array([" ".join(AOSP).split().index(c) for c in km.MK])


def anneal(job):
    w_fitts, w_amb, w_move, steps, seed, start = job
    m = MODEL
    f0, a0 = m.fitts(AOSP_PERM), m.ambiguity(AOSP_PERM)

    def cost(perm):
        c = 0.0
        if w_fitts:
            c += w_fitts * m.fitts(perm) / f0
        if w_amb:
            c += w_amb * m.ambiguity(perm) / a0
        if w_move:
            c += w_move * float((perm != AOSP_PERM).sum())
        return c

    rng = np.random.default_rng(seed)
    perm = AOSP_PERM.copy() if start else rng.permutation(N)
    cur = best = cost(perm)
    best_perm = perm.copy()
    t0, t1 = 0.02, 0.0002
    for step in range(steps):
        t = t0 * (t1 / t0) ** (step / steps)
        a, b = rng.integers(N, size=2)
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


def rows(perm):
    at = {int(k): km.MK[i] for i, k in enumerate(perm)}
    return [" ".join(at[k] for k in range(0, 11)), " ".join(at[k] for k in range(11, 22)),
            " ".join(at[k] for k in range(22, 31))]


def main():
    global MODEL
    ap = argparse.ArgumentParser()
    ap.add_argument("out_prefix")
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--steps", type=int, default=200_000)
    args = ap.parse_args()
    MODEL = Model()
    m = MODEL
    print(f"vocabulary {len(m.words)} words covering {m.total_words:.3f} of tokens", flush=True)
    with open(args.out_prefix + "-meta.tsv", "w", encoding="utf-8") as f:
        f.write(f"vocabulary\t{len(m.words)}\ncoverage\t{m.total_words:.4f}\n")

    def search(w_fitts, w_amb, w_move=0.0):
        jobs = [(w_fitts, w_amb, w_move, args.steps, 500 + i, i % 2 == 1 or w_move > 0) for i in range(args.restarts)]
        with Pool() as pool:
            return min(pool.map(anneal, jobs), key=lambda r: r[0])[1]

    layouts = [("AOSP", AOSP_PERM), ("Fastest", search(1, 0)), ("Clearest", search(0, 1)), ("Balanced", search(1, 1))]
    seen = {}
    for w_move in (0.05, 0.03, 0.02, 0.012, 0.008, 0.005, 0.003, 0.002, 0.001):
        perm = search(1, 1, w_move)
        k = int((perm != AOSP_PERM).sum())
        c = m.fitts(perm) / m.fitts(AOSP_PERM) + m.ambiguity(perm) / m.ambiguity(AOSP_PERM)
        if k and (k not in seen or c < seen[k][0]):
            seen[k] = (c, perm)
    for k in sorted(seen):
        layouts.append((f"Balanced, {k} moved", seen[k][1]))

    alt = Model(row_pitch=1.0)
    f0 = m.fitts(AOSP_PERM)
    with open(args.out_prefix + ".tsv", "w", encoding="utf-8") as f:
        f.write("layout\tmoved\ttravel\tfitts\tfitts_change\tthumb_alternation\tambiguity\tambiguous_tokens\tambiguous_tokens_loose\t"
                "fitts_change_square_keys\trows\n")
        for name, perm in layouts:
            row = [name, str(int((perm != AOSP_PERM).sum())), f"{m.travel(perm):.4f}", f"{m.fitts(perm):.4f}",
                   f"{m.fitts(perm) / f0 - 1:.4f}", f"{m.thumbs(perm):.4f}", f"{m.ambiguity(perm):.5f}",
                   f"{m.ambiguous_tokens(perm):.4f}", f"{m.ambiguous_tokens(perm, False):.4f}",
                   f"{alt.fitts(perm) / alt.fitts(AOSP_PERM) - 1:.4f}",
                   " / ".join(rows(perm))]
            f.write("\t".join(row) + "\n")
            print("  ".join(row), flush=True)
    worst = sorted(((m.msym[a, b] / 2, km.MK[a] + km.MK[b]) for a in range(N) for b in range(a + 1, N)
                    if m.adj[AOSP_PERM[a], AOSP_PERM[b]]), reverse=True)[:8]
    print("most confusable neighbouring pairs on AOSP:", " ".join(f"{p}:{100 * v:.2f}%" for v, p in worst))
    with open(args.out_prefix + "-pairs.tsv", "w", encoding="utf-8") as f:
        f.write("pair\ttoken_mass\n")
        for v, p in worst:
            f.write(f"{p}\t{v:.5f}\n")


if __name__ == "__main__":
    main()
