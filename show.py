"""Find an individual result in the tables. Add --source to read the pinned archives."""

import argparse
import sys
from pathlib import Path

from archives import console, diagnostic
from passages import read_spans
from sources import DEFAULT_WORK, EVIDENCE, ROOT, TREES, fetch, require, table

REF = ROOT / "reference"


def select(path, **criteria):
    for row in table(path):
        if all(row[k] == str(v) for k, v in criteria.items()):
            yield row


def one(path, **criteria):
    found = next(select(path, **criteria), None)
    require(found is not None, f"No row for {criteria} in {path.name}")
    return found


def where(row):
    return f"{row['archive']}  {row['member']}"


def numbered(lines, start, stop):
    require(1 <= start <= stop <= len(lines), "Line range outside file")
    for n in range(start, stop + 1):
        print(f"{n:5} | {lines[n - 1]}")


def imports(args, files, inputs):
    caller = args.file
    flags = one(REF / "import_lists.tsv", N=caller)
    print(where(files[caller]))
    print(
        f"Eligible {flags['eligible']}   sorted before {flags['sorted_before']}   "
        f"sorted after {flags['sorted_after']}"
    )
    mapping = {
        int(r["left"]): int(r["right"]) for r in select(EVIDENCE / "partners.tsv", pair="NS")
    }
    lines = fetch(inputs, {caller: files[caller]})[caller] if args.source else None
    for edge in select(REF / "edges.tsv", caller=caller):
        line, target = int(edge["line"]), int(edge["target"])
        partner = mapping.get(target)
        old = files[target]["module"]
        if lines is not None:
            require(lines[line - 1].split()[-1] == old, f"Unexpected target at line {line}")
        print(f"{line:4}  {old}  ->  {files[partner]['module'] if partner else '(unmatched)'}")
    for extra in select(REF / "exceptions.tsv", N=caller):
        path = extra["alternate_N_path"].split()
        if path:
            print("Indirect path  " + " -> ".join(files[int(i)]["module"] for i in path))
        else:
            print("Same unsorted sequence as", files[int(extra["S"])]["module"])


def block_files(row, files):
    return {int(row[v]): files[int(row[v])] for v in TREES if int(row[v]) >= 0}


def block(args, files, inputs):
    row = one(REF / "blocks.tsv", block=args.block)
    heads = one(EVIDENCE / "headings.tsv", block=args.block)
    widths = one(REF / "widths.tsv", block=args.block, offset=args.offset)
    print(
        f"GRH line {int(row['line_N']) + args.offset}   width {widths['before']} -> {widths['after']}"
    )
    print("Declaration start lines and headings")
    subset = block_files(row, files)
    for i, file in subset.items():
        v = file["tree"]
        print(f"{v} {i}  {where(file)}:{row['line_' + v]}  {heads[v]}")
    if args.source:
        spans = read_spans(row, fetch(inputs, subset))
        print("Aligned tokens rendered with GRH whitespace")
        for v, span in spans.items():
            text = spans["N"].substitute(span)[args.offset]
            print(f"{v} {len(text):3} | {text}")


def code(args, files, inputs):
    hits = list(select(EVIDENCE / "readings.tsv", code=args.code))
    require(0 <= args.hit < len(hits), f"Requested occurrence unavailable. Found {len(hits)}")
    hit = hits[args.hit]
    print(
        f"Occurrence {args.hit + 1} of {len(hits)}. Other-file prediction for {args.code} "
        f"is {hit['prediction']}. N uses {hit['N']}, S uses {hit['S']}."
    )
    tests = [
        (one(REF / "blocks.tsv", block=hit[k + "block"]), int(hit[k + "token"]))
        for k in ("", "witness_")
    ]
    require(tests[0][0]["S"] != tests[1][0]["S"], "Witness in tested file")
    if args.source:
        subset = {i: f for row, _ in tests for i, f in block_files(row, files).items()}
        raw = fetch(inputs, subset)
    for label, (row, token) in zip(("Test", "Witness"), tests, strict=True):
        print(f"{label}  block {row['block']}, token {token} (zero-based)")
        if args.source:
            spans = read_spans(row, raw)
        for v in TREES:
            i = int(row[v])
            if args.source:
                line, column = spans[v].positions[token]
                print(f"{v}  {where(files[i])}:{line}:{column}  {spans[v].tokens[token]}")
                numbered(raw[i], line, line)
            else:
                print(f"{v}  {where(files[i])}  declaration begins on line {row['line_' + v]}")


