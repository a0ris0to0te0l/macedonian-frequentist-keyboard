#!/usr/bin/env python3
"""Write the class of every ordered pair of QWERTY letter keys under the key model.

Usage: python3 keystroke_classes.py OUT.json   (run from the project root)

Classes: repeat (same key), same_finger, scissor, roll_in, roll_out,
same_hand_other, alternation. Also writes the model features of every pair,
used later for the regression (keystroke_fit.py).
"""
import json
import sys

import keymodel as km

ROWS = ["q w e r t y u i o p _ _ _", "a s d f g h j k l _ _", "z x c v b n m"]
flat = " ".join(ROWS).split()
POS = {ch: i for i, ch in enumerate(flat) if ch != "_"}


def pair_class(i, j):
    if i == j:
        return "repeat"
    if km.SFB[i, j]:
        return "same_finger"
    if km.ALT[i, j]:
        return "alternation"
    if km.SCISSOR[i, j]:
        return "scissor"
    if km.ROLL_IN[i, j]:
        return "roll_in"
    if km.ROLL_OUT[i, j]:
        return "roll_out"
    return "same_hand_other"


out = {}
for a, i in POS.items():
    for b, j in POS.items():
        out[a + b] = {"class": pair_class(i, j), "sfb_w": float(km.SFB_W[i, j]),
                      "scissor": float(km.SCISSOR[i, j]), "alt": float(km.ALT[i, j]),
                      "roll_in": float(km.ROLL_IN[i, j]), "roll_out": float(km.ROLL_OUT[i, j]),
                      "effort_first": float(km.EFFORT[i]), "effort_second": float(km.EFFORT[j])}
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(out, f, indent=0)
print(len(out), "pairs")
