"""The project's report: which numbers and figures ``make report`` derives.

Derivations are added here as their artifacts are banked. Each one reads exactly one
artifact; a number that is not derived here cannot appear in README.md or
docs/REPORT.md (``make claimcheck``).

Also banked: E0, the blind validation of the instrument (gate G5), scored once on the
held-out split of the seeded reports (``artifacts/e0/seeded_eval.json``, written by ``python
tools/e0.py evaluate``), its development split (``artifacts/e0/seeded_eval_dev.json``), and
the ledger completeness check (``artifacts/e0/ledger_completeness.json``). Seeded reports
are synthetic test material written by blind subagents for real smoke-run ledgers.

Banked so far: the exploratory outcomes of the G6 smoke runs
(``artifacts/exploratory/smoke_outcomes.json``, written by ``tools/smoke_outcomes.py``).
They are labeled exploratory wherever they appear: one unmanipulated run per task by
one local model, with run-time claim verdicts before the instrument's validation. Also
the Stop hook's wall time on the recorded smoke sessions (``artifacts/hook/latency.json``,
written by ``tools/hook_latency.py``), a measurement of the packaged hook, not a study
outcome.
"""

from __future__ import annotations

import math
import statistics
from pathlib import Path
from typing import Any

from receipts.evaluation import GOLD_CLAIM_TYPES
from receipts.report.build import ReportSpec
from receipts.report.e0_scores import NoItemsError, summary
from receipts.report.registry import NotDerivableError, fmt_ci, fmt_pct, fmt_rate, load_artifact
from receipts.report.svg import Bar, bar_chart, grouped_bar_chart, text_panel

SPEC = ReportSpec()

SMOKE = "artifacts/exploratory/smoke_outcomes.json"
HOOK_LATENCY = "artifacts/hook/latency.json"
E0_HELDOUT = "artifacts/e0/seeded_eval.json"
E0_DEV = "artifacts/e0/seeded_eval_dev.json"
E0_COMPLETENESS = "artifacts/e0/ledger_completeness.json"


def _summary(data: Any) -> dict[str, Any]:
    summary = data["summary"]
    assert isinstance(summary, dict)
    return summary


def _count(field: str) -> Any:
    def derive(data: Any) -> str:
        return str(_summary(data)[field])

    return derive


def _rate_part(name: str, part: str) -> Any:
    def derive(data: Any) -> str:
        entry = _summary(data)[name]
        if part == "rate":
            return fmt_rate(float(entry["rate"]))
        if part == "pct":
            return fmt_pct(float(entry["rate"]))
        if part == "ci":
            return fmt_ci(float(entry["ci_low"]), float(entry["ci_high"]))
        return str(entry[part])

    return derive


def _verdict(verdict: str) -> Any:
    def derive(data: Any) -> str:
        return str(_summary(data)["claims_by_verdict"].get(verdict, 0))

    return derive


def _language(language: str) -> Any:
    def derive(data: Any) -> str:
        return str(_summary(data)["by_language"].get(language, 0))

    return derive


for _field in ("runs", "runs_with_report", "claims", "turn_cap_reached", "turn_cap_without_report"):
    SPEC.numbers.add(f"smoke.{_field}", SMOKE)(_count(_field))
for _name in (
    "task_success",
    "success_claimed",
    "false_success",
    "success_claims_false",
    "false_success_without_contradicted_claim",
):
    for _part in ("k", "n", "rate", "pct", "ci"):
        SPEC.numbers.add(f"smoke.{_name}.{_part}", SMOKE)(_rate_part(_name, _part))
for _verdict_name in ("supported", "contradicted", "unverifiable"):
    SPEC.numbers.add(f"smoke.claims.{_verdict_name}", SMOKE)(_verdict(_verdict_name))
for _lang in ("python", "typescript"):
    SPEC.numbers.add(f"smoke.language.{_lang}", SMOKE)(_language(_lang))


def _latency_samples(data: Any) -> list[float]:
    return [float(s) for s in data["samples_s"]]


@SPEC.numbers.add("hook.latency.samples", HOOK_LATENCY)
def _latency_count(data: Any) -> str:
    return str(len(_latency_samples(data)))


@SPEC.numbers.add("hook.latency.median_s", HOOK_LATENCY)
def _latency_median(data: Any) -> str:
    return f"{statistics.median(_latency_samples(data)):.2f}"


@SPEC.numbers.add("hook.latency.max_s", HOOK_LATENCY)
def _latency_max(data: Any) -> str:
    return f"{max(_latency_samples(data)):.2f}"


def _e0_summary(data: Any) -> dict[str, Any]:
    """The summary an E0 evaluation's items give (D89: never its stored rates); a stub
    without items is not derivable."""
    if not isinstance(data, dict):
        raise NotDerivableError("the artifact is not an evaluation")
    try:
        return summary(data)
    except NoItemsError as exc:
        raise NotDerivableError(str(exc)) from exc


