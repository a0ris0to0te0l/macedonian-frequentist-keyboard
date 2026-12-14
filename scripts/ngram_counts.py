#!/usr/bin/env python3
"""Count letters and within-word letter pairs and triples for any alphabet.

Usage: python3 ngram_counts.py ALPHABET OUT_DIR [REJECT] < text

ALPHABET is the lower-case alphabet as one string. A line is used only if at
least 80% of its letters belong to ALPHABET and it contains none of the
characters in REJECT. Writes letters.tsv, bigrams.tsv and trigrams.tsv in the
format of corpus_stats.py. Used for the reference scores of Bulgarian and
English layouts; it has no dependency on the rest of the project.
"""
import collections
import json
import os
import sys


def main(alphabet, out_dir, reject=""):
    alpha, reject = set(alphabet), set(reject)
    counts = [collections.Counter() for _ in range(3)]
    lines = skipped = 0
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="ignore").lower()
        letters = [ch for ch in line if ch.isalpha()]
        if not letters:
            continue
        inside = sum(1 for ch in letters if ch in alpha)
        if inside < 0.8 * len(letters) or any(ch in reject for ch in line):
            skipped += 1
            continue
        lines += 1
        run = ""
        for ch in line + " ":
            if ch in alpha:
                run += ch
                continue
            for n in (1, 2, 3):
                counts[n - 1].update(run[i:i + n] for i in range(len(run) - n + 1))
            run = ""
    os.makedirs(out_dir, exist_ok=True)
    for name, counter in zip(("letters", "bigrams", "trigrams"), counts):
        total = sum(counter.values())
        with open(os.path.join(out_dir, name + ".tsv"), "w", encoding="utf-8") as f:
            f.write("item\tcount\tshare\n")
            for item, count in counter.most_common():
                f.write(f"{item}\t{count}\t{count / total:.8f}\n")
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"lines": lines, "skipped": skipped, "letters": sum(counts[0].values()),
                   "alphabet": alphabet}, f, ensure_ascii=False, indent=1)
    print(f"{out_dir}: {lines} lines used, {skipped} skipped, {sum(counts[0].values())} letters")


if __name__ == "__main__":
    main(*sys.argv[1:4])