def gap(args, files, inputs):
    r = one(EVIDENCE / "spacing.tsv", D=args.file, line=args.line)
    print("Position+extra spaces, counting items from zero. '-' means no gap. NA means unscored.")
    subset = {int(r[v]): files[int(r[v])] for v in TREES if r[v]}
    if args.source:
        raw = fetch(inputs, subset)
    for v in TREES:
        guess = r["observed" if v == "D" else "guess_" + v]
        prefix = "" if v == "D" else v + "_"
        start, end = int(r[prefix + "anchor"]), int(r[prefix + "line"])
        if not r[v] or not start or not end:
            print(f"{v} NA")
            continue
        i = int(r[v])
        print(f"{v}  {guess}  {where(files[i])}  lines {start}, {end}")
        if args.source:
            numbered(raw[i], start, start)
            numbered(raw[i], end, end)


def piece(args, files, inputs):
    item = one(ROOT / "selection/pieces.tsv", piece=args.piece)
    rows = list(select(EVIDENCE / "intervals.tsv", piece=args.piece))
    print(
        f"{item['method']}  mask {item['mask']}  {item['size']} tokens  "
        f"duplicate of {item['duplicate_of'] or 'none'}"
    )
    docs = {r["document"]: r for r in table(ROOT / "selection/documents.tsv")}
    paths = {}
    for r in table(EVIDENCE / "paths.tsv"):
        paths.setdefault(r["document"], []).append(r)
    if args.source:
        raw = fetch(inputs, {d: docs[d] | paths[d][0] for d in {r["document"] for r in rows}})
    for r in rows:
        doc = r["document"]
        print(
            f"{docs[doc]['release']}  document {doc}, lines {r['first_line']}-{r['last_line']}"
            f", weight {r['weight']}"
        )
        for path in paths[doc]:
            print(where(path))
        if args.source:
            numbered(raw[doc], int(r["first_line"]), int(r["last_line"]))


def lines(args, files, inputs):
    row = files[args.file]
    print(where(row), row["sha256"])
    stop = args.first if args.last is None else args.last
    numbered(fetch(inputs, {args.file: row})[args.file], args.first, stop)


def main():
    console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK)
    parser.add_argument(
        "--source", action="store_true", help="read source from the offline input cache"
    )
    commands = parser.add_subparsers(required=True)
    for action, fields, help_text in [
        (imports, "file", "GRH import targets and any alternate paths"),
        (block, "block offset", "a declaration block and zero-based GRH line offset"),
        (code, "code", "a coded word and its other-file witness"),
        (gap, "file line", "an arithmetic padding forecast"),
        (piece, "piece", "all placements of one overlap interval"),
        (lines, "file first", "original lines from the cache, inclusive"),
    ]:
        cmd = commands.add_parser(action.__name__, help=help_text)
        cmd.set_defaults(action=action)
        for field in fields.split():
            cmd.add_argument(field, type=str if field == "code" else int)
        if action == lines:
            cmd.add_argument("last", nargs="?", type=int)
        if action == code:
            cmd.add_argument("--hit", default=0, type=int, help="zero-based occurrence")
    args = parser.parse_args()
    files = {int(r["id"]): r for r in table(EVIDENCE / "locations.tsv")}
    if hasattr(args, "file"):
        require(args.file in files, "Unknown file ID. See evidence/locations.tsv")
    args.action(args, files, args.work.expanduser() / "inputs")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError) as exc:
        sys.exit(f"FAIL  {diagnostic(exc)}")
