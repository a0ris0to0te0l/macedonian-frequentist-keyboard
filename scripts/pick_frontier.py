#!/usr/bin/env python3
"""Pick one layout from a frontier file written by frontier.py.

Usage: python3 pick_frontier.py FRONTIER.tsv FRACTION OUT.txt

Chooses the layout with the fewest moved letters that closes at least FRACTION
(for example 0.8) of the cost gap between the anchor layout (0 letters moved)
and the best layout in the file.
"""
import sys


def read_frontier(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        header = next(f).rstrip("\n").split("\t")
        for line in f:
            rows.append(dict(zip(header, line.rstrip("\n").split("\t"))))
    for r in rows:
        r["moved"] = int(r["moved"])
        for k in ("cost", "resting", "same_finger", "alternation", "rolls", "effort"):
            r[k] = float(r[k])
    return rows


def pick(rows, fraction):
    start, best = rows[0]["cost"], min(r["cost"] for r in rows)
    for r in rows:
        if (start - r["cost"]) >= fraction * (start - best):
            return r, (start - r["cost"]) / (start - best)
    return rows[-1], 1.0


def main(path, fraction, out):
    row, closed = pick(read_frontier(path), float(fraction))
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# From {path}: {row['moved']} letters moved from the anchor layout,\n")
        f.write(f"# closing {closed:.0%} of the cost gap to the best layout found. cost={row['cost']:.4f}\n")
        f.write("\n".join(row[k] for k in ("top", "home", "bottom")) + "\n")
    print(f"moved {row['moved']}, gap closed {closed:.1%}")
    print("\n".join(row[k] for k in ("top", "home", "bottom")))


if __name__ == "__main__":
    main(*sys.argv[1:4])
