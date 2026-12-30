"""Check selected matches directly in the three release archives using Python only."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

import coverage_check
import orders
import passages
import spacing
from archives import ROOT, console, diagnostic, digest
from overlap import Selection
from sources import DEFAULT_WORK, EVIDENCE, read_corpus, require


def measure(inputs, tables, out):
    selection = Selection()
    corpus, stats = read_corpus(inputs, out, selection)
    print("Checking partners, imports and indirect paths.", flush=True)
    pairs = orders.select(corpus, tables)
    groups = orders.all_four(pairs)
    graph = orders.imports(corpus, tables)
    stats["imports"] = orders.measure(corpus, pairs, groups, graph, tables, out)
    print("Checking aligned source tokens, gaps, widths and code predictions.", flush=True)
    stats["layout"] = passages.measure(corpus, pairs, groups, tables, out)
    stats["spacing"] = spacing.measure(corpus, pairs, out)
    stats["coverage"] = coverage_check.extend(corpus, pairs, graph, out)
    stats["theorem"] = coverage_check.theorem(corpus, groups)
    print("Recounting reviewed passage intervals.", flush=True)
    stats["overlap"] = selection.measure(out)
    (out / "summary.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return stats


def confirm(out):
    files = {p.name for p in out.iterdir()}
    expected = {p.name for p in EVIDENCE.iterdir() if p.suffix in {".tsv", ".json"}}
    different = sorted(
        files ^ expected
        | {name for name in files & expected if digest(out / name) != digest(EVIDENCE / name)}
    )
    require(not different, f"Evidence differs in {', '.join(different)}. Inspect {out.name}/")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--work",
        type=Path,
        default=DEFAULT_WORK,
        help="external directory containing the verified inputs/ cache",
    )
    cli.add_argument(
        "--tables",
        type=Path,
        default=ROOT / "reference",
        help="use a fresh scanner results directory instead of reference/",
    )
    cli.add_argument(
        "--measure-only",
        action="store_true",
        help="write measurements without reading evidence/ or SHA256SUMS",
    )
    args = cli.parse_args()
    work = args.work.expanduser().resolve()
    if work.is_relative_to(ROOT) or (work / "inputs").resolve().is_relative_to(ROOT):
        cli.error("Choose an external work directory")
    if not (work / "inputs").is_dir():
        cli.error("No inputs directory. Run reproduce.py --download-only with the same --work")
    if not args.measure_only:
        from bundle import check_distribution

        check_distribution()
    out = Path(tempfile.mkdtemp(prefix="review-", dir=work))
    print(f"Writing {out.name}/ in the work directory.", flush=True)
    stats = measure(work / "inputs", args.tables.expanduser().resolve(), out)
    imp, layout, spacing_test = stats["imports"], stats["layout"], stats["spacing"]
    print(f"Imports   {imp['ordered_before']} -> {imp['ordered_after']} of {imp['eligible']}")
    print(f"Widths    {layout['over_100_before']} -> {layout['over_100_after']} over 100")
    print(f"Codes     {layout['code_test']['predictions']} other-file predictions")
    print(
        f"Padding   {spacing_test['disagreements_matching_S']} of "
        f"{spacing_test['disagreements_NS']} disagreements favor S"
    )
    print(
        f"Overlap   {stats['overlap']['all_three']['line_equivalents']:,.6f} "
        "line equivalents in all three releases"
    )
    if args.measure_only:
        print(f"Measured without comparison to evidence/. Results in {out.name}/")
    else:
        confirm(out)
        print(f"PASS  Source checks and evidence tables agree. Results in {out.name}/")


if __name__ == "__main__":
    console()
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError) as exc:
        sys.exit(f"FAIL  {diagnostic(exc)}")
