"""Package only the explicitly listed code, documentation and data."""

import argparse
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from archives import ROOT, console, diagnostic, digest

FILES = """
.gitattributes .gitignore README.md FINDINGS.md METHODS.md THIRD_PARTY_NOTICES.txt inputs.json scan.cpp
archives.py bundle.py capture.py coverage_check.py declarations.py examples.py
export_selection.py matching.py orders.py overlap.py passages.py reproduce.py
review.py show.py sources.py spacing.py test_replay.py verify.py
reference/blocks.tsv reference/candidates.tsv reference/codes.tsv reference/edges.tsv
reference/exceptions.tsv reference/import_lists.tsv reference/modules.tsv
reference/order_trials.tsv reference/summary.json reference/width_trials.tsv reference/widths.tsv
selection/documents.tsv selection/leaves.tsv.gz selection/pieces.tsv selection/placements.tsv
evidence/common.tsv evidence/coverage.tsv evidence/headings.tsv evidence/intervals.tsv
evidence/locations.tsv evidence/overruns.tsv evidence/partners.tsv evidence/paths.tsv
evidence/readings.tsv evidence/spacing.tsv evidence/summary.json
""".split()


def checksums():
    for name in sorted(FILES):
        path = ROOT / name
        if path.resolve() != path:
            raise ValueError(f"Unexpected link in package path {name}")
        yield f"{digest(path)}  {name}"


def check_distribution():
    lines = (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    if len(lines) != len(FILES):
        raise ValueError("Unexpected package manifest length")
    for expected, actual in zip(lines, checksums(), strict=True):
        if actual != expected:
            raise ValueError(f"Distribution checksum mismatch in {actual.split('  ', 1)[1]}")


def bundle(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new ZIP file outside the package")
    check_distribution()
    with ZipFile(path, "x") as archive:
        for name in sorted(FILES + ["SHA256SUMS"]):
            # Fix the archive format, timestamps and permissions for every host.
            # Store bytes directly so output does not depend on a local compressor.
            entry = ZipInfo("three-proof-replay/" + name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, (ROOT / name).read_bytes())
    print(f"{digest(path)}  {path.name}")


if __name__ == "__main__":
    console()
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--zip", type=Path, help="create a new local ZIP without publishing it")
    mode.add_argument("--refresh", action="store_true", help="maintainers only, rewrite SHA256SUMS")
    args = cli.parse_args()
    try:
        if args.refresh:
            manifest = "\n".join(checksums()) + "\n"
            (ROOT / "SHA256SUMS").write_text(manifest, encoding="utf-8", newline="\n")
        else:
            bundle(args.zip)
    except (OSError, ValueError) as exc:
        sys.exit(f"FAIL  {diagnostic(exc)}")
