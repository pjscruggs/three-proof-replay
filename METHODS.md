# Methods and tables

## Inputs

[inputs.json](inputs.json) lists URLs, assembly order, sizes, SHA-256 hashes and expected file and line counts. [archives.py](archives.py) checks the archives. [capture.py](capture.py) assigns zero-based IDs to regular `.lean` files in archive order, including duplicates. Source line numbers start at one.

| Release | Archives | Lean files | Lines |
| --- | --- | ---: | ---: |
| [Nov 20, 2026 · GRH](https://math.mit.edu/~drew/grh/) | Join parts 01–14 in order | 175,187 | 17,374,215 |
| [Dec 6 · Resolution of singularities](https://www.math.ias.edu/~bhatt/resolutions/) | 8 from a [fixed mirror snapshot](https://github.com/CBirkbeck/resolutionOfSingularities/tree/6658b17c23c2751d3e9affd7ec9cafe98db6a798/imports) | 38,409 | 4,534,001 |
| [Dec 12 · Arithmetic](https://math.mit.edu/~drew/alpoge-anon-claude/) | 14 [original archives](https://math.mit.edu/~drew/alpoge-anon-claude/source/) | 100,481 | 14,588,931 |

The four comparison trees use the module prefixes in [capture.py](capture.py).

| ID | Label | Tree | Modules |
| ---: | --- | --- | ---: |
| 0 | N | GRH | 477 |
| 1 | E | Embedded resolution | 479 |
| 2 | S | Standalone resolution | 481 |
| 3 | D | Arithmetic, distinct modules | 498 |

## File matching

1. [scan.cpp](scan.cpp) keeps the first occurrence of each byte-identical file per release for matching. It records imports separately, skips comments and selected setup lines, masks most words and retains a fixed vocabulary, punctuation and numbers.
2. Hash each 51-token window. Select the minimum of every 27 consecutive hashes, then deduplicate within each file. Drop fingerprints present in more than 12 distinct file representatives across all releases.
3. [matching.py](matching.py) compares files in different trees sharing at least two fingerprints. For fingerprint counts A and B and shared count C, rank partners in each tree by Dice score `2C / (A + B)`, then by C. Keep mutual best matches and discard unresolved ties.
4. Apply the thresholds below. Four-way groups require all six pairings to agree.

| Threshold | Minimum C | Minimum Dice |
| --- | ---: | ---: |
| Relaxed | 2 | 0 |
| Standard (default) | 4 | 0.50 |
| Strict | 8 | 0.70 |

## Import order

Keep imports within the caller’s tree in source order. Require at least two internal N imports and an S match for every target. The caller can be unmatched. Compare full dotted names in case-sensitive Unicode code-point order before and after substitution.

For each unsorted result, check whether the matching S caller’s entire list forms a sorted prefix. For every extra import, remove its direct edge and search the N graph breadth-first for another path.

For 500 trials, shuffle matched S names within groups defined by parent folder and leaf name length divided by five, rounded down. Reuse each assignment across callers. The seed is `8872026`.

## Declarations and widths

[declarations.py](declarations.py) splits text at recognized column-zero declaration headers and setup commands. Trim trailing whitespace and separate tokens from their preceding whitespace. Mask words except decimal numbers and a fixed vocabulary.

Require at least 32 tokens. Match blocks by declaration kind, final heading token position and masked token sequence. Each key must occur exactly once per participating file. Compare N and S alone, then require E and D matches for the four-way sample.

Keep N whitespace and substitute aligned S tokens. Count Unicode code points per line, including indentation and excluding line breaks. A tab counts as one. Compare N and S whitespace separately.

For 500 trials, shuffle S lengths for changed N words with a single S spelling across four-way matches. Group by N length, occurrence count, initial uppercase status and whether S is shorter. Apply one assignment per word across all occurrences. The seed is `419888`.

## Names

Compare the final word of each heading. For each S spelling, count distinct N spellings within and across S files.

Where N and E agree and D matches `[wv][0-9]{6}`, collect readings from positions where S also agrees. For positions where S differs, look up the D code in other S files. If exactly one reading remains, compare it with N and S.

## Tables

[reference/](reference/) contains UTF-8 tab-separated tables. Missing values use `-1`. Paths list space-separated file IDs.

| Table | Contents |
| --- | --- |
| [modules](reference/modules.tsv) | Tree, name rank, folder, length band, canonical ID and fingerprint count |
| [candidates](reference/candidates.tsv) | File pairs and shared fingerprint counts before selection |
| [edges](reference/edges.tsv) | Caller, line and internal target in source order |
| [import lists](reference/import_lists.tsv) | N and S callers, target counts, eligibility and sort flags |
| [exceptions](reference/exceptions.tsv) | Sorted prefix length, extra targets, positions and alternate N paths |
| [blocks](reference/blocks.tsv) | Block and quartet IDs, files, starting lines, token counts, gap equality, heading IDs and lengths |
| [widths](reference/widths.tsv) | Block ID, zero-based line offset and both widths |
| [codes](reference/codes.tsv) | D code ID, S file, N and S word IDs and occurrence count |
| [order trials](reference/order_trials.tsv) | Sorted lists per shuffle |
| [width trials](reference/width_trials.tsv) | Pairs varied, lines affected and lines over 100 per shuffle |

Join widths to blocks on `block`. Filter to `quartet >= 0` for four-way matches. For example, block 3686 at offset 44 measures 208 characters before substitution and 82 after.

[verify.py](verify.py) reselects pairs, checks import lists and paths, repeats the order shuffles and summarizes the stored block, width, code and width-trial data. [reproduce.py](reproduce.py) regenerates these ten tables, including the width shuffles, from the archives.

## Source checks

The reference scanner and the Python source review share the input manifest and archive digest check. The review has its own archive traversal, partner selection, import reader and block measurement. It accepts the fingerprint counts and candidate pool as inputs. It also accepts the location and size of each selected block. To test whether the scanner missed a candidate or omitted a block, rebuild with [reproduce.py](reproduce.py) or vary the selection rule. Rechecking the chosen spans alone cannot reveal omissions.

[sources.py](sources.py) enumerates the regular Lean members of the pinned tarballs without extracting paths. In the manifest, A is the anonymous release containing E and S. [Locations](evidence/locations.tsv) link file IDs to archive, member, module and uncompressed digest. The five Arithmetic projects containing R must have identical module-to-digest maps. The first path for each D module is its representative. Different anonymous paths survive even when their contents match. Release totals count every path. Nonblank lines contain at least one non-whitespace byte.

[orders.py](orders.py) computes rational Dice scores and resolves ties again. It checks [standard pairs](evidence/partners.tsv), reads literal import lines, compares the full target names in place and verifies every edge of each supplied alternate route. It compares the N and E trees independently by relative path. The [common-list table](evidence/common.tsv) restricts the original N callers to those whose targets have all six matches. It orders that same list under each vocabulary. It does not substitute another caller’s list.

[passages.py](passages.py) reads the specified token count starting at each declaration line, requires a whole final line, verifies the masked token sequence and compares the measured widths with every reference row. [Headings](evidence/headings.tsv) are final name components. [Overruns](evidence/overruns.tsv) locate each line still over 100 after substitution. A zero-based offset always refers to GRH layout. Other sources can have different line breaks.

For each [coded prediction](evidence/readings.tsv), `block` and `token` identify the test position. `witness_block` and `witness_token` give one supporting occurrence from another S file. Both indices start at zero. A spelling can have several witnesses. The test uses all eligible other files to exclude conflicting readings. Spelling equality does not establish binder identity.

## Coverage and theorem example

[coverage_check.py](coverage_check.py) works on a copy of the standard S–D mapping after the main comparisons. It tries two rounds of additional matches among the unpaired modules. Require identical sets of already paired imports and callers. If both sets are empty, require a difference of fewer than ten lines. Drop import lines and compute multiset Dice similarity on masked 11-token windows. Accept unique mutual maxima of at least 0.55.

The [coverage table](evidence/coverage.tsv) labels those additions separately. A further targeted check compares the eight lines beginning at S file 213045 line 15 and D file 226355 line 42 under consistent word replacement. This establishes a declaration match inside a larger module. The unmatched S file 213044 contains only imports.

For the theorem example the reviewer checks the smoothness condition in the four statement files, the N and E theorem bodies after explicit qualification changes, and a consistent two-way word replacement across the S and D module bodies after shortening one qualified name. The same mapping must reproduce the six lines of the weak theorem at S lines 80–85 and D lines 79–84. Inspect D with `python -B show.py lines 226554 79 84`. This check concerns source text. Proof equivalence and dependency tracing would require separate Lean checks.

## Arithmetic padding

[spacing.py](spacing.py) starts with the standard D–S partners. Collapse runs of multiple internal spaces in D for prediction and keep leading indentation. Find lines beginning with `· have` or `calc` and containing an inline `:= by` proof. Visit subsequent lines until a blank line or dedent, keeping lines with at least two whitespace-separated items. Align each version to D by masked line shapes with Python’s `SequenceMatcher` and `autojunk=False`.

On the source line, find the first item starting strictly to the right of the first token after the opener’s `by`. If that item in the compressed D line begins at or before the corresponding D proof column, predict enough spaces to move it one column past that column. Compare with the held-back internal space run. Require aligned lines and equal item counts. [Forecasts](evidence/spacing.tsv) use `3+17` for 17 extra spaces before item 3 counting from zero, `-` for no padding and `NA` for unscored. A missing line mapping uses zero. The observation and predictions are separate columns.

## Whole-release overlap

This recount uses a different unit and a different ID space from the file matcher. A document is a distinct file body within one release. Only selected documents occur in the overlap tables. Join them to archive members using release and digest, never by equating document and file IDs.

1. [Documents](selection/documents.tsv) identify 3,913 bodies by release and SHA-256. [Paths](evidence/paths.tsv) enumerate their archive locations, including repeated projects.
2. [Parser spans](selection/leaves.tsv.gz) is a gzip-compressed ASCII table with a header and one row per document. After the tab each space-separated entry is `gap:length`. Add the signed byte gap to the previous end, initially zero. The absolute length gives the span in UTF-8 bytes. Positive lengths mark identifiers, negative lengths mark other tokens. Gaps can be negative in syntax order. The recount uses the positions only.
3. [Pieces](selection/pieces.tsv) record the reviewed groups, method labels and duplicate links. [Placements](selection/placements.tsv) give zero-based half-open parser token intervals in each body. Mask bits are GRH 1, Resolution 2 and Arithmetic 4. Masks 3, 5 and 6 represent pairs only. Mask 7 means all three.
4. [overlap.py](overlap.py) checks document digests, byte boundaries, span counts, placement sizes, disjoint token intervals, line capacities, release membership and copy links. A placement gets the sum over lines of selected token starts divided by distinct parser spans starting on that line. The [interval table](evidence/intervals.tsv) gives bounding line numbers and per-placement weights rounded to nine decimals. A bounding line may be only partly credited.
5. Each retained piece contributes its minimum placement weight once. Exclude each direct duplicate link and require an equal-length retained representative covering at least its releases. The resolution subtotal counts a piece once if any placement has a path under `ResolutionOfSingularities/EmbeddedResolution`, `HironakaResolution` or `ResolutionCharZero`. The [summary](evidence/summary.json) rounds only the region sums to six decimals.

The parser spans and reviewed selections are frozen research inputs. The recount checks the accounting given those inputs. It neither reruns the original Lean parser and candidate search nor reassesses the library exclusions and individual match decisions. [export_selection.py](export_selection.py) documents the projection from two research snapshots for maintainers. Readers need neither database.

## Interpretation

The scanners approximate Lean syntax. The samples are conditioned on matchability, and several measurements reuse the same declarations and files. The two shuffles are sensitivity checks under specified constraints. No inference here authenticates a publication date or establishes an author, a unique source history or permission to share code.
