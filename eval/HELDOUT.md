# Held-out set

Rules for a second evaluation set. This file was written before that set was scored. It records how each pair was built. It does not record scores.

Lineage does not decide authorship. A same-lineage or vendored label is a documented relationship between two public projects. An independent label means the two projects were developed separately. They may still solve the same problem or implement the same specification. Similarity is not a determination of authorship, not a legal conclusion, and not legal advice.

## Rules fixed before scoring

1. This set does not reuse a repository from the v1 set. Those URLs are `hukkin/tomli`, `python/cpython`, `graingert/tomli`, `uiri/toml`, `sdispater/tomlkit`, `hukkin/tomli-w`, `pytest-dev/iniconfig`, and `benjaminp/six`. The synthetic projects under `eval/projects/` are not reused either.
2. No pair is a live dispute, and no pair is included because someone has accused an author of copying. Forks and vendored copies here are ones the projects themselves document.
3. Labels below were assigned from READMEs, changelogs, and `vendor.txt` pins. They are not assigned from a similarity score.
4. Licenses are permissive and were read from the pinned tree (or from the license text in `setup.py` / the package header when that tag has no top-level license file): MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, or ISC.
5. Every repository is listed with its URL, the commit that was pinned, and its license. A tag name is the requested revision. The commit is what must be measured.
6. Source is cloned or downloaded only into `eval/cache/`. That directory is gitignored. Third-party source is not committed and is not republished.
7. Small repositories are shallow-cloned at the tag (`git clone --depth 1 --branch <tag>`). The clone is kept only if `git rev-parse HEAD` equals the commit in this file. pip is not cloned in full: only the two vendored package directories named below are downloaded at the pinned commit.
8. The compared path is the library package or module in that tree. Tests, docs, and packaging files outside that path are not the pair. `blessings/tests.py` is the test module, so the blessings side is `blessings/__init__.py`.
9. The positive class for AUC is the same full-positive kinds the v1 token summary uses: `vendored_copy`, `same_lineage`, and `adjacent_release` (plus synthetic edit kinds, which this set does not contain). The negative class is `independent`. A missing score is left out of the min, median, max, and AUC, as in v1.
10. `resolvelib` 1.2.1 is one side of the vendored pair and one side of the adjacent-release pair. pip hosts two vendored pairs. Pairs in this set are not independent samples. AUC describes this set only.
11. Bands stay at the v1 labels in `src/lineage/models.py`: low below 0.10, modest below 0.30, substantial below 0.60, high at or above 0.60. This set is not a reason to change them. Held-out AUC and min / median / max are reported separately from v1.
12. After this list was frozen, the existing scorer is run once (`python eval/run_eval.py --heldout`) and the output is written to `eval/results_heldout.json`. The pair list in this file is not edited from those scores.

## Baselines fixed before scoring

On the same pairs, after the library files are chosen:

- **Token-set Jaccard.** Identifiers matching `[A-Za-z_][A-Za-z0-9_]*` and integers matching `\d+`, as a set, over the non-test source Lineage reads. The leading license header Lineage already skips is left out. The score is `|intersection| / |union|`.
- **difflib ratio.** `difflib.SequenceMatcher(a=left, b=right).ratio()` on that same text. Files are sorted by relative path and joined with newlines. `SequenceMatcher` keeps its default autojunk behavior.
- **JPlag was not tried.** JPlag is GPL-3.0. That license is not compatible with this MIT project, so JPlag was not installed.

## Pairs

| Pair | Kind | Left | Right | Why this label |
| --- | --- | --- | --- | --- |
| `resolvelib_1.2.1_vs_pip_26.3.1` | vendored_copy | sarugaku/resolvelib `1.2.1` `src/resolvelib` | pypa/pip `26.3.1` `src/pip/_vendor/resolvelib` | `src/pip/_vendor/vendor.txt` at that pip tag pins `resolvelib==1.2.1`. |
| `pyproject_hooks_1.3.3_vs_pip_26.3.1` | vendored_copy | pypa/pyproject-hooks `v1.3.3` `src/pyproject_hooks` | pypa/pip `26.3.1` `src/pip/_vendor/pyproject_hooks` | The same `vendor.txt` pins `pyproject-hooks==1.3.3`. |
| `appdirs_1.4.4_vs_platformdirs_4.0.0` | same_lineage | ActiveState/appdirs `1.4.4` `appdirs.py` | platformdirs/platformdirs `4.0.0` `src/platformdirs` | The platformdirs 4.0.0 README calls the project a friendly fork of ActiveState appdirs and calls appdirs this package's ancestor. |
| `blessings_1.7_vs_blessed_1.20.0` | same_lineage | erikrose/blessings `1.7` `blessings/__init__.py` | jquast/blessed `1.20.0` `blessed` | The blessed 1.20.0 README says blessed is a fork of erikrose/blessings. |
| `pyjwt_2.9.0_vs_python_jose_3.3.0` | same_lineage | jpadilla/pyjwt `2.9.0` `jwt` | mpdavis/python-jose `3.3.0` `jose` | The python-jose 3.3.0 README says the library was originally based heavily on PyJWT. |
| `resolvelib_1.2.0_vs_1.2.1` | adjacent_release | sarugaku/resolvelib `1.2.0` `src/resolvelib` | sarugaku/resolvelib `1.2.1` `src/resolvelib` | The 1.2.1 changelog lists 1.2.1 and then 1.2.0. Those are the only `1.2` tags. |
| `semver_3.0.2_vs_semantic_version_2.10.0` | independent | python-semver/python-semver `3.0.2` `src/semver` | rbarrois/python-semanticversion `2.10.0` `semantic_version` | Separate libraries. Both implement Semantic Versioning 2.0.0 (`semver.org`). Neither README describes the other as a fork. |
| `pyiso8601_1.1.0_vs_isodate_0.6.1` | independent | micktwomey/pyiso8601 `1.1.0` `iso8601` | gweis/isodate `0.6.1` `src/isodate` | Separate ISO 8601 parsers. Neither README names the other project. |
| `webcolors_24.8.0_vs_colour_0.1.5` | independent | ubernostrum/webcolors `24.8.0` `src/webcolors` | vaab/colour `0.1.5` `colour.py` | Separate libraries for HTML and CSS color values. Neither README names the other project. |
| `python_ulid_3.0.0_vs_ulid_py_1.1.0` | independent | mdomke/python-ulid `3.0.0` `ulid` | ahawker/ulid `v1.1.0` `ulid` | Separate implementations of the ULID specification (`github.com/alizain/ulid`). Neither README names the other project. |
| `mistune_3.4.0_vs_markdown2_2.5.6` | independent | lepture/mistune `v3.4.0` `src/mistune` | trentm/python-markdown2 `2.5.6` `lib/markdown2.py` | Separate Markdown parsers. The mistune README benchmarks markdown2 as another parser. |

