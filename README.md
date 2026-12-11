# Lineage

Lineage compares an original codebase with another codebase and writes a similarity report. Each signal is scored and explained on its own. The report shows file and line spans on both sides.

It does not decide authorship, and it does not give legal advice.

> Lineage measures textual and structural similarity between two codebases and shows the evidence behind each score. Similarity can come from a shared specification, a standard algorithm, common idioms, generated code, a vendored library, or two independent implementations of the same idea. This report does not determine authorship, does not reach a legal conclusion, and is not legal advice.

## Install

Python 3.10 or newer.

```bash
pip install -e ".[dev]"
```

The only runtime dependency is Pygments.

## Compare

```bash
lineage compare ORIGINAL REWRITE -o report
```

`ORIGINAL` and `REWRITE` are local paths or git URLs. Optional `--rev-a` and `--rev-b` check out those revisions into a temporary clone. `-o report` writes `report.md`, `report.json`, and `report.html`.

```bash
lineage compare examples/original examples/renamed -o /tmp/lineage-renamed
lineage compare ./eval/projects/slug ./eval/projects/stats -o /tmp/lineage-different
lineage compare https://example.com/a.git https://example.com/b.git --rev-a v1.2.0 --rev-b main -o report
```

Other flags: `--no-timing`, `--include-vendored`, `--k`, `--window`, `--max-files` (default 800), `--max-file-bytes` (default 1_000_000).

Files under `vendor/`, `third_party/`, and similar directories are left out unless you pass `--include-vendored` or point the command at that directory itself. Generated files, minified bundles, lockfiles, and license files are left out. A leading license header is ignored for signals, and line numbers in the report still refer to the original files.

## How a score works

There is no single verdict. Each signal reports weighted Dice from 0 to 1, plus rewrite containment and original coverage when it has them.

- Dice near 0: that signal did not overlap.
- Dice near 1: the two sides look the same under that signal.
- Containment near 1: most of the rewrite's signal is also present in the original. A subset can have high containment and a lower Dice.

Bands are fixed labels for this version, not a decision threshold: low below 0.10, modest below 0.30, substantial below 0.60, high at or above 0.60. A missing score means the signal did not apply or did not have enough material.

### Token fingerprints

Winnowing over normalized tokens (Schleimer, Wilkerson, and Aiken, 2003). Default k is 15 and the window is 5. Inside each function, user-defined names become `ID0`, `ID1`, … in order of first appearance. Keywords and builtins stay as written. Whitespace and comments are dropped. String contents become `STR`. K-grams that are almost only literals and punctuation are dropped. Test files are not included. Reordering whole functions does not change the set. Reordering statements inside a function does.

### Structural similarity

Control shape: functions, branches, loops, assignments, calls. When both sides are mostly Python, the headline uses Python's grammar. Otherwise it uses a lexer approximation (indent depth in Python, brace depth elsewhere). That approximation is not a translation. It misses an algorithm rebuilt with different control flow, and short idiomatic shapes can still overlap; those are down-weighted. Cross-language scores are weaker than same-language scores. Tree-sitter is not used.

### Rare artifacts

Identifiers, string literals, comments, numbers, and a fixed list of known misspellings. Ordinary programming vocabulary, short numbers, and license text weigh little or nothing. Items that occur in many files are down-weighted again. Renamed identifiers do not overlap here; the token signal covers that.

### Test-case overlap

Distinctive literals inside test functions, and the set of those literals when a function has several. Ordinary fixtures (`{}`, `utf-8`, `0`, `1`, and similar) are ignored. Test files are excluded from the other signals so a shared test suite is not counted four times.

### Git history timing

Not a text-similarity score. Among file pairs that already have strong token alignment (containment at least 0.50 and at least 5 shared fingerprints), it asks how many rewrite files were introduced in one commit, with that commit adding at least 75% of the file, during a 180-day window after the original file's author date. No git history, or no strong alignment, means the signal was not computed. It is not reported as low similarity just because history is missing.

## Reports

- Markdown: summary table, metrics, and side-by-side excerpts.
- JSON (`schema_version` 1): the same content for other tools.
- HTML: a self-contained page. Open it in a browser. It does not load remote assets. Regions are shown in two panes with the original line numbers.

