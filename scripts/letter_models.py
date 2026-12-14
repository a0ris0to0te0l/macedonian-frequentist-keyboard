#!/usr/bin/env python3
"""Rival rank-frequency models of the letter frequencies, and fits to single texts.

Usage (from the project root):
  python3 scripts/letter_models.py pooled OUT.tsv
  python3 scripts/letter_models.py texts ARTICLES.tsv OUT.tsv [--sample 1000] [--seed 1]
  python3 scripts/letter_models.py truncated OUT.tsv ARTICLES.tsv ... [--keep 25 20]
  python3 scripts/letter_models.py shared OUT.tsv ARTICLES_A.tsv ARTICLES_B.tsv
  python3 scripts/letter_models.py respelled OUT.tsv MK_ARTICLES_WITH_PAIRS.tsv BG_ARTICLES.tsv

"pooled" fits six models to the ranked letter counts of each corpus used in the
paper. "texts" fits them to single texts: ARTICLES.tsv holds the letter counts of
one Wikipedia article per line (written by wiki_text.py --articles), from which a
random sample is taken. "truncated" refits the negative hypergeometric
distribution to the most frequent letters of every text only, to see how much
of a difference in K between languages comes from the rare letters. "shared"
compares two languages on the letters that both alphabets have. "respelled"
refits the Macedonian texts after their letter counts are converted to a
Bulgarian-style spelling (ѕ as дз, шт as щ, ќу as кю and so on; see RESPELLING),
which needs the counts of the pairs in RESPELLING, written by wiki_text.py --articles mk N PAIRS.

All models are distributions on the ranks x = 1 .. I, where I is the number of
letters, fitted by minimising the chi-square statistic; fit is reported as the
discrepancy coefficient C = chi2 / N.

  negative hypergeometric (2 parameters K, M; n = I - 1), 1-displaced
  Zipf-Mandelbrot, right-truncated (2 parameters): P_x ~ (x + b)^-a
  Good, right-truncated (2 parameters):            P_x ~ p^x / x^a
  zeta (Zipf), right-truncated (1 parameter):      P_x ~ x^-a
  geometric, right-truncated (1 parameter):        P_x ~ q^x
  Whitworth (no parameter):                        P_x = (1/I) * sum_{j=x..I} 1/j
"""
import argparse
import math
from multiprocessing import Pool

import numpy as np
from scipy.optimize import minimize

from letter_distribution import SOURCES, counts, nhg

MODELS = ["nhg", "zipf_mandelbrot", "good", "zeta", "geometric", "whitworth"]


def _normalised(w):
    return w / w.sum()


def model_probabilities(name, theta, size):
    """Probabilities of ranks 1..size; theta is unconstrained and mapped to the valid range."""
    x = np.arange(1, size + 1, dtype=float)
    if name == "nhg":
        M = math.exp(theta[1])
        K = M + math.exp(theta[0])
        return nhg(K, M, size - 1)
    if name == "zipf_mandelbrot":
        return _normalised((x + math.exp(theta[1]) - 1.0) ** -math.exp(theta[0]))     # b > -1
    if name == "good":
        return _normalised(np.exp(x * -math.exp(theta[1]) - theta[0] * np.log(x)))    # 0 < p < 1, any a
    if name == "zeta":
        return _normalised(x ** -math.exp(theta[0]))
    if name == "geometric":
        return _normalised(np.exp(-x * math.exp(theta[0])))
    if name == "whitworth":
        return np.cumsum((1.0 / x)[::-1])[::-1] / size
    raise ValueError(name)


STARTS = {
    "nhg": [(1.0, -0.2), (1.2, 0.0), (0.6, -0.5), (1.4, 0.4)],
    "zipf_mandelbrot": [(0.0, 0.0), (1.0, 1.5), (2.0, 3.0), (0.5, 0.7)],
    "good": [(0.0, -2.0), (0.5, -2.5), (-0.5, -1.5), (1.0, -3.0)],
    "zeta": [(0.0,), (-0.5,)],
    "geometric": [(-2.0,), (-1.5,)],
    "whitworth": [()],
}


