# Comparing three Lean releases

Why do 281 of 296 GRH import lists fall into alphabetical order when given the corresponding names from the anonymous Resolution project? This package lets you check the lists, measure the line breaks, follow individual name substitutions and recount the shared passages.

[Findings](FINDINGS.md) · [Methods and limitations](METHODS.md) · [Archive manifest](inputs.json) · [Scanner totals](reference/summary.json) · [Source checks](evidence/summary.json)

The inputs are the November GRH proof, the anonymous December 6 Resolution project and the December 12 collection of 41 arithmetic results (AAC). The Resolution project contains two versions of the characteristic-zero library. **Four library versions come from three releases.** The code reads Lean as text. It does not run Lean, check proof terms, identify authors or establish who had access to a repository.

## Start offline

Use Python 3.10 or later from this directory. No Python packages need installing. Substitute `python3` for `python` if needed.

```sh
python -B verify.py
python -B show.py imports 136851
python -B show.py block 2060 5
python -B show.py code w193103
python -B show.py gap 226601 141
python -B show.py piece 2
```

The first command checks the package digests, recalculates the core totals, repeats the import permutations and recounts the overlap from the selected placements. It also cross-checks the two reports. The remaining commands show one result at a time with archive paths and line references. The block example is GRH line 141 of `IsoInvariance.lean`, which measures 107 characters before substitution and 57 after.

## Check the source independently with Python

```sh
python -B reproduce.py --download-only
python -B review.py
python -B show.py --source code w193103
python -B show.py --source gap 226601 141
python -B show.py lines 226554 79 84
```

The download reads the URLs in [inputs.json](inputs.json), joins the GRH parts in order and verifies 23 archive lengths and SHA-256 hashes. Downloads total about 525 MB. If you already have the archives, put the assembled files under `inputs/` in your work directory and skip the download. Only `reproduce.py` can fetch archives. The other commands work offline.

[review.py](review.py) starts from archive bytes and the supplied fingerprint counts, candidate pairs and declaration locations. It independently selects file partners, reads literal import lines, checks indirect paths, remeasures every aligned block, tests the spelling predictions and reproduces the spacing forecasts. It checks every overlap placement against the source bytes and parser positions. It writes fresh tables in `review-*/` and compares them with [evidence/](evidence/).

Use `--source` before any lookup command to read the relevant archive members. The `lines` command always reads source. First access to a file late in a compressed archive may take several seconds.

## Rebuild the matches and check the source in one run

```sh
python -B reproduce.py --review
```

Use a C++20 compiler with its standard library. Put the compiler on `PATH` or set `CXX` to its executable. Allow about 4 GB of disk and 2 GB of memory. Add `--offline` to prohibit downloads. The scanner rebuilds the ten [reference tables](reference/) from the archives, including both sets of shuffle trials. The review uses those newly generated tables. A successful run checks both sets of outputs. The tables under `local/` are additional working files.

**Scope of the overlap recount.** The package includes the reviewed passage choices, duplicate decisions and parser positions in [selection/](selection/). It recalculates their weights and release totals. The original whole-corpus search, library exclusions and human adjudication of ambiguous passages are outside this replay. The resolution file matcher is rebuilt directly from the archives.

## Choose a work directory

All commands that access archives accept `--work PATH`. The default is `three-proof-work` in your home directory. Choose a directory outside this package. For example, with an existing cache next to this folder, run

```sh
python -B reproduce.py --work ../replay-cache --offline --review
python -B show.py --work ../replay-cache --source block 2060 5
```

Each rebuild creates a new `run-*/` directory. Interrupted downloads reuse verified archives. Move a damaged archive aside before retrying. No source archives are distributed here.

## Measure before comparing

```sh
python -B reproduce.py --offline --review --measure-only
python -B verify.py --run PATH_TO_RUN
```

Replace `PATH_TO_RUN` with the path to the printed `run-*` folder inside the work directory. The first command leaves `reference/`, `evidence/` and `SHA256SUMS` unread. It still uses the pinned input manifest and the reviewed overlap selection. To review an existing scanner result, use `python -B review.py --tables PATH_TO_RUN/results`. A standalone review without `--tables` uses `reference/`.

Run `python -B -m unittest -v` for offline tests. To create a local ZIP containing only the listed files, use `python -B bundle.py --zip ../three-proof-replay.zip`. The packager checks the manifest and refuses to replace an existing ZIP. Compare the ZIP digest through a trusted channel if you need to authenticate a copy. The enclosed checksums alone only detect changes relative to the enclosed manifest.
