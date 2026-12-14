#!/usr/bin/env python3
"""Append an XKB symbols variant for a 31-letter Macedonian layout to a file.

Usage: python3 make_xkb.py LAYOUT.txt VARIANT_NAME "Description" OUT_FILE

Layouts that keep letters on the standard keys are built on mk(basic): the 31
letter keys are replaced, the numero sign goes on Shift+7 and the ampersand
moves to AltGr+7. Layouts that use the comma, period and slash keys for letters
(the BDS family) are built on bg(bds), so punctuation, digits and the numero
sign on Shift+0 stay exactly as in BDS; ѐ and ѝ are on AltGr+е and AltGr+и.
A key whose letter differs from the BDS letter is replaced as a whole, so that
it does not inherit the AltGr symbols which BDS attaches to the old letter.
A BDS letter key that holds no letter in the layout gives the grave accent, the
semicolon with Shift and the section sign with AltGr+Shift: this is the key of ъ
in the BDS-based layouts, whose semicolon key holds ѕ.
"""
import sys

import keymodel as km

KEYS = (["AD%02d" % i for i in range(1, 13)] + ["BKSL"]
        + ["AC%02d" % i for i in range(1, 12)]
        + ["AB%02d" % i for i in range(1, 8)]
        + ["AB08", "AB09", "AB10"])
KEYSYM = {
    "а": "Cyrillic_a", "б": "Cyrillic_be", "в": "Cyrillic_ve", "г": "Cyrillic_ghe",
    "д": "Cyrillic_de", "ѓ": "Macedonia_gje", "е": "Cyrillic_ie", "ж": "Cyrillic_zhe",
    "з": "Cyrillic_ze", "ѕ": "Macedonia_dse", "и": "Cyrillic_i", "ј": "Cyrillic_je",
    "к": "Cyrillic_ka", "л": "Cyrillic_el", "љ": "Cyrillic_lje", "м": "Cyrillic_em",
    "н": "Cyrillic_en", "њ": "Cyrillic_nje", "о": "Cyrillic_o", "п": "Cyrillic_pe",
    "р": "Cyrillic_er", "с": "Cyrillic_es", "т": "Cyrillic_te", "ќ": "Macedonia_kje",
    "у": "Cyrillic_u", "ф": "Cyrillic_ef", "х": "Cyrillic_ha", "ц": "Cyrillic_tse",
    "ч": "Cyrillic_che", "џ": "Cyrillic_dzhe", "ш": "Cyrillic_sha",
}
GRAVE = {"е": ("U0450", "U0400"), "и": ("U045D", "U040D")}   # ѐ Ѐ, ѝ Ѝ
# letters of bg(bds) on the keys AD02..AD11, AC01..AC11, AB01..AB10
BDS = dict(zip(["AD%02d" % i for i in range(2, 12)] + ["AC%02d" % i for i in range(1, 12)]
               + ["AB%02d" % i for i in range(1, 11)], "уеишщксдзц" "ьяаожгтнвмч" "юйъэфхпрлб"))


NO_LETTER = ("grave", "semicolon", "NoSymbol", "section")   # a BDS letter key without a letter


def upper(sym):
    prefix, name = sym.split("_", 1)
    return f"{prefix}_{name.upper()}"


def main(layout_path, variant, description, out_path):
    perm = km.read_layout(layout_path)
    letter_at = {int(p): km.MK[k] for k, p in enumerate(perm)}
    bds_family = any(p >= km.N for p in letter_at)
    lines = [
        "partial alphanumeric_keys",
        f'xkb_symbols "{variant}" {{',
        f'    include "{"bg(bds)" if bds_family else "mk(basic)"}"',
        f'    name[Group1]= "{description}";',
        "",
    ]
    for pos, key in enumerate(KEYS):
        if pos not in letter_at:
            if bds_family and key in BDS:
                lines.append(f"    replace key <{key}> {{ [ " + ", ".join(f"{s:>14}" for s in NO_LETTER) + " ] };")
            continue
        letter = letter_at[pos]
        sym = KEYSYM[letter]
        levels = [sym, upper(sym)]
        if bds_family and letter in GRAVE:
            levels += GRAVE[letter]
        prefix = "replace " if bds_family and BDS.get(key) != letter else ""
        lines.append(f"    {prefix}key <{key}> {{ [ " + ", ".join(f"{s:>14}" for s in levels) + " ] };")
    if not bds_family:
        lines += [
            "",
            "    // numero sign on Shift+7, ampersand on AltGr+7",
            "    key <AE07> { [ 7, numerosign, ampersand, ampersand ] };",
        ]
    lines += ['    include "level3(ralt_switch)"', "};", ""]
    text = "\n".join(lines)
    if out_path == "-":
        sys.stdout.write(text)
    else:
        with open(out_path, "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main(*sys.argv[1:5])
