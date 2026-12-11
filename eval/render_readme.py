"""Fill the README evaluation tables from eval/results.json and eval/results_heldout.json.

The marked region is generated. `--check` fails when README and the JSON disagree.
Numbers are formatted from the JSON. This script does not score anything.
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
V1_PATH = ROOT / "eval" / "results.json"
HELDOUT_PATH = ROOT / "eval" / "results_heldout.json"
V2_PATH = ROOT / "eval" / "results_heldout_v2.json"

START = "<!-- eval-results:start -->"
END = "<!-- eval-results:end -->"

# Same full-positive kinds as eval/run_eval.py TOKEN_FULL. Used only to name the
# lowest full-positive token score. Tests check the two sets still match.
TOKEN_FULL = frozenset(
    {
        "exact",
        "rename",
        "reformat",
        "reorder",
        "combo",
        "paraphrase",
        "vendored_copy",
        "same_lineage",
        "adjacent_release",
    }
)

SIGNAL_NAMES = (
    ("token_fingerprint", "Token fingerprints"),
    ("structural", "Structural"),
    ("rare_artifacts", "Rare artifacts"),
    ("test_cases", "Test cases"),
)
BASELINE_NAMES = (
    ("token_jaccard", "Token-set Jaccard"),
    ("difflib_ratio", "difflib ratio"),
)


def _fmt(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return f"{float(value):.3f}"
    return str(value)


def _load(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit(f"{path} is not a JSON object")
    return payload


def _signals(payload: dict[str, object]) -> dict[str, object]:
    summary = payload["summary"]
    if not isinstance(summary, dict):
        raise SystemExit("summary is missing")
    signals = summary["signals"]
    if not isinstance(signals, dict):
        raise SystemExit("summary.signals is missing")
    return signals


def _spread(block: dict[str, object], key: str) -> dict[str, object]:
    spread = block[key]
    if not isinstance(spread, dict):
        raise SystemExit(f"{key} spread is missing")
    return spread


def _range_cell(block: dict[str, object], key: str) -> str:
    spread = _spread(block, key)
    return f"{_fmt(spread['min'])} / {_fmt(spread['median'])} / {_fmt(spread['max'])}"


def _range_cell_n(block: dict[str, object], key: str) -> str:
    spread = _spread(block, key)
    return f"{_range_cell(block, key)} ({spread['n']})"


def _pairs(payload: dict[str, object]) -> list[dict[str, object]]:
    rows = payload["pairs"]
    if not isinstance(rows, list):
        raise SystemExit("pairs is missing")
    return [row for row in rows if isinstance(row, dict)]


def _find(rows: list[dict[str, object]], pair_id: str) -> dict[str, object] | None:
    for row in rows:
        if row.get("id") == pair_id:
            return row
    return None


def _score(row: dict[str, object], signal: str) -> object:
    signals = row.get("signals")
    if not isinstance(signals, dict):
        return None
    payload = signals.get(signal)
    if not isinstance(payload, dict):
        return None
    return payload.get("score")


def _containment(row: dict[str, object]) -> object:
    signals = row.get("signals")
    if not isinstance(signals, dict):
        return None
    payload = signals.get("token_fingerprint")
    if not isinstance(payload, dict):
        return None
    return payload.get("containment")


def _note(row: dict[str, object]) -> str:
    note = row.get("note")
    return str(note) if isinstance(note, str) else ""


def _id_list(value: object) -> str:
    if not isinstance(value, list) or not value:
        return "none"
    return ", ".join(f"`{item}`" for item in value)


def _lowest_full_token(rows: list[dict[str, object]]) -> dict[str, object] | None:
    chosen: dict[str, object] | None = None
    chosen_score: float | None = None
    for row in rows:
        if row.get("kind") not in TOKEN_FULL:
            continue
        score = _score(row, "token_fingerprint")
        if not isinstance(score, (int, float)):
            continue
        if chosen_score is None or float(score) < chosen_score:
            chosen = row
            chosen_score = float(score)
    return chosen


def _highest_independent(rows: list[dict[str, object]], signal: str) -> dict[str, object] | None:
    chosen: dict[str, object] | None = None
    chosen_score: float | None = None
    for row in rows:
        if row.get("kind") != "independent":
            continue
        score = _score(row, signal)
        if not isinstance(score, (int, float)):
            continue
        if chosen_score is None or float(score) > chosen_score:
            chosen = row
            chosen_score = float(score)
    return chosen


def _sentence(row: dict[str, object] | None, prefix: str) -> str | None:
    if row is None:
        return None
    return (
        f"{prefix} `{row['id']}`: tokens {_fmt(_score(row, 'token_fingerprint'))}, "
        f"structural {_fmt(_score(row, 'structural'))}, "
        f"artifacts {_fmt(_score(row, 'rare_artifacts'))}, "
        f"tests {_fmt(_score(row, 'test_cases'))}. {_note(row)}"
    ).rstrip()


def render_v1_section(payload: dict[str, object]) -> str:
    signals = _signals(payload)
    token = signals["token_fingerprint"]
    if not isinstance(token, dict):
        raise SystemExit("token summary is missing")
    full_n = _spread(token, "full")["n"]
    indep_n = _spread(token, "independent")["n"]
    lines = [
        "### v1",
        "",
        "Numbers below are formatted from `eval/results.json`.",
        "",
        f"On that set ({full_n} full positives, {indep_n} independent pairs for token fingerprints):",
        "",
        "| Signal | Full AUC | Full min / median / max | Independent min / median / max |",
        "| --- | ---: | --- | --- |",
    ]
    for key, label in SIGNAL_NAMES:
        block = signals[key]
        if not isinstance(block, dict):
            raise SystemExit(f"{key} summary is missing")
        full = _range_cell(block, "full")
        independent = _range_cell(block, "independent")
        lines.append(f"| {label} | {_fmt(block['full_auc'])} | {full} | {independent} |")
    rows = _pairs(payload)
    lines.append("")
    lowest = _lowest_full_token(rows)
    if lowest is not None:
        lines.append(
            f"The lowest full-positive token score is {_fmt(_score(lowest, 'token_fingerprint'))} "
            f"on `{lowest['id']}`. {_note(lowest)} "
            f"On that pair, structural is {_fmt(_score(lowest, 'structural'))}, "
            f"artifacts are {_fmt(_score(lowest, 'rare_artifacts'))}, "
            f"and tests are {_fmt(_score(lowest, 'test_cases'))}."
        )
        lines.append("")
    for pair_id, lead in (
        ("tomli_2.0.1_vs_cpython_3.11.9_tomllib", "Vendored pair"),
        ("tomli_2.0.1_vs_tomli_2.0.2", "Adjacent releases"),
        ("tomli_vs_uiri_toml", "Same-specification independent pair"),
    ):
        sentence = _sentence(_find(rows, pair_id), lead)
        if sentence is not None:
            lines.append(sentence)
            lines.append("")
    partials = [_find(rows, pair_id) for pair_id in ("slug__partial_70", "slug__partial_40", "slug__partial_20")]
    if all(item is not None for item in partials):
        assert partials[0] is not None and partials[1] is not None and partials[2] is not None
        lines.append(
            "Keeping 70%, 40%, and 20% of slug's functions scores token Dice "
            f"{_fmt(_score(partials[0], 'token_fingerprint'))}, "
            f"{_fmt(_score(partials[1], 'token_fingerprint'))}, and "
            f"{_fmt(_score(partials[2], 'token_fingerprint'))}, with rewrite containment "
            f"{_fmt(_containment(partials[0]))}, {_fmt(_containment(partials[1]))}, and "
            f"{_fmt(_containment(partials[2]))}."
        )
        lines.append("")
    cross = _sentence(_find(rows, "slug_vs_slug_js"), "The Python-to-JavaScript port")
    if cross is not None:
        lines.append(cross)
        lines.append("")
    high_bits = [f"token fingerprints {_id_list(token.get('independent_at_or_above_0_30'))}"]
    for key, label in SIGNAL_NAMES:
        if key == "token_fingerprint":
            continue
        block = signals[key]
        listed = block.get("independent_at_or_above_0_30") if isinstance(block, dict) else None
        high_bits.append(f"{label.lower()} {_id_list(listed)}")
    lines.append("Independent pairs at or above 0.30: " + "; ".join(high_bits) + ".")
    lines.append("")
    highest = _highest_independent(rows, "structural")
    if highest is not None:
        lines.append(
            f"The highest independent structural score is {_fmt(_score(highest, 'structural'))} "
            f"on `{highest['id']}`. {_note(highest)}"
        )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _summary_table(title: str, blocks: dict[str, object], names: tuple[tuple[str, str], ...]) -> list[str]:
    lines = [
        title,
        "",
        "| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |",
        "| --- | ---: | --- | --- |",
    ]
    for key, label in names:
        block = blocks[key]
        if not isinstance(block, dict):
            raise SystemExit(f"{key} summary is missing")
        lines.append(
            f"| {label} | {_fmt(block.get('full_auc'))} | {_range_cell_n(block, 'full')} | "
            f"{_range_cell_n(block, 'independent')} |"
        )
    return lines


def render_heldout_section(payload: dict[str, object]) -> str:
    signals = _signals(payload)
    baselines = payload["baselines"]
    if not isinstance(baselines, dict):
        raise SystemExit("baselines summary is missing")
    jplag = payload.get("jplag")
    reason = ""
    if isinstance(jplag, dict) and isinstance(jplag.get("reason"), str):
        reason = str(jplag["reason"])
    lines = [
        "### Held-out",
        "",
        "Numbers below are formatted from `eval/results_heldout.json`.",
        "This set is separate from v1. The 0.10 / 0.30 / 0.60 bands were not changed from it.",
        "It does not decide authorship.",
        "",
    ]
    if reason:
        lines.append(reason)
        lines.append("")
    lines.extend(_summary_table("#### Lineage signals", signals, SIGNAL_NAMES))
    lines.append("")
    lines.append(
        "A same-lineage label records a documented fork or derivation. "
        "It is not a promise of a near-duplicate."
    )
    test_block = signals.get("test_cases")
    if isinstance(test_block, dict) and test_block.get("full_auc") is None:
        full = _spread(test_block, "full")
        indep = _spread(test_block, "independent")
        lines.append(
            f"Test-case AUC is not defined for this set ({full['n']} full-positive scores, "
            f"{indep['n']} independent score). The held-out paths are library directories, "
            "so a side with no test file has no test score."
        )
    lines.append("")
    for key, label in SIGNAL_NAMES:
        block = signals[key]
        if not isinstance(block, dict):
            continue
        lines.append(f"- **{label}** independent ≥ 0.30: {_id_list(block.get('independent_at_or_above_0_30'))}.")
        lines.append(f"- **{label}** full-positive < 0.60: {_id_list(block.get('full_below_0_60'))}.")
    lines.append("")
    lines.extend(_summary_table("#### Baselines on the same pairs", baselines, BASELINE_NAMES))
    lines.extend(
        [
            "",
            "Token-set Jaccard is the Jaccard index of the identifier and integer sets.",
            "difflib ratio is `SequenceMatcher.ratio` on the same non-test source,",
            "with the leading license header left out.",
            "",
            "| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in _pairs(payload):
        base = row.get("baselines")
        if not isinstance(base, dict):
            base = {}
        jaccard = _fmt(base.get("token_jaccard"))
        ratio = _fmt(base.get("difflib_ratio"))
        lines.append(
            f"| {row['id']} | {row['kind']} | {_fmt(_score(row, 'token_fingerprint'))} | "
            f"{_fmt(_score(row, 'structural'))} | {_fmt(_score(row, 'rare_artifacts'))} | "
            f"{_fmt(_score(row, 'test_cases'))} | {jaccard} | {ratio} |"
        )
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _oxford(ids: list[object]) -> str:
    names = [f"`{item}`" for item in ids]
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def _full_auc(payload: dict[str, object], signal: str) -> object:
    block = _signals(payload)[signal]
    if not isinstance(block, dict):
        raise SystemExit(f"{signal} summary is missing")
    return block.get("full_auc")


def render_heldout_vs_v1(v1: dict[str, object], heldout: dict[str, object]) -> str:
    """Plain comparison of the two result files. Every figure is formatted from those files."""
    held_signals = _signals(heldout)
    v1_aucs = [_fmt(_full_auc(v1, key)) for key, _label in SIGNAL_NAMES]
    if len(set(v1_aucs)) == 1:
        v1_sentence = (
            "On v1, full AUC is "
            f"{v1_aucs[0]} for token fingerprints, structural, rare artifacts, and test cases."
        )
    else:
        bits = [f"{label} {auc}" for (_key, label), auc in zip(SIGNAL_NAMES, v1_aucs, strict=True)]
        v1_sentence = "On v1, full AUC is " + ", ".join(bits) + "."
    rows = _pairs(heldout)
    positive = sum(1 for row in rows if row.get("kind") in TOKEN_FULL)
    negative = sum(1 for row in rows if row.get("kind") == "independent")
    token_auc = _full_auc(heldout, "token_fingerprint")
    structural_auc = _full_auc(heldout, "structural")
    rare_auc = _full_auc(heldout, "rare_artifacts")
    baselines = heldout["baselines"]
    if not isinstance(baselines, dict):
        raise SystemExit("baselines summary is missing")
    jaccard_block = baselines["token_jaccard"]
    if not isinstance(jaccard_block, dict):
        raise SystemExit("token_jaccard summary is missing")
    jaccard_auc = jaccard_block.get("full_auc")
    token = _fmt(token_auc)
    structural = _fmt(structural_auc)
    rare = _fmt(rare_auc)
    jaccard = _fmt(jaccard_auc)
    below_sets = []
    for key in ("token_fingerprint", "structural", "rare_artifacts"):
        block = held_signals[key]
        if not isinstance(block, dict):
            raise SystemExit(f"{key} summary is missing")
        listed = block.get("full_below_0_60")
        if not isinstance(listed, list):
            raise SystemExit(f"{key} full_below_0_60 is missing")
        below_sets.append(listed)
    below = below_sets[0]
    kind_by_id = {str(row.get("id")): str(row.get("kind")) for row in rows}
    same_lineage = [item for item in below if kind_by_id.get(str(item)) == "same_lineage"]
    if below_sets[0] == below_sets[1] == below_sets[2] and len(same_lineage) == len(below):
        count = "Three" if len(below) == 3 else str(len(below))
        low_sentence = (
            f"{count} documented same-lineage pairs scored below 0.60 "
            "on token fingerprints, structural, and rare artifacts: "
            f"{_oxford(below)}."
        )
    else:
        low_sentence = (
            "Full positives below 0.60 are listed with each signal in the held-out table below."
        )
    scored = ("token_fingerprint", "structural", "rare_artifacts")
    lower = all(
        isinstance(_full_auc(heldout, key), (int, float))
        and isinstance(_full_auc(v1, key), (int, float))
        and float(_full_auc(heldout, key)) < float(_full_auc(v1, key))
        for key in scored
    )
    lead = "The held-out numbers are lower than v1." if lower else "Held-out and v1 full AUCs follow."
    jaccard_beats_token_and_structure = (
        isinstance(jaccard_auc, (int, float))
        and isinstance(token_auc, (int, float))
        and isinstance(structural_auc, (int, float))
        and float(jaccard_auc) > float(token_auc)
        and float(jaccard_auc) > float(structural_auc)
    )
    if jaccard_beats_token_and_structure:
        baseline_sentence = (
            f"A simple token-set Jaccard baseline (AUC {jaccard}) beat "
            f"the token fingerprints signal ({token}) and the structural signal ({structural})."
        )
    else:
        baseline_sentence = (
            f"Token-set Jaccard AUC is {jaccard}. "
            f"Token fingerprints are {token} and structural is {structural}."
        )
    other_above = [
        key
        for key in scored
        if key != "rare_artifacts"
        and isinstance(_full_auc(heldout, key), (int, float))
        and isinstance(jaccard_auc, (int, float))
        and float(_full_auc(heldout, key)) > float(jaccard_auc)
    ]
    rare_above = (
        isinstance(rare_auc, (int, float))
        and isinstance(jaccard_auc, (int, float))
        and float(rare_auc) > float(jaccard_auc)
        and not other_above
    )
    if rare_above:
        rare_sentence = f"Only rare artifacts ({rare}) edged past that baseline."
    else:
        rare_sentence = f"Rare artifacts AUC is {rare}."
    sentences = [
        lead,
        v1_sentence,
        f"There are only {positive} positive pairs and {negative} negative pairs.",
        baseline_sentence,
        rare_sentence,
        low_sentence,
    ]
    return " ".join(sentences) + "\n"


def _row_combined(row: dict[str, object]) -> float | None:
    score = row.get("combined")
    if isinstance(score, (int, float)):
        return float(score)
    return None


def v2_honesty_paragraph(v2: dict[str, object], first_heldout: dict[str, object]) -> str:
    """Reading of the printed v2 results. It does not change scores or bands."""
    rows = _pairs(v2)
    positive = [row for row in rows if row.get("kind") in {"vendored_copy", "same_lineage"}]
    vendored = sum(1 for row in positive if row.get("kind") == "vendored_copy")
    baselines = v2.get("baselines")
    if not isinstance(baselines, dict):
        raise SystemExit("held-out v2 baselines are missing")
    difflib_block = baselines.get("difflib_ratio")
    if not isinstance(difflib_block, dict):
        raise SystemExit("difflib baseline is missing")
    same_lineage = [row for row in rows if row.get("kind") == "same_lineage" and _row_combined(row) is not None]
    independent = [row for row in rows if row.get("kind") == "independent" and _row_combined(row) is not None]
    if not same_lineage or not independent:
        raise SystemExit("held-out v2 is missing a combined score")
    lowest = min(same_lineage, key=lambda row: _row_combined(row) or 0.0)
    highest = max(independent, key=lambda row: _row_combined(row) or 0.0)
    token = _fmt(_full_auc(first_heldout, "token_fingerprint"))
    structural = _fmt(_full_auc(first_heldout, "structural"))
    rare = _fmt(_full_auc(first_heldout, "rare_artifacts"))
    if lowest.get("id") == "newspaper4k_0.9.6_vs_newspaper_0.0.9":
        lowest_name = "newspaper4k vs newspaper"
    else:
        lowest_name = f"`{lowest.get('id')}`"
    return (
        f"Held-out v2 is mostly vendored copies, {vendored} of the {len(positive)} positive pairs, "
        f"and difflib ratio scores AUC {_fmt(difflib_block.get('full_auc'))} on it. "
        "The set shows that Lineage separates near-verbatim copies. It says little about rewrites. "
        "That was the hard case in the first held-out set, where the scored signal AUCs were "
        f"{token}, {structural}, and {rare}. "
        "The margin here is thin: the lowest combined score on a same-lineage pair is "
        f"{_fmt(_row_combined(lowest))} ({lowest_name}), and the highest combined score "
        f"on an independent pair is {_fmt(_row_combined(highest))}."
    )


def render_v2_section(payload: dict[str, object], first_heldout: dict[str, object]) -> str:
    signals = _signals(payload)
    baselines = payload.get("baselines")
    combined = payload.get("combined")
    if not isinstance(baselines, dict) or not isinstance(combined, dict):
        raise SystemExit("held-out v2 baselines or combined score is missing")
    lines = [
        "### Held-out v2",
        "",
        "Numbers below are formatted from `eval/results_heldout_v2.json`.",
        "This set is separate from v1 and from the first held-out set.",
        "The 0.10 / 0.30 / 0.60 bands were not changed. v1 did not justify a change.",
        "It does not decide authorship.",
        "",
    ]
    definition = combined.get("definition")
    if isinstance(definition, str) and definition:
        lines.append(definition)
        lines.append("")
    lines.extend(_summary_table("#### Old signals", signals, SIGNAL_NAMES))
    lines.append("")
    lines.extend(_summary_table("#### Combined score", {"combined": combined}, (("combined", "Combined"),)))
    lines.append("")
    lines.extend(_summary_table("#### Baselines", baselines, BASELINE_NAMES))
    lines.append("")
    lines.append(v2_honesty_paragraph(payload, first_heldout))
    lines.extend(
        [
            "",
            "| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib | Combined |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in _pairs(payload):
        base = row.get("baselines")
        if not isinstance(base, dict):
            base = {}
        lines.append(
            f"| {row['id']} | {row['kind']} | {_fmt(_score(row, 'token_fingerprint'))} | "
            f"{_fmt(_score(row, 'structural'))} | {_fmt(_score(row, 'rare_artifacts'))} | "
            f"{_fmt(_score(row, 'test_cases'))} | {_fmt(base.get('token_jaccard'))} | "
            f"{_fmt(base.get('difflib_ratio'))} | {_fmt(row.get('combined'))} |"
        )
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def evaluation_block(v1: dict[str, object], heldout: dict[str, object]) -> str:
    lead = render_heldout_vs_v1(v1, heldout).rstrip()
    v1_section = render_v1_section(v1).rstrip()
    held_section = render_heldout_section(heldout).rstrip()
    parts = [lead, v1_section, held_section]
    if V2_PATH.is_file():
        parts.append(render_v2_section(_load(V2_PATH), heldout).rstrip())
    return "\n\n".join(parts) + "\n"


def splice(readme: str, block: str) -> str:
    if START not in readme or END not in readme:
        raise SystemExit("README is missing eval-results markers")
    pre, rest = readme.split(START, 1)
    _old, post = rest.split(END, 1)
    body = block.strip("\n")
    return f"{pre}{START}\n{body}\n{END}{post}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or check the README evaluation tables")
    parser.add_argument("--check", action="store_true", help="fail if README and the JSON files disagree")
    args = parser.parse_args(argv)
    if not V1_PATH.is_file():
        raise SystemExit(f"missing {V1_PATH}")
    if not HELDOUT_PATH.is_file():
        raise SystemExit(f"missing {HELDOUT_PATH}")
    block = evaluation_block(_load(V1_PATH), _load(HELDOUT_PATH))
    readme = README.read_text(encoding="utf-8")
    updated = splice(readme, block)
    if args.check:
        if updated != readme:
            diff = difflib.unified_diff(
                readme.splitlines(),
                updated.splitlines(),
                fromfile="README.md",
                tofile="README.md (from JSON)",
                lineterm="",
            )
            sys.stdout.write("\n".join(diff) + "\n")
            raise SystemExit("README evaluation tables do not match the JSON files")
        return 0
    README.write_text(updated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
