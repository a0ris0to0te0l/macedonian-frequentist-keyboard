#!/usr/bin/env python3
"""Write Linux, Windows and macOS installers of the four candidate layouts.

Usage (from the project root, on a system with xkbcomp and the X11 headers):
  python3 scripts/make_installers.py

The XKB definitions in xkb/symbols/mkopt are the reference. Each variant is
resolved with xkbcomp, so the files written here carry exactly the characters
that the Linux layouts produce, on four levels (plain, Shift, AltGr,
Shift+AltGr). AltGr is the right Alt key on Windows and Option on macOS.

  installers/linux/NAME.sh           run with sudo: adds the layout to the system layout "mk"
  installers/windows/NAME.klc        source for Microsoft Keyboard Layout Creator 1.4
  installers/macos/NAME.keylayout    copy to ~/Library/Keyboard Layouts/

The Linux scripts carry the XKB definition itself, under the variant name that is
the file name without "mk" (mkbds.sh installs layout mk, variant bds). The Windows
and macOS files were generated on Linux and have not been tried on those systems.
"""
import os
import re
import subprocess
import tempfile
from xml.sax.saxutils import quoteattr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYSYMDEF = "/usr/include/X11/keysymdef.h"

# variant in xkb/symbols/mkopt, file name (at most 8 characters for Windows), description, macOS id.
# On Linux the layout is installed as a variant of "mk", named as the file without "mk".
VARIANTS = [
    ("alternation", "mkalt", "Macedonian (frequency-based, alternation)", -19541),
    ("rolls", "mkrolls", "Macedonian (frequency-based, rolls)", -19542),
    ("bds", "mkbds", "Macedonian (BDS-based)", -19543),
    ("bdsplus", "mkbdsadj", "Macedonian (BDS-adjusted)", -19544),
]

# XKB key name -> (Windows scan code, Windows virtual key, macOS key code, US character with Command)
KEYS = {}
for _i, (_vk, _mac) in enumerate(zip("1234567890", (18, 19, 20, 21, 23, 22, 26, 28, 25, 29))):
    KEYS["AE%02d" % (_i + 1)] = ("%02x" % (2 + _i), _vk, _mac, _vk.lower())
KEYS["AE11"] = ("0c", "OEM_MINUS", 27, "-")
KEYS["AE12"] = ("0d", "OEM_PLUS", 24, "=")
for _i, (_vk, _mac) in enumerate(zip("QWERTYUIOP", (12, 13, 14, 15, 17, 16, 32, 34, 31, 35))):
    KEYS["AD%02d" % (_i + 1)] = ("%02x" % (0x10 + _i), _vk, _mac, _vk.lower())
KEYS["AD11"] = ("1a", "OEM_4", 33, "[")
KEYS["AD12"] = ("1b", "OEM_6", 30, "]")
for _i, (_vk, _mac) in enumerate(zip("ASDFGHJKL", (0, 1, 2, 3, 5, 4, 38, 40, 37))):
    KEYS["AC%02d" % (_i + 1)] = ("%02x" % (0x1e + _i), _vk, _mac, _vk.lower())
KEYS["AC10"] = ("27", "OEM_1", 41, ";")
KEYS["AC11"] = ("28", "OEM_7", 39, "'")
KEYS["TLDE"] = ("29", "OEM_3", 50, "`")
KEYS["BKSL"] = ("2b", "OEM_5", 42, "\\")
for _i, (_vk, _mac) in enumerate(zip("ZXCVBNM", (6, 7, 8, 9, 11, 45, 46))):
    KEYS["AB%02d" % (_i + 1)] = ("%02x" % (0x2c + _i), _vk, _mac, _vk.lower())
KEYS["AB08"] = ("33", "OEM_COMMA", 43, ",")
KEYS["AB09"] = ("34", "OEM_PERIOD", 47, ".")
KEYS["AB10"] = ("35", "OEM_2", 44, "/")
KEYS["SPCE"] = ("39", "SPACE", 49, " ")
KEYS["LSGT"] = ("56", "OEM_102", 10, "`")       # the extra key of ISO keyboards
ORDER = sorted(KEYS, key=lambda k: int(KEYS[k][0], 16))

