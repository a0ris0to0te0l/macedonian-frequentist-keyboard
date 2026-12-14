#!/usr/bin/env python3
"""The parameter K of the negative hypergeometric distribution against the share of the rarest letters.

Usage (from the project root):
  python3 scripts/plot_k_tail.py results/k-tail.tsv paper/figures/k-tail.png paper/figures/k-respelled.png

Every point is one Wikipedia article of at least 10 000 letters (data/wikipedia-articles/ and
results/letter-texts-*.tsv, which hold the same articles in the same order). The horizontal axis
is the share of the five rarest letters of the alphabet in that article. The TSV receives, per
language and for all texts together, the correlation of K with the logarithm of that share and
the least-squares line K = a + b ln(share), alone and with the number of letters as a second
predictor. A second TSV (…-definitions.tsv) gives the squared correlation for other definitions of
the rarest letters.

The second figure shows Macedonian and Bulgarian only, with the Macedonian articles a second
and a third time after their letter counts are respelled by Bulgarian conventions
(letter_models.py respelled; data/wikipedia-articles/mk-pairs.tsv): the mean and the outline of
the texts with the four rare letters respelled, and with the full Bulgarian spelling. They are
drawn in the colour of Macedonian, hollow and dashed, and they do not enter the line.
"""
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patheffects

from letter_models import RESPELLING, _articles, _nhg_only, respell

# language and colour. The four languages whose clouds overlap (Serbian, Bulgarian, Russian, Ukrainian)
# have colours that were checked pair by pair for separation, also under colour-vision deficiencies.
# Bulgarian has the colour furthest from that of Macedonian, because the two are compared most often.
# Every cloud also carries its name and an outline, so that colour is not the only cue.
LANGUAGES = [("mk", "Macedonian", "#257de0"), ("sr", "Serbian", "#ec4647"), ("bg", "Bulgarian", "#f2a600"),
             ("ru", "Russian", "#6a4ce2"), ("uk", "Ukrainian", "#00b894"), ("sl", "Slovene", "#008a17")]
OUTLINE = {"mk": "#1757ac", "sr": "#b3262a", "bg": "#a36f00", "ru": "#3f2aa8", "uk": "#007f66", "sl": "#005f10"}
INK, MUTED = "#1a1a1a", "#6b6b6b"


def load(code):
    counts = np.loadtxt(f"data/wikipedia-articles/{code}.tsv", skiprows=1)
    fits = np.loadtxt(f"results/letter-texts-{code}.tsv", skiprows=1)
    assert len(counts) == len(fits) and np.all(counts[:, 0] == fits[:, 0]), code
    ranked = np.sort(counts[:, 1:], axis=1)
    return ranked[:, :5].sum(axis=1) / counts[:, 0], fits[:, 2], counts.shape[1] - 1


# respelling scenarios of the second figure, in the order of the steps: key in RESPELLING, label, offset of the label
SCENARIOS = [("merged", "1  four rare letters\nrespelled ({n})", (-0.13, -0.50)),
             ("bulgarian", "2  full Bulgarian\nspelling ({n})", (-0.33, -0.40))]


def respelled_texts(key):
    """Share of the five rarest letters, K and number of letters of every respelled Macedonian text."""
    header, rows = _articles("data/wikipedia-articles/mk-pairs.tsv")
    texts = [respell(header, r, RESPELLING[key]) for r in rows]
    letters = sorted(c for c in texts[0] if len(c) == 1)
    freqs = [np.sort(np.array([t[c] for c in letters]))[::-1] for t in texts]
    with Pool() as pool:
        K = np.array([k for k, _, _ in pool.map(_nhg_only, freqs, chunksize=16)])
    return np.array([f[-5:].sum() / f.sum() for f in freqs]), K, len(letters)


