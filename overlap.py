"""Recount the reviewed article intervals, given parser byte spans and selected matches."""

import gzip
import math
import re
from bisect import bisect_left
from collections import Counter, defaultdict

from sources import EVIDENCE, ROOT, require, table, write

BITS = {"N": 1, "A": 2, "D": 4}
REGIONS = {3: "GRH_Resolution", 5: "GRH_Arithmetic", 6: "Resolution_Arithmetic", 7: "all_three"}
CORE = re.compile(
    r"/(ResolutionOfSingularities/EmbeddedResolution|HironakaResolution|ResolutionCharZero)/"
)


def project(raw, encoded, size):
    """Translate parser byte spans in syntax order to physical lines and denominators."""
    newlines = [m.start() for m in re.finditer(b"\n", raw)]
    lines, ends, totals, seen = [], [], Counter(), set()
    end = 0
    for atom in encoded.split():
        gap, length = map(int, atom.split(":"))
        start = end + gap
        end = start + abs(length)
        require(0 <= start < end <= len(raw), "Invalid parser byte span")
        require(
            raw[start] & 192 != 128 and (end == len(raw) or raw[end] & 192 != 128),
            "Token splits a UTF-8 character",
        )
        line = 1 + bisect_left(newlines, start)
        lines.append(line)
        ends.append(1 + bisect_left(newlines, end - 1))
        if (start, end) not in seen:
            totals[line] += 1
            seen.add((start, end))
    require(len(lines) == size, "Unexpected number of parser spans")
    return lines, ends, totals


def weights(raw, encoded, size, intervals):
    lines, ends, totals = project(raw, encoded, size)
    last = 0
    used = Counter()
    for a, b, piece in intervals:
        require(last <= a < b <= size, f"Overlapping or invalid interval for piece {piece}")
        last = b
        counts = Counter(lines[a:b])
        used.update(counts)
        weight = math.fsum(k / totals[n] for n, k in counts.items())
        yield piece, a, b, min(counts), max(ends[a:b]), weight
    require(used <= totals, "Overallocated line")


def summarize(pieces, values, core):
    require(values.keys() == pieces.keys(), "Pieces and placements disagree")
    regions = defaultdict(list)
    for piece, (mask, size, dup) in pieces.items():
        placements = values[piece]
        require(sum(placements) == mask and mask in REGIONS, f"Release mask on piece {piece}")
        if dup:
            parent, length, link = pieces[dup]
            require(
                not link and length == size and mask & parent == mask, f"Copy link on piece {piece}"
            )
            continue
        weight = min(min(group) for group in placements.values())
        regions[mask].append((size, weight, weight if piece in core else 0))
    result = {"copies_excluded": len(pieces) - sum(map(len, regions.values()))}
    for mask, rows in regions.items():
        size, weight, in_core = zip(*rows)
        result[REGIONS[mask]] = {
            "pieces": len(rows),
            "tokens": sum(size),
            "line_equivalents": round(math.fsum(weight), 6),
            "with_resolution_path": round(math.fsum(in_core), 6),
        }
    return result


def recount():
    """Combine published per-placement weights without needing any source archives."""
    selected = ROOT / "selection"
    releases = {int(r["document"]): BITS[r["release"]] for r in table(selected / "documents.tsv")}
    pieces = {
        int(r["piece"]): (int(r["mask"]), int(r["size"]), int(r["duplicate_of"] or 0))
        for r in table(selected / "pieces.tsv")
    }
    core_docs = {
        int(r["document"]) for r in table(EVIDENCE / "paths.tsv") if CORE.search(r["member"])
    }
    intervals = {}
    last = Counter()
    for r in table(selected / "placements.tsv"):
        doc, a, b, piece = (int(r[k]) for k in ("document", "start", "stop", "piece"))
        require(last[doc] <= a < b and b - a == pieces[piece][1], f"Invalid interval in {doc}")
        last[doc] = b
        intervals[doc, a, b] = piece
    core, values = set(), defaultdict(lambda: defaultdict(list))
    for r in table(EVIDENCE / "intervals.tsv"):
        doc, a, b, piece = (int(r[k]) for k in ("document", "start", "stop", "piece"))
        require(intervals.pop((doc, a, b), None) == piece, f"Wrong placement {piece}")
        if doc in core_docs:
            core.add(piece)
        weight = float(r["weight"])
        require(math.isfinite(weight) and 0 < weight <= b - a, f"Invalid weight for {piece}")
        values[piece][releases[doc]].append(weight)
    require(not intervals, "Missing placement weights")
    return summarize(pieces, values, core)


class Selection:
    """Join distinct bodies to the verified archives by (release, SHA-256)."""

    def __init__(self, directory=ROOT / "selection"):
        self.directory = directory
        self.ids, self.release, self.size = {}, {}, {}
        self.paths, self.raw = defaultdict(list), {}
        for row in table(directory / "documents.tsv"):
            doc, release = int(row["document"]), row["release"]
            key = release, row["sha256"]
            require(key not in self.ids and doc not in self.release, "Duplicate document")
            self.ids[key] = doc
            self.release[doc] = BITS[release]
            self.size[doc] = int(row["leaves"])

    def observe(self, key, archive, member, raw):
        if key in self.ids:
            doc = self.ids[key]
            self.paths[doc].append((archive, member))
            self.raw.setdefault(doc, raw)

    def measure(self, out):
        require(self.raw.keys() == self.release.keys(), "Missing source for a selected passage")
        pieces = {}
        for r in table(self.directory / "pieces.tsv"):
            piece = int(r["piece"])
            require(piece not in pieces, "Repeated piece ID")
            pieces[piece] = int(r["mask"]), int(r["size"]), int(r["duplicate_of"] or 0)
        intervals = defaultdict(list)
        for r in table(self.directory / "placements.tsv"):
            doc, a, b, piece = (int(r[k]) for k in ("document", "start", "stop", "piece"))
            require(b - a == pieces[piece][1], f"Different token counts on piece {piece}")
            intervals[doc].append((a, b, piece))
        require(intervals.keys() == self.raw.keys(), "Unexpected selected documents")
        values = defaultdict(lambda: defaultdict(list))
        core, records = set(), []
        with gzip.open(self.directory / "leaves.tsv.gz", "rb") as f:
            require(f.readline() == b"document\tspans\n", "Invalid parser table")
            for doc in sorted(self.raw):
                key, encoded = f.readline().decode("ascii").split("\t", 1)
                require(int(key) == doc, f"Parser records out of order at {doc}")
                inside = any(CORE.search(path) for _, path in self.paths[doc])
                for piece, a, b, first, last, weight in weights(
                    self.raw[doc], encoded, self.size[doc], intervals[doc]
                ):
                    values[piece][self.release[doc]].append(weight)
                    if inside:
                        core.add(piece)
                    records.append((piece, doc, a, b, first, last, f"{weight:.9f}"))
            require(not f.read(1), "Unexpected parser records")
        write(
            out / "paths.tsv",
            "document archive member",
            ((doc, *p) for doc in sorted(self.paths) for p in self.paths[doc]),
        )
        write(
            out / "intervals.tsv",
            "piece document start stop first_line last_line weight",
            sorted(records),
        )
        return summarize(pieces, values, core)