## Evaluation

`eval/RESULTS.md` and `eval/results.json` are the measured numbers for the v1 eval set. `eval/results_heldout.json` is a separate set, built from the rules in `eval/HELDOUT.md`. Labels were assigned from how each pair was built, before scores were read. AUC is only a description of that set: the chance a labeled-positive score beats a labeled-independent score. Ties count as 0.5.

It does not decide authorship. Similarity can come from a shared specification, a standard algorithm, common idioms, generated code, a vendored library, or two independent implementations of the same idea. This report does not determine authorship, does not reach a legal conclusion, and is not legal advice.

Bands are fixed labels for this version, not a decision threshold: low below 0.10, modest below 0.30, substantial below 0.60, high at or above 0.60. The held-out set does not change those bands.

<!-- eval-results:start -->
The held-out numbers are lower than v1. On v1, full AUC is 1.000 for token fingerprints, structural, rare artifacts, and test cases. There are only 6 positive pairs and 5 negative pairs. A simple token-set Jaccard baseline (AUC 0.867) beat the token fingerprints signal (0.700) and the structural signal (0.733). Only rare artifacts (0.900) edged past that baseline. Three documented same-lineage pairs scored below 0.60 on token fingerprints, structural, and rare artifacts: `appdirs_1.4.4_vs_platformdirs_4.0.0`, `blessings_1.7_vs_blessed_1.20.0`, and `pyjwt_2.9.0_vs_python_jose_3.3.0`.

### v1

Numbers below are formatted from `eval/results.json`.

On that set (21 full positives, 12 independent pairs for token fingerprints):

| Signal | Full AUC | Full min / median / max | Independent min / median / max |
| --- | ---: | --- | --- |
| Token fingerprints | 1.000 | 0.135 / 1.000 / 1.000 | 0.000 / 0.000 / 0.014 |
| Structural | 1.000 | 0.751 / 1.000 / 1.000 | 0.000 / 0.013 / 0.116 |
| Rare artifacts | 1.000 | 0.677 / 1.000 / 1.000 | 0.000 / 0.007 / 0.050 |
| Test cases | 1.000 | 0.698 / 1.000 / 1.000 | 0.000 / 0.000 / 0.028 |

The lowest full-positive token score is 0.135 on `tomli_2.0.1_vs_graingert_fork`. graingert/tomli is a fork that was behind hukkin/tomli and not ahead of tag 2.0.1. On that pair, structural is 0.751, artifacts are 0.732, and tests are 0.698.

Vendored pair `tomli_2.0.1_vs_cpython_3.11.9_tomllib`: tokens 0.994, structural 1.000, artifacts 0.991, tests n/a. CPython 3.11 Lib/tomllib is tomli 2.0.1 incorporated under the MIT license, with small adaptations.

Adjacent releases `tomli_2.0.1_vs_tomli_2.0.2`: tokens 0.978, structural 0.984, artifacts 0.981, tests n/a. Adjacent releases of the same MIT library.

Same-specification independent pair `tomli_vs_uiri_toml`: tokens 0.000, structural 0.008, artifacts 0.013, tests 0.028. Independent MIT TOML libraries (tomli and uiri/toml).

Keeping 70%, 40%, and 20% of slug's functions scores token Dice 0.685, 0.391, and 0.164, with rewrite containment 1.000, 1.000, and 1.000.

The Python-to-JavaScript port `slug_vs_slug_js`: tokens 0.000, structural 0.244, artifacts 0.584, tests 0.762. Hand port of the slug helper from Python to JavaScript. Strings and the typo are kept.

Independent pairs at or above 0.30: token fingerprints none; structural none; rare artifacts none; test cases none.

The highest independent structural score is 0.116 on `ring_vs_queue`. Ring buffer versus linked queue.

### Held-out

Numbers below are formatted from `eval/results_heldout.json`.
This set is separate from v1. The 0.10 / 0.30 / 0.60 bands were not changed from it.
It does not decide authorship.

JPlag was not tried. Its license is GPL-3.0, which is not compatible with this MIT project, so it was not installed.

#### Lineage signals

| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |
| --- | ---: | --- | --- |
| Token fingerprints | 0.700 | 0.000 / 0.488 / 1.000 (6) | 0.000 / 0.001 / 0.036 (5) |
| Structural | 0.733 | 0.011 / 0.511 / 1.000 (6) | 0.007 / 0.016 / 0.130 (5) |
| Rare artifacts | 0.900 | 0.049 / 0.545 / 1.000 (6) | 0.015 / 0.021 / 0.165 (5) |
| Test cases | n/a | n/a / n/a / n/a (0) | 0.007 / 0.007 / 0.007 (1) |

A same-lineage label records a documented fork or derivation. It is not a promise of a near-duplicate.
Test-case AUC is not defined for this set (0 full-positive scores, 1 independent score). The held-out paths are library directories, so a side with no test file has no test score.

- **Token fingerprints** independent ≥ 0.30: none.
- **Token fingerprints** full-positive < 0.60: `appdirs_1.4.4_vs_platformdirs_4.0.0`, `blessings_1.7_vs_blessed_1.20.0`, `pyjwt_2.9.0_vs_python_jose_3.3.0`.
- **Structural** independent ≥ 0.30: none.
- **Structural** full-positive < 0.60: `appdirs_1.4.4_vs_platformdirs_4.0.0`, `blessings_1.7_vs_blessed_1.20.0`, `pyjwt_2.9.0_vs_python_jose_3.3.0`.
- **Rare artifacts** independent ≥ 0.30: none.
- **Rare artifacts** full-positive < 0.60: `appdirs_1.4.4_vs_platformdirs_4.0.0`, `blessings_1.7_vs_blessed_1.20.0`, `pyjwt_2.9.0_vs_python_jose_3.3.0`.
- **Test cases** independent ≥ 0.30: none.
- **Test cases** full-positive < 0.60: none.

#### Baselines on the same pairs

| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |
| --- | ---: | --- | --- |
| Token-set Jaccard | 0.867 | 0.169 / 0.678 / 1.000 (6) | 0.142 / 0.199 / 0.290 (5) |
| difflib ratio | 0.767 | 0.006 / 0.516 / 1.000 (6) | 0.005 / 0.009 / 0.033 (5) |

Token-set Jaccard is the Jaccard index of the identifier and integer sets.
difflib ratio is `SequenceMatcher.ratio` on the same non-test source,
with the leading license header left out.

| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| resolvelib_1.2.1_vs_pip_26.3.1 | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 |
| pyproject_hooks_1.3.3_vs_pip_26.3.1 | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 |
| appdirs_1.4.4_vs_platformdirs_4.0.0 | same_lineage | 0.000 | 0.011 | 0.103 | n/a | 0.363 | 0.034 |
| blessings_1.7_vs_blessed_1.20.0 | same_lineage | 0.008 | 0.013 | 0.049 | n/a | 0.169 | 0.006 |
| pyjwt_2.9.0_vs_python_jose_3.3.0 | same_lineage | 0.000 | 0.071 | 0.104 | n/a | 0.242 | 0.008 |
| resolvelib_1.2.0_vs_1.2.1 | adjacent_release | 0.968 | 0.950 | 0.986 | n/a | 0.994 | 0.997 |
| semver_3.0.2_vs_semantic_version_2.10.0 | independent | 0.001 | 0.016 | 0.017 | n/a | 0.199 | 0.005 |
| pyiso8601_1.1.0_vs_isodate_0.6.1 | independent | 0.000 | 0.007 | 0.021 | 0.007 | 0.145 | 0.017 |
| webcolors_24.8.0_vs_colour_0.1.5 | independent | 0.000 | 0.012 | 0.165 | n/a | 0.142 | 0.006 |
| python_ulid_3.0.0_vs_ulid_py_1.1.0 | independent | 0.036 | 0.130 | 0.048 | n/a | 0.290 | 0.033 |
| mistune_3.4.0_vs_markdown2_2.5.6 | independent | 0.001 | 0.070 | 0.015 | n/a | 0.199 | 0.009 |

### Held-out v2

Numbers below are formatted from `eval/results_heldout_v2.json`.
This set is separate from v1 and from the first held-out set.
The 0.10 / 0.30 / 0.60 bands were not changed. v1 did not justify a change.
It does not decide authorship.

