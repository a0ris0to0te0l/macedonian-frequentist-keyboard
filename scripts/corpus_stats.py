#!/usr/bin/env python3
"""Character, n-gram and word statistics from a corpus stream on stdin.

Usage:
  gzip -dc CLASSLA-web.mk.1.0.vert.gz | python3 corpus_stats.py vert OUT_DIR
  gzip -dc mk.txt.gz                  | python3 corpus_stats.py text OUT_DIR

vert: CLASSLA-web vertical format. Only paragraphs tagged lang="mk" are counted,
      and sentences are rebuilt from the token column using the <g/> glue markers.
text: one sentence per line (OPUS monolingual files). Lines that are not mostly
      Macedonian Cyrillic, or that contain letters of other Cyrillic alphabets,
      are skipped.

  ... | python3 corpus_stats.py units vert|text WEIGHTS.json OUT.tsv [BLOCK]

units: instead of pooled counts, write one line per unit of text with its number
      of letters, its number of within-word letter pairs, and one weighted sum for
      every measure in WEIGHTS.json (written by layout_ci.py). The lines are the
      input for confidence intervals obtained by resampling units. A unit is a
      text of the vert format, or in text format the lines between two form-feed
      lines (written by wiki_text.py --mark), or BLOCK consecutive lines if BLOCK
      is given.
"""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

MK_LETTERS = "абвгдѓежзѕијклљмнњопрстќуфхцчџш"
MK_SET = set(MK_LETTERS)
FOREIGN = set("ъщыэюяьћђєіїґў")
WORD_RE = re.compile(r"^[абвгдѓежзѕијклљмнњопрстќуфхцчџшѐѝ]+(?:[-'’][абвгдѓежзѕијклљмнњопрстќуфхцчџшѐѝ]+)*$")
TOKEN_RE = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')


def vert_sentences(stream, counts):
    """Yield (sentence text, [(word form, lemma)], genre)."""
    genre, in_mk, glue = "unknown", False, False
    parts, toks = [], []
    for raw in stream:
        line = raw.rstrip("\n")
        if line.startswith("<") and "\t" not in line:
            if line.startswith("<g/>"):
                glue = True
            elif line.startswith("<text "):
                counts["texts"] += 1
                genre = dict(ATTR_RE.findall(line)).get("genre", "unknown")
            elif line.startswith("<p "):
                in_mk = dict(ATTR_RE.findall(line)).get("lang") == "mk"
            elif line.startswith("</s>"):
                if parts:
                    yield "".join(parts), toks, genre
                parts, toks, glue = [], [], False
            elif line.startswith("</p>"):
                in_mk = False
            continue
        if not in_mk:
            continue
        cols = line.split("\t")
        if len(cols) < 2:
            continue
        tok = html.unescape(cols[0])
        if parts and not glue:
            parts.append(" ")
        parts.append(tok)
        glue = False
        toks.append((tok, html.unescape(cols[1]).rsplit("-", 1)[0]))
    if parts:
        yield "".join(parts), toks, genre


def text_sentences(stream, counts):
    for raw in stream:
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        alpha = sum(c.isalpha() for c in low)
        mk = sum(c in MK_SET for c in low)
        if alpha == 0 or mk / alpha < 0.8 or FOREIGN & set(low):
            counts["skipped_lines"] += 1
            continue
        yield line, [(t, None) for t in TOKEN_RE.findall(line)], "all"


def marked(stream, counts):
    """Pass lines through; a line starting with a form feed starts a new unit."""
    for raw in stream:
        if raw.startswith("\f"):
            counts["texts"] += 1
        else:
            yield raw


