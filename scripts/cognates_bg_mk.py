#!/usr/bin/env python3
"""Which Macedonian spellings correspond to the Bulgarian letters ъ, я and щ.

Usage (from the project root):
  gzip -dc bg.txt.gz | python3 -I scripts/cognates_bg_mk.py count data/reference-bg-subtitles/words.tsv
  python3 scripts/cognates_bg_mk.py match results/cognates-bg-mk.tsv [--show 40]
  python3 scripts/cognates_bg_mk.py sample results/cognates-bg-mk-sample.tsv [--draws 150] [--seed 1]
  python3 scripts/cognates_bg_mk.py precision results/cognates-bg-mk-sample.tsv

"count" writes the word forms of Bulgarian subtitle lines with their frequencies (lines are
kept under the same rule as elsewhere: at least 80% of the letters Bulgarian and no letter of
another Cyrillic alphabet). It has no project imports and can run in isolated mode.

"match" looks for the Macedonian counterpart of every Bulgarian word form that contains ъ, я
or щ. The Bulgarian form is respelled with Macedonian letters (й as ј, ю as ју, лю as љу, кьо as
ќо and so on, the reverse of the respelling used in letter_models.py), and each ъ, я and щ is
tried with every correspondence listed in OPTIONS. Among the resulting strings that are Macedonian word forms of
comparable frequency in the same kind of text (subtitles; relative frequency within a factor
of RATIO), the most frequent one is taken as the counterpart, and the letters of the Bulgarian
form are booked to the correspondences used. The frequency condition removes most chance
matches with unrelated words (Bulgarian мъже "men" against Macedonian може "can"). Word forms without any counterpart
stay unmatched; this is the case wherever the two languages differ in more than these letters.
The method finds spellings that correspond, which are cognates in most cases but not in all.

"sample" draws matched pairs for a check by hand, and "precision" reads the checked file: put 1
in the column "correct" if the Macedonian form is the counterpart of the Bulgarian one and the
letters correspond as listed, 0 otherwise, and 0.5 if this holds for one of two senses of the word.
The sample in results/ was drawn and checked before the errors found in it were added to
OVERRIDES, so "sample" no longer reproduces it: it measures the automatic matching as it was.
"""
import argparse
import itertools
import re
import sys
from collections import Counter, defaultdict

BG = "абвгдежзийклмнопрстуфхцчшщъьюя"
FOREIGN = set("ыэёѓѕјљњќџђћіїєґ")
MK_WORDS = "data/opensubtitles-mk/words.tsv"      # the same kind of text as the Bulgarian list
RATIO = 8.0       # a counterpart must be at most this many times more or less frequent than the Bulgarian form
SOFT = {"л": "љ", "н": "њ", "к": "ќ", "г": "ѓ"}

# Correspondences tried for the three letters. "j" stands for the Macedonian way of writing
# the same sounds: ја (or ља, ња, ќа, ѓа after л, н, к, г).
OPTIONS = {"ъ": ["а", "о", "у", "е", ""], "я": ["j", "е", "а", "о"], "щ": ["шт", "ќ"]}
LABEL = {("ъ", "а"): "а", ("ъ", "о"): "о", ("ъ", "у"): "у", ("ъ", "е"): "е", ("ъ", ""): "nothing",
         ("я", "j"): "ја", ("я", "е"): "е", ("я", "а"): "а", ("я", "о"): "о", ("щ", "шт"): "шт", ("щ", "ќ"): "ќ"}
