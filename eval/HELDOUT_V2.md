# Held-out set v2

Rules for a second held-out set. This file was written before that set was scored. It does not record scores.

Lineage does not decide authorship. A vendored-copy or same-lineage label is a documented relationship. An independent label means the projects were developed separately. They may still solve the same problem. Similarity is not a determination of authorship, not a legal conclusion, and not legal advice.

The earlier held-out set in `eval/HELDOUT.md` was already scored. It is not used to choose the combined score. That score was fixed from the v1 set alone.

## What the printed scores show

This note was added after the one scoring run. It does not change the pairs, the weights, or the bands.

Held-out v2 is mostly vendored copies, 13 of the 16 positive pairs, and difflib ratio scores AUC 1.000 on it. The set shows that Lineage separates near-verbatim copies. It says little about rewrites. That was the hard case in the first held-out set, where the scored signal AUCs were 0.700, 0.733, and 0.900. The margin here is thin: the lowest combined score on a same-lineage pair is 0.105 (newspaper4k vs newspaper), and the highest combined score on an independent pair is 0.097.

## Rules fixed before scoring

1. This set does not reuse a repository from v1 or from `eval/HELDOUT.md`.
2. No pair is a live dispute, and no pair is included because someone has accused an author of copying.
3. Vendored-copy labels come from the `.dist-info` version pins under `setuptools/_vendor` at setuptools 75.3.0. Same-lineage labels come from a project's own description or README. Independent labels mean neither side's documentation describes the other as a fork.
4. Licenses were read from the pinned tree: MIT, BSD-3-Clause, Apache-2.0, or a dual MIT/AFL or Apache/BSD grant.
5. Every repository is listed with its URL, commit, and license. Clones and downloads go only into `eval/cache/`, which is not committed.
6. setuptools is not cloned in full. Only the vendored directories named on that source are downloaded at the pinned commit.
7. The compared path is the library package or module, chosen from the repository layout.
8. Same-lineage here means a documented vendored copy or a documented fork. There are 13 vendored copies and 3 forks (16 pairs), and 15 independent pairs.
9. AUC uses those vendored and fork pairs as the positive class and `independent` as the negative class. A missing score is left out of the min, median, max, and AUC.
10. The combined score is the equal-weight mean of token fingerprints, structural similarity, rare artifacts, test cases, and token-set Jaccard. Missing scores are left out. difflib is reported as a baseline and is not part of the mean. Those weights were fixed from v1, where the mean had AUC 1.000, full minimum 0.616, and independent maximum 0.092. v1 did not justify changing the 0.10 / 0.30 / 0.60 bands, so the bands stay as they are.
11. After this list was frozen, the scorer runs once (`python eval/run_eval.py --heldout-v2`) and writes `eval/results_heldout_v2.json`. The pair list is not edited from those scores.
12. JPlag was not tried. Its license is GPL-3.0, which is not compatible with this MIT project.

## Pairs

