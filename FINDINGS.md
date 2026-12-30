# Results

[Methods](METHODS.md) · [Scanner totals](reference/summary.json) · [Source checks](evidence/summary.json) · [Reproduce](README.md)

## Where the three releases overlap

The [reviewed intervals](evidence/intervals.tsv) give these estimates after counting each passage once. A line contributes the fraction of its distinct token positions covered. For each interval we use the smallest weight among its placements. The four rows are disjoint.

| Releases represented | Counted intervals | Line equivalents |
| --- | ---: | ---: |
| GRH, Resolution and Arithmetic | 6,539 | 119,146.19 |
| Resolution and Arithmetic only | 766 | 9,031.00 |
| GRH and Resolution only | 574 | 2,060.09 |
| GRH and Arithmetic only | 301 | 1,028.20 |

Of the 119,146.19 line equivalents in all three, 119,013.81 (99.89%) have a placement in a characteristic-zero resolution directory in GRH or the anonymous project. The rule counts a whole interval once if any placement qualifies. These estimates depend on the reviewed selection. A missed counterpart can change a passage’s category.

The [standalone coverage table](evidence/coverage.tsv) distinguishes 466 direct file matches to Arithmetic, 13 more supported by the import graph and one definition in a larger Arithmetic module. The remaining standalone file contains only imports. The graph-assisted matches never enter the import-order test.

## Import order

Of 477 GRH modules, 416 had at least two internal imports. In **296 lists**, every internal import matched a standalone resolution module at the standard threshold. The comparison substitutes the matched names in the original order.

| Threshold | Matched module pairs | Eligible lists | Alphabetical before | Alphabetical after |
| --- | ---: | ---: | ---: | ---: |
| Strict | 409 | 99 | 26 | 98 |
| Standard | 452 | 296 | 39 (13.2%) | 281 (94.9%) |
| Relaxed | 471 | 403 | 39 | 364 |

All 39 originally alphabetical lists stayed alphabetical. Another 242 became alphabetical. The 296 lists contained 347 distinct targets. The most frequent appeared in 217 lists.

Of the 15 remaining lists, 14 began with the matching standalone module’s complete alphabetical list of internal imports. All 56 extra imports pointed to modules also imported indirectly. The last list had the same two targets in the same nonalphabetical order in both releases.

Run `python -B show.py imports 136616` to inspect an indirect path. File 136732 shows the shared unsorted pair. All 477 GRH files have an embedded counterpart at the same relative path. All 5,626 internal targets have the same relative names and order there.

## Line lengths

The comparison replaces aligned GRH tokens with standalone resolution tokens and keeps GRH whitespace.

| Sample | Blocks | Lines | Over 100 before | Over 100 after | Maximum before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| GRH and standalone resolution | 5,689 | 76,554 | 5,834 (7.6%) | 119 (0.16%) | 208 → 128 |
| All four [trees](METHODS.md#inputs) | 5,522 | 72,373 | 5,072 (7.0%) | 0 | 208 → 100 |
| Four-way matches with identical GRH and standalone spacing | 5,518 | 72,311 | 5,069 | 0 | 208 → 100 |

Of 448 four-way file matches, 435 contained matching blocks. In the four-way sample, 2,141 blocks contained at least one GRH line over 100 characters.

Across the larger sample, 5,685 of 5,689 blocks have identical GRH and standalone spacing. Every [remaining long line](evidence/overruns.tsv) contains `Desingularization.Blowup.` after substitution.

## Keeping the sample fixed

The [139 GRH lists](evidence/common.tsv) below had matches for every target across all four trees. The width comparison uses the 72,373 lines matched across the trees. The order and whitespace stay fixed in both experiments.

| Names supplied by | Alphabetical lists | Lines over 100 | Maximum width |
| --- | ---: | ---: | ---: |
| GRH (N) | 36 | 5,072 | 208 |
| Embedded Resolution (E) | 36 | 5,107 | 208 |
| Standalone Resolution (S) | 138 | 0 | 100 |
| Arithmetic (D) | 16 | 147 | 133 |

## Shuffles

| Measurement | Observed | Minimum of 500 trials | Median | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Alphabetical lists after substituting module names | 281 | 36 | 63 | 108 |
| Lines over 100 after substituting token lengths in four-way matches | 0 | 237 | 278 | 324 |

## Names in four-way matches

- The final word of the declaration name differed between GRH and standalone resolution in 4,017 of 5,522 blocks. The GRH word was longer in 3,640.
- Of 163 standalone heading names used in multiple files, 98 matched multiple GRH names across files. Within a single standalone file, each matched one GRH name.
- Of 4,667 candidate arithmetic codes, 98 had a unique reading in other files. That reading matched the standalone spelling in all 1,393 testable occurrences.

For example, [the prediction table](evidence/readings.tsv) pairs the heading `w193103` in block 540 with a field in block 1781. The field reads `coSupport_comap` in N, E and S. At the tested heading, N and E read `orderAtLeastLocus_comap`, while S uses the predicted spelling. With the archives available, run `python -B show.py --source code w193103`.

## Arithmetic spacing

Of [379 candidate lines](evidence/spacing.tsv), 376 could be scored with standalone names. These predicted all 123 observed gaps and all 253 cases without a gap. All three comparison versions could be scored on 353 lines. On 98 of those lines, the GRH and standalone predictions disagreed. All 98 matched the standalone prediction. GRH predicted the wrong item 67 times and unnecessary padding 31 times.

Those 98 lines cluster under 32 openers in 14 modules. They are separate from the 98 readable codes. The rule was developed by examining these releases. Related observations and exploratory shuffles cannot supply a probability for a particular history.

The measurements are consistent with a shared development history. They cannot date a renaming, distinguish every direction of reuse, or establish authorship, intent, permission or access to a particular system.