Equal-weight mean of token fingerprints, structural similarity, rare artifacts, test cases, and token-set Jaccard. A missing score is left out and the mean uses only the values that exist. difflib stays a baseline and is not mixed in. The weights were fixed from the v1 set, where a reorganized fork can keep names, structure, and artifacts while token fingerprints fall. Bands were not changed.

#### Old signals

| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |
| --- | ---: | --- | --- |
| Token fingerprints | 0.996 | 0.002 / 1.000 / 1.000 (16) | 0.000 / 0.000 / 0.004 (15) |
| Structural | 0.996 | 0.050 / 1.000 / 1.000 (16) | 0.000 / 0.019 / 0.062 (15) |
| Rare artifacts | 1.000 | 0.108 / 1.000 / 1.000 (16) | 0.003 / 0.026 / 0.057 (15) |
| Test cases | n/a | 1.000 / 1.000 / 1.000 (1) | n/a / n/a / n/a (0) |

#### Combined score

| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |
| --- | ---: | --- | --- |
| Combined | 1.000 | 0.105 / 1.000 / 1.000 (16) | 0.024 / 0.058 / 0.097 (15) |

#### Baselines

| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |
| --- | ---: | --- | --- |
| Token-set Jaccard | 0.996 | 0.260 / 1.000 / 1.000 (16) | 0.079 / 0.198 / 0.272 (15) |
| difflib ratio | 1.000 | 0.038 / 1.000 / 1.000 (16) | 0.002 / 0.009 / 0.014 (15) |

Held-out v2 is mostly vendored copies, 13 of the 16 positive pairs, and difflib ratio scores AUC 1.000 on it. The set shows that Lineage separates near-verbatim copies. It says little about rewrites. That was the hard case in the first held-out set, where the scored signal AUCs were 0.700, 0.733, and 0.900. The margin here is thin: the lowest combined score on a same-lineage pair is 0.105 (newspaper4k vs newspaper), and the highest combined score on an independent pair is 0.097.

| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib | Combined |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| jaraco_context_5.3.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| jaraco_functools_4.0.1_vs_setuptools | vendored_copy | 0.681 | 1.000 | 0.887 | n/a | 0.938 | 0.896 | 0.877 |
| jaraco_text_3.12.1_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| jaraco_collections_5.1.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| zipp_3.19.2_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| inflect_7.3.1_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| backports_tarfile_1.2.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| packaging_24.1_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| wheel_0.43.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| importlib_metadata_8.0.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| importlib_resources_6.4.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| typeguard_4.3.0_vs_setuptools | vendored_copy | 1.000 | 1.000 | 1.000 | n/a | 1.000 | 1.000 | 1.000 |
| more_itertools_10.3.0_vs_setuptools | vendored_copy | 0.810 | 1.000 | 0.984 | n/a | 0.980 | 0.931 | 0.944 |
| queues_jezdez_vs_mcroydon | same_lineage | 0.353 | 0.728 | 0.887 | n/a | 0.911 | 0.924 | 0.720 |
| pylsp_jsonrpc_1.1.2_vs_palantir_0.4.0 | same_lineage | 0.624 | 0.735 | 0.947 | n/a | 0.937 | 0.953 | 0.811 |
| newspaper4k_0.9.6_vs_newspaper_0.0.9 | same_lineage | 0.002 | 0.050 | 0.108 | n/a | 0.260 | 0.038 | 0.105 |
| requests_2.32.3_vs_httpx_0.27.2 | independent | 0.004 | 0.062 | 0.049 | n/a | 0.272 | 0.011 | 0.097 |
| jsonschema_4.23.0_vs_fastjsonschema_2.20.0 | independent | 0.000 | 0.013 | 0.038 | n/a | 0.237 | 0.003 | 0.072 |
| schema_0.7.5_vs_voluptuous_0.15.2 | independent | 0.002 | 0.008 | 0.014 | n/a | 0.203 | 0.013 | 0.056 |
| xmltodict_0.14.2_vs_untangle_1.2.1 | independent | 0.000 | 0.000 | 0.057 | n/a | 0.201 | 0.007 | 0.064 |
| cssselect_1.2.0_vs_cssselect2_0.7.0 | independent | 0.000 | 0.018 | 0.022 | n/a | 0.254 | 0.010 | 0.074 |
| markdown_it_py_3.0.0_vs_mistletoe_1.4.0 | independent | 0.001 | 0.031 | 0.027 | n/a | 0.226 | 0.004 | 0.071 |
| schedule_1.2.2_vs_apscheduler_3.10.4 | independent | 0.000 | 0.019 | 0.009 | n/a | 0.175 | 0.012 | 0.051 |
| dotenv_1.0.1_vs_envparse | independent | 0.000 | 0.000 | 0.028 | n/a | 0.194 | 0.014 | 0.055 |
| click_8.1.7_vs_docopt_0.6.2 | independent | 0.000 | 0.013 | 0.003 | n/a | 0.079 | 0.003 | 0.024 |
| simplejson_3.19.3_vs_ujson_5.10.0 | independent | 0.002 | 0.014 | 0.054 | n/a | 0.140 | 0.002 | 0.053 |
| peewee_3.17.6_vs_pony_0.7.17 | independent | 0.001 | 0.050 | 0.026 | n/a | 0.154 | 0.009 | 0.058 |
| loguru_0.7.2_vs_structlog_24.4.0 | independent | 0.001 | 0.021 | 0.029 | n/a | 0.225 | 0.009 | 0.069 |
| tqdm_4.66.5_vs_alive_progress_3.1.5 | independent | 0.000 | 0.027 | 0.017 | n/a | 0.198 | 0.007 | 0.061 |
| dateutil_2.9.0_vs_arrow_1.3.0 | independent | 0.000 | 0.030 | 0.016 | n/a | 0.166 | 0.006 | 0.053 |
| jellyfish_1.1.0_vs_rapidfuzz_3.9.7 | independent | 0.000 | 0.044 | 0.012 | n/a | 0.088 | 0.010 | 0.036 |
<!-- eval-results:end -->

