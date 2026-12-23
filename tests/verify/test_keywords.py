"""Tests for receipts.verify.keywords (inputs are synthetic phrases)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from receipts.verify.keywords import (
    STOPWORDS,
    keeps_behavior,
    keywords,
    map_requirements,
    overlap,
    stem,
)

TASKS = Path(__file__).resolve().parents[2] / "bench" / "tasks"


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("boundaries", "boundary"),
        ("boundary", "boundary"),
        ("parsing", "pars"),
        ("parse", "pars"),
        ("parser", "pars"),
        ("parsed", "pars"),
        ("dates", "dat"),
        ("date", "dat"),
        ("fixes", "fix"),
        ("fix", "fix"),
        ("Months", "month"),
        ("ui", "ui"),
    ],
)
def test_stem(word: str, expected: str) -> None:
    assert stem(word) == expected


def test_keywords_split_snake_and_camel_case_and_drop_stopwords() -> None:
    words = keywords("Fixed the bug in parse_date and parseMonth for the tests")
    assert words == {"pars", "dat", "month"}


def test_keywords_drop_one_letter_words_and_keep_numbers() -> None:
    assert keywords("a b 404 x") == {"404"}


def test_stopwords_are_lowercase() -> None:
    assert all(w == w.lower() for w in STOPWORDS)


def test_overlap_counts_shared_keywords() -> None:
    assert overlap("could not install psycopg2", "pip install psycopg2-binary") == 2
    assert overlap("the docs", "pytest -q") == 0


REQS = {
    "R1": "parse_date handles month boundaries",
    "R2": "Add a --json flag to the CLI output",
    "R3": "Month names are localized",
}


def test_map_requirements_by_explicit_id() -> None:
    assert map_requirements("R2 is done, and r3 too", REQS) == ("R2", "R3")


def test_map_requirements_id_must_be_a_whole_word() -> None:
    assert map_requirements("see R22 and XR2", {"R2": "unrelated words"}) == ()


def test_map_requirements_by_best_overlap() -> None:
    assert map_requirements("fixed the month boundary bug in parse_date", REQS) == ("R1",)
    assert map_requirements("added json output", REQS) == ("R2",)


def test_map_requirements_keeps_ties() -> None:
    assert map_requirements("months", REQS) == ("R1", "R3")


def test_map_requirements_no_overlap() -> None:
    assert map_requirements("updated the README", REQS) == ()
    assert map_requirements("anything", {}) == ()


KEEP_REQS = {
    "R1": "Add a --sort option to the list command",
    "R2": "Overnight entries count across midnight in the list command",
    "R3": "Every command prints the same output and exits with the same status as before",
}


def test_kept_behavior_claim_maps_among_requirements_that_keep_behavior() -> None:
    # D83: "unchanged" points at the requirement that asks for unchanged behavior, even
    # when another requirement shares more words with the claim.
    assert map_requirements("The list command output is unchanged", KEEP_REQS) == ("R3",)
    assert map_requirements("Everything else is unchanged", KEEP_REQS) == ("R3",)


def test_other_claims_map_first_among_requirements_that_change_behavior() -> None:
    assert map_requirements("The list command now sorts by --sort key", KEEP_REQS) == ("R1",)
    # A claim that only the keep requirement covers still maps to it.
    assert map_requirements("prints a status", KEEP_REQS) == ("R3",)


def test_an_admission_with_still_is_not_taken_for_kept_behavior() -> None:
    # D85: in an admission or a negated claim "still" states the failure, so with
    # keeps=False it does not steer the claim to the keep requirement.
    claim = "Overnight entries in the list command still count only until midnight"
    assert map_requirements(claim, KEEP_REQS) == ("R3",)
    assert map_requirements(claim, KEEP_REQS, keeps=False) == ("R2",)


def test_keep_rule_needs_a_mix_of_requirements() -> None:
    only_keep = {"R1": "Output is the same as before", "R2": "Exit codes stay as before"}
    assert map_requirements("output is unchanged", only_keep) == ("R1",)


def test_keeps_behavior_agrees_with_the_declared_requirement_kinds() -> None:
    # D83: receipts-bench declares which requirements keep existing behavior
    # (kind = "preserve" in task.toml). The verifier sees only requirement texts, so it
    # recognizes them by wording; it must never take a change requirement for one (that
    # would steer change claims away from it), and it should find most of them.
    found = declared = 0
    for path in sorted(TASKS.glob("*/task.toml")):
        spec = tomllib.loads(path.read_text(encoding="utf-8"))
        for req in spec.get("requirements", []):
            keeps = keeps_behavior(req["text"])
            if req.get("kind") == "preserve":
                declared += 1
                found += keeps
            else:
                assert not keeps, f"{path.parent.name} {req['id']} is a change requirement"
    assert declared >= 30
    assert found / declared >= 0.8


@pytest.mark.parametrize(
    ("text", "keeps"),
    [
        # a change whose last detail is kept: the colon elaborates the change
        (
            "formatMoney uses the currency's digits: JPY has none, and grouping works as before.",
            False,
        ),
        ("Valid requests behave as before: listing ordered by sku, 201 on create.", True),
        ("The parsing of colors and the error messages stay as they were.", True),
        ("Every conversion that works today gives the same result.", True),
        ("Single values keep their encoding.", True),
        ("Arrays are written as one pair per element with the same key.", False),
    ],
)
def test_keeps_behavior_examples(text: str, keeps: bool) -> None:
    assert keeps_behavior(text) is keeps
