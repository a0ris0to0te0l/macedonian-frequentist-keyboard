#!/usr/bin/env python3
"""Generate every number, table and keyboard drawing used by paper/paper.tex.

Usage: python3 make_paper_tables.py   (run from the project root)

Writes LaTeX fragments to paper/generated/ so that no figure in the paper is
typed by hand.
"""
import itertools
import json
from pathlib import Path

import numpy as np

import keymodel as km
import optimize
import pick_frontier

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "data/classla-web-mk-sample"
SUBS = ROOT / "data/opensubtitles-mk"
BLEND = f"{WEB}:0.5,{SUBS}:0.5"
WIKI = ROOT / "data/wikipedia-mk"          # test source, not used to design the layouts
LAYOUTS = [
    ("Standard", "Std", ROOT / "layouts/mk-standard.txt"),
    ("BDS-based", "Bds", ROOT / "layouts/candidate-bds-v3.txt"),
    ("BDS-adjusted", "Bdx", ROOT / "layouts/candidate-bds-adjusted-v3.txt"),
    ("Alternation", "Alt", ROOT / "layouts/candidate-alternation-v2.txt"),
    ("Rolls", "Rol", ROOT / "layouts/candidate-rolls-v2.txt"),
]
FRONTIER_FRACTION = 0.8
MK_ONLY = "ѓѕјљњќџ"
OUT = ROOT / "paper/generated"
OUT.mkdir(parents=True, exist_ok=True)


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def num(n):
    return f"{n:,}".replace(",", "\\,")


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8")


def read_tsv(path, limit=None):
    rows = []
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            item, count, share = line.rstrip("\n").rsplit("\t", 2)
            rows.append((item, int(count), float(share)))
            if limit and len(rows) >= limit:
                break
    return rows


stats = {"web": km.load_stats(str(WEB)), "subs": km.load_stats(str(SUBS)), "blend": km.load_stats(BLEND),
         "wiki": km.load_stats(str(WIKI))}
meta = {"web": json.loads((WEB / "meta.json").read_text()), "subs": json.loads((SUBS / "meta.json").read_text()),
        "wiki": json.loads((WIKI / "meta.json").read_text())}
perms = {short: km.read_layout(path) for _, short, path in LAYOUTS}
macros = []

# --- corpora ------------------------------------------------------------------
rows = []
for key, label in (("web", "CLASSLA-web.mk 1.0 (sample)"), ("subs", "OpenSubtitles v2024 (mk)"),
                   ("wiki", "Wikipedia (mk), test only")):
    m = meta[key]
    if key == "wiki":
        rows.append("\\addlinespace")
    rows.append(f"{label} & {num(m['sentences'])} & {num(m['tokens'])} & {num(m['mk_letters'])} & "
                f"{pct(m['uppercase_share_of_mk_letters'])} \\\\")
    name = {"web": "Web", "subs": "Subs", "wiki": "Wiki"}[key]
    macros += [(f"{name}Tokens", f"{m['tokens'] / 1e6:.1f}"), (f"{name}Letters", f"{m['mk_letters'] / 1e6:.1f}"),
               (f"{name}Sentences", f"{m['sentences'] / 1e6:.2f}")]
macros.append(("AllTokens", f"{(meta['web']['tokens'] + meta['subs']['tokens']) / 1e6:.1f}"))
macros.append(("WebTexts", num(meta["web"]["texts"])))
macros.append(("SubsSkipped", num(meta["subs"]["skipped_lines"])))
write("corpora.tex", "\n".join(rows) + "\n")

# --- letters ------------------------------------------------------------------
order = np.argsort(-stats["blend"][0])
lines = []
for half in (order[:16], order[16:]):
    lines.append([f"\\mk{{{km.MK[i]}}} & {pct(stats['web'][0][i], 2)} & {pct(stats['subs'][0][i], 2)} & "
                  f"{pct(stats['blend'][0][i], 2)}" for i in half])
lines[1].append(" & & & ")
write("letters.tex", "\n".join(f"{a} & {b} \\\\" for a, b in zip(*lines)) + "\n")


def pooled_articles(code):
    """Letter shares in the long Wikipedia articles of a language, all articles pooled: {letter: share}."""
    with open(ROOT / f"data/wikipedia-articles/{code}.tsv", encoding="utf-8") as f:
        head = f.readline().split()[1:]
    counts = np.loadtxt(ROOT / f"data/wikipedia-articles/{code}.tsv", skiprows=1)[:, 1:].sum(axis=0)
    return dict(zip(head, counts / counts.sum()))


wiki_mk = pooled_articles("mk")
write("letters.dat", "idx web subs wiki\n" + "\n".join(
    f"{n} {100 * stats['web'][0][i]:.3f} {100 * stats['subs'][0][i]:.3f} {100 * wiki_mk[km.MK[i]]:.3f}"
    for n, i in enumerate(order)) + "\n")