def other_definitions(out_tsv):
    """The same relation with other definitions of the rarest letters, all texts together."""
    K, shares = [], {"three rarest": [], "five rarest": [], "rarest sixth of the alphabet": [], "beyond rank 20": []}
    for code, _, _ in LANGUAGES:
        counts = np.loadtxt(f"data/wikipedia-articles/{code}.tsv", skiprows=1)
        K.append(np.loadtxt(f"results/letter-texts-{code}.tsv", skiprows=1)[:, 2])
        ranked = np.sort(counts[:, 1:], axis=1) / counts[:, [0]]
        n = ranked.shape[1]
        for name, k in (("three rarest", 3), ("five rarest", 5), ("rarest sixth of the alphabet", round(n / 6)),
                        ("beyond rank 20", n - 20)):
            shares[name].append(ranked[:, :k].sum(axis=1))
    K = np.concatenate(K)
    with open(out_tsv, "w", encoding="utf-8") as f:
        f.write("definition\ttexts\ttexts_without_these_letters\tr2\n")
        for name, parts in shares.items():
            share = np.concatenate(parts)
            used = share > 0
            r2 = np.corrcoef(K[used], np.log(share[used]))[0, 1] ** 2
            f.write(f"{name}\t{used.sum()}\t{(~used).sum()}\t{r2:.4f}\n")


def line(x, y):
    X = np.column_stack([np.ones(len(y))] + list(x))
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    r2 = 1 - ((y - X @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return beta, r2


def outline(t, k):
    """Edge of the ellipse that holds 90% of a normal cloud of (log share, K), and its centre."""
    angle = np.linspace(0, 2 * np.pi, 200)
    pts = np.vstack([np.log10(100 * t), k])
    vals, vecs = np.linalg.eigh(np.cov(pts))
    edge = pts.mean(axis=1, keepdims=True) + vecs @ (np.sqrt(4.605 * vals)[:, None] * np.vstack([np.cos(angle), np.sin(angle)]))
    return 10 ** edge[0], edge[1], (10 ** pts[0].mean(), pts[1].mean())


def respelling_figure(data, scenarios, a, b, out_png):
    """Macedonian and Bulgarian texts, and the Macedonian texts after the two steps of respelling."""
    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    rng = np.random.default_rng(1)
    shown = [(code, name, colour) for code, name, colour in LANGUAGES if code in ("mk", "bg")]
    points = [(t, k, colour) for code, _, colour in shown for t, k in zip(data[code][0], data[code][1])]
    order = rng.permutation(len(points))
    ax.scatter([100 * points[i][0] for i in order], [points[i][1] for i in order], s=2.2, linewidths=0,
               c=[points[i][2] for i in order], alpha=0.30, rasterized=True)
    xs = np.array([0.12, 3.0])
    ax.plot(xs, a + b * np.log(xs / 100), color=INK, linewidth=1.0, zorder=3)
    halo = [patheffects.withStroke(linewidth=2.4, foreground="white")]
    centre = {}
    for (code, name, _), (dx, dy) in zip(shown, ((0.0, 0.56), (0.27, 0.52))):
        t, k, n = data[code]
        ex, ey, centre[code] = outline(t, k)
        ax.plot(ex, ey, color=OUTLINE[code], linewidth=1.0, zorder=4)
        cx, cy = centre[code]
        ax.plot([cx], [cy], marker="o", markersize=5.5, markerfacecolor=OUTLINE[code], markeredgecolor="white",
                markeredgewidth=1.0, zorder=6)
        ax.annotate(f"{name} ({n})", (cx, cy), xytext=(cx * 10 ** dx, cy + dy), ha="center", va="center", color=INK,
                    fontsize=8.5, path_effects=halo, zorder=7,
                    arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.5, "shrinkA": 0, "shrinkB": 3})
    previous = centre["mk"]
    for (key, label, (dx, dy)), bend in zip(SCENARIOS, (-0.22, -0.35)):
        t, k, n = scenarios[key]
        ex, ey, (cx, cy) = outline(t[t > 0], k[t > 0])
        ax.plot(ex, ey, color=OUTLINE["mk"], linewidth=1.0, linestyle=(0, (4, 2)), zorder=4)
        ax.annotate("", (cx, cy), xytext=previous, zorder=5,
                    arrowprops={"arrowstyle": "-|>", "color": INK, "linewidth": 0.9, "shrinkA": 4, "shrinkB": 4,
                                "mutation_scale": 9, "connectionstyle": f"arc3,rad={bend}"})
        ax.plot([cx], [cy], marker="D", markersize=5, markerfacecolor="white", markeredgecolor=OUTLINE["mk"],
                markeredgewidth=1.3, zorder=6)
        ax.annotate(label.format(n=n), (cx, cy), xytext=(cx * 10 ** dx, cy + dy), ha="center", va="center", color=INK,
                    fontsize=8.5, path_effects=halo, zorder=7, linespacing=1.1,
                    arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.5, "shrinkA": 0, "shrinkB": 3})
        previous = (cx, cy)
    ax.set_xscale("log")
    ax.set_xlim(0.12, 3.0)
    ax.set_ylim(2.75, 4.85)
    ax.set_yticks([3.0, 3.5, 4.0, 4.5])
    ax.set_xticks([0.2, 0.5, 1, 2])
    ax.set_xticklabels(["0.2", "0.5", "1", "2"])
    ax.minorticks_off()
    ax.set_xlabel("Share of the five rarest letters in the text (%, logarithmic scale)", color=INK)
    ax.set_ylabel("Parameter $K$", color=INK)
    ax.grid(True, color="#e6e6e6", linewidth=0.5)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=4.5, markerfacecolor=colour,
                          markeredgecolor=OUTLINE[code], markeredgewidth=0.8, label=name) for code, name, colour in shown]
    handles.append(plt.Line2D([], [], marker="D", linestyle=(0, (4, 2)), color=OUTLINE["mk"], linewidth=1.0, markersize=4.4,
                              markerfacecolor="white", markeredgewidth=1.2, label="Macedonian, respelled"))
    handles.append(plt.Line2D([], [], color=INK, linewidth=1.0, label="line of the six languages"))
    ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=8, labelcolor=INK, handletextpad=0.5,
              borderaxespad=0.6)
    fig.tight_layout(pad=0.4)
    fig.savefig(out_png, dpi=600)
    plt.close(fig)


