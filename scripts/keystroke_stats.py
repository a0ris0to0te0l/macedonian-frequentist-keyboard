#!/usr/bin/env python3
"""Inter-key intervals of letter pairs in the 136M keystrokes dataset.

Usage: python3 -I keystroke_stats.py Keystrokes.zip PAIR_CLASSES.json OUT_PREFIX

The dataset (Dhakal, Feit, Kristensson & Oulasvirta, CHI 2018; free for research
and non-commercial use with attribution) is read directly from the zip archive.
Only participants who reported a QWERTY layout on a full-size or laptop keyboard are used. They are split into
"touch" (reported typing with 9-10 fingers) and "other".

For every pair of consecutive key presses inside one test sentence in which
both keys are lower-case letters a-z, the inter-key interval (press to press)
is kept if it is between 0 and MAX_IKI ms. Each interval is divided by the
participant's own mean interval, so that fast and slow typists count equally.

Writes OUT_PREFIX-bigrams.tsv (pooled mean per letter pair), OUT_PREFIX-classes.tsv
(mean over participants per pair class of the key model, and the paired
difference from the alternation class) and OUT_PREFIX-meta.json.

This script has no dependency on the rest of the project, so it can be run in
isolated mode on the downloaded archive.
"""
import io
import json
import math
import sys
import zipfile
from multiprocessing import Pool

MAX_IKI = 2000.0          # ms; longer gaps are pauses, not movements
MIN_PAIRS = 200           # per participant
MIN_CLASS = 5             # observations of a class needed for a participant's class mean
LETTERS = "abcdefghijklmnopqrstuvwxyz"
CLASSES = ["alternation", "roll_in", "roll_out", "same_hand_other", "scissor", "same_finger", "repeat"]
GROUPS = ["touch", "other"]


def load_groups(zf):
    name = next(n for n in zf.namelist() if "metadata" in n.lower())
    group = {}
    with zf.open(name) as f:
        text = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
        header = text.readline().rstrip("\r\n").split("\t")
        col = {h: i for i, h in enumerate(header)}
        for line in text:
            cells = line.rstrip("\r\n").split("\t")
            if len(cells) < len(header) or cells[col["LAYOUT"]].strip().lower() != "qwerty":
                continue
            if cells[col["KEYBOARD_TYPE"]].strip().lower() not in ("full", "laptop"):
                continue
            fingers = cells[col["FINGERS"]].strip()
            group[cells[col["PARTICIPANT_ID"]].strip()] = "touch" if fingers == "9-10" else "other"
    return group


def work(job):
    zip_path, names, groups, pair_class = job
    index = {a + b: i * 26 + j for i, a in enumerate(LETTERS) for j, b in enumerate(LETTERS)}
    cls = [CLASSES.index(pair_class[a + b]) for a in LETTERS for b in LETTERS]
    out = {g: {"n": [0] * 676, "rel": [0.0] * 676, "ms": [0.0] * 676, "people": [], "pairs": 0}
           for g in GROUPS}
    with zipfile.ZipFile(zip_path) as zf:
        for name in names:
            pid = name.rsplit("/", 1)[-1].split("_")[0]
            g = groups.get(pid)
            if g is None:
                continue
            obs = []
            with zf.open(name) as f:
                text = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
                header = text.readline().rstrip("\r\n").split("\t")
                try:
                    back = {h: i - len(header) for i, h in enumerate(header)}
                    i_press, i_letter = back["PRESS_TIME"], back["LETTER"]
                    i_section = header.index("TEST_SECTION_ID")
                except (KeyError, ValueError):
                    continue
                prev = None
                for line in text:
                    cells = line.rstrip("\r\n").split("\t")
                    if len(cells) < len(header):
                        prev = None
                        continue
                    try:
                        press = float(cells[i_press])
                    except ValueError:
                        prev = None
                        continue
                    cur = (cells[i_section], cells[i_letter], press)
                    if prev and prev[0] == cur[0]:
                        k = index.get(prev[1] + cur[1])
                        iki = press - prev[2]
                        if k is not None and 0 < iki <= MAX_IKI:
                            obs.append((k, iki))
                    prev = cur
            if len(obs) < MIN_PAIRS:
                continue
            mean = sum(v for _, v in obs) / len(obs)
            o = out[g]
            o["pairs"] += len(obs)
            c_n, c_sum = [0] * len(CLASSES), [0.0] * len(CLASSES)
            for k, v in obs:
                o["n"][k] += 1
                o["rel"][k] += v / mean
                o["ms"][k] += v
                c_n[cls[k]] += 1
                c_sum[cls[k]] += v / mean
            o["people"].append((mean, [c_sum[c] / c_n[c] if c_n[c] >= MIN_CLASS else None
                                       for c in range(len(CLASSES))]))
    return out


def mean_sd(values):
    n = len(values)
    m = sum(values) / n
    return m, math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1)), n


def main(zip_path, classes_path, prefix):
    with open(classes_path, encoding="utf-8") as f:
        pair_class = {k: v["class"] for k, v in json.load(f).items()}
    with zipfile.ZipFile(zip_path) as zf:
        groups = load_groups(zf)
        names = [n for n in zf.namelist() if n.endswith("_keystrokes.txt")]
    print(f"{len(names)} keystroke files, {len(groups)} QWERTY participants in the metadata", flush=True)
    chunks = [names[i::96] for i in range(96)]
    with Pool() as pool:
        parts = pool.map(work, [(zip_path, c, groups, pair_class) for c in chunks], chunksize=1)

    meta = {"max_iki_ms": MAX_IKI, "min_pairs_per_participant": MIN_PAIRS, "groups": {}}
    with open(prefix + "-bigrams.tsv", "w", encoding="utf-8") as fb, \
         open(prefix + "-classes.tsv", "w", encoding="utf-8") as fc:
        fb.write("group\tpair\tn\tmean_rel\tmean_ms\n")
        fc.write("group\tclass\tparticipants\tmean_rel\tsd_rel\tdiff_from_alternation\tsd_diff\tse_diff\n")
        for g in GROUPS:
            n = [sum(p[g]["n"][k] for p in parts) for k in range(676)]
            rel = [sum(p[g]["rel"][k] for p in parts) for k in range(676)]
            ms = [sum(p[g]["ms"][k] for p in parts) for k in range(676)]
            people = [x for p in parts for x in p[g]["people"]]
            meta["groups"][g] = {"participants": len(people), "pairs": sum(p[g]["pairs"] for p in parts),
                                 "mean_iki_ms": sum(m for m, _ in people) / len(people)}
            for i, a in enumerate(LETTERS):
                for j, b in enumerate(LETTERS):
                    k = i * 26 + j
                    if n[k]:
                        fb.write(f"{g}\t{a + b}\t{n[k]}\t{rel[k] / n[k]:.5f}\t{ms[k] / n[k]:.2f}\n")
            for c, label in enumerate(CLASSES):
                vals = [v[c] for _, v in people if v[c] is not None]
                m, sd, k = mean_sd(vals)
                diffs = [v[c] - v[0] for _, v in people if v[c] is not None and v[0] is not None]
                dm, dsd, dk = mean_sd(diffs)
                fc.write(f"{g}\t{label}\t{k}\t{m:.5f}\t{sd:.5f}\t{dm:.5f}\t{dsd:.5f}\t{dsd / math.sqrt(dk):.6f}\n")
                print(g, label, k, f"{m:.4f}", f"diff {dm:+.4f}", flush=True)
    with open(prefix + "-meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