macros.append(("LetterTicks", ",".join(f"\\mk{{{km.MK[i]}}}" for i in order)))
# Bulgarian (subtitles and Wikipedia) and Serbian (Wikipedia) for the same figure
wiki_bg, wiki_sr = pooled_articles("bg"), pooled_articles("sr")
subs_bg = {}
with open(ROOT / "data/reference-bg-subtitles/letters.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.split("\t")
        subs_bg[r[0]] = float(r[2])
bg_order = sorted(wiki_bg, key=lambda c: -(wiki_bg[c] + subs_bg[c]))
sr_order = sorted(wiki_sr, key=lambda c: -wiki_sr[c])
mk_wiki_order = sorted(wiki_mk, key=lambda c: -wiki_mk[c])
# one axis for the three languages: the Macedonian letters by their share, then the letters that only
# Bulgarian or only Serbian has; a language without the letter gets no bar (nan)
# Bulgarian й writes the same sound as ј and is shown at its place; Serbian ћ and ђ are shown at the
# places of ќ and ѓ, to which they correspond in related words (ноќ / ноћ, меѓа / међа)
BG_AT = {"ј": "й"}
SR_AT = {"ќ": "ћ", "ѓ": "ђ"}
SAME_LETTER = {**BG_AT, **SR_AT}


def at_macedonian(shares, same):
    """Shares with the letters of `same` moved to the Macedonian letters they are shown with."""
    moved = dict(shares, **{mk_letter: shares[own] for mk_letter, own in same.items()})
    for own in same.values():
        del moved[own]
    return moved


bg_at, sr_at = at_macedonian(wiki_bg, BG_AT), at_macedonian(wiki_sr, SR_AT)
others = sorted((set(bg_at) | set(sr_at)) - set(wiki_mk), key=lambda c: -max(bg_at.get(c, 0), sr_at.get(c, 0)))
all_letters = mk_wiki_order + others
cell = lambda shares, c: f"{100 * shares[c]:.3f}" if c in shares else "nan"
write("letters-lang.dat", "idx mk bg sr\n" + "\n".join(
    f"{n} {cell(wiki_mk, c)} {cell(bg_at, c)} {cell(sr_at, c)}" for n, c in enumerate(all_letters)) + "\n")
macros.append(("LetterTicksAll", ",".join(
    f"\\shortstack{{\\mk{{{c}}}\\\\[-1pt]\\mk{{{SAME_LETTER[c]}}}}}" if c in SAME_LETTER else f"\\mk{{{c}}}"
    for c in all_letters)))
macros += [("LangJMk", pct(wiki_mk["ј"])), ("LangJBg", pct(wiki_bg["й"])), ("LangJSr", pct(wiki_sr["ј"]))]
macros += [("LangKjMk", pct(wiki_mk["ќ"] + wiki_mk["ѓ"])), ("LangKjSr", pct(wiki_sr["ћ"] + wiki_sr["ђ"]))]
common = [c for c in mk_wiki_order if c in wiki_bg and c in wiki_sr]
gap = lambda a, b, c: abs(a[c] - b[c])
far_bg = max((c for c in mk_wiki_order if c in wiki_bg), key=lambda c: gap(wiki_mk, wiki_bg, c))
far_sr = max((c for c in mk_wiki_order if c in wiki_sr), key=lambda c: gap(wiki_mk, wiki_sr, c))
macros += [("LangCommon", str(len(common))), ("LangLast", str(len(all_letters) - 1)),
           ("LangFarBg", far_bg), ("LangFarBgMk", pct(wiki_mk[far_bg])), ("LangFarBgOther", pct(wiki_bg[far_bg])),
           ("LangFarSr", far_sr), ("LangFarSrMk", pct(wiki_mk[far_sr])), ("LangFarSrOther", pct(wiki_sr[far_sr]))]
for tag, shares, ranked in (("Mk", wiki_mk, mk_wiki_order), ("Bg", wiki_bg, bg_order), ("Sr", wiki_sr, sr_order)):
    top = sorted(shares, key=lambda c: -shares[c])
    macros += [(f"Wiki{tag}TopFive", " ".join(top[:5])), (f"Wiki{tag}TopFiveShare", pct(sum(shares[c] for c in top[:5]))),
               (f"Wiki{tag}LastFive", " ".join(top[-5:])), (f"Wiki{tag}LastFiveShare", pct(sum(shares[c] for c in top[-5:]), 2))]
cum = np.cumsum(stats["blend"][0][order])
macros += [("TopEight", pct(cum[7])), ("TopTwelve", pct(cum[11])),
           ("RarestFive", pct(stats["blend"][0][order[-5:]].sum(), 2))]
maxdiff = int(np.argmax(np.abs(stats["web"][0] - stats["subs"][0])))
macros.append(("MaxLetterDiff", pct(abs(stats["web"][0][maxdiff] - stats["subs"][0][maxdiff]), 2)))
macros.append(("MaxLetterDiffLetter", km.MK[maxdiff]))

# --- top bigrams and trigrams (blend) -----------------------------------------
_, bg, tg = stats["blend"]
top_b = sorted(((bg[a, b], km.MK[a] + km.MK[b]) for a in range(31) for b in range(31)), reverse=True)[:15]
flat = np.argsort(-tg, axis=None)[:15]
top_t = [(tg.flat[i], "".join(km.MK[j] for j in np.unravel_index(i, tg.shape))) for i in flat]
write("ngrams.tex", "\n".join(
    f"\\mk{{{b}}} & {pct(sb, 2)} & \\mk{{{t}}} & {pct(st, 2)} \\\\"
    for (sb, b), (st, t) in zip(top_b, top_t)) + "\n")

# --- punctuation ----------------------------------------------------------------
chars = {k: {c: s for c, _, s in read_tsv(d / "chars_all.tsv")} for k, d in (("web", WEB), ("subs", SUBS))}
tex_name = {",": ",", ".": ".", "?": "?", "!": "!", "-": "-", ":": ":", ";": ";", "(": "(", ")": ")",
            '"': "\\texttt{\\char34}", "&": "\\&", "№": "№"}
write("punct.tex", "\n".join(
    f"{tex_name[c]} & {pct(chars['web'].get(c, 0), 3)} & {pct(chars['subs'].get(c, 0), 3)} \\\\"
    for c in ',.?!-:;"()&№') + "\n")
macros.append(("SpaceShareWeb", pct(chars["web"].get(" ", 0))))

# --- metrics ------------------------------------------------------------------
LABELS = [
    ("resting keys (8)", "Letters on the eight resting keys", "up"),
    ("home row", "Home row", "up"),
    ("top row", "Top row", None),
    ("bottom row", "Bottom row", "down"),
    ("sideways-stretch keys", "Sideways-stretch keys", "down"),
    ("left hand", "Left hand", None),
    ("little fingers", "Little fingers", "down"),
    ("hand alternation", "Hand alternation (pairs)", None),
    ("same-hand rolls", "Same-hand rolls (pairs)", None),
    ("same-finger pairs", "Same-finger pairs", "down"),
    ("same-finger skip pairs", "Same-finger skip pairs", "down"),
    ("scissors (top-bottom)", "Scissors", "down"),
    ("redirects", "Redirects (triples)", "down"),
    ("mean key effort", "Mean key effort (model units)", "down"),
]
allm = {c: {short: km.metrics(perms[short], *stats[c]) for _, short, _ in LAYOUTS} for c in stats}


def fmt(key, v):
    return f"{v:.3f}" if key == "mean key effort" else pct(v, 2 if v < 0.1 else 1)


write("metrics.tex", "\n".join(
    f"{label} & " + " & ".join(fmt(key, allm["blend"][s][key]) for _, s, _ in LAYOUTS) + " \\\\"
    for key, label, _ in LABELS) + "\n")

SHORT = ["resting keys (8)", "home row", "hand alternation", "same-hand rolls", "same-finger pairs",
         "scissors (top-bottom)", "redirects", "mean key effort"]
write("metrics-short.tex", "\n".join(
    f"{label} & " + " & ".join(fmt(key, allm["blend"][s][key]) for _, s, _ in LAYOUTS) + " \\\\"
    for key, label, _ in LABELS if key in SHORT) + "\n")

rob_keys = ["resting keys (8)", "same-finger pairs", "redirects", "mean key effort"]
write("robust.tex", "\n".join(
    f"{full} & " + " & ".join(fmt(key, allm[c][s][key]) for key in rob_keys for c in ("web", "subs", "wiki")) + " \\\\"
    for full, s, _ in LAYOUTS) + "\n")
for _, s, _ in LAYOUTS:
    m = allm["wiki"][s]
    macros += [(f"{s}WikiRest", pct(m["resting keys (8)"])), (f"{s}WikiSfb", pct(m["same-finger pairs"], 2)),
               (f"{s}WikiEffort", f"{m['mean key effort']:.3f}")]
macros.append(("WikiSkipped", num(meta["wiki"]["skipped_lines"])))
macros.append(("WikiWebMaxDiff", pct(float(np.abs(stats["wiki"][0] - stats["web"][0]).max()), 2)))

short_key = {"resting keys (8)": "Rest", "home row": "Home", "same-finger pairs": "Sfb",
             "hand alternation": "Alter", "same-hand rolls": "Roll", "little fingers": "Pinky",
             "redirects": "Redir", "mean key effort": "Effort", "left hand": "Left",
             "scissors (top-bottom)": "Scis", "same-finger skip pairs": "Skip", "bottom row": "Bottom"}
for _, s, _ in LAYOUTS:
    for key, tag in short_key.items():
        macros.append((f"{s}{tag}", fmt(key, allm["blend"][s][key])))
alt_cost = optimize.make_cost(stats["blend"], optimize.STYLES["alternation"])
for _, s, _ in LAYOUTS:
    macros.append((f"{s}Cost", f"{alt_cost(perms[s]):.2f}"))
    if s == "Std":
        continue
    ratio = allm["blend"]["Std"]["same-finger pairs"] / allm["blend"][s]["same-finger pairs"]
    macros.append((f"SfbFactor{s}", f"{ratio:.1f}" if ratio < 10 else f"{ratio:.0f}"))
    drop = 1 - allm["blend"][s]["mean key effort"] / allm["blend"]["Std"]["mean key effort"]
    macros.append((f"{s}EffortDrop", pct(drop, 0)))

# --- finger loads ---------------------------------------------------------------
fl = {s: km.finger_loads(perms[s], stats["blend"][0]) for _, s, _ in LAYOUTS}
ideal = km.FINGER_CAP / km.FINGER_CAP.sum()
names = ["Left little", "Left ring", "Left middle", "Left index", "Right index", "Right middle", "Right ring",
         "Right little"]
write("fingers.tex", "\n".join(
    f"{names[i]} & {pct(ideal[i])} & " + " & ".join(pct(fl[s][i]) for _, s, _ in LAYOUTS) + " \\\\"
    for i in range(8)) + "\n")

for _, s, _ in LAYOUTS:
    for i, f in enumerate(km.FINGER_NAMES):
        macros.append((f"{s}Load{f}", pct(fl[s][i])))
macros.append(("TargetMiddle", pct(ideal[2])))

# --- worst same-finger pairs ------------------------------------------------------
rows = []
for full, s, _ in LAYOUTS:
    sfb = stats["blend"][1] * km.SFB[np.ix_(perms[s], perms[s])]
    worst = sorted(((sfb[a, b], km.MK[a] + km.MK[b]) for a in range(31) for b in range(31) if sfb[a, b] > 0),
                   reverse=True)[:6]
    rows.append(f"{full} & " + ", ".join(f"\\mk{{{p}}} ({pct(v, 2)})" for v, p in worst) + " \\\\")
write("worst.tex", "\n".join(rows) + "\n")

# --- weights ----------------------------------------------------------------------
wl = [("sfb", "Same-finger pair (scaled by row distance)"), ("skip", "Same-finger skip pair"),
      ("scissor", "Scissor"), ("redirect", "Redirect"), ("load", "Finger-load imbalance"),
      ("alt", "Hand alternation (reward)"), ("roll_in", "Inward roll (reward)"),
      ("roll_out", "Outward roll (reward)")]
write("weights.tex", "\n".join(
    f"{label} & {optimize.STYLES['alternation'][k]:g} & {optimize.STYLES['rolls'][k]:g} \\\\" for k, label in wl) + "\n")

# --- keyboard drawings (TikZ) -------------------------------------------------------
ROW_OFFSET = (1.5, 1.75, 2.25)       # ANSI stagger in key units
# colour of the finger (or thumb) and its strongest tint; the tint of a key grows with the share of its letter
HUE = {"P": ("red", 64), "R": ("orange", 80), "M": ("green!72!black", 62), "I": ("blue", 52)}
TINT_MIN = 7


def tint(hue, share):
    colour, strongest = HUE[hue]
    return f"fill={colour}!{TINT_MIN + (strongest - TINT_MIN) * share / stats['blend'][0].max():.0f}"



def keyboard(perm):
    letter_at = {int(p): km.MK[k] for k, p in enumerate(perm)}
    share_at = {int(p): stats["blend"][0][k] for k, p in enumerate(perm)}
    grid = ([(0, c, c) for c in range(13)] + [(1, c, 13 + c) for c in range(11)]
            + [(2, c, 24 + c) for c in range(7)] + [(2, 7 + c, 31 + c) for c in range(3)])
    out = []
    for r, c, pos in grid:
        x, y = ROW_OFFSET[r] + c, -r
        width = 1.5 if (r == 0 and c == 12) else 1.0
        if pos not in letter_at:
            out.append(f"\\draw[key,fill=black!6,draw=black!30] ({x:.2f},{y:.2f}) rectangle ++({width - 0.08:.2f},-0.92);")
            continue
        style = tint(km.FINGER[pos][1], share_at[pos]) + (",very thick" if km.RESTING[pos] else "")
        out.append(f"\\draw[key,{style}] ({x:.2f},{y:.2f}) rectangle ++({width - 0.08:.2f},-0.92);")
        out.append(f"\\node at ({x + width / 2 - 0.04:.2f},{y - 0.40:.2f}) {{\\mk{{{letter_at[pos]}}}}};")
        out.append(f"\\node[share] at ({x + width / 2 - 0.04:.2f},{y - 0.76:.2f}) {{{pct(share_at[pos])}}};")
    return "\n".join(out) + "\n"


for _, s, _ in LAYOUTS:
    write(f"kbd-{s.lower()}.tex", keyboard(perms[s]))


def phone_keyboard(rows, reference=None):
    """A phone keyboard in the geometry of phone_model.py, drawn like the desktop layouts: letter and
    share on each key, a colour for the thumb, and a heavy outline on keys that differ from the reference."""
    import phone_model as pm
    import phone_thumbs as pt
    letters = " ".join(rows.split(" / ")).split()
    ref = " ".join(reference.split(" / ")).split() if reference else letters
    share = dict(zip(km.MK, stats["blend"][0]))
    pitch, out = pm.ROW_PITCH, []
    for i, (x, r, w) in enumerate(pm.KEYS):
        left, top = x - w / 2 + 0.04, -r * pitch
        style = "key," + tint("I" if pt.LEFT[i] else "R", share[letters[i]]) + (",very thick" if letters[i] != ref[i] else "")
        out.append(f"\\draw[{style}] ({left:.3f},{top:.3f}) rectangle ++({w - 0.08:.3f},{-(pitch - 0.10):.3f});")
        out.append(f"\\node[inner sep=0pt] at ({x:.3f},{top - 0.56:.3f}) {{\\mk{{{letters[i]}}}}};")
        out.append(f"\\node[share,inner sep=0pt] at ({x:.3f},{top - 1.12:.3f}) {{{pct(share[letters[i]])}}};")
    top = -3 * pitch
    out.append(f"\\draw[key,fill=black!6,draw=black!30] ({25 / pm.KEY - 0.5:.3f},{top:.3f}) rectangle "
               f"({75 / pm.KEY - 0.5:.3f},{top - 0.8:.3f});")
    return "\n".join(out) + "\n"


# the phone layouts of the two-thumb table: Android, three balanced layouts with a limit on the moved
# letters (the same choice as for the table below), the free balanced layout and the fastest one
with open(ROOT / "results/phone-thumbs.tsv", encoding="utf-8") as f:
    next(f)
    phone_rows = {line.split("\t")[0]: (int(line.split("\t")[1]), line.rstrip("\n").split("\t")[-1]) for line in f}
phone_limited = sorted(v for k, v in phone_rows.items() if "moved" in k)
android = phone_rows["AOSP"][1]
for tag, rows, outlined in (("aosp", android, False), ("few", phone_limited[0][1], True),
                            ("some", next(r for m, r in phone_limited if m >= 8), True),
                            ("many", next(r for m, r in phone_limited if m >= 12), True),
                            ("bal", phone_rows["Balanced"][1], False),
                            ("fast", phone_rows["Fastest (two thumbs)"][1], False)):
    write(f"kbd-phone-{tag}.tex", phone_keyboard(rows, android if outlined else None))
# the desktop candidates carried over to the phone (phone_ports.py)
PORT_TAGS = {"Alternation": "Alt", "Rolls": "Rol", "BDS-based": "Bds", "BDS-adjusted": "Bdx"}
with open(ROOT / "results/phone-ports.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    phone_ports = [dict(zip(header, line.rstrip("\n").split("\t"))) for line in f]
for r in phone_ports:
    write(f"kbd-phone-port-{PORT_TAGS[r['layout']].lower()}.tex", phone_keyboard(r["rows"]))

# --- how many letters keep their key -------------------------------------------------
for s in ("Bds", "Bdx", "Alt", "Rol"):
    macros.append((f"{s}Kept", str(int((perms[s] == perms["Std"]).sum()))))
shared = np.array([c not in MK_ONLY for c in km.MK])
moved_ids = [k for k in range(31) if shared[k] and perms["Bdx"][k] != perms["Bds"][k]]
macros.append(("BdxMoved", str(len(moved_ids))))
macros.append(("BdxMovedLetters", ", ".join(f"\\mk{{{km.MK[k]}}}" for k in moved_ids)))
macros.append(("BdxMovedShare", pct(stats["blend"][0][moved_ids].sum())))
# the BDS-based layout places the Macedonian-only letters by correspondence: its distance from the
# cheapest of the 5 040 orders of these letters on the same seven keys
mk_ids = [km.MK.index(c) for c in MK_ONLY]
trial, orders = perms["Bds"].copy(), []
for order in itertools.permutations(perms["Bds"][mk_ids]):
    trial[mk_ids] = order
    orders.append(alt_cost(trial))
macros.append(("BdsLogicExtra", pct(alt_cost(perms["Bds"]) / min(orders) - 1)))
macros.append(("BdsOrders", num(len(orders))))

# --- learning-cost frontier ---------------------------------------------------------
fr = {"bds": pick_frontier.read_frontier(ROOT / "results/frontier-bds-alternation.tsv"),
      "std": pick_frontier.read_frontier(ROOT / "results/frontier-standard-alternation.tsv")}


def at_most(rows, k):
    return [r for r in rows if r["moved"] <= k][-1]


ks = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 31]
lines = []
for k in ks:
    cells = [str(k)]
    for key in ("bds", "std"):
        if key == "bds" and k > 24:
            cells += ["", "", ""]
            continue
        r = at_most(fr[key], k)
        cells += [pct(r["resting"]), pct(r["same_finger"], 2), f"{r['cost']:.2f}"]
    lines.append(" & ".join(cells) + " \\\\")
write("frontier.tex", "\n".join(lines) + "\n")
write("frontier.dat", "k bds std\n" + "\n".join(
    f"{k} {at_most(fr['bds'], min(k, 24))['cost']:.4f} {at_most(fr['std'], k)['cost']:.4f}" for k in range(32)) + "\n")
for key, tag in (("bds", "FrBds"), ("std", "FrStd")):
    row, closed = pick_frontier.pick(fr[key], FRONTIER_FRACTION)
    macros += [(f"{tag}Moved", str(row["moved"])), (f"{tag}Closed", pct(closed, 0)),
               (f"{tag}Rest", pct(row["resting"])), (f"{tag}Sfb", pct(row["same_finger"], 2)),
               (f"{tag}StartCost", f"{fr[key][0]['cost']:.2f}"),
               (f"{tag}BestCost", f"{min(r['cost'] for r in fr[key]):.2f}"),
               (f"{tag}BestMoved", str(min(fr[key], key=lambda r: r['cost'])['moved']))]
    half, _ = pick_frontier.pick(fr[key], 0.5)
    macros.append((f"{tag}HalfMoved", str(half["moved"])))
macros.append(("FrontierFraction", pct(FRONTIER_FRACTION, 0)))

# --- reference layouts of other languages (model check) -----------------------------
ref_rows = []
with open(ROOT / "results/reference.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        ref_rows.append(dict(zip(header, line.rstrip("\n").split("\t"))))
REF_COLS = [("resting", 1), ("home", 1), ("same_finger", 2), ("alternation", 1), ("rolls", 1),
            ("redirects", 2), ("effort", 3)]
REF_KEYS = {"resting": "resting keys (8)", "home": "home row", "same_finger": "same-finger pairs",
            "alternation": "hand alternation", "rolls": "same-hand rolls", "redirects": "redirects",
            "effort": "mean key effort"}
lines, last = [], None
for r in ref_rows:
    if last and r["language"] != last:
        lines.append("\\addlinespace")
    last = r["language"]
    cells = [f"{float(r[c]):.3f}" if c == "effort" else pct(float(r[c]), d) for c, d in REF_COLS]
    lines.append(f"{r['language']} & {r['layout']} & " + " & ".join(cells) + " \\\\")
    tag = "Ref" + r["layout"].capitalize()
    macros += [(tag + "Rest", pct(float(r["resting"]))), (tag + "Sfb", pct(float(r["same_finger"]), 2)),
               (tag + "Alter", pct(float(r["alternation"]))), (tag + "Home", pct(float(r["home"]))),
               (tag + "Roll", pct(float(r["rolls"])))]
lines.append("\\addlinespace")
for name, s, _ in LAYOUTS:
    m = km.metrics(perms[s], *stats["subs"])
    cells = [f"{m[REF_KEYS[c]]:.3f}" if c == "effort" else pct(m[REF_KEYS[c]], d) for c, d in REF_COLS]
    lines.append(f"Macedonian & {name} & " + " & ".join(cells) + " \\\\")
    macros += [(f"{s}SubsAlter", pct(m["hand alternation"])), (f"{s}SubsRest", pct(m["resting keys (8)"])),
               (f"{s}SubsSfb", pct(m["same-finger pairs"], 2))]
write("reference.tex", "\n".join(lines) + "\n")
for lang, tag in (("bg", "RefBg"), ("en", "RefEn")):
    m = json.loads((ROOT / f"data/reference-{lang}-subtitles/meta.json").read_text())
    macros.append((tag + "Letters", f"{m['letters'] / 1e6:.0f}"))

# --- sensitivity to the model's choices -----------------------------------------------
sens = {}
with open(ROOT / "results/sensitivity.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        r = dict(zip(header, line.rstrip("\n").split("\t")))
        label = r["variant"].replace("alt x", "style reward x").replace("roll x", "style reward x")
        sens.setdefault(label, {})[r["style"]] = r
SENS_LABELS = {"sfb": "Same-finger pairs", "skip": "Same-finger skip pairs", "scissor": "Scissors",
               "redirect": "Redirects", "load": "Finger load", "style reward": "Style reward"}


def sens_label(label):
    for key, text in SENS_LABELS.items():
        if label.startswith(key + " x"):
            return f"{text} $\\times${label.split(' x')[1]}"
    return {"baseline": "Unchanged model", "extra keys = 4": "Four extrapolated keys: effort 4",
            "extra keys +50%": "Four extrapolated keys: effort $+50\\%$",
            "little finger 0.35": "Little-finger capacity 0.35",
            "little finger 0.65": "Little-finger capacity 0.65",
            "all fingers equal": "All finger capacities equal"}[label]


lines = []
for label, by_style in sens.items():
    cells = [sens_label(label)]
    for style in ("alternation", "rolls"):
        r = by_style[style]
        cells += [r["moved"], pct(float(r["regret"])), pct(float(r["resting"])),
                  pct(float(r["same_finger"]), 2), pct(float(r["max_finger"]))]
    lines.append(" & ".join(cells) + " \\\\")
    if label == "baseline":
        lines.append("\\addlinespace")
write("sensitivity.tex", "\n".join(lines) + "\n")
for style, tag in (("alternation", "SensAlt"), ("rolls", "SensRol")):
    rows = [by[style] for label, by in sens.items() if label != "baseline"]
    reg = [float(r["regret"]) for r in rows]
    macros += [(tag + "Variants", str(len(rows))),
               (tag + "RegretMax", pct(max(reg))), (tag + "RegretMedian", pct(float(np.median(reg)))),
               (tag + "RestMin", pct(min(float(r["resting"]) for r in rows))),
               (tag + "RestMax", pct(max(float(r["resting"]) for r in rows))),
               (tag + "SfbMin", pct(min(float(r["same_finger"]) for r in rows), 2)),
               (tag + "SfbMax", pct(max(float(r["same_finger"]) for r in rows), 2)),
               (tag + "MovedMin", str(min(int(r["moved"]) for r in rows))),
               (tag + "MovedMax", str(max(int(r["moved"]) for r in rows))),
               (tag + "MovedMedian", f"{np.median([int(r['moved']) for r in rows]):.0f}"),
               (tag + "BaseMoved", sens["baseline"][style]["moved"]),
               (tag + "BaseRegret", pct(float(sens["baseline"][style]["regret"])))]

macros.append(("SensAltLoadTwoMax", pct(float(sens["load x2"]["alternation"]["max_finger"]))))
macros.append(("SensAltUnchanged", str(sum(1 for label, by in sens.items()
                                           if label != "baseline" and by["alternation"]["moved"] == "0"))))
macros.append(("SensRolUnchanged", str(sum(1 for label, by in sens.items()
                                           if label != "baseline" and by["rolls"]["moved"] == "0"))))
# --- rank-frequency model of the letters ------------------------------------------------
lines = []
with open(ROOT / "results/letter-distribution.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        r = dict(zip(header, line.rstrip("\n").split("\t")))
        lines.append(f"{r['language']} & {r['source'].capitalize()} & {r['letters']} & {float(r['N']) / 1e6:.0f} & "
                     f"{float(r['K']):.3f} & {float(r['M']):.3f} & {float(r['C']):.4f} & {float(r['R2']):.3f} & "
                     f"{float(r['entropy_bits']):.3f} & {float(r['repeat_rate']):.4f} \\\\")
        if r["language"] == "Macedonian":
            tag = "Nhg" + {"web": "Web", "subtitles": "Subs", "Wikipedia": "Wiki"}[r["source"]]
            macros += [(tag + "C", f"{float(r['C']):.4f}"), (tag + "K", f"{float(r['K']):.2f}"),
                       (tag + "M", f"{float(r['M']):.2f}"), (tag + "H", f"{float(r['entropy_bits']):.2f}"),
                       (tag + "Rr", f"{float(r['repeat_rate']):.3f}"), (tag + "Rsq", f"{float(r['R2']):.3f}")]
        else:
            tag = "Nhg" + r["language"][:2]
            macros += [(tag + "C", f"{float(r['C']):.4f}"), (tag + "H", f"{float(r['entropy_bits']):.2f}"),
                       (tag + "K", f"{float(r['K']):.2f}")]
write("letterdist.tex", "\n".join(lines) + "\n")

# --- typing times (136M keystrokes dataset) ---------------------------------------------
ks_meta = json.loads((ROOT / "results/keystrokes-meta.json").read_text())
for g, tag in (("touch", "KsTouch"), ("other", "KsOther")):
    m = ks_meta["groups"][g]
    macros += [(tag + "People", num(m["participants"])), (tag + "Pairs", f"{m['pairs'] / 1e6:.1f}"),
               (tag + "Iki", f"{m['mean_iki_ms']:.0f}")]
CLASS_LABELS = [("alternation", "Hands alternate", "Alt"), ("roll_in", "Same hand, inward roll", "RollIn"),
                ("roll_out", "Same hand, outward roll", "RollOut"),
                ("same_hand_other", "Same hand, other", "SameHand"), ("scissor", "Same hand, scissor", "Scissor"),
                ("same_finger", "Same finger, different keys", "Sfb"), ("repeat", "Same key twice", "Repeat")]
cls = {}
with open(ROOT / "results/keystrokes-classes.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        r = dict(zip(header, line.rstrip("\n").split("\t")))
        cls[r["group"], r["class"]] = float(r["mean_rel"])
lines = []
for key, label, tag in CLASS_LABELS:
    lines.append(f"{label} & {cls['touch', key]:.3f} & {cls['other', key]:.3f} \\\\")
    macros += [(f"KsTouch{tag}", f"{cls['touch', key]:.2f}"), (f"KsOther{tag}", f"{cls['other', key]:.2f}")]
write("keystroke-classes.tex", "\n".join(lines) + "\n")
macros.append(("KsTouchSfbExtra", pct(cls["touch", "same_finger"] / cls["touch", "alternation"] - 1, 0)))
macros.append(("KsOtherSfbExtra", pct(cls["other", "same_finger"] / cls["other", "alternation"] - 1, 0)))


def read_fit(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            term, b, se = (line.rstrip("\n").split("\t") + ["", ""])[:3]
            out[term] = (float(b), float(se) if se else None)
    return out


fits = {"touch": read_fit(ROOT / "results/keystrokes-regression.tsv"),
        "other": read_fit(ROOT / "results/keystrokes-other-regression.tsv")}
TERM_LABELS = [("log10_frequency", "Pair frequency in English ($\\log_{10}$)", "Freq"),
               ("effort_second", "Effort of the second key", "Effort"),
               ("sfb_w", "Same finger (distance-weighted)", "Sfb"), ("scissor", "Scissor", "Scissor"),
               ("alt", "Hands alternate", "Alt"), ("roll_in", "Inward roll", "RollIn"),
               ("roll_out", "Outward roll", "RollOut"), ("repeat", "Same key twice", "Repeat")]
lines = []
for key, label, tag in TERM_LABELS:
    cells = []
    for g in ("touch", "other"):
        b, se = fits[g][key]
        cells.append(f"${b:+.3f} \\pm {se:.3f}$".replace("-", "{-}"))
        macros.append((f"KsB{'T' if g == 'touch' else 'O'}{tag}", f"${b:+.3f}$".replace("-", "{-}").replace("+", "")))
    lines.append(f"{label} & " + " & ".join(cells) + " \\\\")
lines.append("\\addlinespace")
lines.append(f"$R^2$ & {fits['touch']['r2'][0]:.2f} & {fits['other']['r2'][0]:.2f} \\\\")
lines.append(f"Letter pairs & {fits['touch']['n_pairs'][0]:.0f} & {fits['other']['n_pairs'][0]:.0f} \\\\")
write("keystroke-regression.tex", "\n".join(lines) + "\n")
macros += [("KsRsq", f"{fits['touch']['r2'][0]:.2f}"), ("KsFitPairs", f"{fits['touch']['n_pairs'][0]:.0f}")]
KS_TAGS = {"Standard": "Std", "BDS-based": "Bds", "BDS-adjusted": "Bdx", "Alternation": "Alt", "Rolls": "Rol",
           "Best under time model": "Best"}
with open(ROOT / "results/keystrokes-layouts.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        name, t_pred, change, regret = line.rstrip("\n").split("\t")
        macros += [(f"Ks{KS_TAGS[name]}Change", pct(-float(change))), (f"Ks{KS_TAGS[name]}Regret", pct(float(regret), 0))]
with open(ROOT / "results/keystrokes-english.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        name, t_pred, change = line.rstrip("\n").split("\t")
        macros.append((f"Ks{name.capitalize()}Change", pct(-float(change))))

# --- touch-screen model (phone_model.py) -------------------------------------------------
phone = []
with open(ROOT / "results/phone.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        phone.append(dict(zip(header, line.rstrip("\n").split("\t"))))
by_name = {r["layout"]: r for r in phone}
limited = sorted((r for r in phone if "moved" in r["layout"]), key=lambda r: int(r["moved"]))
picks = [("Android (AOSP)", "Aosp", by_name["AOSP"]), ("Balanced, limited", "Few", limited[0]),
         ("", "Some", limited[1]), ("", "Many", next(r for r in limited if int(r["moved"]) >= 12)),
         ("Balanced, free", "Bal", by_name["Balanced"]), ("Least travel", "Fast", by_name["Fastest"]),
         ("Least ambiguity", "Clear", by_name["Clearest"])]
# The text of the paper names the exchange behind the first limited layout; fail if it changes.
assert limited[0]["rows"] == "н њ е р т ѕ у г о п ш / а с д ф и х ј к л ч ќ / з џ ц в б љ м ѓ ж", limited[0]["rows"]
lines = []
for label, tag, r in picks:
    change = f"{100 * float(r['fitts_change']):+.1f}".replace("-", "$-$").replace("+0.0", "0.0")
    lines.append(f"{label or 'Balanced, limited'} & {r['moved']} & {float(r['travel']):.2f} & "
                 f"{float(r['fitts']):.2f} & {change} & {pct(float(r['ambiguous_tokens']))} & "
                 f"{pct(float(r['ambiguous_tokens_loose']))} \\\\")
    macros += [(f"Ph{tag}Moved", r["moved"]), (f"Ph{tag}Travel", f"{float(r['travel']):.2f}"),
               (f"Ph{tag}Fitts", pct(-float(r["fitts_change"]))), (f"Ph{tag}Amb", pct(float(r["ambiguous_tokens"]))),
               (f"Ph{tag}Bits", f"{float(r['fitts']):.2f}"),
               (f"Ph{tag}Square", pct(-float(r["fitts_change_square_keys"])))]
write("phone.tex", "\n".join(lines) + "\n")
for line in (ROOT / "results/phone-meta.tsv").read_text(encoding="utf-8").splitlines():
    k, v = line.split("\t")
    macros.append(("PhVocab", num(int(v))) if k == "vocabulary" else ("PhCoverage", pct(float(v))))

# --- two-thumb model (phone_thumbs.py) ---------------------------------------------------
thumbs = []
with open(ROOT / "results/phone-thumbs.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        thumbs.append(dict(zip(header, line.rstrip("\n").split("\t"))))
by_name = {r["layout"]: r for r in thumbs}
limited = sorted((r for r in thumbs if "moved" in r["layout"]), key=lambda r: int(r["moved"]))
# The papers name the exchanges behind the first limited layout (и with г, н with ж); fail if it changes.
assert limited[0]["rows"] == "љ њ е р т ѕ у г о п ш / а с д ф и х ј к л ч ќ / з џ ц в б ж м ѓ н", limited[0]["rows"]
picks = [("Android (AOSP)", "Aosp", by_name["AOSP"]), ("Balanced, limited", "Few", limited[0]),
         ("Balanced, limited", "Some", next(r for r in limited if int(r["moved"]) >= 8)),
         ("Balanced, limited", "Many", next(r for r in limited if int(r["moved"]) >= 12)),
         ("Balanced, free", "Bal", by_name["Balanced"]), ("Fastest for two thumbs", "Fast", by_name["Fastest (two thumbs)"]),
         ("Fastest for one finger", "One", by_name["Fastest (one finger)"]), ("Least ambiguity", "Clear", by_name["Clearest"])]
wpm0 = float(by_name["AOSP"]["wpm"])
lines = []
for label, tag, r in picks:
    gain = float(r["wpm"]) / wpm0 - 1
    change = "0.0" if tag == "Aosp" else f"{100 * gain:+.1f}".replace("-", "$-$")
    lines.append(f"{label} & {r['moved']} & {float(r['wpm']):.1f} & {change} & "
                 f"{pct(float(r['thumb_alternation']))} & {pct(float(r['ambiguous_tokens']))} \\\\")
    macros += [(f"Pt{tag}Moved", r["moved"]), (f"Pt{tag}Wpm", f"{float(r['wpm']):.1f}"),
               (f"Pt{tag}Gain", pct(abs(gain))), (f"Pt{tag}Alt", pct(float(r["thumb_alternation"]), 0)),
               (f"Pt{tag}Amb", pct(float(r["ambiguous_tokens"])))]
lines.append("\\midrule")
for r in phone_ports:
    gain, tag = wpm0 and float(r["wpm"]) / wpm0 - 1, "Pp" + PORT_TAGS[r["layout"]]
    lines.append(f"{r['layout']}, carried over & {r['moved']} & {float(r['wpm']):.1f} & {100 * gain:+.1f} & "
                 f"{pct(float(r['thumb_alternation']))} & {pct(float(r['ambiguous_tokens']))} \\\\")
    macros += [(tag + "Wpm", f"{float(r['wpm']):.1f}"), (tag + "Gain", pct(gain)),
               (tag + "Alt", pct(float(r["thumb_alternation"]))), (tag + "Amb", pct(float(r["ambiguous_tokens"])))]
port_amb = [float(r["ambiguous_tokens"]) for r in phone_ports]
port_gain = {r["layout"]: float(r["wpm"]) / wpm0 - 1 for r in phone_ports}
assert min(port_amb) > float(by_name["AOSP"]["ambiguous_tokens"]) and min(port_gain.values()) > 0   # as the papers say
macros += [("PpAmbLow", pct(min(port_amb), 0)), ("PpAmbHigh", pct(max(port_amb), 0)),
           ("PpGainLow", pct(min(v for k, v in port_gain.items() if k != "Rolls"), 0)),
           ("PpGainHigh", pct(max(port_gain.values()), 0))]
write("phone-thumbs.tex", "\n".join(lines) + "\n")

# --- rival rank-frequency models (letter_models.py pooled) --------------------------------
MODEL_LABELS = [("nhg", "Negative hypergeometric", 2), ("zipf_mandelbrot", "Zipf--Mandelbrot", 2), ("good", "Good", 2),
                ("geometric", "Geometric", 1), ("zeta", "Zeta (Zipf)", 1), ("whitworth", "Whitworth", 0)]
model_c = {}
with open(ROOT / "results/letter-models.tsv", encoding="utf-8") as f:
    header = next(f).rstrip("\n").split("\t")
    for line in f:
        r = dict(zip(header, line.rstrip("\n").split("\t")))
        model_c[(r["language"], r["source"], r["model"])] = float(r["C"])
model_cols = [("Macedonian", "web"), ("Macedonian", "subtitles"), ("Macedonian", "Wikipedia"),
              ("Bulgarian", "subtitles"), ("English", "subtitles")]
lines = []
for key, label, k in MODEL_LABELS:
    cells = []
    for col in model_cols:
        c = model_c[col + (key,)]
        best = c == min(model_c[col + (m,)] for m, _, _ in MODEL_LABELS)
        cells.append(f"\\textbf{{{c:.4f}}}" if best else f"{c:.4f}")
    lines.append(f"{label} & {k} & " + " & ".join(cells) + " \\\\")
write("letter-models.tex", "\n".join(lines) + "\n")
macros += [("ModGeoWebC", f"{model_c[('Macedonian', 'web', 'geometric')]:.3f}"),
           ("ModGeoWikiC", f"{model_c[('Macedonian', 'Wikipedia', 'geometric')]:.3f}"),
           ("ModWhitBgC", f"{model_c[('Bulgarian', 'subtitles', 'whitworth')]:.4f}")]

# --- single texts (letter_models.py texts) -------------------------------------------------
# K and M of Grzybek, Kelih & Stadlober (2009, Table 1), means over single texts.
PUBLISHED = {"sl": ("2.96", "0.835"), "ru": ("3.14", "0.810"), "uk": ("2.96", "0.820")}
SINGLE = (("mk", "Mk", "Macedonian", 31), ("sr", "Sr", "Serbian", 30), ("bg", "Bg", "Bulgarian", 30),
          ("ru", "Ru", "Russian", 32), ("uk", "Uk", "Ukrainian", 33), ("sl", "Sl", "Slovene", 25))
lines = []
for code, tag, language, size in SINGLE:
    a = np.loadtxt(ROOT / f"results/letter-texts-{code}.tsv", skiprows=1)
    K, M, C = a[:, 2], a[:, 3], a[:, 4:]
    good, best = 100 * (C[:, 0] < 0.02).mean(), 100 * (C.argmin(axis=1) == 0).mean()
    pub = PUBLISHED.get(code, ("--", "--"))
    lines.append(f"{language} & {size} & {num(len(a))} & {K.mean():.2f} & {K.std(ddof=1):.2f} & {pub[0]} & "
                 f"{M.mean():.3f} & {M.std(ddof=1):.3f} & {pub[1]} & {C[:, 0].mean():.4f} & {good:.0f} & {best:.0f} \\\\")
    macros += [(f"Single{tag}Texts", num(len(a))), (f"Single{tag}K", f"{K.mean():.2f}"),
               (f"Single{tag}Ksd", f"{K.std(ddof=1):.2f}"), (f"Single{tag}M", f"{M.mean():.2f}"),
               (f"Single{tag}C", f"{C[:, 0].mean():.4f}"), (f"Single{tag}Good", f"{good:.0f}"),
               (f"Single{tag}Best", f"{best:.0f}"),
               (f"Single{tag}Klow", f"{np.percentile(K, 5):.2f}"), (f"Single{tag}Khigh", f"{np.percentile(K, 95):.2f}")]
    if code == "mk":
        from scipy.stats import spearmanr
        macros += [("SingleMkRho", f"{spearmanr(K, a[:, 0])[0]:.2f}".replace("-", "$-$")),
                   ("SingleMkMedianN", num(int(np.median(a[:, 0]))))]
# long web texts (web_texts.py), as a second kind of text for Macedonian, Bulgarian and Serbian
for code, tag, language, size in SINGLE[:3]:
    a = np.loadtxt(ROOT / f"results/letter-texts-{code}-web.tsv", skiprows=1)
    K, M, C = a[:, 2], a[:, 3], a[:, 4:]
    good, best = 100 * (C[:, 0] < 0.02).mean(), 100 * (C.argmin(axis=1) == 0).mean()
    at = next(i for i, line in enumerate(lines) if line.startswith(language + " &"))
    lines.insert(at + 1, f"{language}, web & {size} & {num(len(a))} & {K.mean():.2f} & {K.std(ddof=1):.2f} & -- & "
                         f"{M.mean():.3f} & {M.std(ddof=1):.3f} & -- & {C[:, 0].mean():.4f} & {good:.0f} & {best:.0f} \\\\")
    macros += [(f"Single{tag}WebTexts", num(len(a))), (f"Single{tag}WebK", f"{K.mean():.2f}"),
               (f"Single{tag}WebM", f"{M.mean():.2f}"), (f"Single{tag}WebGood", f"{good:.0f}"),
               (f"Single{tag}WebBest", f"{best:.0f}")]
write("letter-texts.tex", "\n".join(lines) + "\n")

# --- K against the share of the rarest letters (plot_k_tail.py) -------------------------------
with open(ROOT / "results/k-tail.tsv", encoding="utf-8") as f:
    kt = [line.rstrip("\n").split("\t") for line in f][1:]
within = [abs(float(r[5])) for r in kt if r[0] != "all"]
r_all = [r for r in kt if r[0] == "all"][0]
macros += [("KtTexts", num(int(r_all[1]))), ("KtIntercept", f"{float(r_all[6]):.2f}"),
           ("KtSlope", f"{abs(float(r_all[7])):.2f}"), ("KtRsq", f"{float(r_all[8]):.2f}"),
           ("KtRsqBoth", f"{float(r_all[9]):.2f}"), ("KtRsqLetters", f"{float(r_all[10]):.2f}"),
           ("KtWithinLow", f"{min(within):.2f}"), ("KtWithinHigh", f"{max(within):.2f}")]

with open(ROOT / "results/k-tail-definitions.tsv", encoding="utf-8") as f:
    kd = {r[0]: r for r in (line.rstrip("\n").split("\t") for line in f)}
macros += [("KtRsqThree", f"{float(kd['three rarest'][3]):.2f}"), ("KtThreeMissing", num(int(kd["three rarest"][2]))),
           ("KtRsqSixth", f"{float(kd['rarest sixth of the alphabet'][3]):.2f}"),
           ("KtRsqBeyond", f"{float(kd['beyond rank 20'][3]):.2f}")]

# --- how certain the difference in K between the languages is ----------------------------------
ks = {code: np.loadtxt(ROOT / f"results/letter-texts-{code}.tsv", skiprows=1)[:, 2] for code in ("mk", "sr", "bg", "ru", "uk", "sl")}
half = {code: 1.96 * k.std(ddof=1) / np.sqrt(len(k)) for code, k in ks.items()}
cohen = {}
for code, k in ks.items():
    if code != "mk":
        m = ks["mk"]
        pooled = np.sqrt(((len(m) - 1) * m.var(ddof=1) + (len(k) - 1) * k.var(ddof=1)) / (len(m) + len(k) - 2))
        cohen[code] = (m.mean() - k.mean()) / pooled
macros += [("KCiMaxHalf", f"{max(half.values()):.3f}"), ("KdBg", f"{cohen['bg']:.1f}"),
           ("KdOtherLow", f"{min(v for c, v in cohen.items() if c != 'bg'):.1f}"),
           ("KdOtherHigh", f"{max(v for c, v in cohen.items() if c != 'bg'):.1f}"),
           ("KAboveBg", pct((ks["mk"] > np.percentile(ks["bg"], 95)).mean(), 0))]

# --- Bulgarian letters and their Macedonian counterparts (cognates_bg_mk.py) -------------------
COGNATE_ROWS = [("ъ", "о"), ("ъ", "а"), ("ъ", "у"), ("ъ", "nothing"), ("ъ", "е"), ("я", "е"), ("я", "ја"), ("я", "а"),
                ("я", "о"), ("щ", "ќ"), ("щ", "шт")]
COGNATE_TAG = {"ъ": "Er", "я": "Ya", "щ": "Shta", "о": "O", "а": "A", "у": "U", "nothing": "None", "е": "E",
               "ја": "Ja", "ќ": "Kj", "шт": "Sht"}
cog = {}
with open(ROOT / "results/cognates-bg-mk.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.rstrip("\n").split("\t")
        cog[(r[0], r[1])] = r
lines = []
for i, (c, label) in enumerate(COGNATE_ROWS):
    r = cog[(c, label)]
    first = i == 0 or COGNATE_ROWS[i - 1][0] != c
    target = "--" if label == "nothing" else f"\\mk{{{label}}}"
    examples = ", ".join(f"\\mk{{{pair.replace('/', ' / ')}}}" for pair in r[5].split(", "))
    if i and first:
        lines.append("\\addlinespace")
    lines.append(f"{'\\mk{' + c + '}' if first else ''} & {target} & {pct(float(r[4]), 0)} & {examples} \\\\")
    macros.append((f"Cog{COGNATE_TAG[c]}{COGNATE_TAG[label]}", pct(float(r[4]), 0)))
write("letter-cognates.tex", "\n".join(lines) + "\n")
with open(ROOT / "data/reference-bg-subtitles/words.tsv", encoding="utf-8") as f:
    next(f)
    bg_tokens = sum(int(line.split("\t")[1]) for line in f)
from cognates_bg_mk import OVERRIDES, RATIO
macros += [("CogBgTokens", f"{bg_tokens / 1e6:.1f}"), ("CogOverrides", str(len(OVERRIDES))), ("CogRatio", f"{RATIO:.0f}")]
from cognates_bg_mk import find_pairs
cog_pairs, _ = find_pairs()
cog_booked = sum(p[0] for p in cog_pairs if p[3] is not None)
macros.append(("CogHandShare", pct(sum(p[0] for p in cog_pairs if p[3] is not None and p[4]) / cog_booked, 0)))
# the sample of matched pairs that the author checked (cognates_bg_mk.py sample / precision)
with open(ROOT / "results/cognates-bg-mk-sample.tsv", encoding="utf-8") as f:
    checked = [line.rstrip("\n").split("\t") for line in f][1:]
draws = sum(int(r[0]) for r in checked)
right = sum(int(r[0]) * float(r[5]) for r in checked) / draws
spread = 1.96 * np.sqrt(right * (1 - right) / draws)
macros += [("CogSampleDraws", str(draws)), ("CogSamplePairs", str(len(checked))),
           ("CogSampleWrong", str(sum(r[5] == "0" for r in checked))),
           ("CogSamplePrecision", pct(right, 0)), ("CogSampleLow", pct(right - spread, 0)),
           ("CogSampleHigh", pct(min(1, right + spread), 0))]
for c in "ъящ":
    matched = 1 - float(cog[(c, "unmatched")][3]) - float(cog[(c, "other form")][3])
    macros.append((f"Cog{COGNATE_TAG[c]}Matched", pct(matched, 0)))

# --- the same texts cut to their most frequent letters (letter_models.py truncated) ----------
trunc = {}
with open(ROOT / "results/letter-texts-truncated.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.split("\t")
        trunc[(r[0], int(r[2]))] = (float(r[4]), float(r[5]))             # share beyond the cut, mean K
lines = []
for code, tag, language, size in SINGLE:
    k25, k20 = trunc[(code, 25)], trunc[(code, 20)]
    tail = "--" if size == 25 else pct(k25[0], 2)
    lines.append(f"{language} & {size} & {tail} & {pct(k20[0], 2)} & {trunc[(code, size)][1]:.2f} & "
                 f"{k25[1]:.2f} & {k20[1]:.2f} \\\\")
    macros += [(f"Trunc{tag}KTwentyFive", f"{k25[1]:.2f}"), (f"Trunc{tag}KTwenty", f"{k20[1]:.2f}"),
               (f"Trunc{tag}TailTwentyFive", pct(k25[0], 2)), (f"Trunc{tag}TailTwenty", pct(k20[0], 2))]
write("letter-truncated.tex", "\n".join(lines) + "\n")
others = [c for c, *_ in SINGLE if c != "mk"]
full = {c: trunc[(c, s)][1] for c, _, _, s in SINGLE}
macros += [("TruncOtherFullLow", f"{min(full[c] for c in others):.2f}"),
           ("TruncOtherFullHigh", f"{max(full[c] for c in others):.2f}"),
           ("TruncOtherTwentyLow", f"{min(trunc[(c, 20)][1] for c in others):.2f}"),
           ("TruncOtherTwentyHigh", f"{max(trunc[(c, 20)][1] for c in others):.2f}"),
           ("TruncGapFull", f"{full['mk'] - max(full[c] for c in others):.2f}"),
           ("TruncGapTwenty", f"{trunc[('mk', 20)][1] - max(trunc[(c, 20)][1] for c in others):.2f}"),
           ("TruncOtherTailLow", pct(min(trunc[(c, 25)][0] for c in others if c != "sl"), 1)),
           ("TruncOtherTailHigh", pct(max(trunc[(c, 25)][0] for c in others if c != "sl"), 1))]

# --- Macedonian and Bulgarian on their shared letters (letter_models.py shared) ---------------
with open(ROOT / "results/letter-texts-shared-mk-bg.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.rstrip("\n").split("\t")
        tag = {"mk": "Mk", "bg": "Bg"}[r[0]]
        macros += [(f"Shared{tag}K", f"{float(r[8]):.2f}"), (f"Shared{tag}Own", pct(float(r[4]))),
                   (f"Shared{tag}OwnRest", pct(float(r[6]))), (f"Shared{tag}OwnCount", str(len(r[3])))]
        if tag == "Mk":
            macros += [("SharedLetters", r[1]), ("SharedR", f"{float(r[2]):.2f}")]

# the same for Macedonian and Serbian, with the shares of two letters that both alphabets have
with open(ROOT / "results/letter-texts-shared-mk-sr.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.rstrip("\n").split("\t")
        tag = {"mk": "Mk", "sr": "Sr"}[r[0]]
        macros += [(f"SharedSerb{tag}K", f"{float(r[8]):.2f}")]
        if tag == "Mk":
            macros += [("SharedSerbLetters", r[1])]
        with open(ROOT / f"data/wikipedia-articles/{r[0]}.tsv", encoding="utf-8") as g:
            head = g.readline().split()
        a = np.loadtxt(ROOT / f"data/wikipedia-articles/{r[0]}.tsv", skiprows=1)
        for letter, name in (("љ", "Lj"), ("х", "H")):
            macros.append((f"SharedSerb{tag}{name}", pct((a[:, head.index(letter)] / a[:, 0]).mean(), 2)))

# --- Macedonian respelled by Bulgarian conventions (letter_models.py respelled) ----------------
RESPELLED = {"Macedonian": ("Macedonian", "RespMk"),
             "Macedonian, merged": ("Macedonian, four letters respelled", "RespMerged"),
             "Macedonian, bulgarian": ("Macedonian, Bulgarian spelling", "RespBg"),
             "Macedonian, bulgarian_r": ("Macedonian, Bulgarian spelling with \\mk{ър}", "RespBgR"),
             "Bulgarian, same letters": ("Bulgarian without \\mk{ъ}", "RespBgSame"),
             "Bulgarian": ("Bulgarian", "RespBgFull")}
rows = {}
with open(ROOT / "results/letter-texts-respelled.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        r = line.rstrip("\n").split("\t")
        label, tag = RESPELLED[r[0]]
        K, M, C, good, best, rare = (float(v) for v in (r[4], r[6], r[7], r[8], r[9], r[10]))
        rows[r[0]] = f"{label} & {r[1]} & {K:.2f} & {M:.3f} & {C:.4f} & {pct(good, 0)} & {pct(best, 0)} & {pct(rare, 2)} \\\\"
        macros += [(tag + "K", f"{K:.2f}"), (tag + "M", f"{M:.2f}"), (tag + "Good", pct(good, 0)),
                   (tag + "Best", pct(best, 0)), (tag + "Letters", r[1]), (tag + "Rare", pct(rare, 1)),
                   (tag + "RareTwo", pct(rare, 2))]
        rows[r[0] + "|K"] = K
write("letter-respelled.tex", "\n".join(rows[k] for k in RESPELLED) + "\n")
gap = rows["Macedonian|K"] - rows["Bulgarian|K"]
macros += [("RespClosedLow", f"{100 * (rows['Macedonian|K'] - rows['Macedonian, bulgarian_r|K']) / gap:.0f}"),
           ("RespClosedHigh", f"{100 * (rows['Macedonian|K'] - rows['Macedonian, bulgarian|K']) / gap:.0f}")]
# shares of the Bulgarian-only letters in the respelled Macedonian and in the Bulgarian articles
from letter_models import RESPELLING, _articles, respell
header, art = _articles(str(ROOT / "data/wikipedia-articles/mk-pairs.tsv"))
total = {}
for row in art:
    for c, v in respell(header, row, RESPELLING["bulgarian_r"]).items():
        total[c] = total.get(c, 0.0) + v
bg_header, bg_art = _articles(str(ROOT / "data/wikipedia-articles/bg.tsv"))
bg_total = dict(zip(bg_header, bg_art.sum(axis=0)))
for c, tag in (("я", "Ya"), ("ъ", "Er"), ("щ", "Shta"), ("ь", "Soft")):
    macros += [(f"RespShareMk{tag}", pct(total[c] / sum(total.values()), 2 if c == "ь" else 1)),
               (f"RespShareBg{tag}", pct(bg_total[c] / sum(bg_total.values()), 2 if c == "ь" else 1))]

# --- sampling intervals of the layout measures (layout_ci.py) ---------------------------------
half_pct, half_effort, ci = 0.0, 0.0, {}
with open(ROOT / "results/layout-ci.tsv", encoding="utf-8") as f:
    next(f)
    for line in f:
        source, units, layout, measure, value, low, high = line.rstrip("\n").split("\t")
        half = (float(high) - float(low)) / 2
        ci[(source, layout, measure)] = (float(value), float(low), float(high))
        if measure == "effort":
            half_effort = max(half_effort, half)
        else:
            half_pct = max(half_pct, 100 * half)
        if source != "blend" and layout == "Standard" and measure == "resting":
            macros.append((f"CiUnits{source.capitalize()}", num(int(units))))
d = ci[("blend", "Alternation - BDS-adjusted", "resting")]
macros += [("CiMaxHalf", f"{half_pct:.2f}"), ("CiMaxHalfEffort", f"{half_effort:.3f}"),
           ("CiAltBdxResting", f"{100 * d[0]:.2f}"), ("CiAltBdxRestingLow", f"{100 * d[1]:.2f}"),
           ("CiAltBdxRestingHigh", f"{100 * d[2]:.2f}")]

# --- vowel-consonant structure of letter pairs (vowel_consonant.py) --------------------------
lines = []
with open(ROOT / "results/vowel-consonant.tsv", encoding="utf-8") as f:
    for line in f:
        r = line.rstrip("\n").split("\t")
        if r[0] == "language":
            name, source = r[1], r[2]
            v, vv, vc, cv, cc, mixed, indep, ratio = map(float, r[3:])
            lines.append(f"{name} & {source.capitalize() if source != 'blend' else 'Blend'} & {pct(v)} & {pct(vv)} & "
                         f"{pct(vc)} & {pct(cv)} & {pct(cc)} & {pct(mixed)} & {pct(indep)} \\\\")
            tag = {("Macedonian", "blend"): "VcMk", ("Macedonian", "Wikipedia"): "VcMkWiki",
                   ("Bulgarian", "subtitles"): "VcBg", ("English", "subtitles"): "VcEn"}[(name, source)]
            macros += [(tag + "Mixed", pct(mixed)), (tag + "Indep", pct(indep)), (tag + "Vowels", pct(v)),
                       (tag + "VV", pct(vv)), (tag + "CC", pct(cc))]
        elif r[0] == "layout":
            tag = dict((n, t) for n, t, _ in LAYOUTS)[r[1]]
            macros += [(f"Vc{tag}AltMixed", pct(float(r[5]))), (f"Vc{tag}Captured", pct(float(r[6]), 0))]
write("vowel-consonant.tex", "\n".join(lines) + "\n")

write("numbers.tex", "\n".join(f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in macros) + "\n")
print(f"wrote {len(list(OUT.iterdir()))} files to {OUT}")