def main(out_tsv, out_png, out_respelled_png=None):
    data = {code: load(code) for code, _, _ in LANGUAGES}
    tail = np.concatenate([d[0] for d in data.values()])
    K = np.concatenate([d[1] for d in data.values()])
    size = np.concatenate([np.full(len(d[1]), d[2]) for d in data.values()])
    assert tail.min() > 0
    log_tail = np.log(tail)
    (a, b), r2 = line([log_tail], K)
    (a2, b2, c2), r2_both = line([log_tail, size], K)
    _, r2_size = line([size], K)
    with open(out_tsv, "w", encoding="utf-8") as f:
        f.write("language\ttexts\tletters\tmean_K\tmean_tail\tr_K_logtail\tintercept\tslope\tr2\tr2_with_letters\tr2_letters_only\n")
        for code, name, _ in LANGUAGES:
            t, k, n = data[code]
            (ai, bi), r2i = line([np.log(t)], k)
            f.write(f"{name}\t{len(k)}\t{n}\t{k.mean():.4f}\t{t.mean():.5f}\t{np.corrcoef(k, np.log(t))[0, 1]:.4f}"
                    f"\t{ai:.4f}\t{bi:.4f}\t{r2i:.4f}\t\t\n")
        f.write(f"all\t{len(K)}\t\t{K.mean():.4f}\t{tail.mean():.5f}\t{np.corrcoef(K, log_tail)[0, 1]:.4f}"
                f"\t{a:.4f}\t{b:.4f}\t{r2:.4f}\t{r2_both:.4f}\t{r2_size:.4f}\n")
    print(f"{len(K)} texts: K = {a:.2f} {b:+.2f} ln(share), R2 {r2:.3f}; with letters {r2_both:.3f}; letters only {r2_size:.3f}")
    scenarios = {key: respelled_texts(key) for key, _, _ in SCENARIOS}
    with open(out_tsv.replace(".tsv", "-respelled.tsv"), "w", encoding="utf-8") as f:
        f.write("scenario\ttexts\tletters\tmean_K\tmean_tail\tK_predicted_by_line\n")
        for key, (t, k, n) in scenarios.items():
            f.write(f"{key}\t{len(k)}\t{n}\t{k.mean():.4f}\t{t.mean():.5f}\t{a + b * np.log(t[t > 0]).mean():.4f}\n")
            print(f"respelled, {key}: {n} letters, K {k.mean():.3f}, five rarest {100 * t.mean():.2f}%")

    plt.rcParams.update({"font.family": "serif", "mathtext.fontset": "dejavuserif", "font.size": 9, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
                         "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK, "ytick.labelcolor": INK})
    fig, ax = plt.subplots(figsize=(6.2, 3.9))
    rng = np.random.default_rng(1)
    points = [(t, k, colour) for code, _, colour in LANGUAGES for t, k in zip(data[code][0], data[code][1])]
    order = rng.permutation(len(points))                    # no language is drawn on top of the others
    ax.scatter([100 * points[i][0] for i in order], [points[i][1] for i in order], s=2.2, linewidths=0,
               c=[points[i][2] for i in order], alpha=0.35, rasterized=True)
    xs = np.array([0.1, 7.0])
    ax.plot(xs, a + b * np.log(xs / 100), color=INK, linewidth=1.0, zorder=3)
    angle = np.linspace(0, 2 * np.pi, 200)
    circle = np.vstack([np.cos(angle), np.sin(angle)])
    for code, _, _ in LANGUAGES:                           # outline that holds 90% of a normal cloud
        t, k, _ = data[code]
        pts = np.vstack([np.log10(100 * t), k])
        vals, vecs = np.linalg.eigh(np.cov(pts))
        edge = pts.mean(axis=1, keepdims=True) + vecs @ (np.sqrt(4.605 * vals)[:, None] * circle)
        ax.plot(10 ** edge[0], edge[1], color=OUTLINE[code], linewidth=0.9, zorder=4)
    halo = [patheffects.withStroke(linewidth=2.4, foreground="white")]
    offsets = {"mk": (0.0, 0.62), "sr": (-0.24, -0.40), "bg": (-0.10, 0.62), "ru": (-0.04, -0.66), "uk": (0.20, 0.44),
               "sl": (0.0, 0.47)}
    for code, name, colour in LANGUAGES:
        t, k, n = data[code]
        cx, cy = np.exp(np.log(100 * t).mean()), k.mean()
        dx, dy = offsets[code]
        ax.plot([cx], [cy], marker="o", markersize=5, markerfacecolor=OUTLINE[code], markeredgecolor="white",
                markeredgewidth=1.0, zorder=5)
        ax.annotate(f"{name} ({n})", (cx, cy), xytext=(cx * 10 ** dx, cy + dy), ha="center", va="center", color=INK,
                    fontsize=8.5, path_effects=halo, zorder=6,
                    arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.5, "shrinkA": 0, "shrinkB": 2.5})
    ax.set_xscale("log")
    ax.set_xlim(0.1, 7.0)
    ax.set_ylim(2.3, 5.0)
    ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5])
    ax.set_xticklabels(["0.1", "0.2", "0.5", "1", "2", "5"])
    ax.minorticks_off()
    ax.set_xlabel("Share of the five rarest letters in the text (%, logarithmic scale)", color=INK)
    ax.set_ylabel("Parameter $K$", color=INK)
    ax.grid(True, color="#e6e6e6", linewidth=0.5)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles = [plt.Line2D([], [], marker="o", linestyle="", markersize=4.5, markerfacecolor=colour,
                          markeredgecolor=OUTLINE[code], markeredgewidth=0.8, label=name)
               for code, name, colour in LANGUAGES]
    handles.append(plt.Line2D([], [], color=INK, linewidth=1.0, label=f"$K={a:.2f}{b:+.2f}\\,\\ln$(share), $R^2={r2:.2f}$"))
    ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=8, labelcolor=INK, handletextpad=0.4,
              borderaxespad=0.6)
    fig.tight_layout(pad=0.4)
    fig.savefig(out_png, dpi=600)
    plt.close(fig)
    if out_respelled_png:
        respelling_figure(data, scenarios, a, b, out_respelled_png)


if __name__ == "__main__":
    main(*sys.argv[1:4])
    other_definitions(sys.argv[1].replace(".tsv", "-definitions.tsv"))