def fit(name, freq):
    """Return (C, parameters in their natural form) of the minimum chi-square fit."""
    total, size = freq.sum(), len(freq)

    def chi2(theta):
        try:
            with np.errstate(all="ignore"):
                expected = total * model_probabilities(name, theta, size)
        except OverflowError:
            return 1e30
        if not np.all(np.isfinite(expected)) or expected.min() <= 0:
            return 1e30
        return float(((freq - expected) ** 2 / expected).sum())

    if name == "whitworth":
        return chi2(()) / total, ()
    best = min((minimize(chi2, start, method="Nelder-Mead",
                         options={"xatol": 1e-8, "fatol": 1e-7 * max(total, 1.0) * 1e-3, "maxiter": 5000})
                for start in STARTS[name]), key=lambda r: r.fun)
    t = best.x
    if name == "nhg":
        params = (math.exp(t[1]) + math.exp(t[0]), math.exp(t[1]))           # K, M
    elif name == "zipf_mandelbrot":
        params = (math.exp(t[0]), math.exp(t[1]) - 1.0)                      # a, b
    elif name == "good":
        params = (t[0], math.exp(-math.exp(t[1])))                           # a, p
    elif name == "zeta":
        params = (math.exp(t[0]),)                                           # a
    else:
        params = (math.exp(-math.exp(t[0])),)                                # q
    return best.fun / total, params


def fit_all(freq):
    return {name: fit(name, freq) for name in MODELS}


def pooled(out):
    with open(out, "w", encoding="utf-8") as f:
        f.write("language\tsource\tletters\tmodel\tparameters\tC\tp1\tp2\n")
        for language, source, stats_dir, alphabet in SOURCES:
            freq = counts(stats_dir, alphabet)
            for name, (C, params) in fit_all(freq).items():
                p = [f"{v:.4f}" for v in params] + ["", ""]
                f.write(f"{language}\t{source}\t{len(alphabet)}\t{name}\t{len(params)}\t{C:.5f}\t{p[0]}\t{p[1]}\n")
                print(f"{language:11s} {source:10s} {name:16s} C {C:.4f}  {' '.join(p).strip()}")


def _one_text(row):
    freq = np.array(sorted(row, reverse=True), dtype=float)
    res = fit_all(freq)
    K, M = res["nhg"][1]
    return [int(freq.sum()), int((freq == 0).sum()), K, M] + [res[m][0] for m in MODELS]


def texts(articles, out, sample, seed):
    rows = []
    with open(articles, encoding="utf-8") as f:
        next(f)
        for line in f:
            rows.append([int(v) for v in line.split("\t")[1:]])
    rng = np.random.default_rng(seed)
    if len(rows) > sample:
        rows = [rows[i] for i in sorted(rng.choice(len(rows), size=sample, replace=False))]
    with Pool() as pool:
        results = pool.map(_one_text, rows, chunksize=8)
    with open(out, "w", encoding="utf-8") as f:
        f.write("N\tzero_letters\tK\tM\t" + "\t".join("C_" + m for m in MODELS) + "\n")
        for r in results:
            f.write(f"{r[0]}\t{r[1]}\t{r[2]:.4f}\t{r[3]:.4f}\t" + "\t".join(f"{c:.5f}" for c in r[4:]) + "\n")
    a = np.array(results, dtype=float)
    print(f"{len(rows)} texts, median N {np.median(a[:, 0]):.0f}")
    print(f"K mean {a[:, 2].mean():.3f} sd {a[:, 2].std(ddof=1):.3f}   M mean {a[:, 3].mean():.3f} sd {a[:, 3].std(ddof=1):.3f}")
    for i, m in enumerate(MODELS):
        c = a[:, 4 + i]
        print(f"{m:16s} mean C {c.mean():.4f}  median {np.median(c):.4f}  C<0.02: {100 * (c < 0.02).mean():.0f}%"
              f"  best in {100 * (a[:, 4:].argmin(axis=1) == i).mean():.0f}%")


def _nhg_only(freq):
    C, (K, M) = fit("nhg", freq)
    return K, M, C


def truncated(out, keeps, files):
    """Refit the negative hypergeometric distribution to the KEEP most frequent letters of every text.

    Tests whether a difference in K between languages comes from the rare letters:
    with the same number of ranks, the tails beyond that rank play no part.
    """
    with open(out, "w", encoding="utf-8") as f, Pool() as pool:
        f.write("language\tletters\tkept\ttexts\ttail_share\tK\tK_sd\tM\tM_sd\tC\n")
        for path in files:
            language = path.rsplit("/", 1)[-1].split(".")[0]
            with open(path, encoding="utf-8") as g:
                next(g)
                rows = [np.array(sorted((int(v) for v in line.split("\t")[1:]), reverse=True), dtype=float) for line in g]
            size = len(rows[0])
            for keep in [size] + [k for k in keeps if k < size]:
                a = np.array(pool.map(_nhg_only, [r[:keep] for r in rows], chunksize=16))
                tail = np.mean([r[keep:].sum() / r.sum() for r in rows])
                f.write(f"{language}\t{size}\t{keep}\t{len(rows)}\t{tail:.5f}\t{a[:, 0].mean():.4f}\t{a[:, 0].std(ddof=1):.4f}"
                        f"\t{a[:, 1].mean():.4f}\t{a[:, 1].std(ddof=1):.4f}\t{a[:, 2].mean():.5f}\n")
                print(f"{language} {size} letters, {keep} kept: tail {100 * tail:.2f}%  K {a[:, 0].mean():.3f}"
                      f" ({a[:, 0].std(ddof=1):.3f})  M {a[:, 1].mean():.3f}  C {a[:, 2].mean():.4f}")


