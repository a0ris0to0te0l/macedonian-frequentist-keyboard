#!/usr/bin/env python3
"""Confidence intervals of the layout measures, by resampling units of text.

Usage (from the project root):
  python3 scripts/layout_ci.py weights results/ci-weights.json
  ... | python3 -I scripts/corpus_stats.py units vert|text results/ci-weights.json UNITS.tsv [BLOCK]
  python3 scripts/layout_ci.py bootstrap WEB.tsv SUBS.tsv WIKI.tsv results/layout-ci.tsv

"weights" writes, for each layout and each of four measures, the weight of every
letter or letter pair, so that corpus_stats.py (which runs on the downloaded
corpora without access to the rest of the project) can reduce each unit of text
to a few sums. "bootstrap" resamples the units with replacement (2 000 times),
recomputes each measure as a ratio of sums, and reports the 2.5th and 97.5th
percentiles. The blend is the mean of the web and subtitle values, each
resampled independently. Units: texts (web), blocks of 1 000 lines (subtitles),
articles (Wikipedia). Differences between layouts are resampled on the same units.
"""
import json
import sys

import numpy as np

import keymodel as km

LAYOUTS = [("Standard", "layouts/mk-standard.txt"), ("BDS-based", "layouts/candidate-bds-v3.txt"),
           ("BDS-adjusted", "layouts/candidate-bds-adjusted-v3.txt"),
           ("Alternation", "layouts/candidate-alternation-v2.txt"), ("Rolls", "layouts/candidate-rolls-v2.txt")]
MEASURES = [("resting", "letter"), ("effort", "letter"), ("same_finger", "pair"), ("alternation", "pair")]
PAIRS = [("Alternation", "BDS-adjusted"), ("Alternation", "Rolls"), ("BDS-adjusted", "BDS-based"), ("BDS-based", "Standard")]
B = 2000


def weights(out):
    measures = []
    for name, path in LAYOUTS:
        perm = km.read_layout(path)
        table = {"resting": km.RESTING[perm].astype(float), "effort": km.EFFORT[perm].astype(float),
                 "same_finger": km.SFB[np.ix_(perm, perm)].ravel(), "alternation": km.ALT[np.ix_(perm, perm)].ravel()}
        for measure, kind in MEASURES:
            measures.append({"name": f"{name}|{measure}", "kind": kind, "weights": [float(x) for x in table[measure]]})
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"letters": km.MK, "measures": measures}, f, ensure_ascii=False)


def load(path):
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
    return header, np.loadtxt(path, skiprows=1)


def resampled(header, data, rng):
    """Value of every measure in the sample and in B resamples of the units: (columns,), (B, columns)."""
    den = np.where([h.split("|")[1] in ("resting", "effort") for h in header[2:]], 0, 1)   # letters or pairs
    full = data[:, 2:].sum(axis=0) / data[:, den].sum(axis=0)
    out = np.empty((B, data.shape[1] - 2))
    for b in range(B):
        s = data[rng.integers(len(data), size=len(data))].sum(axis=0)
        out[b] = s[2:] / s[den]
    return full, out


def bootstrap(web, subs, wiki, out):
    rng = np.random.default_rng(1)
    header, _ = load(web)
    names = header[2:]
    res = {}
    for label, path in (("web", web), ("subtitles", subs), ("Wikipedia", wiki)):
        _, data = load(path)
        res[label] = resampled(header, data, rng) + (len(data),)
        print(label, len(data), "units")
    res["blend"] = ((res["web"][0] + res["subtitles"][0]) / 2, (res["web"][1] + res["subtitles"][1]) / 2, 0)
    col = {n: i for i, n in enumerate(names)}
    with open(out, "w", encoding="utf-8") as f:
        f.write("source\tunits\tlayout\tmeasure\tvalue\tlow\thigh\n")
        for source in ("blend", "web", "subtitles", "Wikipedia"):
            full, boot, n = res[source]
            for name in names:
                layout, measure = name.split("|")
                lo, hi = np.percentile(boot[:, col[name]], [2.5, 97.5])
                f.write(f"{source}\t{n}\t{layout}\t{measure}\t{full[col[name]]:.6f}\t{lo:.6f}\t{hi:.6f}\n")
            for a, b in PAIRS:
                for measure, _ in MEASURES:
                    i, j = col[f"{a}|{measure}"], col[f"{b}|{measure}"]
                    d = boot[:, i] - boot[:, j]
                    lo, hi = np.percentile(d, [2.5, 97.5])
                    f.write(f"{source}\t{n}\t{a} - {b}\t{measure}\t{full[i] - full[j]:.6f}\t{lo:.6f}\t{hi:.6f}\n")


if __name__ == "__main__":
    if sys.argv[1] == "weights":
        weights(sys.argv[2])
    else:
        bootstrap(*sys.argv[2:6])