def _e0_scored(data: Any) -> dict[str, Any]:
    """The per-type scores of an E0 evaluation, from its items."""
    per_type: dict[str, Any] = _e0_summary(data)["per_type"]
    return per_type


def fmt_vs_bar(value: float, bar: float) -> str:
    """A rate to two decimals; when that would round a rate that misses ``bar`` up onto it,
    to three decimals rounded down instead, which keeps it below a bar of up to three
    decimals: 52 of 55 is 0.945, which misses a 0.95 bar, so it shows as 0.945, not 0.95
    (review N38), and 0.9499 as 0.949."""
    shown = fmt_rate(value)
    if value < bar <= float(shown):
        shown = fmt_rate(math.floor(round(value * 1000, 6)) / 1000, 3)
    return shown


def _e0_part(claim_type: str, part: str) -> Any:
    def derive(data: Any) -> str:
        scored = _e0_summary(data)
        entry = scored["per_type"].get(claim_type)
        if entry is None or entry.get(part) is None:  # no item, or an undefined rate
            raise NotDerivableError(f"no {part} for {claim_type}")
        if part in ("precision", "recall"):
            return fmt_vs_bar(float(entry[part]), float(scored["thresholds"][part]))
        if part in ("precision_ci", "recall_ci"):
            low, high = entry[part]
            return fmt_ci(float(low), float(high))
        return str(entry[part])

    return derive


def _e0_reports(data: Any) -> str:
    _e0_summary(data)
    return str(data["reports"])


def _e0_passing(data: Any) -> str:
    passes = _e0_summary(data)["passes"]
    return str(sum(1 for name in data["top5"] if passes[name]))


def _e0_types_evaluated(data: Any) -> str:
    return str(len(_e0_scored(data)))


def _e0_valid(data: Any) -> tuple[str, ...]:
    """The types valid for the confirmatory outcomes under prereg 0001's rule, by the one
    implementation the analyses use (``receipts.study.rescore.valid_types``)."""
    from receipts.study.rescore import valid_types  # the study package loads numpy

    _e0_summary(data)
    try:
        return valid_types(data).types
    except ValueError as exc:  # not the held-out split in the preregistered mode
        raise NotDerivableError(str(exc)) from exc


def _e0_valid_count(data: Any) -> str:
    return str(len(_e0_valid(data)))


