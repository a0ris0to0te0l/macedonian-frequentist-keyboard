#!/usr/bin/env python3
"""Write phone layouts as custom layouts for the Android keyboard HeliBoard.

Usage: python3 scripts/make_heliboard.py        (from the project root)

Two groups of files are written to layouts/heliboard/, in HeliBoard's simple layout format (one
key per line, an empty line between rows):

  mk-phone-*.txt    the layouts of panels b-f of the paper's phone figure, read from
                    results/phone-thumbs.tsv (written by phone_thumbs.py); panel a is the Android
                    layout, which HeliBoard already has;
  mk-desktop-*.txt  the four desktop candidates carried over to the phone's rows of 11, 11 and 9
                    keys by the rules of phone_ports.py, which also scores them
                    (results/phone-ports.tsv).
"""
import csv
from pathlib import Path

import phone_ports

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "layouts/heliboard"
PORT_FILES = {"Alternation": "alternation", "Rolls": "rolls", "BDS-based": "bds", "BDS-adjusted": "bds-adjusted"}


def layouts():
    with open(ROOT / "results/phone-thumbs.tsv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    by_name = {r["layout"]: r for r in rows}
    # the same choice of limited layouts as in make_paper_tables.py
    limited = sorted((r for r in rows if "moved" in r["layout"]), key=lambda r: int(r["moved"]))
    some = next(r for r in limited if int(r["moved"]) >= 8)
    many = next(r for r in limited if int(r["moved"]) >= 12)
    split = lambda r: [row.split() for row in r["rows"].split(" / ")]
    return [(f"mk-phone-b-{limited[0]['moved']}-moved", split(limited[0])),
            (f"mk-phone-c-{some['moved']}-moved", split(some)),
            (f"mk-phone-d-{many['moved']}-moved", split(many)),
            ("mk-phone-e-balanced", split(by_name["Balanced"])),
            ("mk-phone-f-two-thumbs", split(by_name["Fastest (two thumbs)"]))] \
        + [(f"mk-desktop-{PORT_FILES[name]}", keys) for name, keys in phone_ports.ports()]


def main():
    todo = layouts()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("mk-*.txt"):
        old.unlink()
    for name, keys in todo:
        assert [len(row) for row in keys] == [11, 11, 9] and len({k for row in keys for k in row}) == 31, name
        (OUT / f"{name}.txt").write_text("\n\n".join("\n".join(row) for row in keys) + "\n", encoding="utf-8")
        print(f"layouts/heliboard/{name}.txt: " + " / ".join(" ".join(row) for row in keys))


if __name__ == "__main__":
    main()
