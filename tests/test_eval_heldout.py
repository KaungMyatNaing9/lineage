"""Baselines, held-out rules, and the README table check.

The held-out scorer is not run here. Scores, when present, are read from the JSON.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))

from heldout_v2 import BURNED_URLS, HELDOUT_V2_PAIRS, HELDOUT_V2_SOURCES  # noqa: E402
from lineage.models import BAND_HIGH, BAND_LOW, BAND_MODEST, BAND_SUBSTANTIAL  # noqa: E402
from render_readme import TOKEN_FULL as RENDER_TOKEN_FULL  # noqa: E402
from render_readme import evaluation_block, render_v1_section, v2_honesty_paragraph  # noqa: E402
from render_readme import main as render_readme_main  # noqa: E402
from run_eval import (  # noqa: E402
    HELDOUT_PAIRS,
    HELDOUT_SOURCES,
    TOKEN_FULL,
    V1_SOURCE_URLS,
    combined_score,
    difflib_ratio,
    token_set_jaccard,
)


def test_score_bands_stay_at_the_v1_cuts() -> None:
    assert (BAND_LOW, BAND_MODEST, BAND_SUBSTANTIAL, BAND_HIGH) == (0.10, 0.30, 0.60, 0.60)


def test_token_set_jaccard_identical_partial_and_empty() -> None:
    assert token_set_jaccard("alpha beta gamma", "alpha beta gamma") == 1.0
    assert token_set_jaccard("alpha beta gamma", "alpha delta") == 0.25
    assert token_set_jaccard("alpha beta", "gamma delta") == 0.0
    assert token_set_jaccard("", "alpha") is None


def test_difflib_ratio_identical_and_blank() -> None:
    same = difflib_ratio("alpha beta\n", "alpha beta\n")
    changed = difflib_ratio("alpha beta\n", "alpha gamma\n")
    assert same == 1.0
    assert changed is not None and changed < same
    assert difflib_ratio("   ", "alpha") is None


def test_heldout_rules_list_every_source_before_scores() -> None:
    text = (ROOT / "eval" / "HELDOUT.md").read_text(encoding="utf-8")
    assert "does not decide authorship" in text
    assert "were not read" in text or "before that set was scored" in text
    assert "JPlag was not tried" in text
    assert "eval/cache/" in text
    urls = set()
    for source in HELDOUT_SOURCES:
        url = str(source["url"])
        commit = str(source["commit"])
        license_name = str(source["license"])
        assert url in text
        assert commit in text
        assert license_name in text
        assert len(commit) == 40
        assert all(character in "0123456789abcdef" for character in commit)
        urls.add(url)
    assert urls.isdisjoint(V1_SOURCE_URLS)
    kinds = {pair["kind"] for pair in HELDOUT_PAIRS}
    assert kinds <= {"vendored_copy", "same_lineage", "adjacent_release", "independent"}
    assert "independent" in kinds
    assert "vendored_copy" in kinds
    assert "same_lineage" in kinds
    for pair in HELDOUT_PAIRS:
        assert pair["id"] in text
        assert pair["kind"] in text


def test_readme_token_full_kinds_match_the_scorer() -> None:
    assert RENDER_TOKEN_FULL == TOKEN_FULL


def test_v1_table_is_formatted_from_results_json() -> None:
    payload = json.loads((ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
    text = render_v1_section(payload)
    assert "| Token fingerprints | 1.000 | 0.135 / 1.000 / 1.000 | 0.000 / 0.000 / 0.014 |" in text
    assert "| Structural | 1.000 | 0.751 / 1.000 / 1.000 | 0.000 / 0.013 / 0.116 |" in text
    assert "| Rare artifacts | 1.000 | 0.677 / 1.000 / 1.000 | 0.000 / 0.007 / 0.050 |" in text
    assert "| Test cases | 1.000 | 0.698 / 1.000 / 1.000 | 0.000 / 0.000 / 0.028 |" in text
    assert "tomli_2.0.1_vs_graingert_fork" in text


def test_combined_score_averages_only_the_values_that_exist() -> None:
    row = {
        "signals": {
            "token_fingerprint": {"score": 0.2},
            "structural": {"score": 0.8},
            "rare_artifacts": {"score": None},
            "test_cases": {"score": 0.4},
        },
        "baselines": {"token_jaccard": 0.6, "difflib_ratio": 0.1},
    }
    assert combined_score(row) == 0.5


def test_v2_note_quotes_the_printed_margin() -> None:
    v2 = json.loads((ROOT / "eval" / "results_heldout_v2.json").read_text(encoding="utf-8"))
    first = json.loads((ROOT / "eval" / "results_heldout.json").read_text(encoding="utf-8"))
    paragraph = v2_honesty_paragraph(v2, first)
    rules = (ROOT / "eval" / "HELDOUT_V2.md").read_text(encoding="utf-8")
    assert paragraph in rules
    assert "13 of the 16 positive pairs" in paragraph
    assert "AUC 1.000" in paragraph
    assert "0.700, 0.733, and 0.900" in paragraph
    assert "0.105 (newspaper4k vs newspaper)" in paragraph
    assert "0.097" in paragraph


def test_heldout_v2_rules_are_fixed_before_scores() -> None:
    text = (ROOT / "eval" / "HELDOUT_V2.md").read_text(encoding="utf-8")
    assert "does not decide authorship" in text
    assert "before that set was scored" in text
    assert "Bands were not changed" in text or "bands stay" in text
    urls = set()
    for source in HELDOUT_V2_SOURCES:
        assert str(source["url"]) in text
        assert str(source["commit"]) in text
        assert str(source["license"]) in text
        urls.add(str(source["url"]))
    assert urls.isdisjoint(BURNED_URLS)
    assert urls.isdisjoint(V1_SOURCE_URLS)
    kinds = {pair["kind"] for pair in HELDOUT_V2_PAIRS}
    same_lineage = [pair for pair in HELDOUT_V2_PAIRS if pair["kind"] in {"vendored_copy", "same_lineage"}]
    independent = [pair for pair in HELDOUT_V2_PAIRS if pair["kind"] == "independent"]
    assert len(same_lineage) >= 15
    assert len(independent) >= 15
    assert kinds <= {"vendored_copy", "same_lineage", "independent"}
    for pair in HELDOUT_V2_PAIRS:
        assert pair["id"] in text


def test_readme_says_heldout_numbers_are_lower_than_v1() -> None:
    v1 = json.loads((ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
    heldout = json.loads((ROOT / "eval" / "results_heldout.json").read_text(encoding="utf-8"))
    text = evaluation_block(v1, heldout)
    jaccard = heldout["baselines"]["token_jaccard"]["full_auc"]
    token = heldout["summary"]["signals"]["token_fingerprint"]["full_auc"]
    structural = heldout["summary"]["signals"]["structural"]["full_auc"]
    rare = heldout["summary"]["signals"]["rare_artifacts"]["full_auc"]
    assert text.startswith("The held-out numbers are lower than v1.")
    assert f"AUC {jaccard:.3f}" in text
    assert f"token fingerprints signal ({token:.3f})" in text
    assert f"structural signal ({structural:.3f})" in text
    assert f"Only rare artifacts ({rare:.3f}) edged past that baseline." in text
    assert "only 6 positive pairs and 5 negative pairs" in text
    assert "scored below 0.60" in text
    assert "`appdirs_1.4.4_vs_platformdirs_4.0.0`" in text
    assert "`blessings_1.7_vs_blessed_1.20.0`" in text
    assert "`pyjwt_2.9.0_vs_python_jose_3.3.0`" in text


def test_readme_tables_match_the_json_files() -> None:
    assert render_readme_main(["--check"]) == 0


def test_heldout_json_keeps_v1_bands_and_records_baselines() -> None:
    path = ROOT / "eval" / "results_heldout.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["eval_set"] == "lineage-heldout"
    assert payload["bands"] == {"low": 0.10, "modest": 0.30, "substantial": 0.60, "high": 0.60}
    assert payload["jplag"]["status"] == "not_tried"
    assert payload["jplag"]["license"] == "GPL-3.0"
    pairs = payload["pairs"]
    assert {row["id"] for row in pairs} == {pair["id"] for pair in HELDOUT_PAIRS}
    for row in pairs:
        assert set(row["baselines"]) == {"token_jaccard", "difflib_ratio"}
        for signal in ("token_fingerprint", "structural", "rare_artifacts", "test_cases"):
            assert signal in row["signals"]
    for name in ("token_jaccard", "difflib_ratio"):
        block = payload["baselines"][name]
        assert "full_auc" in block
        assert "min" in block["full"]
        assert "min" in block["independent"]