# Frequent Bulgarian words whose counterpart differs in more than the three letters, so that
# the search would miss it or pick an unrelated word of the same spelling. Checked by hand.
OVERRIDES = {"със": "со", "във": "во", "към": "кон", "съм": "сум", "ще": "ќе", "бях": "бев", "бяха": "беа",
             "някой": "некој", "нещо": "нешто", "няма": "нема", "бъде": "биде", "бъда": "бидам", "бъдеш": "бидеш",
             "бъди": "биди", "бъдат": "бидат", "бъдете": "бидете", "бъдем": "бидеме", "тя": "таа", "тях": "нив",
             "я": "ја", "също": "исто", "вътре": "внатре", "моля": "молам", "благодаря": "благодарам",
             "мисля": "мислам", "тъй": "така", "нея": "неа", "още": "уште", "баща": "татко", "трябва": "треба",
             "трябваше": "требаше", "всъщност": "всушност", "върна": "врати", "върни": "врати",
             # errors found in the checked sample (results/cognates-bg-mk-sample.tsv), with the counterparts
             # that the author gave; съд is 'court' (суд) far more often than 'vessel' (сад) in subtitles
             "пълен": "полн", "вън": "надвор", "успях": "успеав", "ям": "јадам", "роля": "улога",
             "сменя": "заменам", "носът": "носот", "яма": "јама", "къс": "кус", "тамян": "темјан",
             "мокря": "намокрам", "съд": "суд",
             # errors of the same kinds seen among the most frequent matches: verb forms in -я and -ят
             # matched with nouns and adverbs, and different words whose spellings correspond. The author
             # confirmed every counterpart and replaced five of them (затвораат, левиот, пљачката, глупа, злобен).
             # плячката has two counterparts by sense: пљачката (the loot, a heist) and пленот (the prey)
             "правя": "правам", "убия": "убијам", "зная": "знам", "живея": "живеам", "чуя": "чујам",
             "пия": "пијам", "намеря": "најдам", "оставя": "оставам", "платя": "платам", "променя": "променам",
             "успея": "успеам", "отворя": "отворам", "водя": "водам", "загубя": "загубам", "летя": "летам",
             "поканя": "поканам", "затворя": "затворам", "чудя": "чудам", "простя": "простам",
             "почистя": "исчистам", "женя": "женам", "говорят": "говорат", "вървят": "врват", "съдят": "судат",
             "летят": "летаат", "затворят": "затвораат", "ядат": "јадат", "бяга": "бега", "бягат": "бегаат",
             "яко": "јако", "ляв": "левиот", "дял": "дел", "пясъка": "песокот", "плячката": "пљачката",
             "мъжете": "мажите", "мъжът": "мажот", "ъгъла": "аголот", "съвет": "совет", "замъка": "замокот",
             "кърви": "крвари", "лъжи": "лажи", "тъпа": "глупа", "зъл": "злобен", "съди": "суди", "глътка": "голтка",
             "братя": "браќа", "леля": "тетка"}
MAX_VARIANTS = 4000
# Pairs shown in the paper. Each must be among the matches of its row, or the run stops.
CHOSEN = {("ъ", "о"): ["какъв/каков", "дълго/долго", "животът/животот"],
          ("ъ", "а"): ["път/пат", "ръка/рака", "мъж/маж"],
          ("ъ", "у"): ["съм/сум", "къща/куќа", "съдия/судија"],
          ("ъ", "nothing"): ["бързо/брзо", "първо/прво", "смърт/смрт"],
          ("ъ", "е"): ["питър/питер", "компютър/компјутер", "министър/министер"],
          ("я", "е"): ["място/место", "голям/голем", "свят/свет"],
          ("я", "ја"): ["приятел/пријател", "ясно/јасно", "идея/идеја"],
          ("я", "а"): ["правят/прават", "знаят/знаат", "вечеря/вечера"],
          ("я", "о"): ["нашият/нашиот", "денят/денот", "целият/целиот"],
          ("щ", "ќ"): ["нощ/ноќ", "къща/куќа", "ще/ќе"],
          ("щ", "шт"): ["нещо/нешто", "училище/училиште", "защита/заштита"]}


def count(out_path):
    words = Counter()
    letters = set(BG)
    token = re.compile("[" + BG + "]+")
    lines = kept = 0
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")     # a partial download may end inside a character
    for line in sys.stdin:
        low = line.lower()
        lines += 1
        alpha = sum(c.isalpha() for c in low)
        own = sum(c in letters for c in low)
        if alpha == 0 or own / alpha < 0.8 or FOREIGN & set(low):
            continue
        kept += 1
        words.update(token.findall(low))
    total = sum(words.values())
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("item\tcount\tshare\n")
        for w, n in words.most_common():
            if n < 3:
                break
            f.write(f"{w}\t{n}\t{n / total:.8f}\n")
    print(f"{lines} lines, {kept} kept, {total} tokens, {len(words)} word forms", file=sys.stderr)