def _articles(path):
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")[1:]
        rows = np.array([[int(v) for v in line.split("\t")[1:]] for line in f], dtype=float)
    return header, rows


def shared(out, path_a, path_b):
    """Compare two languages on the letters that both alphabets have.

    The negative hypergeometric distribution is fitted to the shared letters of every
    text; the letters that only one of the alphabets has are reported by their share.
    """
    data = [(path.rsplit("/", 1)[-1].split(".")[0],) + _articles(path) for path in (path_a, path_b)]
    common = [c for c in data[0][1] if c in data[1][1]]
    pooled_share = []
    for _, header, rows in data:
        p = rows[:, [header.index(c) for c in common]].sum(axis=0)
        pooled_share.append(p / p.sum())
    r = float(np.corrcoef(pooled_share[0], pooled_share[1])[0, 1])
    with open(out, "w", encoding="utf-8") as f, Pool() as pool:
        f.write("language\tshared_letters\tshared_r\town_letters\town_share\town_share_sd\town_share_without_first"
                "\town_first\tK\tK_sd\tM\tC\n")
        for language, header, rows in data:
            idx = [header.index(c) for c in common]
            own = [i for i, c in enumerate(header) if c not in common]
            own_share = rows[:, own].sum(axis=1) / rows.sum(axis=1)
            first = max(own, key=lambda i: rows[:, i].sum())
            rest = rows[:, [i for i in own if i != first]].sum(axis=1) / rows.sum(axis=1)
            a = np.array(pool.map(_nhg_only, [np.sort(row[idx])[::-1] for row in rows], chunksize=16))
            f.write(f"{language}\t{len(common)}\t{r:.4f}\t{''.join(header[i] for i in own)}\t{own_share.mean():.5f}"
                    f"\t{own_share.std(ddof=1):.5f}\t{rest.mean():.5f}\t{header[first]}\t{a[:, 0].mean():.4f}"
                    f"\t{a[:, 0].std(ddof=1):.4f}\t{a[:, 1].mean():.4f}\t{a[:, 2].mean():.5f}\n")
            print(f"{language}: {len(common)} shared letters (r {r:.3f}), own letters {100 * own_share.mean():.2f}% of a text,"
                  f" without {header[first]} {100 * rest.mean():.2f}%;  K {a[:, 0].mean():.3f} ({a[:, 0].std(ddof=1):.3f})"
                  f"  M {a[:, 1].mean():.3f}  C {a[:, 2].mean():.4f}")


# Macedonian respelled by the conventions of Bulgarian orthography, as a scenario.
# "letters": what a letter becomes wherever it stands. "pairs": what a pair of letters becomes
# as a whole; the palatal consonants lose their own letter and the softness moves to я, ю or ьо.
RESPELLING = {
    "merged": {"letters": {"ѕ": "дз", "џ": "дж", "њ": "н", "љ": "л"}, "pairs": {}},
    "bulgarian": {"letters": {"ѕ": "дз", "џ": "дж", "њ": "н", "љ": "л", "ќ": "к", "ѓ": "г", "ј": "й"},
                  "pairs": {"шт": "щ", "ја": "я", "ју": "ю",
                            "ља": "ля", "љу": "лю", "љо": "льо", "ња": "ня", "њу": "ню", "њо": "ньо",
                            "ќа": "кя", "ќу": "кю", "ќо": "кьо", "ѓа": "гя", "ѓу": "гю", "ѓо": "гьо"}},
}
# Third scenario: in addition, syllabic р (between consonants, or marked by an apostrophe) is
# written ър, which brings in the last Bulgarian letter. "extra": {column: letters added}.
_CONS = "бвгдѓжзѕјклљмнњпстќфхцчџш"
SYLLABIC_R = f"syllabic_r=(?<=[{_CONS}'’`ʼ])р(?=[{_CONS}])"
RESPELLING["bulgarian_r"] = dict(RESPELLING["bulgarian"], extra={"syllabic_r": "ъ"})
PAIRS = ",".join(list(RESPELLING["bulgarian"]["pairs"]) + [SYLLABIC_R])      # argument for wiki_text.py --articles


