"""Predict internal arithmetic padding from the spacing in other versions."""

import re
from collections import Counter
from difflib import SequenceMatcher

from sources import require, write

WORD = r"[\w'?!\u2070-\u209f]+"
TOKENS = re.compile(WORD + r"|\S")
FIXED = set(
    "theorem by def have let exact rw show at apply intro fun obtain calc simp refine".split()
)
GAP = re.compile(r"(?<=\S)  +(?=\S)")
OPEN = re.compile(r"^\s*(?:· have |calc ).*:= by +\S")
COLUMN = re.compile(r":= by +(?=\S)")


def shape(line):
    return tuple(
        w if w.isdecimal() or w in FIXED or not re.fullmatch(WORD, w) else "_"
        for w in TOKENS.findall(line)
    )


def align(target, source):
    matches = SequenceMatcher(
        None, list(map(shape, target)), list(map(shape, source)), autojunk=False
    ).get_matching_blocks()
    return {i + k: j + k for i, j, size in matches for k in range(size)}


def observed(line):
    gaps = list(GAP.finditer(line))
    require(len(gaps) <= 1, "Multiple interior gaps on one candidate line")
    if not gaps:
        return "-"
    gap = gaps[0]
    return f"{len(line[: gap.start()].split())}+{len(gap[0]) - 1}"


def predict(source_open, source_line, coded_open, coded_line):
    """The coded inputs have already had interior runs of spaces compressed."""
    old, new = COLUMN.search(source_open), COLUMN.search(coded_open)
    left, right = (list(re.finditer(r"\S+", line)) for line in (source_line, coded_line))
    if not old or not new or len(left) != len(right):
        return "NA"
    for pos, token in enumerate(left):
        if token.start() > old.end():
            if pos and right[pos].start() <= new.end():
                return f"{pos}+{new.end() + 1 - right[pos].start()}"
            break
    return "-"


def candidates(lines):
    def indent(line):
        return len(line) - len(line.lstrip())

    for h, anchor in enumerate(lines):
        if OPEN.search(anchor):
            for i in range(h + 1, len(lines)):
                if not lines[i].strip() or indent(lines[i]) <= indent(anchor):
                    break
                if len(lines[i].split()) >= 2:
                    yield h, i


def measure(corpus, pairs, out):
    rows = []
    for d, s in sorted(pairs["DS"].items(), key=lambda p: corpus.names[p[0]]):
        original = corpus.lines[d]
        plain = [GAP.sub(" ", line) for line in original]
        selected = list(candidates(plain))
        if not selected:
            continue
        versions = [pairs["DN"].get(d), pairs["DE"].get(d), s]
        maps = [align(plain, corpus.lines[v]) if v is not None else {} for v in versions]
        for h, i in selected:
            predictions, positions = [], []
            for v, mapping in zip(versions, maps, strict=True):
                guess = "NA"
                if h in mapping and i in mapping:
                    lines = corpus.lines[v]
                    guess = predict(lines[mapping[h]], lines[mapping[i]], plain[h], plain[i])
                predictions.append(guess)
                positions.extend((v, mapping.get(h, -1) + 1, mapping.get(i, -1) + 1))
            rows.append((d, h + 1, i + 1, observed(original[i]), *predictions, *positions))
    write(
        out / "spacing.tsv",
        "D anchor line observed guess_N guess_E guess_S N N_anchor N_line E E_anchor E_line S S_anchor S_line",
        rows,
    )
    scored = [r for r in rows if "NA" not in r[4:7]]
    differing = [r for r in scored if r[4] != r[6]]
    errors = Counter(
        "unneeded"
        if r[3] == "-"
        else "missing"
        if r[4] == "-"
        else "wrong_position"
        if r[3].split("+")[0] != r[4].split("+")[0]
        else "wrong_size"
        for r in differing
        if r[4] != r[3]
    )
    return {
        "candidate_lines": len(rows),
        "scored_all": len(scored),
        "scored_S": sum(r[6] != "NA" for r in rows),
        "correct_S": sum(r[6] == r[3] for r in rows),
        "correct_S_with_gap": sum(r[6] == r[3] != "-" for r in rows),
        "disagreements_NE": sum(r[4] != r[5] for r in scored),
        "disagreements_NS": len(differing),
        "disagreements_matching_S": sum(r[6] == r[3] for r in differing),
        "openers": len({r[:2] for r in differing}),
        "modules": len({r[0] for r in differing}),
        "N_errors_on_disagreements": errors,
    }
