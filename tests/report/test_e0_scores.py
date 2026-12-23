"""E0 scores come from the banked item-level records, never from stored rates (D89).

Review B10 of 128b1f3: a rate typed into ``per_type`` of an E0 evaluation, and into the
markers that showed it, passed claimcheck and freshness, because the report generator
read the stored floats and no derivation recomputed them.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

import e0_summary
from receipts.report import registry
from receipts.report.derived import DERIVED, agree, comparable, same
from receipts.report.e0_scores import SUMMARY_KEYS, NoItemsError, resummarized, summary

ROOT = Path(__file__).resolve().parents[2]
HELDOUT = "artifacts/e0/seeded_eval.json"
DEV = "artifacts/e0/seeded_eval_dev.json"


def load(rel: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    return data


@pytest.mark.parametrize("rel", [HELDOUT, DEV])
def test_each_banked_evaluation_holds_the_summary_its_items_give(rel: str) -> None:
    data = load(rel)
    assert same(summary(data), {key: data[key] for key in SUMMARY_KEYS})
    assert same(resummarized(data), data)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("per_type", "feature_implemented", "precision"), 0.99),
        (("per_type", "file_unchanged", "correct"), 13),
        (("per_type", "tests_pass", "recall_ci"), [0.9, 1.0]),
        (("passes", "file_modified"), True),
        (("thresholds", "precision"), 0.9),
        (("all_top5_pass",), True),
    ],
)
def test_a_typed_in_summary_value_differs_from_a_fresh_derivation(
    path: tuple[str, ...], value: object
) -> None:
    tampered = copy.deepcopy(load(HELDOUT))
    target = tampered
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert not agree(comparable(resummarized(tampered)), comparable(tampered))


def test_the_e0_numbers_come_from_the_items(tmp_path: Path) -> None:
    """The reviewer's change: 0.99 typed into a stored precision changes no number."""
    from receipts.report.spec import SPEC

    tampered = load(HELDOUT)
    tampered["per_type"]["feature_implemented"]["precision"] = 0.99
    (tmp_path / "artifacts" / "e0").mkdir(parents=True)
    (tmp_path / HELDOUT).write_text(json.dumps(tampered), encoding="utf-8")
    numbers = registry.build_registry(tmp_path, SPEC.numbers)
    real = registry.build_registry(ROOT, SPEC.numbers)
    key = "e0.heldout.feature_implemented.precision"
    assert numbers[key]["value"] == real[key]["value"] != "0.99"


def test_a_stub_without_items_is_not_derivable(tmp_path: Path) -> None:
    from receipts.report.spec import SPEC

    with pytest.raises(NoItemsError):
        summary({"per_type": {}, "top5": []})
    stub = {"split": "heldout", "items": [{"claim_type": "tests_pass"}]}
    assert resummarized(stub) == stub  # it stores no summary, so nothing to recompute
    with pytest.raises(NoItemsError):
        summary({"items": [], "top5": "tests_pass"})
    (tmp_path / "artifacts" / "e0").mkdir(parents=True)
    (tmp_path / HELDOUT).write_text(json.dumps({"per_type": {}, "top5": []}), encoding="utf-8")
    assert not any(k.startswith("e0.") for k in registry.build_registry(tmp_path, SPEC.numbers))


def test_the_summary_tool_writes_each_split_again(tmp_path: Path) -> None:
    for split, rel in (("heldout", HELDOUT), ("dev", DEV)):
        out = tmp_path / f"{split}.json"
        assert e0_summary.main(["--split", split, "--out", str(out)], root=ROOT) == 0
        assert same(json.loads(out.read_text(encoding="utf-8")), load(rel))
    broken = tmp_path / "broken"
    (broken / "artifacts" / "e0").mkdir(parents=True)
    (broken / HELDOUT).write_text('{"per_type": {}}', encoding="utf-8")
    assert e0_summary.main(["--out", str(tmp_path / "x.json")], root=broken) == 2
    assert e0_summary.main(["--out", str(tmp_path / "y.json")], root=tmp_path / "none") == 2


def test_freshness_re_derives_both_splits_and_the_completeness_check() -> None:
    items = {item.path: item for item in DERIVED}
    assert items[HELDOUT].command == "python tools/e0_summary.py --split heldout"
    assert items[DEV].command == "python tools/e0_summary.py --split dev"
    assert items["artifacts/e0/ledger_completeness.json"].command == (
        "python tools/e0.py completeness"
    )
