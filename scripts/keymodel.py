"""Shared key geometry, corpus loading and metrics for 31-letter Macedonian layouts.

Positions 0-30 are the keys the standard layout uses for letters on an ANSI keyboard:
    top (13):   Q W E R T Y U I O P [ ] \\
    home (11):  A S D F G H J K L ; '
    bottom (7): Z X C V B N M
Positions 31-33 are the remaining bottom-row keys  , . /  which BDS-style layouts
use for letters. On ISO keyboards the 13th "top" key sits on the home row next
to ', but it is still the far right little-finger key, so it is treated the same way.
"""
from pathlib import Path

import numpy as np

MK = "абвгдѓежзѕијклљмнњопрстќуфхцчџш"
ROW_SIZES = (13, 11, 7)
ROW_NAMES = ("top", "home", "bottom")

_FINGERS = [
    ["LP", "LR", "LM", "LI", "LI", "RI", "RI", "RM", "RR", "RP", "RP", "RP", "RP"],
    ["LP", "LR", "LM", "LI", "LI", "RI", "RI", "RM", "RR", "RP", "RP"],
    ["LP", "LR", "LM", "LI", "LI", "RI", "RI"],
]
# Per-key effort: the Workman difficulty grid (workmanlayout.org, image
# keyboard_graded_grid.png, checked 2026-12-13), which covers three rows of ten keys.
# The four keys right of it ([ ] \\ on top, ' on home) are extrapolated by us.
_EFFORT = [
    [4.0, 2.0, 2.0, 3.0, 4.0, 4.0, 3.0, 2.0, 2.0, 4.0, 4.5, 5.5, 6.5],
    [1.5, 1.0, 1.0, 1.0, 3.0, 3.0, 1.0, 1.0, 1.0, 1.5, 3.0],
    [4.0, 4.0, 3.0, 2.0, 4.0, 4.0, 2.0],
]
_RESTING_COLS = {0, 1, 2, 3, 6, 7, 8, 9}
_FINGER_ORDER = {"P": 0, "R": 1, "M": 2, "I": 3}

ROW = []      # row index per position
FINGER = []   # e.g. "LI"
EFFORT = []
RESTING = []
STRETCH = []  # keys reached by moving a finger sideways off its column
for r, size in enumerate(ROW_SIZES):
    for c in range(size):
        ROW.append(r)
        FINGER.append(_FINGERS[r][c])
        EFFORT.append(_EFFORT[r][c])
        RESTING.append(r == 1 and c in _RESTING_COLS)
        STRETCH.append(c in (4, 5) or c >= 10)
N = len(ROW)                      # the 31 standard letter positions
for finger, effort in (("RM", 3.0), ("RR", 4.0), ("RP", 4.0)):   # , . /
    ROW.append(2)
    FINGER.append(finger)
    EFFORT.append(effort)
    RESTING.append(False)
    STRETCH.append(False)
NPOS = len(ROW)
EMPTY = "_"                       # marks a key that holds no letter in a layout file
ROW = np.array(ROW)
EFFORT = np.array(EFFORT)
RESTING = np.array(RESTING)
STRETCH = np.array(STRETCH)
LEFT = np.array([f[0] == "L" for f in FINGER])
PINKY = np.array([f[1] == "P" for f in FINGER])


def _pair_matrices():
    """Classify every ordered pair of positions (first key, second key)."""
    alt = np.zeros((NPOS, NPOS))
    sfb = np.zeros((NPOS, NPOS))        # same finger, different key
    sfb_w = np.zeros((NPOS, NPOS))      # the same, weighted by row distance
    scissor = np.zeros((NPOS, NPOS))    # neighbouring fingers jumping top<->bottom
    roll_in = np.zeros((NPOS, NPOS))    # comfortable same-hand roll towards the index
    roll_out = np.zeros((NPOS, NPOS))
    for i in range(NPOS):
        for j in range(NPOS):
            if i == j:
                continue
            fi, fj = FINGER[i], FINGER[j]
            dr = abs(int(ROW[i]) - int(ROW[j]))
            if fi[0] != fj[0]:
                alt[i, j] = 1
            elif fi == fj:
                sfb[i, j] = 1
                sfb_w[i, j] = 1 + 0.5 * dr
            else:
                gap = abs(_FINGER_ORDER[fi[1]] - _FINGER_ORDER[fj[1]])
                if dr == 2 and gap == 1:
                    scissor[i, j] = 1
                elif dr <= 1 and not STRETCH[i] and not STRETCH[j]:
                    if _FINGER_ORDER[fj[1]] > _FINGER_ORDER[fi[1]]:
                        roll_in[i, j] = 1
                    else:
                        roll_out[i, j] = 1
    return alt, sfb, sfb_w, scissor, roll_in, roll_out


ALT, SFB, SFB_W, SCISSOR, ROLL_IN, ROLL_OUT = _pair_matrices()


def _neighbour_matrices():
    """Ordered pairs of keys typed by neighbouring fingers of one hand, and those of them typed by
    a ring finger and a little finger."""
    order = np.array([_FINGER_ORDER[f[1]] for f in FINGER])
    near = (LEFT[:, None] == LEFT[None, :]) & (np.abs(order[:, None] - order[None, :]) == 1)
    return near.astype(float), (near & (np.minimum(order[:, None], order[None, :]) == 0)).astype(float)


