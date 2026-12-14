#!/usr/bin/env python3
"""Rank-frequency model of the letter frequencies.

Usage: python3 letter_distribution.py OUT.tsv   (run from the project root)

Fits the 1-displaced negative hypergeometric distribution, which Grzybek, Kelih
and Stadlober found to describe the ranked letter frequencies of Slavic
languages,

    P_x = C(M+x-2, x-1) * C(K-M+n-x, n-x+1) / C(K+n-1, n),   x = 1 .. n+1,

with n = (number of letters) - 1 and parameters K > M > 0, by minimising the
chi-square statistic. Reports K, M, the discrepancy coefficient C = chi2 / N
(the usual criterion in quantitative linguistics for large samples; C < 0.02 is
read as a good fit and C < 0.01 as a very good one), the determination
coefficient R2, the entropy of the letter distribution and its repeat rate.
"""
import math
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln

import keymodel as km

SOURCES = [
    ("Macedonian", "web", "data/classla-web-mk-sample", km.MK),
    ("Macedonian", "subtitles", "data/opensubtitles-mk", km.MK),
    ("Macedonian", "Wikipedia", "data/wikipedia-mk", km.MK),
    ("Bulgarian", "subtitles", "data/reference-bg-subtitles", "абвгдежзийклмнопрстуфхцчшщъьюя"),
    ("English", "subtitles", "data/reference-en-subtitles", "abcdefghijklmnopqrstuvwxyz"),
]


def counts(stats_dir, alphabet):
    c = dict.fromkeys(alphabet, 0)
    with open(f"{stats_dir}/letters.tsv", encoding="utf-8") as f:
        next(f)
        for line in f:
            item, count, _ = line.rstrip("\n").rsplit("\t", 2)
            if item in c:
                c[item] = int(count)
    return np.array(sorted(c.values(), reverse=True), dtype=float)


def lbinom(a, b):
    return gammaln(a + 1) - gammaln(b + 1) - gammaln(a - b + 1)


def nhg(K, M, n):
    x = np.arange(1, n + 2)
    return np.exp(lbinom(M + x - 2, x - 1) + lbinom(K - M + n - x, n - x + 1) - lbinom(K + n - 1, n))


def fit(freq):
    n, total = len(freq) - 1, freq.sum()

    def chi2(theta):
        K, M = theta
        if not (0 < M < K):
            return 1e30
        expected = total * nhg(K, M, n)
        return float(((freq - expected) ** 2 / expected).sum())

    best = min((minimize(chi2, start, method="Nelder-Mead", options={"xatol": 1e-9, "fatol": 1e-6, "maxiter": 20000})
                for start in ((3.0, 0.8), (4.0, 1.0), (2.5, 0.6), (5.0, 1.5))), key=lambda r: r.fun)
    K, M = best.x
    expected = total * nhg(K, M, n)
    r2 = 1 - ((freq - expected) ** 2).sum() / ((freq - freq.mean()) ** 2).sum()
    return K, M, best.fun / total, r2


def main(out):
    with open(out, "w", encoding="utf-8") as f:
        f.write("language\tsource\tletters\tN\tK\tM\tC\tR2\tentropy_bits\trelative_entropy\trepeat_rate\n")
        for language, source, stats_dir, alphabet in SOURCES:
            freq = counts(stats_dir, alphabet)
            p = freq / freq.sum()
            entropy = float(-(p * np.log2(p)).sum())
            K, M, C, r2 = fit(freq)
            row = [language, source, str(len(alphabet)), f"{int(freq.sum())}", f"{K:.4f}", f"{M:.4f}", f"{C:.5f}",
                   f"{r2:.4f}", f"{entropy:.4f}", f"{entropy / math.log2(len(alphabet)):.4f}", f"{float((p ** 2).sum()):.5f}"]
            f.write("\t".join(row) + "\n")
            print(" ".join(row))


if __name__ == "__main__":
    main(sys.argv[1])