def respell(header, row, rules):
    """Letter counts of one text after the respelling; returns {letter: count}.

    No two of the pairs can overlap in a text, so the counts can be corrected pair by pair.
    """
    count = dict(zip(header, row))
    out = {}

    def add(text, n):
        for c in text:
            out[c] = out.get(c, 0.0) + n

    for c, n in count.items():
        if len(c) == 1:
            add(rules["letters"].get(c, c), n)
    for pair, target in rules["pairs"].items():
        n = count[pair]
        for c in pair:                       # undo the letter-by-letter respelling of the pair
            add(rules["letters"].get(c, c), -n)
        add(target, n)
    for column, target in rules.get("extra", {}).items():
        add(target, count[column])
    return out


def respelled(out_path, mk_path, bg_path):
    header, rows = _articles(mk_path)
    bg_header, bg_rows = _articles(bg_path)
    jobs = {"Macedonian": [np.sort(r[:31])[::-1] for r in rows]}
    alphabets = {"Macedonian": "".join(header[:31])}
    for name, rules in RESPELLING.items():
        texts = [respell(header, r, rules) for r in rows]
        letters = sorted(c for c in texts[0] if len(c) == 1)
        assert all(min(t.values()) >= 0 for t in texts), "negative count after respelling"
        jobs["Macedonian, " + name] = [np.sort(np.array([t[c] for c in letters]))[::-1] for t in texts]
        alphabets["Macedonian, " + name] = "".join(letters)
        if name == "bulgarian":
            idx = [bg_header.index(c) for c in letters]
            jobs["Bulgarian, same letters"] = [np.sort(r[idx])[::-1] for r in bg_rows]
            alphabets["Bulgarian, same letters"] = "".join(letters)
    jobs["Bulgarian"] = [np.sort(r)[::-1] for r in bg_rows]
    alphabets["Bulgarian"] = "".join(bg_header)
    with open(out_path, "w", encoding="utf-8") as f, Pool() as pool:
        f.write("text\tletters\talphabet\ttexts\tK\tK_sd\tM\tC\tgood\tbest\trarest_five\n")
        for name, freqs in jobs.items():
            a = np.array(pool.map(_one_text, freqs, chunksize=8))       # N, zero letters, K, M, C of the six models
            rare = np.mean([fr[-5:].sum() / fr.sum() for fr in freqs])
            good, best = (a[:, 4] < 0.02).mean(), (a[:, 4:].argmin(axis=1) == 0).mean()
            f.write(f"{name}\t{len(freqs[0])}\t{alphabets[name]}\t{len(freqs)}\t{a[:, 2].mean():.4f}\t{a[:, 2].std(ddof=1):.4f}"
                    f"\t{a[:, 3].mean():.4f}\t{a[:, 4].mean():.5f}\t{good:.4f}\t{best:.4f}\t{rare:.5f}\n")
            print(f"{name:26s} {len(freqs[0])} letters  K {a[:, 2].mean():.3f} ({a[:, 2].std(ddof=1):.3f})  M {a[:, 3].mean():.3f}"
                  f"  C {a[:, 4].mean():.4f}  C<0.02 {100 * good:.0f}%  best {100 * best:.0f}%  five rarest {100 * rare:.2f}%")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("pooled")
    p.add_argument("out")
    t = sub.add_parser("texts")
    t.add_argument("articles")
    t.add_argument("out")
    t.add_argument("--sample", type=int, default=1000)
    t.add_argument("--seed", type=int, default=1)
    u = sub.add_parser("truncated")
    u.add_argument("out")
    u.add_argument("--keep", type=int, nargs="+", default=[25])
    u.add_argument("articles", nargs="+")
    v = sub.add_parser("shared")
    v.add_argument("out")
    v.add_argument("articles", nargs=2)
    w = sub.add_parser("respelled")
    w.add_argument("out")
    w.add_argument("articles", nargs=2)
    args = ap.parse_args()
    if args.mode == "pooled":
        pooled(args.out)
    elif args.mode == "respelled":
        respelled(args.out, *args.articles)
    elif args.mode == "shared":
        shared(args.out, *args.articles)
    elif args.mode == "truncated":
        truncated(args.out, args.keep, args.articles)
    else:
        texts(args.articles, args.out, args.sample, args.seed)


if __name__ == "__main__":
    main()