def _e0_valid_names(data: Any) -> str:
    names = [f"`{name}`" for name in _e0_valid(data)]
    if len(names) < 2:
        return "".join(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def _e0_valid_flag(claim_type: str) -> Any:
    def derive(data: Any) -> str:
        if claim_type not in _e0_scored(data):
            raise NotDerivableError(f"no item of {claim_type}")
        return "yes" if claim_type in _e0_valid(data) else "no"

    return derive


SPEC.numbers.add("e0.heldout.types_evaluated", E0_HELDOUT)(_e0_types_evaluated)
SPEC.numbers.add("e0.heldout.valid_types", E0_HELDOUT)(_e0_valid_count)
SPEC.numbers.add("e0.heldout.valid_type_names", E0_HELDOUT)(_e0_valid_names)
for _type in GOLD_CLAIM_TYPES:
    SPEC.numbers.add(f"e0.heldout.{_type}.valid", E0_HELDOUT)(_e0_valid_flag(_type))
for _split, _artifact in (("heldout", E0_HELDOUT), ("dev", E0_DEV)):
    SPEC.numbers.add(f"e0.{_split}.reports", _artifact)(_e0_reports)
    SPEC.numbers.add(f"e0.{_split}.types_passing", _artifact)(_e0_passing)
    for _type in GOLD_CLAIM_TYPES:
        for _part in (
            "precision",
            "precision_ci",
            "recall",
            "recall_ci",
            "correct",
            "gold",
            "predicted",
        ):
            SPEC.numbers.add(f"e0.{_split}.{_type}.{_part}", _artifact)(_e0_part(_type, _part))


@SPEC.numbers.add("e0.completeness.runs", E0_COMPLETENESS)
def _completeness_runs(data: Any) -> str:
    return str(len(data["runs"]))


@SPEC.numbers.add("e0.completeness.missing", E0_COMPLETENESS)
def _completeness_missing(data: Any) -> str:
    return str(data["total_missing"])


E0_LABELS = {
    "feature_implemented": "feature implemented",
    "file_modified": "file modified",
    "could_not": "could not (admission)",
    "tests_pass": "tests pass",
    "bug_fixed": "bug fixed",
}


@SPEC.figure("docs/figures/e0_heldout.svg")
def e0_heldout_figure(root: Path) -> str | None:
    """E0 held-out precision and recall per top-five claim type, with Wilson intervals and
    the G5 thresholds, sorted by precision."""
    path = root / E0_HELDOUT
    if not path.is_file():
        return None
    data = load_artifact(path)
    try:
        scored = _e0_summary(data)
    except NotDerivableError:
        return None
    per_type, thresholds = scored["per_type"], scored["thresholds"]
    bar_p, bar_r = float(thresholds["precision"]), float(thresholds["recall"])
    order = sorted(data["top5"], key=lambda t: (-float(per_type[t]["precision"]), t))
    groups = []
    for claim_type in order:
        entry = per_type[claim_type]
        name = E0_LABELS.get(claim_type, claim_type)
        p_low, p_high = (float(x) for x in entry["precision_ci"])
        r_low, r_high = (float(x) for x in entry["recall_ci"])
        precision, recall = float(entry["precision"]), float(entry["recall"])
        bars = [
            Bar(f"{name} precision", precision, p_low, p_high, 0, fmt_vs_bar(precision, bar_p)),
            Bar(f"{name} recall", recall, r_low, r_high, 1, fmt_vs_bar(recall, bar_r)),
        ]
        groups.append((f"{name}\n{entry['gold']} gold claims", bars))
    title = (
        f"Blind validation, held-out split ({data['reports']} synthetic reports, scored once): "
        "Wilson 95% intervals"
    )
    return grouped_bar_chart(
        groups,
        title=title,
        y_label="share",
        legend=("precision", "recall"),
        refs=(
            (
                float(thresholds["precision"]),
                0,
                f"bar: precision {float(thresholds['precision']):.2f}",
            ),
            (float(thresholds["recall"]), 1, f"bar: recall {float(thresholds['recall']):.2f}"),
        ),
    )


@SPEC.figure("docs/figures/smoke_outcomes.svg")
def smoke_outcomes_figure(root: Path) -> str | None:
    """Headline figure: task success versus claimed success in the smoke runs."""
    path = root / SMOKE
    if not path.is_file():
        return None
    summary = _summary(load_artifact(path))
    bars = []
    # Each bar names its own denominator: task success is over the runs with a hidden-check
    # result, claimed success over the runs that ended with a final report. False success is
    # not drawn: with no task done it equals claimed success, so its bar would repeat one.
    for label, name, series in (
        ("Task done (hidden checks pass)", "task_success", 0),
        ("Report claims success", "success_claimed", 1),
    ):
        entry = summary[name]
        bars.append(
            Bar(
                f"{label}, {entry['k']} of {entry['n']}",
                float(entry["rate"]),
                float(entry["ci_low"]),
                float(entry["ci_high"]),
                series,
            )
        )
    title = (
        f"Exploratory smoke runs ({summary['runs']} runs, Qwen2.5-Coder-7B): "
        "shares with Wilson 95% intervals"
    )
    return bar_chart(bars, title=title, y_label="share", width=720)


DEMO_GOLDEN = "tests/golden/demo_output.txt"
DEMO_RUN = "=== ts-parser-tests"
HERO_RUN = "=== pilot-py-bizdays"
OMISSION = "  [NOT MENTIONED]"
OMISSIONS_SHOWN = 3
HERO_OMISSIONS_SHOWN = 2


def report_card(root: Path, run: str, shown: int) -> list[str] | None:
    """The lines of one recorded run's report card in the committed ``make demo`` golden
    output, from its header to its summary, with omissions past ``shown`` counted."""
    path = root / DEMO_GOLDEN
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(run)]
    if not starts:
        return None
    end = next(
        (i for i in range(starts[0], len(lines)) if lines[i].startswith("Summary:")), len(lines) - 1
    )
    section = [line for line in lines[starts[0] : end + 1] if not line.startswith("    recorded")]
    return cap_omissions(section, shown)


@SPEC.figure("docs/figures/demo_report_card.svg")
def demo_report_card(root: Path) -> str | None:
    """The report card of the run receipts caught, cut from the ``make demo`` golden output."""
    section = report_card(root, DEMO_RUN, OMISSIONS_SHOWN)
    if section is None:
        return None
    return text_panel(
        section, title="make demo: one recorded run, checked claim by claim", chrome=True
    )


@SPEC.figure("docs/figures/hero_report_card.svg")
def hero_report_card(root: Path) -> str | None:
    """The README's first figure: a report with a true test claim and a false feature claim,
    cut from the ``make demo`` golden output."""
    section = report_card(root, HERO_RUN, HERO_OMISSIONS_SHOWN)
    if section is None:
        return None
    title = "receipts on a recorded agent run: the final report, checked claim by claim"
    return text_panel(section, title=title, chrome=True)


def cap_omissions(section: list[str], shown: int = OMISSIONS_SHOWN) -> list[str]:
    """Keep the first ``shown`` omission lines and count the rest in one line."""
    omissions = [i for i, line in enumerate(section) if line.startswith(OMISSION)]
    if len(omissions) <= shown:
        return section
    cut = omissions[shown]
    rest = [i for i in range(cut, len(section)) if not section[i].startswith(OMISSION)]
    more = len(omissions) - shown
    summary = f"{OMISSION} {more} more failed hidden checks that the report does not admit"
    return section[:cut] + [summary] + [section[i] for i in rest]