| Pair | Kind | Left path | Right path | Why this label |
| --- | --- | --- | --- | --- |
| `jaraco_context_5.3.0_vs_setuptools` | vendored_copy | `jaraco-context-5.3.0` `jaraco/context.py` | `setuptools-75.3.0` `setuptools/_vendor/jaraco/context.py` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `jaraco_functools_4.0.1_vs_setuptools` | vendored_copy | `jaraco-functools-4.0.1` `jaraco/functools` | `setuptools-75.3.0` `setuptools/_vendor/jaraco/functools` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `jaraco_text_3.12.1_vs_setuptools` | vendored_copy | `jaraco-text-3.12.1` `jaraco/text` | `setuptools-75.3.0` `setuptools/_vendor/jaraco/text` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `jaraco_collections_5.1.0_vs_setuptools` | vendored_copy | `jaraco-collections-5.1.0` `jaraco/collections` | `setuptools-75.3.0` `setuptools/_vendor/jaraco/collections` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `zipp_3.19.2_vs_setuptools` | vendored_copy | `zipp-3.19.2` `zipp` | `setuptools-75.3.0` `setuptools/_vendor/zipp` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `inflect_7.3.1_vs_setuptools` | vendored_copy | `inflect-7.3.1` `inflect` | `setuptools-75.3.0` `setuptools/_vendor/inflect` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `backports_tarfile_1.2.0_vs_setuptools` | vendored_copy | `backports-tarfile-1.2.0` `backports/tarfile` | `setuptools-75.3.0` `setuptools/_vendor/backports/tarfile` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `packaging_24.1_vs_setuptools` | vendored_copy | `packaging-24.1` `src/packaging` | `setuptools-75.3.0` `setuptools/_vendor/packaging` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `wheel_0.43.0_vs_setuptools` | vendored_copy | `wheel-0.43.0` `src/wheel` | `setuptools-75.3.0` `setuptools/_vendor/wheel` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `importlib_metadata_8.0.0_vs_setuptools` | vendored_copy | `importlib-metadata-8.0.0` `importlib_metadata` | `setuptools-75.3.0` `setuptools/_vendor/importlib_metadata` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `importlib_resources_6.4.0_vs_setuptools` | vendored_copy | `importlib-resources-6.4.0` `importlib_resources` | `setuptools-75.3.0` `setuptools/_vendor/importlib_resources` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `typeguard_4.3.0_vs_setuptools` | vendored_copy | `typeguard-4.3.0` `src/typeguard` | `setuptools-75.3.0` `setuptools/_vendor/typeguard` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `more_itertools_10.3.0_vs_setuptools` | vendored_copy | `more-itertools-10.3.0` `more_itertools` | `setuptools-75.3.0` `setuptools/_vendor/more_itertools` | setuptools 75.3.0 vendors this release. The pin is the matching .dist-info directory name under setuptools/_vendor. |
| `queues_jezdez_vs_mcroydon` | same_lineage | `queues-mcroydon` `queues` | `queues-jezdez` `queues` | The jezdez/queues description calls the project a friendly fork of Matt Croydon's queues library. |
| `pylsp_jsonrpc_1.1.2_vs_palantir_0.4.0` | same_lineage | `palantir-jsonrpc-0.4.0` `pyls_jsonrpc` | `pylsp-jsonrpc-1.1.2` `pylsp_jsonrpc` | The python-lsp-jsonrpc description calls the project a fork of python-jsonrpc-server. |
| `newspaper4k_0.9.6_vs_newspaper_0.0.9` | same_lineage | `newspaper-0.0.9` `newspaper` | `newspaper4k-0.9.6` `newspaper` | The newspaper4k README says the project grew from a fork of newspaper3k by codelucas. |
| `requests_2.32.3_vs_httpx_0.27.2` | independent | `requests-2.32.3` `src/requests` | `httpx-0.27.2` `httpx` | Separate HTTP client libraries. Neither README describes the other as a fork. |
| `jsonschema_4.23.0_vs_fastjsonschema_2.20.0` | independent | `jsonschema-4.23.0` `jsonschema` | `fastjsonschema-2.20.0` `fastjsonschema` | Separate implementations of JSON Schema. |
| `schema_0.7.5_vs_voluptuous_0.15.2` | independent | `schema-0.7.5` `schema.py` | `voluptuous-0.15.2` `voluptuous` | Separate data-validation libraries. |
| `xmltodict_0.14.2_vs_untangle_1.2.1` | independent | `xmltodict-0.14.2` `xmltodict.py` | `untangle-1.2.1` `untangle.py` | Separate libraries that turn XML into Python values. |
| `cssselect_1.2.0_vs_cssselect2_0.7.0` | independent | `cssselect-1.2.0` `cssselect` | `cssselect2-0.7.0` `cssselect2` | Separate CSS selector implementations. |
| `markdown_it_py_3.0.0_vs_mistletoe_1.4.0` | independent | `markdown-it-py-3.0.0` `markdown_it` | `mistletoe-1.4.0` `mistletoe` | Separate Markdown parsers. |
| `schedule_1.2.2_vs_apscheduler_3.10.4` | independent | `schedule-1.2.2` `schedule` | `apscheduler-3.10.4` `apscheduler` | Separate job-scheduling libraries. |
| `dotenv_1.0.1_vs_envparse` | independent | `dotenv-1.0.1` `src/dotenv` | `envparse` `envparse.py` | Separate helpers for reading configuration from the environment. |
| `click_8.1.7_vs_docopt_0.6.2` | independent | `click-8.1.7` `src/click` | `docopt-0.6.2` `docopt.py` | Separate command-line interface libraries. |
| `simplejson_3.19.3_vs_ujson_5.10.0` | independent | `simplejson-3.19.3` `simplejson` | `ujson-5.10.0` `python` | Separate JSON encoder/decoder libraries. |
| `peewee_3.17.6_vs_pony_0.7.17` | independent | `peewee-3.17.6` `peewee.py` | `pony-0.7.17` `pony` | Separate object-relational mappers. |
| `loguru_0.7.2_vs_structlog_24.4.0` | independent | `loguru-0.7.2` `loguru` | `structlog-24.4.0` `src/structlog` | Separate logging libraries. |
| `tqdm_4.66.5_vs_alive_progress_3.1.5` | independent | `tqdm-4.66.5` `tqdm` | `alive-progress-3.1.5` `alive_progress` | Separate progress-bar libraries. |
| `dateutil_2.9.0_vs_arrow_1.3.0` | independent | `dateutil-2.9.0` `src/dateutil` | `arrow-1.3.0` `arrow` | Separate date and time libraries. |
| `jellyfish_1.1.0_vs_rapidfuzz_3.9.7` | independent | `jellyfish-1.1.0` `python/jellyfish` | `rapidfuzz-3.9.7` `src/rapidfuzz` | Separate string-similarity libraries. The compared paths are the Python packages. |

