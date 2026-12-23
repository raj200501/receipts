"""Tests for the numbers registry, SVG figures, and report build (synthetic artifacts)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from receipts.report import build as report_build
from receipts.report import registry, svg
from receipts.report.build import ReportSpec


def make_spec() -> ReportSpec:
    spec = ReportSpec()

    @spec.numbers.add("e1.rate", "artifacts/e1/results.json")
    def rate(data: Any) -> str:
        return registry.fmt_rate(data["rate"])

    @spec.numbers.add("e1.ci", "artifacts/e1/results.json")
    def ci(data: Any) -> str:
        return registry.fmt_ci(data["lo"], data["hi"])

    @spec.numbers.add("e1.rows", "artifacts/e1/runs.jsonl")
    def rows(data: Any) -> str:
        return str(len(data))

    @spec.numbers.add("absent", "artifacts/none.json")
    def absent(data: Any) -> str:
        return "never"

    @spec.figure("docs/figures/headline.svg")
    def headline(root: Path) -> str | None:
        data = json.loads((root / "artifacts/e1/results.json").read_text())
        return svg.bar_chart(
            [
                svg.Bar("a", data["rate"], data["lo"], data["hi"]),
                svg.Bar("b", 0.5, 0.4, 0.6, series=1),
            ],
            title="Synthetic",
            y_label="rate",
        )

    @spec.figure("docs/figures/skipped.svg")
    def skipped(root: Path) -> str | None:
        return None

    return spec


def seed(root: Path, rate: float = 0.25) -> None:
    (root / "artifacts/e1").mkdir(parents=True, exist_ok=True)
    (root / "artifacts/e1/results.json").write_text(
        json.dumps({"rate": rate, "lo": 0.2, "hi": 0.3})
    )
    (root / "artifacts/e1/runs.jsonl").write_text('{"a": 1}\n\n{"a": 2}\n')


def test_build_registry_and_manifest(tmp_path: Path) -> None:
    seed(tmp_path)
    manifest = report_build.build(tmp_path, make_spec())
    numbers = json.loads((tmp_path / report_build.NUMBERS).read_text())["numbers"]
    assert numbers["e1.rate"]["value"] == "0.25" and numbers["e1.ci"]["value"] == "[0.20, 0.30]"
    assert numbers["e1.rows"]["value"] == "2" and "absent" not in numbers
    assert numbers["e1.rate"]["derivation"].endswith("make_spec.<locals>.rate")
    assert manifest["figures"] == ["docs/figures/headline.svg"]
    assert (tmp_path / "docs/figures/headline.svg").read_text().startswith("<svg")
    assert report_build.reproduce(tmp_path, make_spec()) == []
    seed(tmp_path, rate=0.5)
    assert any("differs" in p for p in report_build.reproduce(tmp_path, make_spec()))
    (tmp_path / "docs/figures/headline.svg").unlink()
    assert any("not committed" in p for p in report_build.reproduce(tmp_path, make_spec()))


def test_numbers_only(tmp_path: Path) -> None:
    seed(tmp_path)
    out = tmp_path / "x" / "n.json"
    numbers = report_build.numbers_only(tmp_path, make_spec(), out)
    assert set(numbers) == {"e1.rate", "e1.ci", "e1.rows"} and out.is_file()


def test_registry_rules() -> None:
    reg = registry.Registry()
    reg.add("k", "a.json")(lambda d: "1")
    with pytest.raises(ValueError, match="twice"):
        reg.add("k", "b.json")(lambda d: "2")
    assert len(reg) == 1
    spec = ReportSpec()
    with pytest.raises(ValueError, match="SVG"):
        spec.figure("docs/figures/x.png")(lambda root: None)
    assert registry.fmt_pct(0.234) == "23%" and registry.fmt_rate(0.2345, 3) == "0.234"


def test_bar_chart_requires_bars_and_escapes() -> None:
    with pytest.raises(ValueError):
        svg.bar_chart([], title="t", y_label="y")
    out = svg.bar_chart([svg.Bar("<a>", 1.2, -0.1, 0.9)], title="A & B", y_label="y")
    assert "&lt;a&gt;" in out and "A &amp; B" in out and "prefers-color-scheme: dark" in out


def test_project_spec_builds_on_an_empty_tree(tmp_path: Path) -> None:
    from receipts.report.spec import SPEC

    manifest = report_build.build(tmp_path, SPEC)
    assert manifest["numbers"] == len(
        json.loads((tmp_path / report_build.NUMBERS).read_text())["numbers"]
    )


def test_grouped_bar_chart_draws_groups_legend_and_reference_lines() -> None:
    with pytest.raises(ValueError):
        svg.grouped_bar_chart([], title="t", y_label="y", legend=("a", "b"))
    with pytest.raises(ValueError):
        svg.grouped_bar_chart([("g", [])], title="t", y_label="y", legend=("a", "b"))
    bars = [svg.Bar("p", 0.9, 0.8, 0.95, 0), svg.Bar("r", 0.5, 0.4, 0.6, 1)]
    out = svg.grouped_bar_chart(
        [("tests pass\n41 gold claims", bars), ("<b>", bars)],
        title="A & B",
        y_label="share",
        legend=("precision", "recall"),
        refs=((0.95, 0, "bar 0.95"), (0.9, 1, "bar 0.90")),
    )
    assert out.count('class="ref"') == 2 and "stroke-dasharray" in out
    assert out.count("<rect") == 1 + 4 + 2  # background, four bars, two legend swatches
    assert out.count('class="value"') == 4 and ">0.90</text>" in out and ">0.50</text>" in out
    assert "41 gold claims" in out and "&lt;b&gt;" in out and "A &amp; B" in out


def test_e0_numbers_and_figure_come_from_the_banked_evaluation() -> None:
    from receipts.report.spec import SPEC, fmt_vs_bar
    from receipts.study.rescore import valid_types

    root = Path(__file__).resolve().parents[2]
    numbers = registry.build_registry(root, SPEC.numbers)
    data = json.loads((root / "artifacts/e0/seeded_eval.json").read_text())
    bar = float(data["thresholds"]["precision"])
    for claim_type, entry in data["per_type"].items():
        assert numbers[f"e0.heldout.{claim_type}.gold"]["value"] == str(entry["gold"])
        assert numbers[f"e0.heldout.{claim_type}.precision"]["value"] == fmt_vs_bar(
            float(entry["precision"]), bar
        )
    passing = sum(1 for t in data["top5"] if data["passes"][t])
    assert numbers["e0.heldout.types_passing"]["value"] == str(passing)
    valid = valid_types(data).types
    assert numbers["e0.heldout.valid_types"]["value"] == str(len(valid))
    assert numbers["e0.heldout.types_evaluated"]["value"] == str(len(data["per_type"]))
    assert all(f"`{name}`" in numbers["e0.heldout.valid_type_names"]["value"] for name in valid)
    assert {
        k.split(".")[2] for k, v in numbers.items() if k.endswith(".valid") and v["value"] == "yes"
    } == set(valid)
    figure = SPEC.figures["docs/figures/e0_heldout.svg"](root)
    assert figure is not None and figure.count('class="ref"') == 2


def test_a_rate_shows_on_the_side_of_its_bar_it_is_on() -> None:
    """Review N38: 52 of 55 misses a 0.95 bar, so it must not show as 0.95."""
    from receipts.report.spec import fmt_vs_bar

    assert fmt_vs_bar(52 / 55, 0.95) == "0.945"
    assert fmt_vs_bar(0.9499, 0.95) == "0.949" and fmt_vs_bar(0.94999999, 0.95) == "0.949"
    assert fmt_vs_bar(0.95, 0.95) == "0.95" and fmt_vs_bar(0.9, 0.9) == "0.90"
    assert fmt_vs_bar(25 / 28, 0.90) == "0.89" and fmt_vs_bar(52 / 55, 0.90) == "0.95"
    assert fmt_vs_bar(0.947, 0.95) == "0.947" and fmt_vs_bar(0.9455, 0.95) == "0.945"


def test_a_derivation_can_decline_a_stub_artifact(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text('{"x": 1}')
    reg = registry.Registry()

    @reg.add("kept", "a.json")
    def _kept(data: Any) -> str:
        return str(data["x"])

    @reg.add("declined", "a.json")
    def _declined(data: Any) -> str:
        raise registry.NotDerivableError("stub")

    assert set(registry.build_registry(tmp_path, reg)) == {"kept"}