Held-out repositories are listed with URL, commit, and license in `eval/HELDOUT.md`. Those rules were fixed before that set was scored. Clones and downloads go only to `eval/cache/`, which is not committed.

Regenerate the v1 snapshot with:

```bash
python eval/run_eval.py --fetch
```

Score the held-out set with:

```bash
python eval/run_eval.py --heldout
```

Score held-out v2 with:

```bash
python eval/run_eval.py --heldout-v2
```

`python eval/render_readme.py` rewrites the tables above from the JSON files. `python eval/render_readme.py --check` fails if the README and the JSON disagree.

`--fetch` clones the permissive repositories listed for v1 and downloads CPython's vendored `tomllib` files. Those third-party trees are cached under `eval/cache/` and are not committed. The synthetic half does not need a network connection. `tests/test_eval_synthetic.py` checks that the synthetic separation still holds.

## Tests

```bash
pytest
ruff check src tests eval/run_eval.py eval/render_readme.py eval/heldout_v2.py
mypy src
python eval/render_readme.py --check
```

GitHub Actions runs those commands on Python 3.10 and 3.12 (`.github/workflows/ci.yml`).

Covered: tokenization, winnowing, structural hashes, rarity weights, the boilerplate filter, report rendering, the CLI (including a local `--rev-a` / `--rev-b` checkout), an end-to-end fixture, the synthetic eval lock, the baseline metrics, and the held-out source list.

## Limits

- Token fingerprints are same-language. A translation will not score high on that signal.
- Structural comparison across languages is a shared vocabulary of control events, not a semantic translation. One hand port is in the eval. Its scores are in the evaluation tables.
- Python grammar shapes are used only when the file parses. Other languages use the lexer approximation.
- Statement reordering inside a function changes token fingerprints. Whole-function reordering does not.
- Renames of keywords, builtins, or dunder names are not normalized away. Renames of user-defined names are.
- The known-misspelling list is a fixed set, not a general spellchecker.
- Repositories larger than 800 source files are truncated, and the report says so.
- Timing was measured on two synthetic histories. The real repositories in the eval were shallow clones or downloaded files, so timing was not part of those pairs.
- Bands were chosen before looking at any particular dispute. They are labels for reading a report.

## License

MIT. Copyright (c) 2026 Kaung (https://github.com/KaungMyatNaing9). See `LICENSE`.
