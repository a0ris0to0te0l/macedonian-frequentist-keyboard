#!/usr/bin/env python3
"""Letter counts of single web texts from a CLASSLA-web corpus (vertical format on stdin).

Usage: gzip -dc CLASSLA-web.LANG.1.0.vert.gz | python3 -I scripts/web_texts.py LANG MIN_LETTERS > data/web-texts/LANG.tsv

LANG is mk, bg or sr. One line is written per text with at least MIN_LETTERS letters: the number
of letters and the count of every letter of the alphabet, in the format of wiki_text.py --articles.
Only paragraphs that the corpus tags with the language are counted, as in corpus_stats.py.

The Serbian corpus holds every token in Latin script and records the script of the source in the
paragraph tag. Only paragraphs written in Cyrillic are counted, and their tokens are turned back
into Cyrillic. That step is exact except where a Cyrillic text had лј, нј or дж, which come back
as љ, њ and џ (as in инјекција or надживети); such words are rare.

No project imports, so the script can run in isolated mode on a downloaded corpus.
"""
import html
import re
import sys

ALPHABETS = {
    "mk": "абвгдѓежзѕијклљмнњопрстќуфхцчџш",
    "bg": "абвгдежзийклмнопрстуфхцчшщъьюя",
    "sr": "абвгдђежзијклљмнњопрстћуфхцчџш",
}
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
DIGRAPHS = {"lj": "љ", "nj": "њ", "dž": "џ"}
SINGLE = dict(zip("abcčćdđefghijklmnoprsštuvzž", "абцчћдђефгхијклмнопрсштувзж"))
LATIN_RE = re.compile("lj|nj|dž|.", re.S)


def to_cyrillic(text):
    return LATIN_RE.sub(lambda m: DIGRAPHS.get(m.group(), SINGLE.get(m.group(), m.group())), text)


def main():
    lang, minimum = sys.argv[1], int(sys.argv[2])
    alphabet = ALPHABETS[lang]
    index = {c: i for i, c in enumerate(alphabet)}
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")      # the stream may be cut off
    out = sys.stdout
    out.write("letters\t" + "\t".join(alphabet) + "\n")
    counts, wanted, texts, kept = [0] * len(alphabet), False, 0, 0

    def flush():
        nonlocal kept
        if sum(counts) >= minimum:
            kept += 1
            out.write(str(sum(counts)) + "\t" + "\t".join(map(str, counts)) + "\n")
        for i in range(len(counts)):
            counts[i] = 0

    for raw in sys.stdin:
        line = raw.rstrip("\n")
        if line.startswith("<") and "\t" not in line:
            if line.startswith("<text "):
                flush()
                texts += 1
            elif line.startswith("<p "):
                attrs = dict(ATTR_RE.findall(line))
                wanted = attrs.get("lang") == lang and (lang != "sr" or attrs.get("script") == "Cyrillic")
            elif line.startswith("</p>"):
                wanted = False
            continue
        if not wanted:
            continue
        token = html.unescape(line.split("\t", 1)[0]).lower()
        if lang == "sr":
            token = to_cyrillic(token)
        for ch in token:
            i = index.get(ch, -1)
            if i >= 0:
                counts[i] += 1
    flush()
    sys.stderr.write(f"{texts} texts, {kept} with at least {minimum} letters\n")


if __name__ == "__main__":
    main()