def units(fmt, weights_path, out_path, block=0):
    spec = json.loads(Path(weights_path).read_text(encoding="utf-8"))
    n = len(spec["letters"])
    index = {c: i for i, c in enumerate(spec["letters"])}
    measures = spec["measures"]            # {"name", "kind": "letter" | "pair", "weights": [...]}
    counts = Counter()
    stream = marked(sys.stdin, counts) if fmt == "text" else sys.stdin
    reader = {"vert": vert_sentences, "text": text_sentences}[fmt]
    letters, pairs = [0] * n, Counter()
    with open(out_path, "w", encoding="utf-8") as out:
        out.write("letters\tpairs\t" + "\t".join(m["name"] for m in measures) + "\n")

        def flush():
            total = sum(letters)
            if total:
                row = [str(total), str(sum(pairs.values()))]
                for m in measures:
                    w = m["weights"]
                    if m["kind"] == "letter":
                        v = sum(c * x for c, x in zip(letters, w))
                    else:
                        v = sum(c * w[k] for k, c in pairs.items())
                    row.append(f"{v:.6g}")
                out.write("\t".join(row) + "\n")
            for i in range(n):
                letters[i] = 0
            pairs.clear()

        current, kept = None, 0
        for text, _, _ in reader(stream, counts):
            unit = kept // block if block else counts["texts"]
            kept += 1
            if current is not None and unit != current:
                flush()
            current = unit
            prev = -1
            for ch in text.lower():
                i = index.get(ch, -1)
                if i >= 0:
                    letters[i] += 1
                    if prev >= 0:
                        pairs[prev * n + i] += 1
                prev = i
        flush()


def main(fmt, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    chars = Counter()          # every typed character, case preserved
    bigrams = Counter()        # lowercased, space included as "␣"
    trigrams = Counter()       # lowercased, letters only, inside words
    words = Counter()          # lowercased word forms
    lemmas = Counter()
    word_initial = Counter()
    genre_letters = {}
    counts = Counter()

    reader = {"vert": vert_sentences, "text": text_sentences}[fmt]
    for text, toks, genre in reader(sys.stdin, counts):
        counts["sentences"] += 1
        counts["tokens"] += len(toks)
        text += " "
        chars.update(text)
        low = text.lower().replace(" ", "␣")
        bigrams.update(a + b for a, b in zip(low, low[1:]))
        genre_letters.setdefault(genre, Counter()).update(c for c in low if c in MK_SET)
        for tok, lemma in toks:
            w = tok.lower()
            if WORD_RE.match(w):
                words[w] += 1
                word_initial[w[0]] += 1
                if lemma is not None:
                    lemmas[lemma.lower()] += 1
                trigrams.update(w[i:i + 3] for i in range(len(w) - 2))

    def dump(name, counter, min_count=1):
        total = sum(counter.values())
        with open(out / name, "w", encoding="utf-8") as f:
            f.write("item\tcount\tshare\n")
            for item, c in counter.most_common():
                if c < min_count:
                    break
                f.write(f"{item}\t{c}\t{c / total:.8f}\n")

    mk_letters = Counter({c: 0 for c in MK_LETTERS})
    for c, n in chars.items():
        if c.lower() in MK_SET:
            mk_letters[c.lower()] += n

    dump("letters.tsv", mk_letters)
    dump("chars_all.tsv", chars)
    dump("bigrams.tsv", bigrams, min_count=2)
    dump("trigrams.tsv", trigrams, min_count=2)
    dump("words.tsv", words, min_count=3)
    dump("word_initial.tsv", word_initial)
    if lemmas:
        dump("lemmas.tsv", lemmas, min_count=3)

    with open(out / "letters_by_genre.tsv", "w", encoding="utf-8") as f:
        genres = sorted(genre_letters, key=lambda g: -sum(genre_letters[g].values()))
        f.write("letter\t" + "\t".join(genres) + "\n")
        for c in MK_LETTERS:
            f.write(c + "\t" + "\t".join(
                f"{genre_letters[g][c] / max(1, sum(genre_letters[g].values())):.5f}"
                for g in genres) + "\n")

    meta = dict(counts)
    meta.update({
        "characters": sum(chars.values()),
        "mk_letters": sum(mk_letters.values()),
        "distinct_word_forms": len(words), "distinct_lemmas": len(lemmas),
        "uppercase_share_of_mk_letters":
            sum(n for c, n in chars.items() if c.lower() in MK_SET and c != c.lower())
            / max(1, sum(mk_letters.values())),
    })
    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1] == "units":
        units(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 0)
    else:
        main(sys.argv[1], sys.argv[2])
