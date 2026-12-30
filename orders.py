"""Check import order using full source names and exact rational scores."""

import re
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations

from sources import PREFIX, TREES, require, table, write


def select(corpus, tables):
    """Re-select partners from the fingerprint counts, without using imports."""
    counts = {}
    for row in table(tables / "modules.tsv"):
        i = int(row["id"])
        require(i not in counts and corpus.trees[i] == TREES[int(row["view"])], f"Module {i}")
        counts[i] = int(row["rare"])
    require(counts.keys() == corpus.names.keys(), "Different module populations")
    scores, rankings = {}, defaultdict(list)
    for row in table(tables / "candidates.tsv"):
        i, j, shared = (int(row[k]) for k in ("left", "right", "shared"))
        require(
            i < j
            and (i, j) not in scores
            and 2 <= shared <= min(counts[i], counts[j])
            and corpus.trees[i] != corpus.trees[j],
            f"Invalid candidate {i}, {j}",
        )
        score = Fraction(2 * shared, counts[i] + counts[j]), shared
        scores[i, j] = score
        rankings[i, corpus.trees[j]].append(score)
        rankings[j, corpus.trees[i]].append(score)
    best = {key: max(values) for key, values in rankings.items()}
    top = {}
    ties = Counter()
    for (i, j), score in scores.items():
        left, right = (i, corpus.trees[j]), (j, corpus.trees[i])
        if best[left] == best[right] == score:
            top[i, j] = (left, right)
            ties.update([left, right])
    pairs = defaultdict(dict)
    for (i, j), (left, right) in top.items():
        dice, shared = scores[i, j]
        if ties[left] == ties[right] == 1 and shared >= 4 and dice >= Fraction(1, 2):
            a, b = corpus.trees[i], corpus.trees[j]
            pairs[a + b][i], pairs[b + a][j] = j, i
    return pairs


def all_four(pairs):
    """Retain a group only if all six unordered edges agree."""
    groups = {}
    for n in pairs["NS"]:
        row = {"N": n, **{v: pairs["N" + v].get(n) for v in "ESD"}}
        if None not in row.values() and all(
            pairs[a + b].get(row[a]) == row[b] for a, b in combinations(TREES, 2)
        ):
            groups[n] = tuple(row.values())
    return groups


def imports(corpus, tables):
    ids = corpus.ids
    edges = []
    graph = {i: [] for i in corpus.names}
    for i, lines in corpus.lines.items():
        for number, line in enumerate(lines, 1):
            match = re.fullmatch(r"\s*(?:public\s+)?import\s+(\S+)\s*", line)
            if match and match[1].startswith(PREFIX[corpus.trees[i]]):
                target = ids[match[1]]
                graph[i].append(target)
                edges.append((i, number, target))
    recorded = [
        (int(r["caller"]), int(r["line"]), int(r["target"])) for r in table(tables / "edges.tsv")
    ]
    require(edges == recorded, "Internal source imports differ from edges.tsv")
    return graph


def check_exceptions(graph, pairs, corpus, tables, unsorted):
    """Validate each supplied path as a witness, without repeating the BFS."""
    expected, prefixes, shared = {}, set(), set()
    for n in unsorted:
        s = pairs["NS"][n]
        translated = [pairs["NS"][i] for i in graph[n]]
        other = graph[s]
        if other == translated:
            shared.add(n)
            expected[n, -1] = (s, -1, -1, -1)
            continue
        require(
            other
            and other == sorted(other, key=corpus.names.get)
            and translated[: len(other)] == other,
            f"Unexplained exception {n}",
        )
        prefixes.add(n)
        for pos in range(len(other), len(translated)):
            expected[n, pos + 1] = (s, len(other), graph[n][pos], translated[pos])
    routes = 0
    for row in table(tables / "exceptions.tsv"):
        n, pos = int(row["N"]), int(row["position"])
        values = tuple(int(row[k]) for k in ("S", "prefix", "target_N", "target_S"))
        require(expected.pop((n, pos), None) == values, f"Wrong exception {n}, position {pos}")
        path = list(map(int, row["alternate_N_path"].split()))
        if pos == -1:
            require(not path, f"Unexpected path for {n}")
            continue
        require(
            len(path) >= 3
            and len(set(path)) == len(path)
            and path[0] == n
            and path[-1] == values[2]
            and all(b in graph[a] for a, b in zip(path, path[1:])),
            f"Invalid indirect path from {n} at position {pos}",
        )
        routes += 1
    require(not expected, "Missing exceptions")
    return {
        "sorted_prefix": len(prefixes),
        "identical_unsorted": len(shared),
        "indirect_routes": routes,
    }


def measure(corpus, pairs, groups, graph, tables, out):
    names = corpus.names
    ids = corpus.ids

    def sorted_under(sequence):
        values = [names[j] for j in sequence]
        return values == sorted(values)

    write(
        out / "partners.tsv",
        "left right pair",
        ((i, j, a + b) for a, b in combinations(TREES, 2) for i, j in sorted(pairs[a + b].items())),
    )
    rows, common, unsorted = [], [], set()
    matched_edges = matched_lists = 0
    for i, targets in graph.items():
        if corpus.trees[i] != "N":
            continue
        e = ids[PREFIX["E"] + corpus.relative(i)]
        if list(map(corpus.relative, targets)) == list(map(corpus.relative, graph[e])):
            matched_edges += len(targets)
            matched_lists += 1
        missing = sum(t not in pairs["NS"] for t in targets)
        eligible = not missing and len(targets) >= 2
        before = after = -1
        if eligible:
            before = int(sorted_under(targets))
            after = int(sorted_under([pairs["NS"][t] for t in targets]))
            if not after:
                unsorted.add(i)
            if all(t in groups for t in targets):
                common.append(
                    (i, *(int(sorted_under(seq)) for seq in zip(*(groups[t] for t in targets))))
                )
        rows.append(
            (i, pairs["NS"].get(i, -1), len(targets), missing, int(eligible), before, after)
        )
    expected = [tuple(map(int, row.values())) for row in table(tables / "import_lists.tsv")]
    require(rows == expected, "Per-caller results differ from import_lists.tsv")
    write(out / "common.tsv", "caller sorted_N sorted_E sorted_S sorted_D", common)
    stats = {
        "embedded_same_relative_lists": matched_lists,
        "embedded_same_edges": matched_edges,
        "eligible": sum(r[4] for r in rows),
        "ordered_before": sum(r[5] == 1 for r in rows),
        "ordered_after": sum(r[6] == 1 for r in rows),
        "newly_ordered": sum(r[5:] == (0, 1) for r in rows),
        "lost_order": sum(r[5:] == (1, 0) for r in rows),
        "common_lists": len(common),
        "common_ordered": {v: sum(r[j] for r in common) for j, v in enumerate(TREES, 1)},
    }
    stats.update(check_exceptions(graph, pairs, corpus, tables, unsorted))
    return stats
