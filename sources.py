"""Read the three releases as data. No checkout, extraction or Lean execution."""

import csv
import hashlib
import tarfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from archives import INPUTS, ROOT, check

TREES = "NESD"
PREFIX = {
    "N": "Development.ResolutionOfSingularities.EmbeddedResolution.",
    "E": "Desingularization.LogResolution.ResolutionOverIntegers.HironakaResolution.",
    "S": "ResolutionCharZero.",
    "D": "R.",
}
DEFAULT_WORK = Path.home() / "three-proof-work"
EVIDENCE = ROOT / "evidence"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def write(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


def members(archive):
    # Older tarfile implementations copy the remaining decompressed buffer per
    # read. Keep it small when walking hundreds of thousands of short files.
    with tarfile.open(archive, "r|gz", bufsize=16384, encoding="utf-8") as tar:
        for entry in tar:
            if entry.isfile() and entry.name.endswith(".lean"):
                with tar.extractfile(entry) as src:
                    yield entry.name, src
            tar.members.clear()


def identify(release, path):
    """Recognize only the published project roots. Keep both anonymous paths."""
    first, _, tail = path.partition("/")
    project = release
    if release == "D":
        project, _, tail = tail.partition("/")
        require(first == "Arithmetic" and project.startswith("project-"), path)
    if release != "A":
        if not tail.startswith("src/"):
            return None
        tail = tail[4:]
    name = tail.removesuffix(".lean").replace("/", ".")
    for tree in "ES" if release == "A" else release:
        if name.startswith(PREFIX[tree]):
            return tree, name, project
    return None


@dataclass
class Corpus:
    names: dict[int, str]
    trees: dict[int, str]
    lines: dict[int, list[str]]

    @property
    def ids(self):
        return {name: i for i, name in self.names.items()}

    def relative(self, i):
        return self.names[i].removeprefix(PREFIX[self.trees[i]])


def read_corpus(inputs, out, selection=None):
    """Enumerate paths independently of the scanner and preserve all project copies."""
    names, trees, lines = {}, {}, {}
    locations = []
    projects = defaultdict(dict)
    reps = {}
    total = 0
    stats = defaultdict(Counter)
    seen = set()
    for item in INPUTS:
        filename, release = item["file"], item["release"]
        archive = inputs / filename
        check(archive, item)
        print(f"Reading {filename}", flush=True)
        count = physical = 0
        for path, src in members(archive):
            raw = src.read()
            sha = hashlib.sha256(raw).hexdigest()
            key = release, sha
            if selection is not None:
                selection.observe(key, filename, path, raw)
            n = raw.count(b"\n") + int(bool(raw) and not raw.endswith(b"\n"))
            physical += n
            stats[release]["paths"] += 1
            stats[release]["lines"] += n
            stats[release]["nonblank"] += sum(bool(line.strip()) for line in raw.splitlines())
            if key not in seen:
                stats[release]["distinct_bodies"] += 1
                seen.add(key)
            location = identify(release, path)
            if location:
                tree, name, project = location
                i = reps.setdefault(name, total)
                if tree == "D":
                    require(name not in projects[project], f"Duplicate {name} in {project}")
                    projects[project][name] = sha
                if i == total:
                    names[i], trees[i] = name, tree
                    lines[i] = raw.decode("utf-8").splitlines()
                else:
                    require(tree == "D", f"Unexpected repeated path for {name}")
                locations.append((total, i, tree, project, filename, path, name, sha))
            count += 1
            total += 1
        require((count, physical) == (item["lean_files"], item["lines"]), f"Counts in {filename}")
    require(
        projects and all(p == next(iter(projects.values())) for p in projects.values()),
        "Arithmetic projects differ in R module names or source digests",
    )
    write(
        out / "locations.tsv",
        "id representative tree project archive member module sha256",
        locations,
    )
    return Corpus(names, trees, lines), {
        "releases": dict(stats),
        "modules": Counter(trees.values()),
        "R_projects": sorted(projects),
    }


def fetch(inputs, locations):
    """Retrieve selected members only, checking archive and member digests."""
    grouped = defaultdict(dict)
    for i, row in locations.items():
        grouped[row["archive"]][row["member"]] = i
    result = {}
    for item in INPUTS:
        wanted = grouped.get(item["file"])
        if not wanted:
            continue
        filename = inputs / item["file"]
        check(filename, item)
        for path, src in members(filename):
            if path in wanted:
                i = wanted.pop(path)
                raw = src.read()
                require(
                    hashlib.sha256(raw).hexdigest() == locations[i]["sha256"], f"Digest for {path}"
                )
                result[i] = raw.decode("utf-8").splitlines()
                if not wanted:
                    break
    require(result.keys() == locations.keys(), "Requested member missing")
    return result
