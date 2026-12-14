#!/usr/bin/env python3
"""Plain text from a Wikipedia pages-articles dump (XML on stdin, one paragraph per line on stdout).

Usage: bzip2 -dc mkwiki-latest-pages-articles.xml.bz2 | python3 -I wiki_text.py | python3 -I corpus_stats.py text OUT_DIR

       bzip2 -dc DUMP.xml.bz2 | python3 -I wiki_text.py --articles LANG MIN_LETTERS [PAIRS] > ARTICLES.tsv

With --mark as the only argument, a line holding a form feed is written before
every article, so that corpus_stats.py can tell the articles apart.

The second form writes one line per article instead of the text: the number of
letters and the count of every letter of the alphabet of LANG (mk, bg, ru, sl, sr, uk),
for articles with at least MIN_LETTERS letters. Paragraphs are kept under the
same rule as in corpus_stats.py: at least 80% of the letters belong to the
alphabet and no letter specific to another alphabet of the same script occurs.
For Russian, ё is counted as е (32 letters). PAIRS is an optional comma-separated
list of letter pairs (for example ја,ју,шт) whose counts are added as further columns.
An item of the form NAME=REGEX adds the number of matches of a regular expression instead.

Only articles (namespace 0) that are not redirects are used. Markup is removed
with a simple filter: comments, references, templates, tables, file and
category links, headings and list markers are dropped, and links are replaced
by their visible text. The filter is approximate; what it leaves behind is
mostly caught by the line filter of corpus_stats.py. No project imports, so the
script can run in isolated mode on a downloaded dump.
"""
import html
import re
import sys

COMMENT = re.compile(r"<!--.*?-->", re.S)
REF = re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
BLOCK = re.compile(r"<(math|gallery|code|syntaxhighlight|source|timeline|pre|score|imagemap)[^>]*>.*?</\1>", re.S | re.I)
TAG = re.compile(r"</?[a-zA-Z][^>]*>")
TEMPLATE = re.compile(r"\{\{[^{}]*\}\}", re.S)
TABLE = re.compile(r"\{\|[^{}]*?\|\}", re.S)
MEDIA = re.compile(r"\[\[(?:Податотека|Слика|Категорија|File|Image|Category|Media)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", re.I)
LINK = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]")
EXTERNAL = re.compile(r"\[(?:https?:)?//\S+\s*([^\]]*)\]")
URL = re.compile(r"https?://\S+")
QUOTES = re.compile(r"'{2,}")


def clean(text):
    text = html.unescape(text)
    text = COMMENT.sub("", text)
    text = REF.sub("", text)
    text = BLOCK.sub("", text)
    for _ in range(8):
        text, n = TEMPLATE.subn("", text)
        if not n:
            break
    for _ in range(4):
        text, n = TABLE.subn("", text)
        if not n:
            break
    text = MEDIA.sub("", text)
    text = LINK.sub(r"\1", text)
    text = EXTERNAL.sub(r"\1", text)
    text = URL.sub("", text)
    text = TAG.sub("", text)
    text = QUOTES.sub("", text)
    for line in text.split("\n"):
        line = line.strip()
        if not line or line[0] in "=|!{}<_" or "[[" in line or "{{" in line or "}}" in line:
            continue
        line = line.lstrip("*#:; ").strip()
        if len(line) >= 40:
            yield " ".join(line.split())


ALPHABETS = {
    "mk": ("абвгдѓежзѕијклљмнњопрстќуфхцчџш", "ъщыэюяьћђєіїґўйё"),
    "bg": ("абвгдежзийклмнопрстуфхцчшщъьюя", "ыэёѓѕјљњќџћђєіїґў"),
    "ru": ("абвгдежзийклмнопрстуфхцчшщъыьэюя", "ѓѕјљњќџћђєіїґў"),
    "sl": ("abcčdefghijklmnoprsštuvzž", ""),
    "sr": ("абвгдђежзијклљмнњопрстћуфхцчџш", "ъщыэюяьѓѕќєіїґўйё"),
    "uk": ("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя", "ъыэёѓѕјљњќџћђў"),
}


def articles(stream):
    """Yield the wikitext of every article (namespace 0, not a redirect)."""
    ns, redirect, buf, inside = None, False, [], False
    for line in stream:
        if inside:
            end = line.find("</text>")
            if end >= 0:
                buf.append(line[:end])
                inside = False
                if ns == "0" and not redirect:
                    yield "".join(buf)
                buf = []
            else:
                buf.append(line)
            continue
        s = line.strip()
        if s.startswith("<page>"):
            ns, redirect = None, False
        elif s.startswith("<ns>"):
            ns = s[4:s.find("</ns>")]
        elif s.startswith("<redirect"):
            redirect = True
        elif s.startswith("<text"):
            if s.endswith("/>"):
                continue
            start = line.find(">", line.find("<text")) + 1
            end = line.find("</text>")
            if end >= 0:
                if ns == "0" and not redirect:
                    yield line[start:end]
            else:
                buf, inside = [line[start:]], True


def main():
    out = sys.stdout
    if len(sys.argv) > 1 and sys.argv[1] == "--articles":
        alphabet, foreign = ALPHABETS[sys.argv[2]]
        minimum, index, foreign = int(sys.argv[3]), {c: i for i, c in enumerate(alphabet)}, set(foreign)
        fold = {"ё": "е"} if sys.argv[2] == "ru" else {}
        pairs = sys.argv[4].split(",") if len(sys.argv) > 4 else []
        patterns = [re.compile(p.split("=", 1)[1]) if "=" in p else None for p in pairs]
        out.write("letters\t" + "\t".join(list(alphabet) + [p.split("=", 1)[0] for p in pairs]) + "\n")
        for text in articles(sys.stdin):
            counts, pair_counts = [0] * len(alphabet), [0] * len(pairs)
            for para in clean(text):
                low = para.lower()
                for a, b in fold.items():
                    low = low.replace(a, b)
                alpha = sum(c.isalpha() for c in low)
                own = sum(c in index for c in low)
                if alpha == 0 or own / alpha < 0.8 or foreign & set(low):
                    continue
                for c in low:
                    if c in index:
                        counts[index[c]] += 1
                for i, pair in enumerate(pairs):
                    pair_counts[i] += len(patterns[i].findall(low)) if patterns[i] else low.count(pair)
            if sum(counts) >= minimum:
                out.write(str(sum(counts)) + "\t" + "\t".join(map(str, counts + pair_counts)) + "\n")
        return
    mark = len(sys.argv) > 1 and sys.argv[1] == "--mark"
    for text in articles(sys.stdin):
        if mark:
            out.write("\f\n")
        for para in clean(text):
            out.write(para + "\n")


if __name__ == "__main__":
    main()
