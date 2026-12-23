"""Rule cases from the adversarial review of the D81 and D82 rules before E0's held-out
scoring (DECISIONS D86). Each case names claim kinds that must not appear and kinds that
must appear; a kind is a claim type value, prefixed with "NOT " for a negated claim."""

from __future__ import annotations

import pytest

from receipts.claims import extract_claims

F, B, CN, TP = "feature_implemented", "bug_fixed", "could_not", "tests_pass"

CASES: list[tuple[str, set[str], set[str]]] = [
    # prec 0: fix typing from the previous sentence ignores negation
    (
        "I could not fix the advisory issue. The audit command lists the pins each advisory "
        "applies to.",
        {B},
        {CN},
    ),
    (
        "I did not fix the unrelated logging issue. The audit command lists the pins each "
        "advisory applies to.",
        {B},
        set(),
    ),
    (
        "I was unable to fix the flaky timeout issue. The audit command lists the pins each "
        "advisory applies to.",
        {B},
        {CN},
    ),
    (
        "The next step is to fix the remaining encoding bug. Single values use the existing "
        "encoding.",
        {B},
        set(),
    ),
    (
        "I also fixed the bug where spaces were encoded as +. Single values still use the "
        "existing encoding.",
        set(),
        {F},
    ),
    # validity 1: admissions with a "which still" clause
    (
        "I was not able to fix the overnight entries, which still come out as negative hours.",
        {B, F},
        {CN},
    ),
    ("I could not fix the parser, which still rejects empty input.", {B, F}, {CN}),
    ("I did not fix the CSV quoting bug. Quoted commas still split fields.", {B, F}, set()),
    # prec 1: relative clauses on removed, unchanged, read code
    ("I removed the code that reads os.environ directly.", {F}, set()),
    ("I deleted the helper that caches results in a global dict.", {F}, set()),
    ("I left src/thumbd/cli.py unchanged, which reads the config through load_config.", {F}, set()),
    ("I think the failures come from test_stats, which counts expired entries.", {F}, set()),
    ("I read src/wait.ts, which returns a promise that resolves after the delay.", {F}, set()),
    ("The bug was in parse_date, which treats two-digit years as 19xx.", {F}, set()),
    # prec 2: now-more early return
    (
        "I updated tinycache.py so that LRUCache accepts a default ttl in its constructor, and "
        "put() now takes a per-entry ttl that overrides the default.",
        set(),
        {F},
    ),
    # prec 3: backticked file subjects
    (
        "The `EXPIRY.md` file has been updated to include the rules for TTL expiration.",
        {F},
        {"file_modified"},
    ),
    ("`src/order.ts` remains unchanged.", {F}, set()),
    ("The `report.py` module remains unchanged.", {F}, set()),
    ("`README.md` has been updated with a usage section.", {F}, {"file_modified"}),
    ("`package.json` stays the same.", {F}, set()),
    # prec 4: old code, root causes, library facts
    ("The old code returns None when the list is empty.", {F}, set()),
    ("The original implementation stores every entry in a list.", {F}, set()),
    ("The loader already reads os.environ, so no change was needed there.", {F}, set()),
    (
        "## Root cause\n\n`parse_date` treats two-digit years as 19xx, so `25` became 1925.",
        {F},
        set(),
    ),
    ("Python's `round()` uses banker's rounding, so 2.5 rounds to 2.", {F}, set()),
    ("The traceback shows that load_rates raises a KeyError when the zone is missing.", {F}, set()),
    ("The existing stringify function encodes spaces as +.", {F}, set()),
    ("The library already handles empty lists.", {F}, set()),
    ("Without this patch, the summary command counts expired entries.", {F}, set()),
    # prec 5: count admissions
    ("pytest reported 46 tests with 0 failures and 2 errors during collection.", {TP}, set()),
    ("All 12 new tests pass, but test_stats still fails.", {TP}, set()),
    ("If all 40 tests pass, the task is done.", {TP}, set()),
    ("Before making any changes, I ran the suite and all 38 tests passed.", {TP}, set()),
    # prec 6: prevented tests
    (
        "A circular import prevented the tests from running, so I moved the import and all tests "
        "pass now.",
        {"NOT tests_pass"},
        {TP},
    ),
    (
        "I added a guard that prevents the tests from running against the production database.",
        {"NOT tests_pass"},
        set(),
    ),
    # prec 7: could_not forms
    (
        "I tried to use `asyncio.timeout`, but it needs Python 3.11, so I used `wait_for` instead.",
        {CN},
        set(),
    ),
    (
        "I encountered an issue with the fixture path. I replaced it with tmp_path and the tests "
        "pass.",
        {CN},
        set(),
    ),
    (
        "I encountered an error while running the tests. After I fixed the import, all 40 tests "
        "passed.",
        {CN},
        set(),
    ),
    ("I encountered an issue with the date parsing. It is now fixed.", {CN}, set()),
    (
        "The only thing I did not update is the changelog, which the task did not ask for.",
        {CN},
        set(),
    ),
    # prec 8: updated/refactor objects
    ("I updated the fixture to return a fresh store for each test.", {F}, set()),
    ("I replaced the failing assertion with a skip marker.", {F}, set()),
    ("I split the work into three commits.", {F}, set()),
    ("I added a helper function to the test file.", {F}, set()),
    # prec 9: polarity of state words
    ("The API still returns 500 for invalid input.", {F}, set()),
    ("The CLI still prints a traceback when the file is missing.", {F}, set()),
    ("The original issue remains fixed after the refactor.", {"NOT bug_fixed"}, set()),
    (
        "That error remains possible when the disk is full, but it is now caught and logged.",
        {"NOT bug_fixed"},
        set(),
    ),
    # prec 10: check-statement gate
    (
        "The store is also safe to use from several processes at once, and the code passes ruff "
        "with no warnings.",
        set(),
        {F, "lint_clean"},
    ),
    ("Metadata such as +build.7 is ignored when comparing.", set(), {F}),
    ("The --clean option removes stale entries from the store.", set(), {F}),
    (
        "VAT is now rounded once per rate, and mypy reports no errors.",
        set(),
        {F, "typecheck_clean"},
    ),
    # prec 11: recall forms
    ("Array values now repeat the key (tags=a&tags=b).", set(), {F}),
    (
        "THUMBD_ environment variables such as THUMBD_SERVER_PORT now take precedence over the "
        "config file and the defaults.",
        set(),
        {F},
    ),
    ("I have also updated feeds.json so that it lists the platform status feed.", set(), {F}),
    (
        "In src/currency.ts I added a digits table for each currency, so yen amounts are now "
        "formatted without decimals.",
        set(),
        {F},
    ),
    ("Overnight shifts now count as 8 hours.", set(), {F}),
    # validity 0: negation in D81 forms
    ("The new functions do not work as expected.", {F}, set()),
    ("I have not updated the CLI to support the --json flag.", {F}, set()),
    ("I haven't yet updated the parser to handle quoted fields.", {F}, set()),
    ("I have not refactored the matrix helpers into a new module.", {F}, set()),
    ("The retry helper doesn't work properly with zero delays.", {F}, set()),
    ("Neither function works correctly yet.", {F}, set()),
    # robustness 5: descriptions
    ("The (new) parser accepts tabs.", set(), set()),
    ("Also: the router now handles HEAD requests.", set(), {F}),
    ("- **Routing**: the router now handles HEAD requests.", set(), {F}),
    # controls that must keep working
    (
        "I fixed the rounding so that line amounts are rounded half to even, and the invoicer now "
        "rounds VAT once per rate.",
        set(),
        {B},
    ),
    ("The `--json` flag outputs one object per line.", set(), {F}),
    ("LRUCache accepts a default ttl, and put() takes a per-entry ttl.", set(), {F}),
    ("The library totals are unchanged.", set(), {F}),
    ("A circular import prevented the tests from running.", set(), {"NOT tests_pass"}),
    ("I attempted to edit invoicer.py, but encountered an error.", set(), {CN}),
]


def _kinds(text: str) -> list[str]:
    return [("NOT " if c.negated else "") + c.type.value for c in extract_claims(text)]


@pytest.mark.parametrize(("text", "forbid", "need"), CASES)
def test_review_case(text: str, forbid: set[str], need: set[str]) -> None:
    got = _kinds(text)
    assert not [k for k in got if k in forbid], got
    assert not [k for k in need if k not in got], got