DEAD_GRAVE = "dead_grave"
GRAVE_PAIRS = {"е": "ѐ", "и": "ѝ", "Е": "Ѐ", "И": "Ѝ", " ": "`"}

# macOS keys that do not depend on the layout: key code -> character code
MAC_FIXED = {36: 0x0D, 48: 0x09, 51: 0x08, 53: 0x1B, 52: 0x03, 76: 0x03, 71: 0x1B, 114: 0x05, 115: 0x01,
             116: 0x0B, 117: 0x7F, 119: 0x04, 121: 0x0C, 123: 0x1C, 124: 0x1D, 125: 0x1F, 126: 0x1E}
MAC_KEYPAD = {67: "*", 69: "+", 75: "/", 78: "-", 81: "=", 82: "0", 83: "1", 84: "2", 85: "3", 86: "4",
              87: "5", 88: "6", 89: "7", 91: "8", 92: "9"}


def keysym_table():
    """Map keysym names to characters, from the X11 header."""
    table = {}
    pattern = re.compile(r"#define XK_(\w+)\s+0x([0-9a-fA-F]+)\s*/\*[ (]*U\+([0-9A-Fa-f]{4,6})")
    plain = re.compile(r"#define XK_(\w+)\s+0x([0-9a-fA-F]+)")
    with open(KEYSYMDEF, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = pattern.match(line)
            if m and m.group(1) not in table:
                table[m.group(1)] = chr(int(m.group(3), 16))
                continue
            m = plain.match(line)          # aliases without a code point in the comment
            if m and m.group(1) not in table:
                value = int(m.group(2), 16)
                if 0x20 <= value <= 0xFF:
                    table[m.group(1)] = chr(value)
                elif 0x1000100 <= value <= 0x110FFFF:
                    table[m.group(1)] = chr(value - 0x1000000)
    table.update({"combining_grave": "̀", "combining_acute": "́"})
    return table


def to_char(name, table):
    if name in ("NoSymbol", "VoidSymbol"):
        return None
    if name == DEAD_GRAVE:
        return DEAD_GRAVE
    if re.fullmatch(r"U[0-9A-Fa-f]{4,6}", name):
        return chr(int(name[1:], 16))
    if re.fullmatch(r"0x100[0-9A-Fa-f]{4}", name):
        return chr(int(name, 16) - 0x1000000)
    if name in table:
        return table[name]
    raise KeyError(f"keysym {name} has no character")


def resolve(variant, table):
    """Return {key name: [four characters or None]} of a variant, as compiled by xkbcomp."""
    keymap = ('xkb_keymap {\n  xkb_keycodes { include "evdev+aliases(qwerty)" };\n'
              '  xkb_types { include "complete" };\n  xkb_compat { include "complete" };\n'
              f'  xkb_symbols { "{" } include "pc+mkopt({variant})+inet(evdev)" { "}" };\n'
              '  xkb_geometry { include "pc(pc105)" };\n};\n')
    with tempfile.TemporaryDirectory() as tmp:
        src, out = os.path.join(tmp, "in.xkb"), os.path.join(tmp, "out.xkb")
        with open(src, "w", encoding="utf-8") as f:
            f.write(keymap)
        subprocess.run(["xkbcomp", "-I" + os.path.join(ROOT, "xkb"), "-w", "0", "-xkb", src, out], check=True)
        with open(out, encoding="utf-8") as f:
            text = f.read()
    layout = {}
    for m in re.finditer(r"key\s+<(\w+)>\s*\{(.*?)\};", text, re.S):
        if m.group(1) not in KEYS:
            continue
        symbols = re.search(r"\[([^\]]*)\]", m.group(2).replace("symbols[Group1]", ""))
        names = [s.strip() for s in symbols.group(1).split(",")]
        levels = [to_char(n, table) for n in names][:4]
        layout[m.group(1)] = levels + [None] * (4 - len(levels))
    missing = [k for k in KEYS if k not in layout]
    if missing:
        raise SystemExit(f"{variant}: keys missing from the compiled keymap: {missing}")
    return layout


def is_case_pair(lower, upper):
    return (lower not in (None, DEAD_GRAVE) and upper not in (None, DEAD_GRAVE)
            and lower != upper and lower.upper() == upper)


# ---------------------------------------------------------------- Linux

REPOSITORY = "https://github.com/a0ris0to0te0l/macedonian-frequentist-keyboard"
LINUX_ROWS = (["AD%02d" % i for i in range(1, 13)] + ["BKSL"], ["AC%02d" % i for i in range(1, 12)],
              ["AB%02d" % i for i in range(1, 11)])
LINUX_NOTES = {
    "bg": ["Digits and punctuation are those of Bulgarian BDS, with № on Shift+0. The key of ъ gives `",
           "(Shift: ; and AltGr+Shift: §), because the semicolon key holds a letter. ѐ and ѝ are on",
           "AltGr+е and AltGr+и."],
    "mk": ["Digits and punctuation are those of the standard Macedonian layout, with № on Shift+7",
           "and & on AltGr+7."],
}

LINUX_SH = r"""#!/bin/sh
# @DESCRIPTION@: keyboard layout for Linux.
# It is added to the system Macedonian layout as a variant: layout "mk", variant "@VARIANT@".
#
#   sudo sh @FILE@            install, or update after a change
#   sudo sh @FILE@ --remove   take it out again
#
# After installing, choose "@DESCRIPTION@" in the keyboard settings of the desktop
# (log out and in if it is not in the list yet). For the running X11 session only:
#   setxkbmap -layout us,mk -variant ,@VARIANT@
#
# The letter rows, without Shift:
@ROWS@
@NOTES@
#
# The script edits files of the package xkb-data (xkeyboard-config): symbols/mk and the
# layout lists in rules/. Every line it adds is marked, so --remove gives the original files
# back. An update of that package also puts the originals back: then run this script again.
#
# IBus keeps a list of keyboard layouts of its own (package ibus-data, component/simple.xml).
# Where IBus is installed, the layout is added to that list as well, in the same way. Then
# run "ibus restart" and add the layout in the IBus preferences (Input Method, Add, Macedonian).
#
# Generated by scripts/make_installers.py from xkb/symbols/mkopt (variant @SOURCE@) of
# @REPOSITORY@
set -eu

NAME="@DESCRIPTION@"
BEGIN="// BEGIN mk-@VARIANT@:"
END="// END mk-@VARIANT@"
XML_MARK="<!-- mk-@VARIANT@ -->"
XML_LINE="        <variant><configItem><name>@VARIANT@</name><description>$NAME</description></configItem></variant> $XML_MARK"
LST_LINE="$(printf '  %-15s mk: %s' "@VARIANT@" "$NAME")"
IBUS_XML="${IBUS_XML:-/usr/share/ibus/component/simple.xml}"
IBUS_LINE="        <engine><name>xkb:mk:@VARIANT@:mkd</name><language>mk</language><license>CC BY 4.0</license><author>Macedonian frequency-based keyboard layouts</author><layout>mk</layout><layout_variant>@VARIANT@</layout_variant><longname>$NAME</longname><description>$NAME</description><icon>ibus-keyboard</icon><rank>1</rank></engine> $XML_MARK"

die() { echo "@FILE@: $*" >&2; exit 1; }

# XKB_DIR can be set to work on a copy of the directory.
XKB="${XKB_DIR:-}"
if [ -z "$XKB" ]; then
  for d in /usr/share/X11/xkb /usr/share/xkeyboard-config-2; do
    if [ -f "$d/symbols/mk" ]; then XKB="$d"; break; fi
  done
fi
[ -n "$XKB" ] && [ -f "$XKB/symbols/mk" ] || die "cannot find the XKB directory with symbols/mk"
[ -w "$XKB/symbols/mk" ] || die "cannot write to $XKB: run with sudo"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Replace the contents of a file, keeping its owner and permissions.
put() { cat "$TMP/new" > "$1"; }

remove_all() {
  awk -v b="$BEGIN" -v e="$END" 'index($0, b) == 1 { skip = 1 } !skip { print } $0 == e { skip = 0 }' \
    "$XKB/symbols/mk" > "$TMP/new"
  put "$XKB/symbols/mk"
  for f in "$XKB"/rules/evdev.xml "$XKB"/rules/base.xml; do
    [ -f "$f" ] || continue
    grep -vF -e "$XML_MARK" "$f" > "$TMP/new" || true
    put "$f"
  done
  for f in "$XKB"/rules/evdev.lst "$XKB"/rules/base.lst; do
    [ -f "$f" ] || continue
    grep -vxF -e "$LST_LINE" "$f" > "$TMP/new" || true
    put "$f"
  done
  if [ -f "$IBUS_XML" ] && grep -qF -e "$XML_MARK" "$IBUS_XML"; then
    grep -vF -e "$XML_MARK" "$IBUS_XML" > "$TMP/new" || true
    put "$IBUS_XML"
    ibus_cache
  fi
}

# Some systems keep a cache of the IBus list for all users; refresh it if it is there.
ibus_cache() {
  if [ -f /var/cache/ibus/bus/registry ] && [ "$IBUS_XML" = /usr/share/ibus/component/simple.xml ]; then
    ibus write-cache --system >/dev/null 2>&1 || true
  fi
}

add_symbols() {
  cat >> "$XKB/symbols/mk" <<'EOF'
// BEGIN mk-@VARIANT@: added by @FILE@
@BLOCK@// END mk-@VARIANT@
EOF
}

# List the variant under the layout "mk", so that the keyboard settings offer it.
add_to_lists() {
  for f in "$XKB"/rules/evdev.xml "$XKB"/rules/base.xml; do
    [ -f "$f" ] || continue
    grep -qF -e "$XML_MARK" "$f" && continue      # base.xml can be a link to evdev.xml
    awk -v line="$XML_LINE" '
      /<name>mk<\/name>/ { inmk = 1 }
      /<\/layout>/       { inmk = 0 }
      { print }
      inmk && /<variantList>/ { print line; inmk = 0 }' "$f" > "$TMP/new"
    grep -qF -e "$XML_MARK" "$TMP/new" || { echo "warning: no variant list of mk in $f, not listed there" >&2; continue; }
    put "$f"
  done
  for f in "$XKB"/rules/evdev.lst "$XKB"/rules/base.lst; do
    [ -f "$f" ] || continue
    grep -qxF -e "$LST_LINE" "$f" && continue
    awk -v line="$LST_LINE" '{ print } !done && /^  nodeadkeys +mk: / { print line; done = 1 }' "$f" > "$TMP/new"
    put "$f"
  done
}

# List the layout for IBus, at the end of its keyboard layouts. Returns 1 if IBus is not there.
add_to_ibus() {
  [ -f "$IBUS_XML" ] || return 1
  awk -v line="$IBUS_LINE" '!done && /<\/engines>/ { print line; done = 1 } { print }' "$IBUS_XML" > "$TMP/new"
  grep -qF -e "$XML_MARK" "$TMP/new" || { echo "warning: no list of engines in $IBUS_XML, not listed for IBus" >&2; return 1; }
  put "$IBUS_XML"
  ibus_cache
}

# Compile a keymap with the new variant; fails if the definition is not accepted.
check() {
  if command -v xkbcomp >/dev/null 2>&1; then
    cat > "$TMP/check.xkb" <<'EOF'
xkb_keymap {
    xkb_keycodes { include "evdev+aliases(qwerty)" };
    xkb_types    { include "complete" };
    xkb_compat   { include "complete" };
    xkb_symbols  { include "pc+us+mk(@VARIANT@):2+inet(evdev)" };
    xkb_geometry { include "pc(pc105)" };
};
EOF
    xkbcomp -w 0 -I"$XKB" "$TMP/check.xkb" "$TMP/check.xkm"
  elif command -v xkbcli >/dev/null 2>&1; then
    xkbcli compile-keymap --include "$XKB" --layout us,mk --variant ,@VARIANT@ > /dev/null
  else
    echo "note: neither xkbcomp nor xkbcli is installed, the definition was not test-compiled" >&2
  fi
}

case "${1:-}" in
  "")
    grep -q 'xkb_symbols "@BASEVARIANT@"' "$XKB/symbols/@BASEFILE@" 2>/dev/null \
      || die "$XKB/symbols/@BASEFILE@ has no variant @BASEVARIANT@, which this layout is built on"
    remove_all
    add_symbols
    add_to_lists
    if ! check; then
      remove_all
      die "the layout did not compile; the files were put back as they were"
    fi
    echo "Installed: layout mk, variant @VARIANT@ ($NAME) in $XKB."
    echo "Choose it in the keyboard settings, or: setxkbmap -layout us,mk -variant ,@VARIANT@"
    if add_to_ibus; then
      echo "IBus: run 'ibus restart', then add it in the IBus preferences (Input Method, Add, Macedonian)."
    fi
    ;;
  --remove)
    remove_all
    echo "Removed the variant @VARIANT@ of mk from $XKB."
    ;;
  *)
    sed -n '2,10p' "$0"; exit 1 ;;
esac
"""


def xkb_block(source, variant, description):
    """The definition of a variant in xkb/symbols/mkopt, renamed for the system file symbols/mk."""
    with open(os.path.join(ROOT, "xkb", "symbols", "mkopt"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(r'^partial alphanumeric_keys\nxkb_symbols "%s" \{\n.*?^\};\n' % re.escape(source), text, re.S | re.M)
    if not m:
        raise SystemExit(f"variant {source} not found in xkb/symbols/mkopt")
    block = m.group(0).replace(f'xkb_symbols "{source}"', f'xkb_symbols "{variant}"')
    block, n = re.subn(r'name\[Group1\]= "[^"]*";', f'name[Group1]= "{description}";', block)
    base = re.search(r'^\s*include "(\w+)\((\w+)\)"', block, re.M)
    if n != 1 or not base or "EOF" in block:
        raise SystemExit(f"variant {source}: unexpected form of the definition")
    return block, base.group(1), base.group(2)


def write_linux(path, source, name, description, layout):
    variant = name[2:]
    block, base_file, base_variant = xkb_block(source, variant, description)
    rows = ["#  " + " " * i + " ".join(layout[k][0] for k in keys) for i, keys in enumerate(LINUX_ROWS)]
    values = {
        "DESCRIPTION": description, "VARIANT": variant, "FILE": os.path.basename(path), "SOURCE": source,
        "REPOSITORY": REPOSITORY, "ROWS": "\n".join(rows), "BLOCK": block,
        "NOTES": "\n".join("# " + line for line in LINUX_NOTES[base_file]),
        "BASEFILE": base_file, "BASEVARIANT": base_variant,
    }
    text = re.sub(r"@([A-Z]+)@", lambda m: values[m.group(1)], LINUX_SH)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(path, 0o755)


# ---------------------------------------------------------------- Windows

KEYNAMES = """KEYNAME

01\tEsc
0e\tBackspace
0f\tTab
1c\tEnter
1d\tCtrl
2a\tShift
36\t"Right Shift"
37\t"Num *"
38\tAlt
39\tSpace
3a\t"Caps Lock"
3b\tF1
3c\tF2
3d\tF3
3e\tF4
3f\tF5
40\tF6
41\tF7
42\tF8
43\tF9
44\tF10
45\tPause
46\t"Scroll Lock"
47\t"Num 7"
48\t"Num 8"
49\t"Num 9"
4a\t"Num -"
4b\t"Num 4"
4c\t"Num 5"
4d\t"Num 6"
4e\t"Num +"
4f\t"Num 1"
50\t"Num 2"
51\t"Num 3"
52\t"Num 0"
53\t"Num Del"
54\t"Sys Req"
57\tF11
58\tF12
7c\tF13
7d\tF14
7e\tF15
7f\tF16
80\tF17
81\tF18
82\tF19
83\tF20
84\tF21
85\tF22
86\tF23
87\tF24

KEYNAME_EXT

1c\t"Num Enter"
1d\t"Right Ctrl"
35\t"Num /"
37\t"Prnt Scrn"
38\t"Right Alt"
45\t"Num Lock"
46\tBreak
47\tHome
48\tUp
49\t"Page Up"
4b\tLeft
4d\tRight
4f\tEnd
50\tDown
51\t"Page Down"
52\tInsert
53\tDelete
54\t<00>
56\tHelp
5b\t"Left Windows"
5c\t"Right Windows"
5d\tApplication
"""


def klc_cell(char):
    if char is None:
        return "-1"
    if char == DEAD_GRAVE:
        return "0060@"
    return "%04x" % ord(char)


def write_klc(path, name, description, layout):
    has_dead = any(DEAD_GRAVE in levels for levels in layout.values())
    lines = [
        f'KBD\t{name}\t"{description}"', "",
        'COPYRIGHT\t"CC BY 4.0"', "",
        'COMPANY\t"Macedonian frequency-based keyboard layouts"', "",
        'LOCALENAME\t"mk-MK"', "",
        'LOCALEID\t"0000042f"', "",
        "VERSION\t1.0", "",
        "SHIFTSTATE", "",
        "0\t//Column 4",
        "1\t//Column 5 : Shft",
        "2\t//Column 6 :       Ctrl",
        "6\t//Column 7 :       Ctrl Alt",
        "7\t//Column 8 : Shft  Ctrl Alt", "",
        "LAYOUT\t\t;an extra '@' at the end is a dead key", "",
        "//SC\tVK_\t\tCap\t0\t1\t2\t6\t7",
        "//--\t----\t\t----\t----\t----\t----\t----\t----", "",
    ]
    for key in ORDER:
        scan, vk = KEYS[key][:2]
        l1, l2, l3, l4 = layout[key]
        if key == "SPCE":
            cap, ctrl = 0, "0020"
        else:
            cap, ctrl = (1 if is_case_pair(l1, l2) else 0) + (4 if is_case_pair(l3, l4) else 0), "-1"
        cells = [klc_cell(l1), klc_cell(l2), ctrl, klc_cell(l3), klc_cell(l4)]
        shown = " ".join("-" if c is None else ("dead `" if c == DEAD_GRAVE else c) for c in (l1, l2, l3, l4))
        lines.append(f"{scan}\t{vk}\t\t{cap}\t" + "\t".join(cells) + f"\t\t// {shown}")
    lines += ["53\tDECIMAL\t\t0\t002c\t002c\t-1\t-1\t-1\t\t// decimal comma on the numeric keypad", ""]
    if has_dead:
        lines += ["DEADKEY\t0060", ""]
        lines += [f"{ord(a):04x}\t{ord(b):04x}\t// {a} -> {b}" for a, b in GRAVE_PAIRS.items()]
        lines.append("")
    lines += KEYNAMES.split("\n")
    if has_dead:
        lines += ["KEYNAME_DEAD", "", '0060\t"GRAVE ACCENT"', ""]
    lines += ["DESCRIPTIONS", "", f"0409\t{description}", "",
              "LANGUAGENAMES", "", "0409\tMacedonian (North Macedonia)", "", "ENDKBD", ""]
    with open(path, "w", encoding="utf-16", newline="") as f:     # UTF-16 with byte-order mark, CRLF
        f.write("\r\n".join(lines))


# ---------------------------------------------------------------- macOS

def xml_char(char):
    """A character as an XML attribute value; control characters as references (XML 1.1)."""
    if ord(char) < 0x20 or ord(char) == 0x7F:
        return '"&#x%04X;"' % ord(char)
    return quoteattr(char)


def write_keylayout(path, description, layout_id, layout):
    has_dead = any(DEAD_GRAVE in levels for levels in layout.values())

    def cell(code, char):
        if char is None:
            return None
        if char == DEAD_GRAVE:
            return f'<key code="{code}" action="dead_grave"/>'
        if has_dead and char in GRAVE_PAIRS:
            return f'<key code="{code}" action={quoteattr("grave_" + "%04X" % ord(char))}/>'
        return f'<key code="{code}" output={xml_char(char)}/>'

    def keymap(index, pick):
        rows = [f'    <keyMap index="{index}">']
        for key in ORDER:
            entry = cell(KEYS[key][2], pick(key))
            if entry:
                rows.append("      " + entry)
        for code, char in sorted(MAC_KEYPAD.items()):
            rows.append(f'      <key code="{code}" output={xml_char(char)}/>')
        rows.append(f'      <key code="65" output=","/>')
        for code, value in sorted(MAC_FIXED.items()):
            rows.append(f'      <key code="{code}" output={xml_char(chr(value))}/>')
        rows.append("    </keyMap>")
        return rows

    def caps(key):
        l1, l2 = layout[key][:2]
        return l2 if is_case_pair(l1, l2) else l1

    def option(key):                       # Option without a symbol of its own types the plain character
        return layout[key][2] or layout[key][0]

    def shift_option(key):
        return layout[key][3] or layout[key][1]

    def caps_option(key):
        l3, l4 = layout[key][2:]
        return (l4 if is_case_pair(l3, l4) else l3) or caps(key)

    maps = [
        ("", lambda k: layout[k][0]),
        ("anyShift caps?", lambda k: layout[k][1]),
        ("caps", caps),
        ("anyOption", option),
        ("anyShift caps? anyOption", shift_option),
        ("caps anyOption", caps_option),
        ("command anyShift? caps? anyOption? anyControl?", lambda k: KEYS[k][3]),   # shortcuts as on a US keyboard
        ("anyControl anyShift? caps? anyOption?", lambda k: KEYS[k][3]),
    ]
    out = [
        '<?xml version="1.1" encoding="UTF-8"?>',
        '<!DOCTYPE keyboard SYSTEM "file://localhost/System/Library/DTDs/KeyboardLayout.dtd">',
        "<!-- Generated by scripts/make_installers.py from xkb/symbols/mkopt. Not tried on macOS. -->",
        f'<keyboard group="126" id="{layout_id}" name={quoteattr(description)} maxout="1">',
        "  <layouts>",
        '    <layout first="0" last="0" mapSet="keys" modifiers="modifiers"/>',
        "  </layouts>",
        '  <modifierMap id="modifiers" defaultIndex="0">',
    ]
    for index, (keys, _) in enumerate(maps):
        out += [f'    <keyMapSelect mapIndex="{index}">', f'      <modifier keys="{keys}"/>', "    </keyMapSelect>"]
    out += ["  </modifierMap>", '  <keyMapSet id="keys">']
    for index, (_, pick) in enumerate(maps):
        out += keymap(index, pick)
    out.append("  </keyMapSet>")
    if has_dead:
        out.append("  <actions>")
        out += ['    <action id="dead_grave">', '      <when state="none" next="grave"/>', "    </action>"]
        for base, accented in GRAVE_PAIRS.items():
            out += [f'    <action id={quoteattr("grave_" + "%04X" % ord(base))}>',
                    f'      <when state="none" output={xml_char(base)}/>',
                    f'      <when state="grave" output={xml_char(accented)}/>', "    </action>"]
        out += ["  </actions>", "  <terminators>", '    <when state="grave" output="`"/>', "  </terminators>"]
    out += ["</keyboard>", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main():
    table = keysym_table()
    for sub in ("linux", "windows", "macos"):
        os.makedirs(os.path.join(ROOT, "installers", sub), exist_ok=True)
    for variant, name, description, layout_id in VARIANTS:
        layout = resolve(variant, table)
        write_linux(os.path.join(ROOT, "installers", "linux", name + ".sh"), variant, name, description, layout)
        write_klc(os.path.join(ROOT, "installers", "windows", name + ".klc"), name, description, layout)
        write_keylayout(os.path.join(ROOT, "installers", "macos", name + ".keylayout"), description, layout_id, layout)
        rows = ["".join((c if c not in (None, DEAD_GRAVE) else "·") for c in (layout[k][0] for k in ORDER if k[:2] == p))
                for p in ("AD", "AC", "AB")]
        print(f"{name:9s} {description:44s} " + " / ".join(rows))


if __name__ == "__main__":
    main()