## Sources

Cloned or downloaded into `eval/cache/` only. Not committed.

| Name | URL | Revision | Commit | License |
| --- | --- | --- | --- | --- |
| `resolvelib-1.2.0` | https://github.com/sarugaku/resolvelib | `1.2.0` | `50f221ba803f6c127b6e20ff2c9a4470524e1239` | ISC |
| `resolvelib-1.2.1` | https://github.com/sarugaku/resolvelib | `1.2.1` | `982d9f7daefbeca5a7feaac46ad09234ddefe2f5` | ISC |
| `pyproject-hooks-1.3.3` | https://github.com/pypa/pyproject-hooks | `v1.3.3` | `184c9f56a87ede1276a5b33f5024204adb792cd2` | MIT |
| `pip-26.3.1` | https://github.com/pypa/pip | `26.3.1` | `b95c41a579e8dd1cbe06fd2ecd290599acd77d08` | MIT |
| `platformdirs-4.0.0` | https://github.com/platformdirs/platformdirs | `4.0.0` | `3935ea2cb801ae4a8a75da73bd49e52e0daaa01d` | MIT |
| `appdirs-1.4.4` | https://github.com/ActiveState/appdirs | `1.4.4` | `7af32e0b1fe57070ae8b5a717cdaebc094449518` | MIT |
| `blessed-1.20.0` | https://github.com/jquast/blessed | `1.20.0` | `d404d8ccde9ba900bc968c1213b915a691581603` | MIT |
| `blessings-1.7` | https://github.com/erikrose/blessings | `1.7` | `a6be73029a1329ac927628cdca17e109c4bd902f` | MIT |
| `semver-3.0.2` | https://github.com/python-semver/python-semver | `3.0.2` | `ec9348aefd8e9f287f451fcf2e837621a40e3ca4` | BSD-3-Clause |
| `semantic-version-2.10.0` | https://github.com/rbarrois/python-semanticversion | `2.10.0` | `e49b5b065b845cd7798c0219e0fa8986c75f6a4a` | BSD-2-Clause |
| `pyiso8601-1.1.0` | https://github.com/micktwomey/pyiso8601 | `1.1.0` | `e3b4ed3deb40bdff78339281590a841d14811ee0` | MIT |
| `isodate-0.6.1` | https://github.com/gweis/isodate | `0.6.1` | `4f36d7e6f6adee4c1ec719bb9beb035df4a7d76c` | BSD-3-Clause |
| `webcolors-24.8.0` | https://github.com/ubernostrum/webcolors | `24.8.0` | `ec0702e3d9e9a2b1d5e2ed53c82668b45f601626` | BSD-3-Clause |
| `colour-0.1.5` | https://github.com/vaab/colour | `0.1.5` | `11f138eb7841d2045160b378a2eec0c2321144c0` | BSD-2-Clause |
| `python-ulid-3.0.0` | https://github.com/mdomke/python-ulid | `3.0.0` | `1f1a9e19f740b91c78f00e62de6983376f90ab41` | MIT |
| `ulid-py-1.1.0` | https://github.com/ahawker/ulid | `v1.1.0` | `c07998bd51ec06d557172975385aa188abb91a6d` | Apache-2.0 |
| `pyjwt-2.9.0` | https://github.com/jpadilla/pyjwt | `2.9.0` | `868cf4ab2ca5a0a39da40e5a14dd740b203662b2` | MIT |
| `python-jose-3.3.0` | https://github.com/mpdavis/python-jose | `3.3.0` | `e5fcca27712c0ebdeb55d3c3cdad1c6e0f708ac3` | MIT |
| `mistune-3.4.0` | https://github.com/lepture/mistune | `v3.4.0` | `f19057fdf339affb61ca63c7fe28df7a951ec588` | BSD-3-Clause |
| `markdown2-2.5.6` | https://github.com/trentm/python-markdown2 | `2.5.6` | `601effaed103ad0bcb4c4a3e34223a83205284d7` | MIT |

`pip-26.3.1` is the pip repository license (MIT). Only `src/pip/_vendor/resolvelib` and `src/pip/_vendor/pyproject_hooks` are downloaded. Those directories keep the upstream ISC and MIT licenses. Tag `0.6.1` of isodate has no top-level license file; the BSD-3-Clause text is in `setup.py` and `src/isodate/__init__.py`.
