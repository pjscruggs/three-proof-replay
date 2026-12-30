"""Supplement the content matches with an explicitly separate coverage check."""

import re
from collections import Counter
from functools import lru_cache

from passages import TOKEN, shape
from sources import require, write


def renaming(left, right):
    """Find a bijection on identifier spellings and verify all untouched bytes."""
    word = re.compile(r"[A-Za-z_][\w']*")
    changes = {}
    for x, y in zip(word.findall(left), word.findall(right), strict=True):
        require(changes.setdefault(x, y) == y, f"Inconsistent replacement of {x}")
    require(len(set(changes.values())) == len(changes), "Many-to-one replacement")
    require(word.sub(lambda m: changes[m[0]], left) == right, "Other source changes")
    return {x: y for x, y in changes.items() if x != y}


def theorem(corpus, groups):
    def group(name):
        key = corpus.ids[name]
        (ids,) = [group for group in groups.values() if key in group]
        return [corpus.lines[i] for i in ids]

    def body(lines):
        return "\n".join(line for line in lines if not line.startswith("import "))

    n, e, s, d = group("R.M68094")
    qualified = "Desingularization.Blowup.blowupIsProper"
    require(
        body(n)
        == body(e)
        .replace(
            "Desingularization.LogResolution.CharZeroEmbeddedResolution",
            "FunctorialResolution.EmbeddedResolution",
        )
        .replace(qualified, "Blowup.blowupIsProper"),
        "GRH and embedded theorem modules differ beyond qualification",
    )
    require(
        n[68:77] == e[68:77]
        and n[68] == "theorem strongResolutionOfSingularitiesCharZero :"
        and s[69] == "theorem strongResolutionOfSingularitiesCharZeroRelDim_holds :"
        and d[68] == "theorem w649273 :",
        "Strong theorem headings",
    )
    statements = group("ResolutionCharZero.StatementExtra")
    conditions = [lines[i - 1] for lines, i in zip(statements, (139, 139, 140, 148), strict=True)]
    require(
        len(set(conditions)) == 1 and "SmoothOfRelativeDimension r φ" in conditions[0],
        "Different smoothness condition",
    )
    changes = renaming(body(s).replace(qualified, "blowupIsProper"), body(d))
    weak = renaming("\n".join(s[79:85]), "\n".join(d[78:84]))
    require(weak.items() <= changes.items(), "Weak theorem substitutions differ")
    return {"module_changes": len(changes), "weak_theorem_changes": weak}


def extend(corpus, pairs, graph, out):
    """Use paired neighbors and masked 11-token windows for unmatched modules only."""

    @lru_cache(None)
    def grams(i):
        text = "\n".join(
            line for line in corpus.lines[i] if not re.match(r"^(?:public )?import ", line)
        )
        tokens = list(map(shape, TOKEN.findall(text)))
        return Counter(tuple(tokens[j : j + 11]) for j in range(len(tokens) - 10))

    def similarity(i, j):
        a, b = grams(i), grams(j)
        return 2 * (a & b).total() / max(1, a.total() + b.total())

    mapping = dict(pairs["SD"])
    labels = {i: ("content", "") for i in mapping}
    for _ in range(2):
        left = [i for i in graph if corpus.trees[i] == "S" and i not in mapping]
        right = [i for i in graph if corpus.trees[i] == "D" and i not in mapping.values()]
        scores = {}
        for i in left:
            imports = {mapping[t] for t in graph[i] if t in mapping}
            callers = {v for k, v in mapping.items() if i in graph[k]}
            for j in right:
                if imports != set(graph[j]).intersection(mapping.values()):
                    continue
                if callers != {v for v in mapping.values() if j in graph[v]}:
                    continue
                if (
                    not imports
                    and not callers
                    and abs(len(corpus.lines[i]) - len(corpus.lines[j])) >= 10
                ):
                    continue
                scores[i, j] = similarity(i, j)
        for (i, j), score in scores.items():
            if score >= 0.55 and not any(
                other >= score and (u == i or v == j) and (u, v) != (i, j)
                for (u, v), other in scores.items()
            ):
                mapping[i] = j
                labels[i] = "neighbors", f"{score:.6f}"
    # This targeted declaration check supplies no module-level match.
    ids = corpus.ids
    i, j = ids["ResolutionCharZero.Blowup.BlowupPropertiesExtra"], ids["R.M25534"]
    require(
        i not in mapping and j not in mapping.values(), "Changed coverage for clopen definition"
    )
    change = renaming("\n".join(corpus.lines[i][14:22]), "\n".join(corpus.lines[j][41:49]))
    require(change["SNCRestrictsToClopen"] == "w100512", "Clopen definition differs")
    labels[i] = "declaration", ""
    mapping[i] = j
    for i in graph:
        if corpus.trees[i] == "S" and i not in labels:
            require(
                all(line.startswith("import ") for line in corpus.lines[i]),
                f"Unpaired file contains code at {i}",
            )
            labels[i] = "imports_only", ""
    write(
        out / "coverage.tsv",
        "S D method dice11",
        ((i, mapping.get(i, -1), *labels[i]) for i in sorted(labels)),
    )
    return Counter(label for label, _ in labels.values())