## Sources

Cloned or downloaded into `eval/cache/` only. Not committed.

| Name | URL | Revision | Commit | License |
| --- | --- | --- | --- | --- |
| `setuptools-75.3.0` | https://github.com/pypa/setuptools | `v75.3.0` | `d8da7dfaa0cef4a69ee21d9406391651c4dc5ce4` | MIT |
| `jaraco-context-5.3.0` | https://github.com/jaraco/jaraco.context | `v5.3.0` | `e0e9224b3dbe6520c986bf41820f882160dd55ab` | MIT |
| `jaraco-functools-4.0.1` | https://github.com/jaraco/jaraco.functools | `v4.0.1` | `a6260038fe2d1fdd66468bee670798af0c8e453b` | MIT |
| `jaraco-text-3.12.1` | https://github.com/jaraco/jaraco.text | `v3.12.1` | `6c38804da50242fe860467aae5d3a25ee0d14df0` | MIT |
| `jaraco-collections-5.1.0` | https://github.com/jaraco/jaraco.collections | `v5.1.0` | `0c3346c4d5117860a9ef4e449ee1da4a3030950c` | MIT |
| `zipp-3.19.2` | https://github.com/jaraco/zipp | `v3.19.2` | `c6a33399cec6df75ec416d051217cf5b2a5d4863` | MIT |
| `inflect-7.3.1` | https://github.com/jaraco/inflect | `v7.3.1` | `0a52f1546df58c8553cd3a3d4aba27196f498f53` | MIT |
| `backports-tarfile-1.2.0` | https://github.com/jaraco/backports.tarfile | `v1.2.0` | `8d5d0671850cc1beed5cef9a74aecac7b552f062` | MIT |
| `packaging-24.1` | https://github.com/pypa/packaging | `24.1` | `85442b8032cb7bae72866dfd7782234a98dd2fb7` | Apache-2.0 OR BSD-3-Clause |
| `wheel-0.43.0` | https://github.com/pypa/wheel | `0.43.0` | `fa33dfd01fd665c1fd90097563b34bce4b5527ef` | MIT |
| `importlib-metadata-8.0.0` | https://github.com/python/importlib_metadata | `v8.0.0` | `f3901686abc47853523f3b211873fc2b9e0c5ab5` | Apache-2.0 |
| `importlib-resources-6.4.0` | https://github.com/python/importlib_resources | `v6.4.0` | `1f4d3f10a3ed5d65b3092a39369c08e71e30a97c` | Apache-2.0 |
| `typeguard-4.3.0` | https://github.com/agronholm/typeguard | `4.3.0` | `016f8139f5a0a63147d68df9558cc5584cd2c49a` | MIT |
| `more-itertools-10.3.0` | https://github.com/more-itertools/more-itertools | `v10.3.0` | `7e46c39ea5d73b80f36ef2faf266e10108029b02` | MIT |
| `queues-jezdez` | https://github.com/jezdez/queues | `d36ee320ae23a8d35de4a25f3d768c95f46ddfda` | `d36ee320ae23a8d35de4a25f3d768c95f46ddfda` | MIT |
| `queues-mcroydon` | https://github.com/mcroydon/queues | `5de3745dd00cea18fbb43e2444dede0f0b00905a` | `5de3745dd00cea18fbb43e2444dede0f0b00905a` | MIT |
| `pylsp-jsonrpc-1.1.2` | https://github.com/python-lsp/python-lsp-jsonrpc | `v1.1.2` | `786d8dd8f830dbd83a17962c0167183a6609e72f` | MIT |
| `palantir-jsonrpc-0.4.0` | https://github.com/palantir/python-jsonrpc-server | `0.4.0` | `73ab099c0a3d7d68cfb3e785a4271a7e44447833` | MIT |
| `newspaper4k-0.9.6` | https://github.com/AndyTheFactory/newspaper4k | `0.9.6` | `b53a81fc01ff54601faaeae68d6b4a6d2f18efcb` | MIT |
| `newspaper-0.0.9` | https://github.com/codelucas/newspaper | `0.0.9` | `70f6866b11bfff718a36fd3d07f43e3fb8badae3` | MIT |
| `requests-2.32.3` | https://github.com/psf/requests | `v2.32.3` | `0e322af87745eff34caffe4df68456ebc20d9068` | Apache-2.0 |
| `httpx-0.27.2` | https://github.com/encode/httpx | `0.27.2` | `609df7ecc0f7cb10a1c998aa9c269bba77337c5f` | BSD-3-Clause |
| `jsonschema-4.23.0` | https://github.com/python-jsonschema/jsonschema | `v4.23.0` | `cfe8a4071672b9652c8f083faed1c4ffa7d67705` | MIT |
| `fastjsonschema-2.20.0` | https://github.com/horejsek/python-fastjsonschema | `v2.20.0` | `d2fbc8ffb6579ca4e3d6f206965570b7c3906784` | BSD-3-Clause |
| `schema-0.7.5` | https://github.com/keleshev/schema | `v0.7.5` | `09c00eda9599e53f7e6b84d7c91ecd3b42f71772` | MIT |
| `voluptuous-0.15.2` | https://github.com/alecthomas/voluptuous | `0.15.2` | `dcaaf3dd68be156253518a045feb1c4172dbd2d5` | BSD-3-Clause |
| `xmltodict-0.14.2` | https://github.com/martinblech/xmltodict | `v0.14.2` | `0952f382c2340bc8b86a5503ba765a35a49cf7c4` | MIT |
| `untangle-1.2.1` | https://github.com/stchris/untangle | `1.2.1` | `35cae38fd0d3dbc099d400ab5893a06960ff40c9` | MIT |
| `cssselect-1.2.0` | https://github.com/scrapy/cssselect | `v1.2.0` | `ddd9784977fca6e7da4439d837e4f510f1f10638` | BSD-3-Clause |
| `cssselect2-0.7.0` | https://github.com/Kozea/cssselect2 | `0.7.0` | `6c6ec8ad4d5efc75ce1553d861b52efe16d62dda` | BSD-3-Clause |
| `markdown-it-py-3.0.0` | https://github.com/executablebooks/markdown-it-py | `v3.0.0` | `bee6d1953be75717a3f2f6a917da6f464bed421d` | MIT |
| `mistletoe-1.4.0` | https://github.com/miyuchina/mistletoe | `v1.4.0` | `7a80e7f457f69adfd090432bf20cf43137a8414d` | MIT |
| `schedule-1.2.2` | https://github.com/dbader/schedule | `1.2.2` | `82a43db1b938d8fdf60103bd41f329e06c8d3651` | MIT |
| `apscheduler-3.10.4` | https://github.com/agronholm/apscheduler | `3.10.4` | `2cd37918351c266ff4149abccc40635b79a80477` | MIT |
| `dotenv-1.0.1` | https://github.com/theskumar/python-dotenv | `v1.0.1` | `d6c0b9638349a7dd605d60ee555ff60421c1a594` | BSD-3-Clause |
| `envparse` | https://github.com/rconradharris/envparse | `e67e70307af19d925e194b2a163e0608dae7eb55` | `e67e70307af19d925e194b2a163e0608dae7eb55` | MIT |
| `click-8.1.7` | https://github.com/pallets/click | `8.1.7` | `874ca2bc1c30d93a4ac6e36a15ed685eafe89097` | BSD-3-Clause |
| `docopt-0.6.2` | https://github.com/docopt/docopt | `0.6.2` | `944641a7357376a43151bd4a3ca44f9c07c4d1ae` | MIT |
| `simplejson-3.19.3` | https://github.com/simplejson/simplejson | `v3.19.3` | `6932004966ab70ef47250a2b3152acd8c904e6b5` | MIT OR AFL-2.1 |
| `ujson-5.10.0` | https://github.com/ultrajson/ultrajson | `5.10.0` | `59875e089937c8b05c2f4b474530e3a9ec706a56` | BSD-3-Clause |
| `peewee-3.17.6` | https://github.com/coleifer/peewee | `3.17.6` | `0b16576460439297874732c8cf42761371d5c6a4` | MIT |
| `pony-0.7.17` | https://github.com/ponyorm/pony | `v0.7.17` | `3f605052edf06cf99eadf70c4959acbc51756829` | Apache-2.0 |
| `loguru-0.7.2` | https://github.com/Delgan/loguru | `0.7.2` | `e1f48c91cf2646b6429020f784881cd200663114` | MIT |
| `structlog-24.4.0` | https://github.com/hynek/structlog | `24.4.0` | `42fca8c440d4460a9665acd72e0a5a1b9888c3ca` | Apache-2.0 OR MIT |
| `tqdm-4.66.5` | https://github.com/tqdm/tqdm | `v4.66.5` | `951a2ba8d8754b7385e6e8c08dae9045f73b1438` | MIT |
| `alive-progress-3.1.5` | https://github.com/rsalmei/alive-progress | `v3.1.5` | `2b4d3cb66c9ca0c0e2b9e921c39759e9dd5a7b50` | MIT |
| `dateutil-2.9.0` | https://github.com/dateutil/dateutil | `2.9.0.post0` | `1ae807774053c071acc9e7d3d27778fba0a7773e` | Apache-2.0 |
| `arrow-1.3.0` | https://github.com/arrow-py/arrow | `1.3.0` | `87a1a774aad0505d9da18ad1d16f6e571f262503` | Apache-2.0 |
| `jellyfish-1.1.0` | https://github.com/jamesturk/jellyfish | `v1.1.0` | `0ac9dfb15fc9a7355be64e65e7a3aa11014de956` | MIT |
| `rapidfuzz-3.9.7` | https://github.com/maxbachmann/RapidFuzz | `v3.9.7` | `cb960f940f90e55c84f5f2b30eea8bc9132f6515` | MIT |

setuptools is the MIT repository named above. The vendored directories keep the upstream licenses listed for each package.