NEIGHBOUR, RING_LITTLE = _neighbour_matrices()

FINGER_NAMES = ["LP", "LR", "LM", "LI", "RI", "RM", "RR", "RP"]
FINGER_ID = np.array([FINGER_NAMES.index(f) for f in FINGER])
FINGER_ONEHOT = np.eye(8)[FINGER_ID]                      # N x 8
# Relative capacity of little, ring, middle and index fingers (both hands).
FINGER_CAP = np.array([0.5, 0.8, 1.0, 1.0, 1.0, 1.0, 0.8, 0.5])


def _redirect_tensor():
    """1 where three keys are on one hand, three fingers, and the direction reverses."""
    order = np.array([_FINGER_ORDER[f[1]] for f in FINGER])
    hand = LEFT.astype(int)
    same_hand = (hand[:, None, None] == hand[None, :, None]) & (hand[None, :, None] == hand[None, None, :])
    a, b, c = order[:, None, None], order[None, :, None], order[None, None, :]
    turn = ((a < b) & (b > c)) | ((a > b) & (b < c))
    return (same_hand & turn & (a != c)).astype(float)


REDIRECT = _redirect_tensor()


def _load_one(stats_dir, alphabet=MK):
    idx = {c: i for i, c in enumerate(alphabet)}
    n = len(alphabet)
    letters, bigrams, trigrams = np.zeros(n), np.zeros((n, n)), np.zeros((n, n, n))
    for name in ("letters.tsv", "bigrams.tsv", "trigrams.tsv"):
        with open(Path(stats_dir) / name, encoding="utf-8") as f:
            next(f)
            for line in f:
                item, count, _ = line.rstrip("\n").rsplit("\t", 2)
                if any(ch not in idx for ch in item):
                    continue
                ids = tuple(idx[ch] for ch in item)
                if name == "letters.tsv" and len(ids) == 1:
                    letters[ids] = int(count)
                elif name == "bigrams.tsv" and len(ids) == 2:
                    bigrams[ids] = int(count)
                elif name == "trigrams.tsv" and len(ids) == 3:
                    trigrams[ids] = int(count)
    return letters / letters.sum(), bigrams / bigrams.sum(), trigrams / trigrams.sum()


def load_stats(spec):
    """Load statistics from "DIR" or a weighted blend "DIR1:0.5,DIR2:0.5".

    Returns letter shares (31), within-word bigram shares (31x31) and trigram
    shares (31x31x31), all indexed in MK order.
    """
    parts = []
    for item in spec.split(","):
        path, _, weight = item.partition(":")
        parts.append((path, float(weight) if weight else 1.0))
    total = sum(w for _, w in parts)
    out = None
    for path, w in parts:
        one = _load_one(path)
        out = [w / total * x for x in one] if out is None else [o + w / total * x for o, x in zip(out, one)]
    return tuple(out)


def read_layout(path):
    """Return perm, where perm[k] is the position of letter MK[k].

    A layout file has three rows: 13 and 11 keys, then 7 keys (Z..M) or 10 keys
    (Z../). Keys that hold no letter are written as "_".
    """
    rows = [l.split() for l in Path(path).read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]
    sizes = tuple(len(r) for r in rows)
    if sizes not in ((13, 11, 7), (13, 11, 10)):
        raise SystemExit(f"{path}: expected rows of 13, 11 and 7 or 10 keys, got {list(sizes)}")
    flat = [ch for row in rows for ch in row]
    letters = [ch for ch in flat if ch != EMPTY]
    if sorted(letters) != sorted(MK):
        raise SystemExit(f"{path}: must contain each of the 31 letters exactly once")
    return np.array([flat.index(c) for c in MK])


def layout_rows(perm):
    flat = [EMPTY] * NPOS
    for k, p in enumerate(perm):
        flat[p] = MK[k]
    rows = [flat[0:13], flat[13:24], flat[24:31] + flat[31:34]]
    if all(ch == EMPTY for ch in flat[31:34]):
        rows[2] = flat[24:31]
    return [" ".join(r) for r in rows]


def finger_loads(perm, letters):
    return FINGER_ONEHOT[perm].T @ letters


def metrics(perm, letters, bigrams, trigrams):
    pair = lambda m: float((bigrams * m[np.ix_(perm, perm)]).sum())
    key = lambda v: float((letters * v[perm]).sum())
    skip = trigrams.sum(axis=1)                       # first and third letter of a trigram
    return {
        "resting keys (8)": key(RESTING),
        "home row": key(ROW == 1),
        "top row": key(ROW == 0),
        "bottom row": key(ROW == 2),
        "sideways-stretch keys": key(STRETCH),
        "left hand": key(LEFT),
        "little fingers": key(PINKY),
        "hand alternation": pair(ALT),
        "same-hand rolls": pair(ROLL_IN) + pair(ROLL_OUT),
        "neighbouring fingers": pair(NEIGHBOUR),
        "ring and little finger": pair(RING_LITTLE),
        "same-finger pairs": pair(SFB),
        "same-finger skip pairs": float((skip * SFB[np.ix_(perm, perm)]).sum()),
        "scissors (top-bottom)": pair(SCISSOR),
        "redirects": float((trigrams * REDIRECT[np.ix_(perm, perm, perm)]).sum()),
        "mean key effort": key(EFFORT),
    }
