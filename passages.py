"""Read block spans directly from numbered source lines, independent of the block finder."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from sources import TREES, require, table, write

WORD = r"[\w'!?₀-₉]+"
TOKEN = re.compile(WORD + r"|\S")
HEADING = re.compile(
    r"\b(?:theorem|lemma|def|abbrev|instance|structure|inductive|class)\s+("
    + WORD
    + r"(?:\."
    + WORD
    + r")*)"
)
FIXED = set(
    """
theorem lemma def instance class structure inductive abbrev where let have in by fun if then
else with do match exact rw simp rfl refine cases open private protected noncomputable apply
using at calc only intro show obtain change suffices rcases generalize unfold
""".split()
)


def shape(word):
    return word if word in FIXED or word.isdecimal() or not re.fullmatch(WORD, word) else None


@dataclass
class Span:
    tokens: list[str]
    gaps: list[str]
    positions: list[tuple[int, int]]
    heading: int

    def substitute(self, other):
        return "".join(a + b for a, b in zip(self.gaps, other.tokens, strict=True)).split("\n")


def span(lines, start, size):
    """Read a given token count. Require a heading and a whole final source line."""
    require(0 < start <= len(lines) and size > 0, f"Invalid span at line {start}")
    head = HEADING.search(lines[start - 1])
    require(head is not None, f"No declaration heading at line {start}")
    tokens, gaps, positions = [], [], []
    heading = None
    gap = ""
    for k in range(start - 1, len(lines)):
        line = lines[k]
        pos = 0
        for match in TOKEN.finditer(line):
            if k == start - 1 and match.end() == head.end(1):
                heading = len(tokens)
            gaps.append(gap + line[pos : match.start()])
            gap = ""
            tokens.append(match[0])
            positions.append((k + 1, match.start() + 1))
            pos = match.end()
        if len(tokens) >= size:
            break
        gap += line[pos:] + "\n"
    require(len(tokens) == size and heading is not None, f"Invalid block extent at line {start}")
    return Span(tokens, gaps, positions, heading)


def read_spans(row, files):
    return {
        v: span(files[int(row[v])], int(row["line_" + v]), int(row["tokens"]))
        for v in TREES
        if int(row[v]) >= 0
    }


def held_out(observations, out):
    """One vote per disagreement position, with one explicit other-file witness."""
    known = defaultdict(lambda: defaultdict(dict))
    tests = []
    for code, file, n, s, block, pos, role in observations:
        if n == s:
            known[code][s].setdefault(file, (block, pos))
        else:
            tests.append((code, file, n, s, block, pos, role))
    rows, results = [], Counter()
    for code, file, n, s, block, pos, role in tests:
        options = {}
        for word, files in known[code].items():
            for other, location in files.items():
                if other != file:
                    options[word] = location
                    break
        if len(options) == 1:
            ((prediction, witness),) = options.items()
            vote = "S" if prediction == s else "N" if prediction == n else "other"
            results[vote] += 1
            rows.append((code, block, pos, role, n, s, prediction, vote, *witness))
    write(
        out / "readings.tsv",
        "code block token role N S prediction supports witness_block witness_token",
        rows,
    )
    return {
        "candidates": len({r[0] for r in tests}),
        "readable": len({r[0] for r in rows}),
        "predictions": len(rows),
        "support": dict(results),
    }


def measure(corpus, pairs, groups, tables, out):
    widths = iter(table(tables / "widths.tsv"))
    readings, residual, heads = [], [], []
    coded = Counter()
    ids = {}

    def label(word):
        return ids.setdefault(word, len(ids))

    same = count = common = long_before = 0
    identical, maxima, over, star = Counter(), Counter(), Counter(), Counter()
    seen = set()
    for b, row in enumerate(table(tables / "blocks.tsv")):
        n, e, s, d = (int(row[v]) for v in TREES)
        four = int(row["quartet"]) >= 0
        require(
            int(row["block"]) == b and pairs["NS"][n] == s and int(row["tokens"]) >= 32,
            f"Invalid selection for block {b}",
        )
        require(
            (groups.get(n) == (n, e, s, d) and int(row["quartet"]) == common)
            if four
            else (e, d, int(row["line_E"]), int(row["line_D"])) == (-1,) * 4,
            f"Group {b}",
        )
        spans = read_spans(row, corpus.lines)
        base = spans["N"]
        key = list(map(shape, base.tokens))
        names = {}
        for v, part in spans.items():
            place = (int(row[v]), int(row["line_" + v]))
            require(place not in seen, f"Repeated declaration {place}")
            seen.add(place)
            require(
                base.heading == part.heading and key == list(map(shape, part.tokens)),
                f"Token shapes differ at block {b} in {v}",
            )
            name = names[v] = part.tokens[part.heading]
            require(label(name) == int(row["name_" + v]), f"Heading ID at block {b} in {v}")
            if v in "NS":
                require(len(name) == int(row["length_" + v]), f"Heading length at block {b}")
        heads.append((b, *(names.get(v, "") for v in TREES)))
        equal = base.gaps == spans["S"].gaps
        require(int(equal) == int(row["same_gaps"]), f"Gap flag at block {b}")
        same += equal
        rendered = {v: base.substitute(part) for v, part in spans.items()}
        for offset, (before, after) in enumerate(zip(rendered["N"], rendered["S"], strict=True)):
            measured = (b, offset, len(before), len(after))
            actual = next(widths, None)
            require(
                actual and tuple(map(int, actual.values())) == measured,
                f"Width mismatch at block {b}, offset {offset}",
            )
            count += 1
            long_before += len(before) > 100
            if len(after) > 100:
                residual.append(
                    (
                        b,
                        offset,
                        n,
                        int(row["line_N"]) + offset,
                        len(after),
                        int("Desingularization.Blowup." in after),
                    )
                )
        if not four:
            continue
        common += 1
        for v, lines in rendered.items():
            identical[v] += base.tokens == spans[v].tokens
            maxima[v] = max(maxima[v], max(map(len, lines)))
            over[v] += sum(len(line) > 100 for line in lines)
        for pos, (x, y, z, code) in enumerate(zip(*(spans[v].tokens for v in TREES), strict=True)):
            if x == "hstar":
                require(z == x and code == "w254445", f"hstar at block {b}")
                star[y] += 1
            if x == y and key[pos] is None and re.fullmatch("[wv][0-9]{6}", code):
                coded[label(code), s, label(x), label(z)] += 1
                readings.append(
                    (code, s, x, z, b, pos, "heading" if pos == base.heading else "body")
                )
    require(next(widths, None) is None, "Unaccounted width rows")
    recorded = [tuple(map(int, r.values())) for r in table(tables / "codes.tsv")]
    require(recorded == [(*k, v) for k, v in sorted(coded.items())], "Coded positions differ")
    write(out / "overruns.tsv", "block offset N line width has_prefix", residual)
    write(out / "headings.tsv", "block N E S D", heads)
    return {
        "blocks": len(heads),
        "identical_gaps": same,
        "lines": count,
        "over_100_before": long_before,
        "over_100_after": len(residual),
        "over_100_with_prefix": sum(r[-1] for r in residual),
        "common_blocks": common,
        "common_identical_tokens_to_N": identical,
        "common_over_100": over,
        "common_maximum": maxima,
        "hstar_in_E": star,
        "code_test": held_out(readings, out),
    }