def read_words(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        next(f)
        for line in f:
            w, n = line.split("\t")[:2]
            out[w] = int(n)
    return out


def variants(word):
    """Macedonian spellings to try for a Bulgarian word form: [(spelling, ((letter, option), ...))]."""
    slots = []                                    # per position: list of (text, booking or None)
    i = 0
    while i < len(word):
        c = word[i]
        prev = word[i - 1] if i else ""
        if c in OPTIONS:
            choices = []
            for option in OPTIONS[c]:
                text = option
                if option == "j":
                    text = "\x01а" if prev in SOFT else "ја"          # \x01: soften the consonant before
                choices.append((text, (c, option)))
            slots.append(choices)
        elif c == "ю":
            slots.append([("\x01у" if prev in SOFT else "ју", None)])
        elif c == "ь" and word[i + 1:i + 2] == "о":
            slots.append([("\x01о", None), ("о", None)] if prev in SOFT else [("јо", None), ("о", None)])
            i += 1
        elif c == "й":
            slots.append([("ј", None)])
        elif c == "д" and word[i + 1:i + 2] in ("ж", "з"):
            both = "џ" if word[i + 1] == "ж" else "ѕ"
            slots.append([(c + word[i + 1], None), (both, None)])
            i += 1
        else:
            slots.append([(c, None)])
        i += 1
    size = 1
    for s in slots:
        size *= len(s)
    if size > MAX_VARIANTS:
        return []
    out = []
    for combo in itertools.product(*slots):
        text = "".join(t for t, _ in combo)
        text = re.sub("(.)\x01", lambda m: SOFT.get(m.group(1), m.group(1)), text)
        out.append((text, tuple(b for _, b in combo if b)))
    return out


def find_pairs():
    """Every Bulgarian word form with one of the three letters: (tokens, form, counterpart or None,
    booking or None, set by hand?), and the number of Bulgarian tokens."""
    bg = read_words("data/reference-bg-subtitles/words.tsv")
    mk = read_words(MK_WORDS)
    total_tokens, mk_tokens = sum(bg.values()), sum(mk.values())
    out = []
    for word, n in bg.items():
        if not any(c in OPTIONS for c in word):
            continue
        best, by_hand = None, word in OVERRIDES
        if by_hand:
            wanted = OVERRIDES[word]
            hits = [v for v in variants(word) if v[0] == wanted]
            best = hits[0] if hits else (wanted, None)
        else:
            share = n / total_tokens
            found = [(mk[text], text, booking) for text, booking in variants(word)
                     if text in mk and share / RATIO <= mk[text] / mk_tokens <= share * RATIO]
            if found:
                _, text, booking = max(found)
                best = (text, booking)
        out.append((n, word, best[0] if best else None, best[1] if best else None, by_hand))
    return out, total_tokens


def match(out_path, show):
    pairs, total_tokens = find_pairs()
    booked = defaultdict(Counter)                  # letter -> label -> tokens of the letter
    examples = defaultdict(list)                   # (letter, label) -> [(tokens, bg, mk)]
    letter_tokens = Counter()
    for n, word, text, booking, _ in pairs:
        targets = [c for c in word if c in OPTIONS]
        for c in targets:
            letter_tokens[c] += n
        if text is None:
            for c in targets:
                booked[c]["unmatched"] += n
            continue
        if booking is None:                        # hand-checked counterpart of another shape
            for c in targets:
                booked[c]["other form"] += n
            examples[("*", "other form")].append((n, word, text))
            continue
        for c, option in booking:
            label = LABEL[(c, option)]
            booked[c][label] += n
            examples[(c, label)].append((n, word, text))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("letter\tcorresponds_to\ttokens\tshare_of_letter\tshare_of_matched\tchosen_examples\tmost_frequent\n")
        for c in OPTIONS:
            matched = letter_tokens[c] - booked[c]["unmatched"] - booked[c]["other form"]
            for label, n in booked[c].most_common():
                ex = sorted(examples.get((c, label), []), reverse=True)[:show]
                shown = ", ".join(f"{b}/{m}" for _, b, m in ex[:6])
                among = n / matched if label not in ("unmatched", "other form") else float("nan")
                every = {f"{b}/{m}" for _, b, m in examples.get((c, label), [])}
                chosen = CHOSEN.get((c, label), [])
                missing = [pair for pair in chosen if pair not in every]
                if missing:
                    raise SystemExit(f"chosen examples not among the matches of {c} -> {label}: {missing}")
                f.write(f"{c}\t{label}\t{n}\t{n / letter_tokens[c]:.4f}\t{among:.4f}\t{', '.join(chosen)}\t{shown}\n")
                print(f"{c} -> {label:10s} {100 * n / letter_tokens[c]:5.1f}% of {c}"
                      + (f"  ({100 * among:4.1f}% of matched)" if among == among else "")
                      + "  " + " ".join(f"{b}/{m}" for _, b, m in ex))
    print(f"{total_tokens} Bulgarian tokens; Macedonian lexicon word forms from {MK_WORDS}")


def sample(out_path, draws, seed):
    """Pairs for a check by hand. The automatically matched pairs are drawn with replacement and with
    probability proportional to their tokens, so that the share of correct draws estimates the share of
    correctly matched tokens. A pair drawn several times is listed once with its number of draws."""
    import random
    pairs, _ = find_pairs()
    auto = [p for p in pairs if p[2] is not None and p[3] is not None and not p[4]]
    by_hand = sum(p[0] for p in pairs if p[4] and p[3] is not None)
    rng = random.Random(seed)
    drawn = Counter(rng.choices(range(len(auto)), weights=[p[0] for p in auto], k=draws))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("draws\tbulgarian\tmacedonian\tcorrespondences\tbulgarian_tokens\tcorrect\n")
        for i, k in sorted(drawn.items(), key=lambda item: (-item[1], -auto[item[0]][0])):
            n, word, text, booking, _ = auto[i]
            f.write(f"{k}\t{word}\t{text}\t{', '.join(c + '>' + LABEL[(c, o)] for c, o in booking)}\t{n}\t\n")
    tokens = sum(p[0] for p in auto)
    print(f"{draws} draws, {len(drawn)} different pairs, from {len(auto)} automatically matched pairs "
          f"({tokens} tokens; {by_hand} more tokens were matched by hand)")


def precision(sample_path):
    """Share of correct draws in a checked sample (column "correct": 1 or 0), with a 95% interval."""
    good = total = 0
    with open(sample_path, encoding="utf-8") as f:
        next(f)
        for line in f:
            r = line.rstrip("\n").split("\t")
            if r[5].strip() not in ("0", "0.5", "1"):
                raise SystemExit(f"not checked yet: {r[1]} / {r[2]}")
            total += int(r[0])
            good += int(r[0]) * float(r[5])
    share = good / total
    half = 1.96 * (share * (1 - share) / total) ** 0.5
    print(f"{good:g} of {total} draws correct: {100 * share:.1f}% (95% interval {100 * (share - half):.1f}-{100 * (share + half):.1f}%)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    c = sub.add_parser("count")
    c.add_argument("out")
    m = sub.add_parser("match")
    m.add_argument("out")
    m.add_argument("--show", type=int, default=12)
    d = sub.add_parser("sample")
    d.add_argument("out")
    d.add_argument("--draws", type=int, default=150)
    d.add_argument("--seed", type=int, default=1)
    c2 = sub.add_parser("precision")
    c2.add_argument("sample")
    args = ap.parse_args()
    if args.mode == "count":
        count(args.out)
    elif args.mode == "match":
        match(args.out, args.show)
    elif args.mode == "sample":
        sample(args.out, args.draws, args.seed)
    else:
        precision(args.sample)


if __name__ == "__main__":
    main()
