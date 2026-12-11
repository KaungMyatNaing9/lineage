"""Build labeled pairs and measure how Lineage separates them.

Positive and negative labels are assigned from how each pair was constructed,
before scores are read. Numbers in RESULTS.md come from this script.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EVAL = Path(__file__).resolve().parent
PROJECTS = EVAL / "projects"
CACHE = EVAL / "cache"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from lineage import __version__ as TOOL_VERSION  # noqa: E402
from lineage.compare import compare_paths  # noqa: E402
from lineage.discover import load_corpus  # noqa: E402
from lineage.models import BAND_HIGH, BAND_LOW, BAND_MODEST, BAND_SUBSTANTIAL, Settings  # noqa: E402
from lineage.transforms import (  # noqa: E402
    combine_rename_reformat_reorder,
    keep_function_fraction,
    paraphrase_strings,
    reformat_loose,
    rename_user_identifiers,
    reorder_toplevel,
)

SETTINGS = Settings(timing=False, max_files=800)

# Repositories already measured in the v1 set. The held-out set must not reuse them.
V1_SOURCE_URLS = frozenset(
    {
        "https://github.com/hukkin/tomli",
        "https://github.com/python/cpython",
        "https://github.com/graingert/tomli",
        "https://github.com/uiri/toml",
        "https://github.com/sdispater/tomlkit",
        "https://github.com/hukkin/tomli-w",
        "https://github.com/pytest-dev/iniconfig",
        "https://github.com/benjaminp/six",
    }
)

_BASELINE_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")

SIGNAL_NAMES = {
    "token_fingerprint": "Token fingerprints",
    "structural": "Structural",
    "rare_artifacts": "Rare artifacts",
    "test_cases": "Test cases",
}
BASELINE_NAMES = {
    "token_jaccard": "Token-set Jaccard",
    "difflib_ratio": "difflib ratio",
}

# JPlag is GPL-3.0. That license is not compatible with this MIT project.
JPLAG = {
    "status": "not_tried",
    "license": "GPL-3.0",
    "reason": (
        "JPlag was not tried. Its license is GPL-3.0, which is not compatible "
        "with this MIT project, so it was not installed."
    ),
}

# Kinds that should score high on token fingerprints. Chosen from the edit,
# not from the score.
TOKEN_FULL = {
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
TOKEN_PARTIAL = {"partial_70", "partial_40", "partial_20", "diluted"}
INDEPENDENT = {"independent"}
ARTIFACT_FULL = {
    "exact",
    "reformat",
    "reorder",
    "partial_70",
    "partial_40",
    "vendored_copy",
    "same_lineage",
    "adjacent_release",
}


def token_set_jaccard(left: str, right: str) -> float | None:
    """Jaccard index of identifier and integer sets. Empty text has no score."""
    left_tokens = set(_BASELINE_TOKEN.findall(left))
    right_tokens = set(_BASELINE_TOKEN.findall(right))
    if not left_tokens or not right_tokens:
        return None
    union = left_tokens | right_tokens
    return len(left_tokens & right_tokens) / len(union)


def difflib_ratio(left: str, right: str) -> float | None:
    """difflib.SequenceMatcher.ratio on the two texts. Blank text has no score."""
    if not left.strip() or not right.strip():
        return None
    return difflib.SequenceMatcher(a=left, b=right).ratio()


def _baseline_text(root: Path) -> str:
    """Non-test source Lineage would read, without the leading license header."""
    corpus = load_corpus(
        root,
        include_vendored=SETTINGS.include_vendored,
        max_file_bytes=SETTINGS.max_file_bytes,
        max_files=SETTINGS.max_files,
    )
    parts: list[str] = []
    for item in sorted(corpus.files, key=lambda source_file: source_file.rel_path):
        if item.is_test:
            continue
        lines = item.text.splitlines()
        parts.append("\n".join(lines[item.license_skip_lines :]))
    return "\n".join(parts)


def baseline_scores(left: Path, right: Path) -> dict[str, float | None]:
    left_text = _baseline_text(left)
    right_text = _baseline_text(right)
    return {
        "token_jaccard": token_set_jaccard(left_text, right_text),
        "difflib_ratio": difflib_ratio(left_text, right_text),
    }


# Equal weights, fixed from the v1 set before held-out v2 was scored.
# On that set this mean had AUC 1.000, full minimum 0.616 (the graingert/tomli
# fork, whose token score is 0.135), and independent maximum 0.092.
# difflib is left out: its v1 full minimum was 0.092, below an independent pair.
COMBINED_PARTS = (
    "token_fingerprint",
    "structural",
    "rare_artifacts",
    "test_cases",
    "token_jaccard",
)
COMBINED_DEFINITION = (
    "Equal-weight mean of token fingerprints, structural similarity, rare artifacts, "
    "test cases, and token-set Jaccard. A missing score is left out and the mean uses "
    "only the values that exist. difflib stays a baseline and is not mixed in. "
    "The weights were fixed from the v1 set, where a reorganized fork can keep names, "
    "structure, and artifacts while token fingerprints fall. Bands were not changed."
)


def combined_score(row: dict[str, object]) -> float | None:
    """Mean of the available Lineage signals and token-set Jaccard."""
    values: list[float] = []
    signals = row.get("signals")
    if isinstance(signals, dict):
        for name in COMBINED_PARTS:
            if name == "token_jaccard":
                continue
            payload = signals.get(name)
            if not isinstance(payload, dict):
                continue
            score = payload.get("score")
            if isinstance(score, (int, float)):
                values.append(float(score))
    baselines = row.get("baselines")
    if isinstance(baselines, dict):
        jaccard = baselines.get("token_jaccard")
        if isinstance(jaccard, (int, float)):
            values.append(float(jaccard))
    if not values:
        return None
    return sum(values) / len(values)


def _copy_project(source: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)


def _transform_tree(dest: Path, fn, *, tests_too: bool) -> None:
    for path in dest.rglob("*.py"):
        rel = path.relative_to(dest).as_posix()
        if not tests_too and ("/tests/" in f"/{rel}" or rel.startswith("tests/") or rel.startswith("test/")):
            continue
        path.write_text(fn(path.read_text(encoding="utf-8")), encoding="utf-8")


def _pair_row(pair_id: str, group: str, kind: str, left: Path, right: Path, note: str) -> dict[str, object]:
    report = compare_paths(left, right, settings=SETTINGS)
    signals: dict[str, object] = {}
    for signal in report.signals:
        signals[signal.id] = {
            "score": signal.score,
            "band": signal.band,
            "containment": signal.metrics.get("rewrite_containment"),
            "coverage": signal.metrics.get("original_coverage"),
        }
    return {
        "id": pair_id,
        "group": group,
        "kind": kind,
        "note": note,
        "signals": signals,
        "baselines": baseline_scores(left, right),
    }


def synthetic_rows(work: Path | None = None) -> list[dict[str, object]]:
    own_tmp = work is None
    if work is None:
        tmp = tempfile.TemporaryDirectory(prefix="lineage-eval-")
        work = Path(tmp.name)
    else:
        tmp = None
    rows: list[dict[str, object]] = []
    try:
        rows.extend(_transform_rows(work))
        rows.extend(_independent_rows())
        rows.append(
            _pair_row(
                "slug_vs_slug_js",
                "synthetic",
                "cross_language",
                PROJECTS / "slug",
                PROJECTS / "slug_js",
                "Hand port of the slug helper from Python to JavaScript. Strings and the typo are kept.",
            )
        )
        rows.extend(_timing_rows(work))
    finally:
        if own_tmp and tmp is not None:
            tmp.cleanup()
    return rows


def _transform_rows(work: Path) -> list[dict[str, object]]:
    bases = {
        "slug": PROJECTS / "slug",
        "json_a": PROJECTS / "json_a",
        "argv_a": PROJECTS / "argv_a",
    }
    edits = {
        "exact": (None, False),
        "rename": (lambda text: rename_user_identifiers(text, prefix="n"), True),
        "reformat": (reformat_loose, True),
        "reorder": (reorder_toplevel, False),
        "combo": (lambda text: combine_rename_reformat_reorder(text, prefix="n"), True),
        "paraphrase": (paraphrase_strings, False),
    }
    rows: list[dict[str, object]] = []
    for name, source in bases.items():
        for kind, (fn, tests_too) in edits.items():
            dest = work / f"{name}-{kind}"
            _copy_project(source, dest)
            if fn is not None:
                _transform_tree(dest, fn, tests_too=tests_too)
            rows.append(
                _pair_row(
                    f"{name}__{kind}",
                    "synthetic",
                    kind,
                    source,
                    dest,
                    f"Synthetic {kind} of {name}.",
                )
            )
    # Partials are only applied to slug, which has six top-level functions.
    slug = bases["slug"]
    for fraction, kind in ((0.7, "partial_70"), (0.4, "partial_40"), (0.2, "partial_20")):
        dest = work / f"slug-{kind}"
        _copy_project(slug, dest)
        _transform_tree(dest, lambda text, fraction=fraction: keep_function_fraction(text, fraction), tests_too=False)
        rows.append(
            _pair_row(
                f"slug__{kind}",
                "synthetic",
                kind,
                slug,
                dest,
                f"First {int(fraction * 100)}% of slug's top-level functions, identifiers left as written.",
            )
        )
    dest = work / "slug-diluted"
    _copy_project(slug, dest)
    extra = (PROJECTS / "stats" / "src" / "stats.py").read_text(encoding="utf-8")

    def dilute(text: str) -> str:
        return keep_function_fraction(text, 0.5).rstrip() + "\n\n" + extra

    _transform_tree(dest, dilute, tests_too=False)
    rows.append(
        _pair_row(
            "slug__diluted",
            "synthetic",
            "diluted",
            slug,
            dest,
            "Half of slug's functions plus an unrelated stats module appended in the same file.",
        )
    )
    return rows


def _independent_rows() -> list[dict[str, object]]:
    pairs = [
        ("json_a_vs_json_b", PROJECTS / "json_a", PROJECTS / "json_b", "Two JSON readers written separately."),
        ("argv_a_vs_argv_b", PROJECTS / "argv_a", PROJECTS / "argv_b", "Two argument readers written separately."),
        ("ring_vs_queue", PROJECTS / "ring", PROJECTS / "queue", "Ring buffer versus linked queue."),
        ("stats_vs_units", PROJECTS / "stats", PROJECTS / "units", "Summaries versus unit conversions."),
        ("slug_vs_stats", PROJECTS / "slug", PROJECTS / "stats", "Slug helper versus numeric summaries."),
        ("json_a_vs_argv_a", PROJECTS / "json_a", PROJECTS / "argv_a", "JSON reader versus argument reader."),
        ("ring_vs_slug", PROJECTS / "ring", PROJECTS / "slug", "Ring buffer versus slug helper."),
        ("units_vs_json_b", PROJECTS / "units", PROJECTS / "json_b", "Unit conversions versus the second JSON reader."),
    ]
    return [
        _pair_row(pair_id, "synthetic", "independent", left, right, note)
        for pair_id, left, right, note in pairs
    ]


def _timing_rows(work: Path) -> list[dict[str, object]]:
    original = work / "timing-original"
    later = work / "timing-later"
    earlier = work / "timing-earlier"
    body = (PROJECTS / "slug" / "src" / "slug.py").read_text(encoding="utf-8")
    _git_repo(original, "2020-01-01T00:00:00", body)
    _git_repo(later, "2020-01-20T00:00:00", body)
    _git_repo(earlier, "2019-06-01T00:00:00", body)
    settings = Settings(timing=True)
    rows = []
    for pair_id, right, kind, note in (
        ("timing_fully_formed_later", later, "timing_later", "Rewrite file added in one commit 19 days later."),
        ("timing_predates", earlier, "timing_earlier", "Rewrite file added months before the original file."),
    ):
        report = compare_paths(original, right, settings=settings)
        signal = report.signal("git_timing")
        rows.append(
            {
                "id": pair_id,
                "group": "synthetic",
                "kind": kind,
                "note": note,
                "signals": {
                    "git_timing": {
                        "score": signal.score,
                        "band": signal.band,
                        "containment": None,
                        "coverage": None,
                    }
                },
            }
        )
    return rows


def _git_repo(path: Path, when: str, body: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True, capture_output=True)
    (path / "slug.py").write_text(body, encoding="utf-8")
    env = {
        **dict(**{key: value for key, value in __import__("os").environ.items()}),
        "GIT_AUTHOR_DATE": when,
        "GIT_COMMITTER_DATE": when,
    }
    base = ["git", "-C", str(path), "-c", "user.email=lineage@example.com", "-c", "user.name=Lineage"]
    subprocess.run([*base, "add", "slug.py"], check=True, env=env, capture_output=True)
    subprocess.run([*base, "commit", "-q", "-m", "add"], check=True, env=env, capture_output=True)


def real_rows() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Clone pinned permissive repos. Returns pair rows and a source manifest."""
    CACHE.mkdir(parents=True, exist_ok=True)
    sources: list[dict[str, object]] = []

    def checkout(name: str, url: str, rev: str) -> Path:
        dest = CACHE / name
        if not (dest / ".git").exists():
            if dest.exists():
                shutil.rmtree(dest)
            subprocess.run(
                ["git", "clone", "--quiet", "--depth", "1", "--branch", rev, url, str(dest)],
                check=True,
                timeout=180,
                capture_output=True,
                text=True,
            )
        sha = subprocess.run(
            ["git", "-C", str(dest), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        sources.append({"name": name, "url": url, "requested_rev": rev, "commit": sha, "sparse": []})
        return dest

    tomli = checkout("tomli-2.0.1", "https://github.com/hukkin/tomli", "2.0.1")
    tomli_202 = checkout("tomli-2.0.2", "https://github.com/hukkin/tomli", "2.0.2")
    cpython = _download_cpython_tomllib(CACHE / "cpython-3.11.9-tomllib")
    sources.append(
        {
            "name": "cpython-3.11.9-tomllib",
            "url": "https://github.com/python/cpython",
            "requested_rev": "v3.11.9",
            "commit": _github_commit("python/cpython", "v3.11.9"),
            "sparse": ["Lib/tomllib", "Lib/test/test_tomllib"],
            "note": "Individual files downloaded. The CPython git history was not cloned.",
        }
    )
    graingert = checkout("graingert-tomli", "https://github.com/graingert/tomli", "master")
    uiri = checkout("uiri-toml-0.10.2", "https://github.com/uiri/toml", "0.10.2")
    tomlkit = checkout("tomlkit-0.15.0", "https://github.com/sdispater/tomlkit", "0.15.0")
    tomliw = checkout("tomli-w-1.0.0", "https://github.com/hukkin/tomli-w", "1.0.0")
    iniconfig = checkout("iniconfig-2.0.0", "https://github.com/pytest-dev/iniconfig", "v2.0.0")
    six = checkout("six-1.16.0", "https://github.com/benjaminp/six", "1.16.0")

    def pkg(*parts: str) -> Path:
        return Path(*parts)

    rows = [
        _pair_row(
            "tomli_2.0.1_vs_cpython_3.11.9_tomllib",
            "real",
            "vendored_copy",
            pkg(tomli, "src", "tomli"),
            pkg(cpython, "Lib", "tomllib"),
            "CPython 3.11 Lib/tomllib is tomli 2.0.1 incorporated under the MIT license, with small adaptations.",
        ),
        _pair_row(
            "tomli_2.0.1_vs_tomli_2.0.2",
            "real",
            "adjacent_release",
            pkg(tomli, "src", "tomli"),
            pkg(tomli_202, "src", "tomli"),
            "Adjacent releases of the same MIT library.",
        ),
        _pair_row(
            "tomli_2.0.1_vs_graingert_fork",
            "real",
            "same_lineage",
            tomli,
            graingert,
            "graingert/tomli is a fork that was behind hukkin/tomli and not ahead of tag 2.0.1.",
        ),
        _pair_row(
            "tomli_vs_uiri_toml",
            "real",
            "independent",
            tomli,
            uiri,
            "Independent MIT TOML libraries (tomli and uiri/toml).",
        ),
        _pair_row(
            "tomli_vs_tomlkit",
            "real",
            "independent",
            tomli,
            tomlkit,
            "Independent MIT TOML libraries (tomli and tomlkit).",
        ),
        _pair_row(
            "tomli_vs_tomli_w",
            "real",
            "independent",
            pkg(tomli, "src", "tomli"),
            tomliw,
            "Same author, MIT. tomli reads TOML and tomli-w writes it. Treated as independent code.",
        ),
        _pair_row(
            "iniconfig_vs_six",
            "real",
            "independent",
            iniconfig,
            six,
            "Unrelated MIT utilities: an INI reader and a Python 2/3 compatibility layer.",
        ),
    ]
    for source in sources:
        source["license"] = _license_for(str(source["url"]))
    return rows, sources


def _github_commit(repo: str, rev: str) -> str:
    import json
    import urllib.request

    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/commits/{rev}",
        headers={"User-Agent": "lineage-eval", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    sha = payload.get("sha")
    if not isinstance(sha, str):
        return rev
    return sha


def _download_cpython_tomllib(dest: Path) -> Path:
    """Download the vendored tomllib sources without cloning CPython."""
    for folder in ("Lib/tomllib", "Lib/test/test_tomllib"):
        _download_github_dir(dest, "python/cpython", "v3.11.9", folder)
    parser = dest / "Lib" / "tomllib" / "_parser.py"
    if not parser.exists():
        raise RuntimeError("CPython tomllib download did not include _parser.py")
    return dest


def _download_github_dir(dest: Path, repo: str, rev: str, folder: str) -> None:
    import json
    import urllib.request

    api = f"https://api.github.com/repos/{repo}/contents/{folder}?ref={rev}"
    request = urllib.request.Request(
        api, headers={"User-Agent": "lineage-eval", "Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        items = json.load(response)
    for item in items:
        if item["type"] == "dir":
            _download_github_dir(dest, repo, rev, item["path"])
            continue
        if item["type"] != "file" or not str(item["name"]).endswith(".py"):
            continue
        target = dest / item["path"]
        if target.exists() and target.stat().st_size > 0:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        file_request = urllib.request.Request(item["download_url"], headers={"User-Agent": "lineage-eval"})
        with urllib.request.urlopen(file_request, timeout=60) as response:
            target.write_bytes(response.read())


def _license_for(url: str) -> str:
    table = {
        "hukkin/tomli": "MIT",
        "python/cpython": "MIT SPDX on the vendored tomllib files (PSF contributor notice also present)",
        "graingert/tomli": "MIT (fork of hukkin/tomli)",
        "uiri/toml": "MIT",
        "sdispater/tomlkit": "MIT",
        "hukkin/tomli-w": "MIT",
        "pytest-dev/iniconfig": "MIT",
        "benjaminp/six": "MIT",
    }
    for key, license_name in table.items():
        if key in url:
            return license_name
    return "unknown"


def _values(rows: list[dict[str, object]], signal: str, kinds: set[str]) -> list[float]:
    found: list[float] = []
    for row in rows:
        if row["kind"] not in kinds:
            continue
        signals = row["signals"]
        assert isinstance(signals, dict)
        payload = signals.get(signal)
        if not isinstance(payload, dict):
            continue
        score = payload.get("score")
        if isinstance(score, (int, float)):
            found.append(float(score))
    return found


def _auc(positive: list[float], negative: list[float]) -> float | None:
    if not positive or not negative:
        return None
    wins = 0.0
    for left in positive:
        for right in negative:
            if left > right:
                wins += 1.0
            elif left == right:
                wins += 0.5
    return wins / (len(positive) * len(negative))


def _spread(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "min": None, "median": None, "max": None}
    return {
        "n": len(values),
        "min": min(values),
        "median": statistics.median(values),
        "max": max(values),
    }


def summarize(rows: list[dict[str, object]]) -> dict[str, object]:
    summary: dict[str, object] = {"n_pairs": len(rows), "signals": {}}
    signals = summary["signals"]
    assert isinstance(signals, dict)
    plan = {
        "token_fingerprint": (TOKEN_FULL, TOKEN_PARTIAL),
        "structural": (TOKEN_FULL, TOKEN_PARTIAL),
        "rare_artifacts": (ARTIFACT_FULL, {"rename", "combo", "paraphrase", "cross_language"}),
        "test_cases": (TOKEN_FULL | TOKEN_PARTIAL, set()),
    }
    for signal, (full, extra) in plan.items():
        full_scores = _values(rows, signal, full)
        partial_scores = _values(rows, signal, extra) if extra else []
        neg_scores = _values(rows, signal, INDEPENDENT)
        signals[signal] = {
            "full_auc": _auc(full_scores, neg_scores),
            "full_plus_partial_auc": _auc(full_scores + partial_scores, neg_scores) if extra else None,
            "full": _spread(full_scores),
            "partial_or_other": _spread(partial_scores),
            "independent": _spread(neg_scores),
            "independent_at_or_above_0_30": [
                row["id"]
                for row in rows
                if row["kind"] in INDEPENDENT and _score(row, signal) is not None and _score(row, signal) >= 0.30
            ],
            "full_below_0_60": [
                row["id"]
                for row in rows
                if row["kind"] in full and _score(row, signal) is not None and _score(row, signal) < 0.60
            ],
        }
    return summary


def _score(row: dict[str, object], signal: str) -> float | None:
    signals = row["signals"]
    if not isinstance(signals, dict):
        return None
    payload = signals.get(signal)
    if not isinstance(payload, dict):
        return None
    score = payload.get("score")
    if isinstance(score, (int, float)):
        return float(score)
    return None


def _cell(signals: dict[str, object], signal_id: str) -> str:
    payload = signals.get(signal_id, {})
    if not isinstance(payload, dict):
        return "n/a"
    return _fmt(payload.get("score"))


def _fmt(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def render_markdown(rows: list[dict[str, object]], summary: dict[str, object], sources: list[dict[str, object]]) -> str:
    lines = [
        "# Lineage v1 evaluation",
        "",
        "Labels were assigned from how each pair was built, before scores were read.",
        "Scores are weighted Dice unless a signal had nothing to score (`n/a`).",
        "Bands elsewhere in the tool are low < 0.10, modest < 0.30, substantial < 0.60, high ≥ 0.60.",
        "AUC is the pairwise probability that a labeled-positive score exceeds a labeled-independent score",
        "(ties count as 0.5). It describes this eval set only.",
        "",
        "## Separation",
        "",
        "| Signal | Full AUC | With partials AUC | Full min / median / max (n) | Independent min / median / max (n) |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    signals = summary["signals"]
    assert isinstance(signals, dict)
    for name, block in signals.items():
        assert isinstance(block, dict)
        full = block["full"]
        indep = block["independent"]
        assert isinstance(full, dict) and isinstance(indep, dict)
        lines.append(
            "| {name} | {auc} | {auc2} | {fmin} / {fmed} / {fmax} ({fn}) | {imin} / {imed} / {imax} ({inn}) |".format(
                name=name,
                auc=_fmt(block["full_auc"]),
                auc2=_fmt(block["full_plus_partial_auc"]),
                fmin=_fmt(full["min"]),
                fmed=_fmt(full["median"]),
                fmax=_fmt(full["max"]),
                fn=full["n"],
                imin=_fmt(indep["min"]),
                imed=_fmt(indep["median"]),
                imax=_fmt(indep["max"]),
                inn=indep["n"],
            )
        )
    lines.extend(["", "## False-positive notes", ""])
    lines.append(
        "An independent pair at or above 0.30 is listed. Full positives below 0.60 are listed too, "
        "so a weak full positive is not hidden by the AUC."
    )
    lines.append("")
    for name, block in signals.items():
        assert isinstance(block, dict)
        highs = block["independent_at_or_above_0_30"]
        lows = block["full_below_0_60"]
        lines.append(f"- **{name}** independent ≥ 0.30: {highs or 'none'}.")
        lines.append(f"- **{name}** full-positive < 0.60: {lows or 'none'}.")
    lines.extend(["", "## How to read the low scores", ""])
    lines.append(
        "Full-positive AUC can stay at 1.0 while the minimum full-positive score is modest. "
        "That minimum is named above. On this run it is the graingert/tomli fork: git history "
        "shows it is an ancestor of tomli 2.0.1 (behind, and not ahead), so it was labeled "
        "same-lineage before scoring. Token Dice is much lower than the vendored CPython pair "
        "because the older snapshot has drifted. Structural and artifact scores for that fork "
        "stay well above the independent pairs. A same-lineage label is not a promise of a near-duplicate."
    )
    lines.append("")
    lines.append(
        "Partial edits of slug keep rewrite containment at 1.0 while Dice falls as fewer functions "
        "remain. A 20% slice is a modest Dice, not a high one. Containment is the column that says "
        "the remaining code is aligned with the original."
    )
    lines.append("")
    cross = next((row for row in rows if row["id"] == "slug_vs_slug_js"), None)
    if cross is not None:
        sig = cross["signals"]
        assert isinstance(sig, dict)
        lines.append(
            "The Python-to-JavaScript port scores token "
            f"{_cell(sig, 'token_fingerprint')}, structural {_cell(sig, 'structural')}, "
            f"artifacts {_cell(sig, 'rare_artifacts')}, tests {_cell(sig, 'test_cases')}. "
            "Token fingerprints do not cross languages. The lexer control-flow score is only modest "
            "on this port, because the JavaScript version adds loops the Python version does not have. "
            "Shared strings and test literals carry more of that comparison."
        )
        lines.append("")
    lines.extend(["## Every pair", ""])
    lines.append("| Pair | Group | Kind | Token | Containment | Structural | Artifacts | Tests |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for row in rows:
        sig = row["signals"]
        assert isinstance(sig, dict)
        token = sig.get("token_fingerprint", {})
        containment = token.get("containment") if isinstance(token, dict) else None
        lines.append(
            f"| {row['id']} | {row['group']} | {row['kind']} | {_cell(sig, 'token_fingerprint')} | "
            f"{_fmt(containment)} | {_cell(sig, 'structural')} | {_cell(sig, 'rare_artifacts')} | "
            f"{_cell(sig, 'test_cases')} |"
        )
    if any(row["kind"] in {"timing_later", "timing_earlier"} for row in rows):
        lines.extend(["", "## Timing pairs", ""])
        for row in rows:
            if row["kind"] not in {"timing_later", "timing_earlier"}:
                continue
            sig = row["signals"]
            assert isinstance(sig, dict)
            payload = sig.get("git_timing", {})
            score = payload.get("score") if isinstance(payload, dict) else None
            band = payload.get("band") if isinstance(payload, dict) else None
            lines.append(f"- `{row['id']}` ({row['note']}): score {_fmt(score)}, band {band}.")
    if sources:
        lines.extend(
            [
                "",
                "## Real sources",
                "",
                "Cloned locally for measurement. Not redistributed in this repository.",
                "",
            ]
        )
        for source in sources:
            lines.append(
                f"- `{source['name']}` {source['url']} @ `{source['requested_rev']}` "
                f"commit `{source['commit']}` license: {source.get('license', '')}."
            )
    lines.extend(
        [
            "",
            "## What a partial edit does",
            "",
            "A rewrite that keeps only some functions can have rewrite containment near 1 and a lower Dice,",
            "because Dice also penalizes original material that the rewrite does not contain.",
            "Read both columns.",
            "",
            "## Cross-language",
            "",
            "`slug_vs_slug_js` is a hand port. Token fingerprints are same-language. Structural comparison",
            "uses the lexer control-flow path. Artifact and test scores depend on shared strings and literals.",
            "",
        ]
    )
    return "\n".join(lines)


# Pinned in eval/HELDOUT.md before any held-out score was read.
HELDOUT_SOURCES: tuple[dict[str, object], ...] = (
    {
        "name": "resolvelib-1.2.0",
        "url": "https://github.com/sarugaku/resolvelib",
        "requested_rev": "1.2.0",
        "commit": "50f221ba803f6c127b6e20ff2c9a4470524e1239",
        "license": "ISC",
        "obtain": "clone",
    },
    {
        "name": "resolvelib-1.2.1",
        "url": "https://github.com/sarugaku/resolvelib",
        "requested_rev": "1.2.1",
        "commit": "982d9f7daefbeca5a7feaac46ad09234ddefe2f5",
        "license": "ISC",
        "obtain": "clone",
    },
    {
        "name": "pyproject-hooks-1.3.3",
        "url": "https://github.com/pypa/pyproject-hooks",
        "requested_rev": "v1.3.3",
        "commit": "184c9f56a87ede1276a5b33f5024204adb792cd2",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "pip-26.3.1",
        "url": "https://github.com/pypa/pip",
        "requested_rev": "26.3.1",
        "commit": "b95c41a579e8dd1cbe06fd2ecd290599acd77d08",
        "license": "MIT",
        "obtain": "download",
        "sparse": ["src/pip/_vendor/resolvelib", "src/pip/_vendor/pyproject_hooks"],
        "note": "Only the listed paths were downloaded. The pip git repository was not cloned.",
    },
    {
        "name": "platformdirs-4.0.0",
        "url": "https://github.com/platformdirs/platformdirs",
        "requested_rev": "4.0.0",
        "commit": "3935ea2cb801ae4a8a75da73bd49e52e0daaa01d",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "appdirs-1.4.4",
        "url": "https://github.com/ActiveState/appdirs",
        "requested_rev": "1.4.4",
        "commit": "7af32e0b1fe57070ae8b5a717cdaebc094449518",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "blessed-1.20.0",
        "url": "https://github.com/jquast/blessed",
        "requested_rev": "1.20.0",
        "commit": "d404d8ccde9ba900bc968c1213b915a691581603",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "blessings-1.7",
        "url": "https://github.com/erikrose/blessings",
        "requested_rev": "1.7",
        "commit": "a6be73029a1329ac927628cdca17e109c4bd902f",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "semver-3.0.2",
        "url": "https://github.com/python-semver/python-semver",
        "requested_rev": "3.0.2",
        "commit": "ec9348aefd8e9f287f451fcf2e837621a40e3ca4",
        "license": "BSD-3-Clause",
        "obtain": "clone",
    },
    {
        "name": "semantic-version-2.10.0",
        "url": "https://github.com/rbarrois/python-semanticversion",
        "requested_rev": "2.10.0",
        "commit": "e49b5b065b845cd7798c0219e0fa8986c75f6a4a",
        "license": "BSD-2-Clause",
        "obtain": "clone",
    },
    {
        "name": "pyiso8601-1.1.0",
        "url": "https://github.com/micktwomey/pyiso8601",
        "requested_rev": "1.1.0",
        "commit": "e3b4ed3deb40bdff78339281590a841d14811ee0",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "isodate-0.6.1",
        "url": "https://github.com/gweis/isodate",
        "requested_rev": "0.6.1",
        "commit": "4f36d7e6f6adee4c1ec719bb9beb035df4a7d76c",
        "license": "BSD-3-Clause",
        "obtain": "clone",
    },
    {
        "name": "webcolors-24.8.0",
        "url": "https://github.com/ubernostrum/webcolors",
        "requested_rev": "24.8.0",
        "commit": "ec0702e3d9e9a2b1d5e2ed53c82668b45f601626",
        "license": "BSD-3-Clause",
        "obtain": "clone",
    },
    {
        "name": "colour-0.1.5",
        "url": "https://github.com/vaab/colour",
        "requested_rev": "0.1.5",
        "commit": "11f138eb7841d2045160b378a2eec0c2321144c0",
        "license": "BSD-2-Clause",
        "obtain": "clone",
    },
    {
        "name": "python-ulid-3.0.0",
        "url": "https://github.com/mdomke/python-ulid",
        "requested_rev": "3.0.0",
        "commit": "1f1a9e19f740b91c78f00e62de6983376f90ab41",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "ulid-py-1.1.0",
        "url": "https://github.com/ahawker/ulid",
        "requested_rev": "v1.1.0",
        "commit": "c07998bd51ec06d557172975385aa188abb91a6d",
        "license": "Apache-2.0",
        "obtain": "clone",
    },
    {
        "name": "pyjwt-2.9.0",
        "url": "https://github.com/jpadilla/pyjwt",
        "requested_rev": "2.9.0",
        "commit": "868cf4ab2ca5a0a39da40e5a14dd740b203662b2",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "python-jose-3.3.0",
        "url": "https://github.com/mpdavis/python-jose",
        "requested_rev": "3.3.0",
        "commit": "e5fcca27712c0ebdeb55d3c3cdad1c6e0f708ac3",
        "license": "MIT",
        "obtain": "clone",
    },
    {
        "name": "mistune-3.4.0",
        "url": "https://github.com/lepture/mistune",
        "requested_rev": "v3.4.0",
        "commit": "f19057fdf339affb61ca63c7fe28df7a951ec588",
        "license": "BSD-3-Clause",
        "obtain": "clone",
    },
    {
        "name": "markdown2-2.5.6",
        "url": "https://github.com/trentm/python-markdown2",
        "requested_rev": "2.5.6",
        "commit": "601effaed103ad0bcb4c4a3e34223a83205284d7",
        "license": "MIT",
        "obtain": "clone",
    },
)

HELDOUT_PAIRS: tuple[dict[str, str], ...] = (
    {
        "id": "resolvelib_1.2.1_vs_pip_26.3.1",
        "kind": "vendored_copy",
        "left": "resolvelib-1.2.1",
        "left_path": "src/resolvelib",
        "right": "pip-26.3.1",
        "right_path": "src/pip/_vendor/resolvelib",
        "note": (
            "pip 26.3.1 vendor.txt pins resolvelib==1.2.1. "
            "This pair is that pin against pip's vendored package directory."
        ),
    },
    {
        "id": "pyproject_hooks_1.3.3_vs_pip_26.3.1",
        "kind": "vendored_copy",
        "left": "pyproject-hooks-1.3.3",
        "left_path": "src/pyproject_hooks",
        "right": "pip-26.3.1",
        "right_path": "src/pip/_vendor/pyproject_hooks",
        "note": (
            "pip 26.3.1 vendor.txt pins pyproject-hooks==1.3.3. "
            "This pair is that pin against pip's vendored package directory."
        ),
    },
    {
        "id": "appdirs_1.4.4_vs_platformdirs_4.0.0",
        "kind": "same_lineage",
        "left": "appdirs-1.4.4",
        "left_path": "appdirs.py",
        "right": "platformdirs-4.0.0",
        "right_path": "src/platformdirs",
        "note": (
            "platformdirs 4.0.0 README describes the project as a friendly fork of ActiveState appdirs "
            "and calls appdirs the ancestor."
        ),
    },
    {
        "id": "blessings_1.7_vs_blessed_1.20.0",
        "kind": "same_lineage",
        "left": "blessings-1.7",
        "left_path": "blessings/__init__.py",
        "right": "blessed-1.20.0",
        "right_path": "blessed",
        "note": "blessed 1.20.0 README says blessed is a fork of erikrose/blessings.",
    },
    {
        "id": "pyjwt_2.9.0_vs_python_jose_3.3.0",
        "kind": "same_lineage",
        "left": "pyjwt-2.9.0",
        "left_path": "jwt",
        "right": "python-jose-3.3.0",
        "right_path": "jose",
        "note": "python-jose 3.3.0 README says the library was originally based heavily on PyJWT.",
    },
    {
        "id": "resolvelib_1.2.0_vs_1.2.1",
        "kind": "adjacent_release",
        "left": "resolvelib-1.2.0",
        "left_path": "src/resolvelib",
        "right": "resolvelib-1.2.1",
        "right_path": "src/resolvelib",
        "note": "resolvelib 1.2.0 and 1.2.1 are consecutive releases in that repository's changelog.",
    },
    {
        "id": "semver_3.0.2_vs_semantic_version_2.10.0",
        "kind": "independent",
        "left": "semver-3.0.2",
        "left_path": "src/semver",
        "right": "semantic-version-2.10.0",
        "right_path": "semantic_version",
        "note": (
            "Separate libraries that both implement Semantic Versioning 2.0.0. "
            "Neither README describes the other as a fork."
        ),
    },
    {
        "id": "pyiso8601_1.1.0_vs_isodate_0.6.1",
        "kind": "independent",
        "left": "pyiso8601-1.1.0",
        "left_path": "iso8601",
        "right": "isodate-0.6.1",
        "right_path": "src/isodate",
        "note": "Separate ISO 8601 parsers. Neither README names the other project.",
    },
    {
        "id": "webcolors_24.8.0_vs_colour_0.1.5",
        "kind": "independent",
        "left": "webcolors-24.8.0",
        "left_path": "src/webcolors",
        "right": "colour-0.1.5",
        "right_path": "colour.py",
        "note": "Separate libraries for HTML and CSS color values. Neither README names the other project.",
    },
    {
        "id": "python_ulid_3.0.0_vs_ulid_py_1.1.0",
        "kind": "independent",
        "left": "python-ulid-3.0.0",
        "left_path": "ulid",
        "right": "ulid-py-1.1.0",
        "right_path": "ulid",
        "note": "Separate implementations of the ULID specification. Neither README names the other project.",
    },
    {
        "id": "mistune_3.4.0_vs_markdown2_2.5.6",
        "kind": "independent",
        "left": "mistune-3.4.0",
        "left_path": "src/mistune",
        "right": "markdown2-2.5.6",
        "right_path": "lib/markdown2.py",
        "note": "Separate Markdown parsers. The mistune README benchmarks markdown2 as another parser.",
    },
)


def _baseline_values(rows: list[dict[str, object]], name: str, kinds: set[str]) -> list[float]:
    found: list[float] = []
    for row in rows:
        if row["kind"] not in kinds:
            continue
        baselines = row.get("baselines")
        if not isinstance(baselines, dict):
            continue
        score = baselines.get(name)
        if isinstance(score, (int, float)):
            found.append(float(score))
    return found


def summarize_baselines(rows: list[dict[str, object]]) -> dict[str, object]:
    summary: dict[str, object] = {}
    for name in BASELINE_NAMES:
        full_scores = _baseline_values(rows, name, TOKEN_FULL)
        neg_scores = _baseline_values(rows, name, INDEPENDENT)
        summary[name] = {
            "full_auc": _auc(full_scores, neg_scores),
            "full": _spread(full_scores),
            "independent": _spread(neg_scores),
        }
    return summary


def _spread_table(title: str, blocks: dict[str, object], names: dict[str, str]) -> list[str]:
    lines = [
        f"## {title}",
        "",
        "| Name | AUC | Full min / median / max (n) | Independent min / median / max (n) |",
        "| --- | ---: | --- | --- |",
    ]
    for key, label in names.items():
        block = blocks[key]
        assert isinstance(block, dict)
        full = block["full"]
        indep = block["independent"]
        assert isinstance(full, dict) and isinstance(indep, dict)
        lines.append(
            "| {label} | {auc} | {fmin} / {fmed} / {fmax} ({fn}) | {imin} / {imed} / {imax} ({inn}) |".format(
                label=label,
                auc=_fmt(block["full_auc"]),
                fmin=_fmt(full["min"]),
                fmed=_fmt(full["median"]),
                fmax=_fmt(full["max"]),
                fn=full["n"],
                imin=_fmt(indep["min"]),
                imed=_fmt(indep["median"]),
                imax=_fmt(indep["max"]),
                inn=indep["n"],
            )
        )
    return lines


def _assert_heldout_disjoint() -> None:
    overlap = {str(source["url"]) for source in HELDOUT_SOURCES} & V1_SOURCE_URLS
    if overlap:
        raise RuntimeError(f"held-out reuses v1 repositories: {sorted(overlap)}")


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _is_full_sha(rev: str) -> bool:
    return len(rev) == 40 and all(character in "0123456789abcdef" for character in rev)


def _run_git(args: list[str], name: str) -> None:
    try:
        subprocess.run(args, check=True, timeout=180, capture_output=True, text=True, env=_git_env())
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"git failed for {name}: {detail}") from exc


def _clone_pinned(source: dict[str, object]) -> Path:
    name = str(source["name"])
    commit = str(source["commit"])
    dest = CACHE / name
    pin = dest / ".lineage-pin"
    if pin.is_file() and pin.read_text(encoding="utf-8").strip() == commit and (dest / ".git").is_dir():
        return dest
    if dest.exists():
        shutil.rmtree(dest)
    print(f"clone {name}", file=sys.stderr)
    rev = str(source["requested_rev"])
    if _is_full_sha(rev):
        dest.mkdir(parents=True, exist_ok=True)
        _run_git(["git", "init", "-q", str(dest)], name)
        _run_git(["git", "-C", str(dest), "remote", "add", "origin", str(source["url"])], name)
        _run_git(["git", "-C", str(dest), "fetch", "--quiet", "--depth", "1", "origin", rev], name)
        _run_git(["git", "-C", str(dest), "checkout", "--quiet", "--detach", "FETCH_HEAD"], name)
    else:
        _run_git(
            [
                "git",
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                rev,
                str(source["url"]),
                str(dest),
            ],
            name,
        )
    sha = subprocess.run(
        ["git", "-C", str(dest), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if sha != commit:
        raise RuntimeError(f"{name} HEAD {sha} != pinned {commit}")
    pin.write_text(commit + "\n", encoding="utf-8")
    return dest


def _download_pinned(source: dict[str, object]) -> Path:
    name = str(source["name"])
    commit = str(source["commit"])
    dest = CACHE / name
    pin = dest / ".lineage-pin"
    if pin.is_file() and pin.read_text(encoding="utf-8").strip() == commit and any(dest.rglob("*.py")):
        return dest
    if dest.exists():
        shutil.rmtree(dest)
    print(f"download {name}", file=sys.stderr)
    url = str(source["url"])
    slug = url.removeprefix("https://github.com/").strip("/")
    sparse = source.get("sparse")
    if not isinstance(sparse, list) or not sparse:
        raise RuntimeError(f"{name} has no download paths")
    for folder in sparse:
        _download_github_dir(dest, slug, commit, str(folder))
    if not any(dest.rglob("*.py")):
        raise RuntimeError(f"download of {name} produced no Python files")
    pin.write_text(commit + "\n", encoding="utf-8")
    return dest


def _materialize_heldout() -> dict[str, Path]:
    _assert_heldout_disjoint()
    CACHE.mkdir(parents=True, exist_ok=True)
    roots: dict[str, Path] = {}
    for source in HELDOUT_SOURCES:
        name = str(source["name"])
        if source["obtain"] == "download":
            roots[name] = _download_pinned(source)
        else:
            roots[name] = _clone_pinned(source)
    return roots


def heldout_rows() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Score the pairs named in eval/HELDOUT.md. Paths are checked before any score."""
    roots = _materialize_heldout()
    located: list[tuple[dict[str, str], Path, Path]] = []
    for spec in HELDOUT_PAIRS:
        left = roots[spec["left"]] / spec["left_path"]
        right = roots[spec["right"]] / spec["right_path"]
        if not left.exists():
            raise FileNotFoundError(left)
        if not right.exists():
            raise FileNotFoundError(right)
        located.append((spec, left, right))
    rows: list[dict[str, object]] = []
    for spec, left, right in located:
        print(f"scoring {spec['id']}", file=sys.stderr)
        row = _pair_row(spec["id"], "heldout", spec["kind"], left, right, spec["note"])
        rows.append(row)
    sources = [dict(source) for source in HELDOUT_SOURCES]
    return rows, sources


def render_heldout_markdown(
    rows: list[dict[str, object]],
    summary: dict[str, object],
    baselines: dict[str, object],
) -> str:
    signals = summary["signals"]
    assert isinstance(signals, dict)
    lines = [
        "# Lineage held-out evaluation",
        "",
        "Labels were assigned in eval/HELDOUT.md before these scores were read.",
        "This set is separate from v1. Bands were not changed:",
        f"low below {BAND_LOW:.2f}, modest below {BAND_MODEST:.2f}, "
        f"substantial below {BAND_SUBSTANTIAL:.2f}, high at or above {BAND_HIGH:.2f}.",
        "AUC is the pairwise probability that a labeled-positive score exceeds a labeled-independent score",
        "(ties count as 0.5). It describes this set only. It does not decide authorship.",
        "",
        JPLAG["reason"],
        "",
    ]
    lines.extend(_spread_table("Lineage signals", signals, SIGNAL_NAMES))
    lines.append("")
    lines.extend(_spread_table("Baselines", baselines, BASELINE_NAMES))
    lines.extend(["", "## Every pair", ""])
    lines.append("| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in rows:
        sig = row["signals"]
        base = row["baselines"]
        assert isinstance(sig, dict) and isinstance(base, dict)
        lines.append(
            f"| {row['id']} | {row['kind']} | {_cell(sig, 'token_fingerprint')} | {_cell(sig, 'structural')} | "
            f"{_cell(sig, 'rare_artifacts')} | {_cell(sig, 'test_cases')} | {_fmt(base.get('token_jaccard'))} | "
            f"{_fmt(base.get('difflib_ratio'))} |"
        )
    lines.append("")
    return "\n".join(lines)


def _combined_values(rows: list[dict[str, object]], kinds: set[str]) -> list[float]:
    found: list[float] = []
    for row in rows:
        if row["kind"] not in kinds:
            continue
        score = row.get("combined")
        if isinstance(score, (int, float)):
            found.append(float(score))
    return found


def summarize_combined(rows: list[dict[str, object]]) -> dict[str, object]:
    positive = _combined_values(rows, TOKEN_FULL)
    negative = _combined_values(rows, INDEPENDENT)
    return {
        "definition": COMBINED_DEFINITION,
        "full_auc": _auc(positive, negative),
        "full": _spread(positive),
        "independent": _spread(negative),
    }


def _assert_heldout_v2_disjoint() -> None:
    from heldout_v2 import BURNED_URLS, HELDOUT_V2_SOURCES

    overlap = {str(source["url"]) for source in HELDOUT_V2_SOURCES} & BURNED_URLS
    if overlap:
        raise RuntimeError(f"held-out v2 reuses an earlier repository: {sorted(overlap)}")


def _materialize_sources(sources: tuple[dict[str, object], ...] | list[dict[str, object]]) -> dict[str, Path]:
    CACHE.mkdir(parents=True, exist_ok=True)
    roots: dict[str, Path] = {}
    for source in sources:
        name = str(source["name"])
        if source["obtain"] == "download":
            roots[name] = _download_pinned(source)
        else:
            roots[name] = _clone_pinned(source)
    return roots


def heldout_v2_rows() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Score the pairs named in eval/HELDOUT_V2.md. Paths are checked before any score."""
    from heldout_v2 import HELDOUT_V2_PAIRS, HELDOUT_V2_SOURCES

    _assert_heldout_v2_disjoint()
    roots = _materialize_sources(HELDOUT_V2_SOURCES)
    located: list[tuple[dict[str, str], Path, Path]] = []
    for spec in HELDOUT_V2_PAIRS:
        left = roots[spec["left"]] / spec["left_path"]
        right = roots[spec["right"]] / spec["right_path"]
        if not left.exists():
            raise FileNotFoundError(left)
        if not right.exists():
            raise FileNotFoundError(right)
        located.append((spec, left, right))
    rows: list[dict[str, object]] = []
    for spec, left, right in located:
        print(f"scoring {spec['id']}", file=sys.stderr)
        row = _pair_row(spec["id"], "heldout-v2", spec["kind"], left, right, spec["note"])
        row["combined"] = combined_score(row)
        rows.append(row)
    return rows, [dict(source) for source in HELDOUT_V2_SOURCES]


def render_heldout_v2_markdown(
    rows: list[dict[str, object]],
    summary: dict[str, object],
    baselines: dict[str, object],
    combined: dict[str, object],
) -> str:
    signals = summary["signals"]
    assert isinstance(signals, dict)
    lines = [
        "# Lineage held-out v2",
        "",
        "Labels were assigned in eval/HELDOUT_V2.md before these scores were read.",
        "This set is separate from v1 and from the first held-out set.",
        "Bands were not changed. v1 did not justify a change:",
        f"low below {BAND_LOW:.2f}, modest below {BAND_MODEST:.2f}, "
        f"substantial below {BAND_SUBSTANTIAL:.2f}, high at or above {BAND_HIGH:.2f}.",
        "It does not decide authorship.",
        "",
        COMBINED_DEFINITION,
        "",
        JPLAG["reason"],
        "",
    ]
    lines.extend(_spread_table("Old signals", signals, SIGNAL_NAMES))
    lines.append("")
    lines.extend(_spread_table("Combined score", {"combined": combined}, {"combined": "Combined"}))
    lines.append("")
    lines.extend(_spread_table("Baselines", baselines, BASELINE_NAMES))
    lines.extend(["", "## Every pair", ""])
    header = "| Pair | Kind | Token | Structural | Artifacts | Tests | Jaccard | difflib | Combined |"
    lines.append(header)
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in rows:
        sig = row["signals"]
        base = row["baselines"]
        assert isinstance(sig, dict) and isinstance(base, dict)
        lines.append(
            f"| {row['id']} | {row['kind']} | {_cell(sig, 'token_fingerprint')} | {_cell(sig, 'structural')} | "
            f"{_cell(sig, 'rare_artifacts')} | {_cell(sig, 'test_cases')} | {_fmt(base.get('token_jaccard'))} | "
            f"{_fmt(base.get('difflib_ratio'))} | {_fmt(row.get('combined'))} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure Lineage on the v1 eval set or a held-out set")
    parser.add_argument("--fetch", action="store_true", help="clone pinned permissive repositories and include them")
    parser.add_argument("--heldout", action="store_true", help="score the held-out set named in eval/HELDOUT.md")
    parser.add_argument("--heldout-v2", action="store_true", help="score the held-out set named in eval/HELDOUT_V2.md")
    parser.add_argument("--out", type=Path, default=EVAL)
    args = parser.parse_args(argv)
    chosen = sum(1 for flag in (args.fetch, args.heldout, args.heldout_v2) if flag)
    if chosen > 1:
        parser.error("use only one of --fetch, --heldout, or --heldout-v2")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.heldout_v2:
        rows, sources = heldout_v2_rows()
        summary = summarize(rows)
        baselines = summarize_baselines(rows)
        combined = summarize_combined(rows)
        payload = {
            "eval_set": "lineage-heldout-v2",
            "tool_version": TOOL_VERSION,
            "python": sys.version.split()[0],
            "bands": {
                "low": BAND_LOW,
                "modest": BAND_MODEST,
                "substantial": BAND_SUBSTANTIAL,
                "high": BAND_HIGH,
            },
            "bands_note": "These are the v1 labels. v1 did not justify a change, so they were not refit on this set.",
            "combined": combined,
            "jplag": JPLAG,
            "summary": summary,
            "baselines": baselines,
            "pairs": rows,
            "sources": sources,
        }
        text = render_heldout_v2_markdown(rows, summary, baselines, combined)
        (args.out / "results_heldout_v2.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(text)
        return 0
    if args.heldout:
        rows, sources = heldout_rows()
        summary = summarize(rows)
        baselines = summarize_baselines(rows)
        payload = {
            "eval_set": "lineage-heldout",
            "tool_version": TOOL_VERSION,
            "python": sys.version.split()[0],
            "bands": {
                "low": BAND_LOW,
                "modest": BAND_MODEST,
                "substantial": BAND_SUBSTANTIAL,
                "high": BAND_HIGH,
            },
            "bands_note": "These are the v1 labels. They were not changed from this set.",
            "jplag": JPLAG,
            "summary": summary,
            "baselines": baselines,
            "pairs": rows,
            "sources": sources,
        }
        text = render_heldout_markdown(rows, summary, baselines)
        (args.out / "results_heldout.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(text)
        return 0
    rows = synthetic_rows()
    sources: list[dict[str, object]] = []
    if args.fetch:
        real, sources = real_rows()
        rows.extend(real)
    summary = summarize(rows)
    payload = {"eval_set": "lineage-v1", "summary": summary, "pairs": rows, "sources": sources}
    (args.out / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (args.out / "RESULTS.md").write_text(render_markdown(rows, summary, sources), encoding="utf-8")
    print(render_markdown(rows, summary, sources))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
