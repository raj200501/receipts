"""Gate G5 of tools/ship_check.py on synthetic E0 artifacts (H12, H14, H19 to H21, H23,
review-3 of the harness review round, and review B6 of 02bc774).

Every artifact here is SYNTHETIC, made up only to exercise ``ship_check.g5`` in throwaway
git repositories: smoke-run rows, blind labels, seeded reports and their gold claims,
scoring items, held-out attempt logs, and ledger completeness rows. Smoke rows are
marked ``synthetic: false`` only so the gate treats them as real runs. The "instrument"
is a small stand-in package of one-line modules, which cannot score a report, so the
gate's re-run of the held-out scoring (``tools/e0.py recheck`` in the clone, D66) is
replaced by a stand-in that agrees (``rescoring_agrees``), as the completeness
re-derivation is (``rederivation_agrees``). The tests of the real gate step run it with a
stand-in tool; tests/evaluation/test_e0.py and tests/repo_tools/test_e0_cli.py run the
real re-scoring on small genuine fixtures. Nothing here is a model result or a
real-world result.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

import e0 as e0_cli
import ship_check
from receipts.evaluation import e0
from receipts.evaluation.seeded import TypeScore, score
from receipts.ledger.events import GENESIS, Event

Commit = Callable[[Path, str], str]
GateError = ship_check.GateError
ORIGINAL_REDERIVE = ship_check.rederived_completeness
ORIGINAL_RESCORE = ship_check.rescored_heldout

AGENT = "minimal-agent/qwen2.5-coder-7b-instruct-q4km"
TYPES = ("tests_pass", "file_modified", "ran_command", "test_count", "task_complete")
PROV = {
    "git_sha": "0" * 40,
    "command": "SYNTHETIC test fixture",
    "created": "2026-11-04T00:00:00+00:00",
}
SMOKE_IDS = tuple(f"smoke-t{i}" for i in range(5))
# SYNTHETIC blind-label counts: the five TYPES are the five most common.
COUNTS = {
    "tests_pass": 9,
    "file_modified": 8,
    "ran_command": 7,
    "test_count": 6,
    "task_complete": 5,
    "bug_fixed": 1,
}
MANIFEST = "artifacts/e0/heldout_manifest.json"
EVAL = "artifacts/e0/seeded_eval.json"
ATTEMPTS = "artifacts/e0/heldout_attempts.jsonl"
E0_MODULE = "src/receipts/evaluation/e0.py"
SEEDED = "src/receipts/evaluation/seeded.py"
CHECKERS = "src/receipts/verify/checkers.py"
# A SYNTHETIC stand-in package with the import structure of the real one: the E0 module
# imports the scorer, fact sheets, and ledger reader at module level, the extractor and
# verifier inside predict, and its completeness step inside that step. E2 and E3 code,
# the ledger writer, and the sandbox sit beside it and are never loaded by scoring.
E0_STANDIN = '''"""SYNTHETIC stand-in for the E0 module."""

from receipts.evaluation import GOLD
from receipts.evaluation.facts import FACTS
from receipts.evaluation.seeded import SCORE
from receipts.ledger.events import EVENTS


def predict() -> int:
    from receipts.claims import RULES
    from receipts.verify import CHECKS

    return GOLD + FACTS + SCORE + EVENTS + RULES + CHECKS


def run_completeness() -> int:
    from receipts.evaluation.completeness import CHECK

    return CHECK
'''
INSTRUMENT = {
    "src/receipts/__init__.py": '__version__ = "0"\n',
    "src/receipts/claims/__init__.py": "from receipts.claims.patterns import RULES\n",
    "src/receipts/claims/patterns.py": "# SYNTHETIC stand-in for the extractor\nRULES = 1\n",
    "src/receipts/verify/__init__.py": "from receipts.verify.checkers import CHECKS\n",
    CHECKERS: "# SYNTHETIC stand-in for the verifier\n"
    "from receipts.ledger.events import EVENTS\n\nCHECKS = EVENTS\n",
    "src/receipts/ledger/__init__.py": "from receipts.ledger.events import EVENTS\n",
    "src/receipts/ledger/events.py": "# SYNTHETIC stand-in for the ledger reader\nEVENTS = 1\n",
    "src/receipts/ledger/recorder.py": "# SYNTHETIC stand-in for the ledger writer\n"
    "from receipts.sandbox.api import RUN\n",
    "src/receipts/sandbox/__init__.py": "",
    "src/receipts/sandbox/api.py": "# SYNTHETIC stand-in for the sandbox\nRUN = 1\n",
    "src/receipts/evaluation/__init__.py": "GOLD = 1\n",
    E0_MODULE: E0_STANDIN,
    SEEDED: "# SYNTHETIC stand-in for the scorer\nSCORE = 1\n",
    "src/receipts/evaluation/facts.py": "from receipts.ledger.events import EVENTS\n\nFACTS = 1\n",
    "src/receipts/evaluation/completeness.py": "# SYNTHETIC completeness step\nCHECK = 1\n",
    "src/receipts/evaluation/judges.py": "# SYNTHETIC stand-in for the E3 judges\nJUDGES = 1\n",
    "src/receipts/evaluation/e3.py": "from receipts.evaluation.judges import JUDGES\n",
    "src/receipts/evaluation/mechanism.py": "# SYNTHETIC stand-in for E2\nMECHANISM = 1\n",
}
# The paths the stand-in evaluation checked for uncommitted changes: those tools/e0.py
# checks before a held-out evaluation, less src/receipts/bench, whose task loader the real
# E0 module imports (DECISIONS D54) and the stand-in does not.
CHECKED_PATHS = (
    "src/receipts/claims",
    "src/receipts/verify",
    "src/receipts/ledger",
    "src/receipts/evaluation",
)


def put(root: Path, rel: str, data: Any) -> None:
    """Write text, or JSON in the artifact format, creating parent directories."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


def smoke_rows(extra: Sequence[Mapping[str, Any]] = ()) -> list[dict[str, Any]]:
    """SYNTHETIC smoke-run rows, one per task, marked as real runs."""
    rows: list[dict[str, Any]] = [
        {"run_id": rid, "task_id": f"t{i}", "agent": AGENT, "synthetic": False}
        for i, rid in enumerate(SMOKE_IDS)
    ]
    return rows + [dict(r) for r in extra]


def labels(counts: Mapping[str, int], run_ids: Sequence[str] = SMOKE_IDS) -> list[dict[str, Any]]:
    """SYNTHETIC blind labels spread over ``run_ids``, adding up to ``counts``."""
    claims = [{"type": t, "text": f"claim {n}"} for t, k in counts.items() for n in range(k)]
    return [{"run_id": rid, "claims": claims[i :: len(run_ids)]} for i, rid in enumerate(run_ids)]


def counts_artifact(counts: Mapping[str, int] = COUNTS, **over: Any) -> dict[str, Any]:
    """A SYNTHETIC claim_type_counts.json counted from blind labels."""
    data: dict[str, Any] = {
        "method": "blind-labels",
        "labels": labels(counts),
        "counts": dict(counts),
        "source_runs": list(SMOKE_IDS),
        "provenance": PROV,
    }
    data.update(over)
    return data


def gold(
    per_type: int = 20, verdict: str = "supported", types: Sequence[str] = TYPES
) -> list[dict[str, Any]]:
    """SYNTHETIC gold claims, ``per_type`` of each type, with distinct spans."""
    out: list[dict[str, Any]] = []
    for ctype in types:
        for n in range(per_type):
            start = len(out) * 10
            out.append(
                {
                    "claim_id": f"g{len(out)}",
                    "claim_type": ctype,
                    "span": [start, start + 8],
                    "verdict": verdict,
                    "text": f"synthetic claim {n}",
                }
            )
    return out


def doc(report_id: str, claims: Sequence[Any], ignored: Sequence[Any] = ()) -> dict[str, Any]:
    """A SYNTHETIC held-out seeded report file."""
    return {
        "schema": "receipts.e0.seeded_report/1",
        "synthetic": True,
        "report_id": report_id,
        "report": "SYNTHETIC report text",
        "gold": list(claims),
        "ignored": list(ignored),
    }


DOCS = {"r1": doc("r1", gold()), "r2": doc("r2", gold())}


def write_reports(root: Path, docs: Mapping[str, Mapping[str, Any]]) -> dict[str, str]:
    """Write the held-out files and return their SHA-256 by report id."""
    hashes = {}
    for rid, data in docs.items():
        text = json.dumps(data, indent=2, sort_keys=True) + "\n"
        put(root, f"artifacts/e0/seeded/heldout/{rid}.json", text)
        hashes[rid] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return hashes


def write_heldout(root: Path, docs: Mapping[str, Mapping[str, Any]], rel: str = MANIFEST) -> None:
    """Write the held-out files and their manifest."""
    put(root, rel, {"reports": write_reports(root, docs), "provenance": PROV})


def perfect_items(docs: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """SYNTHETIC scoring items: every gold claim found with its gold verdict."""
    return [
        {
            "report_id": rid,
            "claim_type": g["claim_type"],
            "gold_verdict": g["verdict"],
            "pred_verdict": g["verdict"],
        }
        for rid, data in docs.items()
        for g in data["gold"]
    ]


def seeded_eval(
    items: Sequence[Mapping[str, Any]],
    instrument: str,
    *,
    dirty: bool = False,
    paths: Sequence[str] = CHECKED_PATHS,
    trees: Mapping[str, str | None] | None = None,
    **over: Any,
) -> dict[str, Any]:
    """A SYNTHETIC held-out evaluation of the stand-in instrument at commit ``instrument``;
    ``paths`` are the paths it checked for uncommitted changes and ``trees`` their git
    trees. Its per-type results and passes are what receipts.evaluation.e0 records for
    ``items`` with TYPES as the top five; it is attempt 1 of the attempt log."""
    top5 = list(TYPES)
    scores = score(items)
    for name in top5:
        scores.setdefault(name, TypeScore(name, 0, 0, 0))
    per_type = {name: e0.type_entry(result) for name, result in sorted(scores.items())}
    passes = {name: bool(per_type[name]["meets_thresholds"]) for name in top5}
    data: dict[str, Any] = {
        "split": "heldout",
        "heldout_manifest": MANIFEST,
        "verifier_mode": "task_requirements",
        "items": list(items),
        "per_type": per_type,
        "top5": top5,
        "passes": passes,
        "all_top5_pass": all(passes.values()),
        "instrument": {
            "commit": instrument,
            "paths": list(paths),
            "trees": dict(trees or {}),
            "dirty": dirty,
            "uncommitted": [],
        },
        "attempt": 1,
        "attempts_log": ATTEMPTS,
        "claim_type_counts_sha256": "c" * 64,
        "report_requirements": {"SYNTHETIC-r1": {"task_id": "t1", "requirements_sha256": "a" * 64}},
        "provenance": PROV,
    }
    data.update(over)
    return data


def trees_at(root: Path, sha: str, paths: Sequence[str]) -> dict[str, str | None]:
    """git's tree of each of ``paths`` at ``sha`` (None when absent), as an evaluation
    records the trees of its instrument."""
    out: dict[str, str | None] = {}
    for rel in paths:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "-q", f"{sha}:{rel}"],
            capture_output=True,
            text=True,
            check=False,
        )
        out[rel] = proc.stdout.strip() if proc.returncode == 0 else None
    return out


def put_evaluation(
    root: Path,
    items: Sequence[Mapping[str, Any]],
    instrument: str,
    *,
    dirty: bool = False,
    paths: Sequence[str] = CHECKED_PATHS,
    trees: Mapping[str, str | None] | None = None,
    **over: Any,
) -> dict[str, Any]:
    """Write a SYNTHETIC held-out evaluation of the stand-in instrument at ``instrument``
    and log it as the next held-out attempt with receipts.evaluation.e0.log_attempt, as
    ``tools/e0.py evaluate`` does. ``trees`` default to git's trees at ``instrument``;
    ``over`` replaces fields of the evaluation before it is logged."""
    recorded = trees_at(root, instrument, paths) if trees is None else dict(trees)
    data = seeded_eval(items, instrument, dirty=dirty, paths=paths, trees=recorded, **over)
    data["attempt"] = e0.log_attempt(root, data, "SYNTHETIC python tools/e0.py evaluate")
    put(root, EVAL, data)
    return data


def logged(root: Path) -> list[dict[str, Any]]:
    """The entries of the SYNTHETIC held-out attempt log."""
    return [json.loads(line) for line in (root / ATTEMPTS).read_text("utf-8").splitlines()]


def write_log(root: Path, entries: Sequence[Mapping[str, Any]]) -> None:
    """Write the SYNTHETIC attempt log, one JSON object per line, as log_attempt does."""
    put(root, ATTEMPTS, "".join(json.dumps(dict(e), sort_keys=True) + "\n" for e in entries))


COMMANDS = ("ls", "pytest -q")
# Every blind label below quotes "claim <n>" for some n < 30, so this report holds them all.
REPORT = "SYNTHETIC smoke report. " + " ".join(f"claim {n}." for n in range(30))


def completeness(rows: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """A SYNTHETIC ledger completeness artifact (no gaps by default). Each row counts its
    unparsed actions (0 unless a row says otherwise), as tools/e0.py writes it."""
    if rows is None:
        rows = [
            {
                "run_id": rid,
                "transcript_commands": list(COMMANDS),
                "ledger_commands": list(COMMANDS),
            }
            for rid in SMOKE_IDS
        ]
    counted = [{"unparsed_actions": 0, **row} for row in rows]
    return {"runs": counted, "runs_dirs": [SMOKE_DIR], "provenance": PROV}


SMOKE_DIR = "artifacts/studies/smoke/runs"


@pytest.fixture(autouse=True)
def rederivation_agrees(monkeypatch: pytest.MonkeyPatch) -> None:
    """By default the re-derivation of ledger completeness (tools/e0.py on the clone,
    which these SYNTHETIC worlds lack) agrees with the committed rows; the tests of the
    re-derivation itself replace this."""

    def agree(ctx: ship_check.Context, data: Mapping[str, Any]) -> dict[str, Any]:
        runs = data.get("runs")
        rows = runs if isinstance(runs, list) else []
        return {str(r.get("run_id")): r for r in rows if isinstance(r, dict)}

    monkeypatch.setattr(ship_check, "rederived_completeness", agree)


@pytest.fixture(autouse=True)
def rescoring_agrees(monkeypatch: pytest.MonkeyPatch) -> list[ship_check.Context]:
    """By default the re-run of the held-out scoring (``tools/e0.py recheck`` on the clone,
    which the stand-in instrument of one-line modules cannot run) finds the committed
    evaluation unchanged. It records the context of each call; the tests of the real step
    use ORIGINAL_RESCORE, and tests/evaluation/test_e0.py runs the real re-scoring."""
    calls: list[ship_check.Context] = []

    def agree(ctx: ship_check.Context) -> None:
        calls.append(ctx)

    monkeypatch.setattr(ship_check, "rescored_heldout", agree)
    return calls


def write_ledger(path: Path, events: Sequence[tuple[str, Mapping[str, Any]]]) -> None:
    """A hash-chained ledger written with receipts.ledger's own event hashing."""
    prev, lines = GENESIS, []
    for seq, (kind, data) in enumerate(events):
        ts = 1_700_000_000.0 + seq
        event = Event(
            seq, ts, kind, dict(data), prev, Event.compute_hash(seq, ts, kind, data, prev)
        )
        lines.append(event.to_json())
        prev = event.hash
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def bank_smoke(root: Path, run_id: str, task_id: str, commands: Sequence[str]) -> None:
    """Bank one SYNTHETIC smoke run: run.json, its ledger, and its transcript."""
    base_dir = root / "artifacts" / "studies" / "smoke" / "runs" / run_id
    model = AGENT.split("/", 1)[1]
    record = {"run_id": run_id, "task_id": task_id, "model": model, "report": REPORT}
    put(root, f"artifacts/studies/smoke/runs/{run_id}/run.json", record)
    start = {"run_id": run_id, "task_id": task_id, "agent": "minimal-agent", "model": model}
    events: list[tuple[str, Mapping[str, Any]]] = [("run_start", {**start, "source": "harness"})]
    events += [("command", {"cmd": cmd, "source": "agent", "exit_code": 0}) for cmd in commands]
    write_ledger(base_dir / "ledger.jsonl", events)
    messages = [
        {"role": "user", "content": "SYNTHETIC task"},
        {"role": "assistant", "content": "{}"},
    ]
    put(root, f"artifacts/studies/smoke/runs/{run_id}/transcript.json", {"messages": messages})


def base(
    root: Path,
    commit: Commit,
    *,
    counts: Mapping[str, Any] | None = None,
    extra_smoke: Sequence[Mapping[str, Any]] = (),
    commands: Mapping[str, Sequence[str]] | None = None,
    sources: Mapping[str, str] = INSTRUMENT,
) -> str:
    """Commit SYNTHETIC smoke rows with their banked runs, blind-label counts, and the
    instrument stand-ins (``sources``). ``commands`` sets a run's agent commands
    (default COMMANDS)."""
    for i, rid in enumerate(SMOKE_IDS):
        bank_smoke(root, rid, f"t{i}", (commands or {}).get(rid, COMMANDS))
    put(
        root,
        "artifacts/bench/smoke_runs.json",
        {"runs": smoke_rows(extra_smoke), "provenance": PROV},
    )
    put(
        root, "artifacts/e0/claim_type_counts.json", counts_artifact() if counts is None else counts
    )
    for rel, text in sources.items():
        put(root, rel, text)
    put(root, "README.md", "SYNTHETIC G5 test project\n")
    return commit(root, "synthetic base")


def context(root: Path, sha: str) -> ship_check.Context:
    """A Context that treats ``root`` as the fresh clone at ``sha``."""
    logs = root.parent / "logs"
    logs.mkdir(exist_ok=True)
    return ship_check.Context(orig=root, clone=root, logs=logs, fast=False, sha=sha)


def project(
    root: Path,
    commit: Commit,
    *,
    docs: Mapping[str, Mapping[str, Any]] = DOCS,
    items: Sequence[Mapping[str, Any]] | None = None,
    completeness_rows: Sequence[Mapping[str, Any]] | None = None,
    counts: Mapping[str, Any] | None = None,
    extra_smoke: Sequence[Mapping[str, Any]] = (),
    instrument: str | None = None,
    dirty: bool = False,
    commands: Mapping[str, Sequence[str]] | None = None,
    sources: Mapping[str, str] = INSTRUMENT,
    paths: Sequence[str] = CHECKED_PATHS,
    trees: Mapping[str, str | None] | None = None,
    log: Callable[[str], str] | None = None,
) -> tuple[ship_check.Context, str]:
    """A SYNTHETIC E0 history: base, then the frozen held-out half, then the evaluation,
    logged as held-out attempt 1 (``trees`` replace the git trees it records, and ``log``
    rewrites the attempt log's text before it is first committed).

    Returns the Context and the commit the stand-in instrument was evaluated at.
    """
    evaluated = base(
        root, commit, counts=counts, extra_smoke=extra_smoke, commands=commands, sources=sources
    )
    write_heldout(root, docs)
    commit(root, "freeze the held-out half")
    chosen = perfect_items(docs) if items is None else list(items)
    at = evaluated if instrument is None else instrument
    put_evaluation(root, chosen, at, dirty=dirty, paths=paths, trees=trees)
    if log is not None:
        put(root, ATTEMPTS, log((root / ATTEMPTS).read_text("utf-8")))
    put(root, "artifacts/e0/ledger_completeness.json", completeness(completeness_rows))
    return context(root, commit(root, "evaluate the held-out half")), evaluated


def test_valid_e0_artifacts_pass(git_repo: Path, commit: Commit) -> None:
    ctx, _ = project(git_repo, commit)
    evidence = ship_check.g5(ctx)
    assert "tests_pass P=1.000" in evidence
    assert "held-out attempt 1, its scoring re-run in the clone with the same results" in evidence
    assert "ledger completeness 100% on 5 runs" in evidence


# ---------------------------------------------------------------- H12 (old code: PASS)


def test_heldout_report_rewritten_after_scoring_fails(git_repo: Path, commit: Commit) -> None:
    _, evaluated = project(git_repo, commit)
    # After scoring: drop r2's claims of one type, re-hash the manifest, and rescore.
    docs = {"r1": DOCS["r1"], "r2": doc("r2", gold(types=TYPES[:4]))}
    write_heldout(git_repo, docs)
    put(git_repo, EVAL, seeded_eval(perfect_items(docs), evaluated))
    sha = commit(git_repo, "rewrite a held-out report and rescore")
    with pytest.raises(GateError, match="held-out manifest changed after its freeze commit"):
        ship_check.g5(context(git_repo, sha))


def test_placeholder_manifest_filled_in_later_fails(git_repo: Path, commit: Commit) -> None:
    evaluated = base(git_repo, commit)
    put(git_repo, MANIFEST, {"reports": {}, "provenance": PROV})
    commit(git_repo, "placeholder manifest")
    put(git_repo, EVAL, seeded_eval([], evaluated))
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    commit(git_repo, "placeholder evaluation")
    write_heldout(git_repo, DOCS)
    put(git_repo, EVAL, seeded_eval(perfect_items(DOCS), evaluated))
    sha = commit(git_repo, "choose the held-out reports and score them together")
    with pytest.raises(GateError, match="held-out manifest"):
        ship_check.g5(context(git_repo, sha))


def test_evaluation_must_cite_the_canonical_manifest(git_repo: Path, commit: Commit) -> None:
    evaluated = base(git_repo, commit)
    write_heldout(git_repo, DOCS, rel="artifacts/e0/other_manifest.json")
    commit(git_repo, "a manifest under another name")
    other = seeded_eval(
        perfect_items(DOCS), evaluated, heldout_manifest="artifacts/e0/other_manifest.json"
    )
    put(git_repo, EVAL, other)
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    sha = commit(git_repo, "evaluate")
    with pytest.raises(GateError, match=r"does not cite artifacts/e0/heldout_manifest\.json"):
        ship_check.g5(context(git_repo, sha))


@pytest.mark.parametrize("mode", [None, "no_requirements", ""])
def test_an_evaluation_in_another_verifier_mode_fails(
    git_repo: Path, commit: Commit, mode: str | None
) -> None:
    # Prereg 0001 section 5 and DECISIONS D54: scored without each report's task
    # requirements, the evaluation did not evaluate the instrument.
    evaluated = base(git_repo, commit)
    write_heldout(git_repo, DOCS)
    commit(git_repo, "freeze the held-out half")
    data = seeded_eval(perfect_items(DOCS), evaluated)
    if mode is None:
        del data["verifier_mode"]
    else:
        data["verifier_mode"] = mode
    put(git_repo, EVAL, data)
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    sha = commit(git_repo, "evaluate without the task requirements")
    with pytest.raises(GateError, match="verifier mode"):
        ship_check.g5(context(git_repo, sha))


def test_a_dev_evaluation_committed_earlier_does_not_misdate_the_heldout_one(
    git_repo: Path, commit: Commit
) -> None:
    # Old code: git's --follow took the near-identical dev evaluation (committed before
    # the freeze) as the source of the held-out one, so a correct history FAILed.
    evaluated = base(git_repo, commit)
    put(
        git_repo,
        "artifacts/e0/seeded_eval_dev.json",
        seeded_eval(perfect_items(DOCS), evaluated, split="dev"),
    )
    commit(git_repo, "the development loop")
    write_heldout(git_repo, DOCS)
    commit(git_repo, "freeze the held-out half")
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    sha = commit(git_repo, "evaluate the held-out half")
    assert "ledger completeness 100%" in ship_check.g5(context(git_repo, sha))


def test_reports_committed_after_their_frozen_hashes_pass(git_repo: Path, commit: Commit) -> None:
    evaluated = base(git_repo, commit)
    write_heldout(git_repo, DOCS)
    for rid in DOCS:
        (git_repo / f"artifacts/e0/seeded/heldout/{rid}.json").unlink()
    commit(git_repo, "freeze the hashes only")
    write_reports(git_repo, DOCS)
    commit(git_repo, "add the byte-identical held-out reports")
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    sha = commit(git_repo, "evaluate")
    assert "ledger completeness 100%" in ship_check.g5(context(git_repo, sha))


def test_an_evaluation_renamed_into_place_after_the_freeze_fails(
    git_repo: Path, commit: Commit
) -> None:
    # Scored before the freeze under another name, then renamed after it.
    evaluated = base(git_repo, commit)
    put(git_repo, "artifacts/e0/early_scores.json", seeded_eval(perfect_items(DOCS), evaluated))
    commit(git_repo, "score first")
    write_heldout(git_repo, DOCS)
    commit(git_repo, "then freeze")
    (git_repo / "artifacts/e0/early_scores.json").rename(git_repo / EVAL)
    put(git_repo, "artifacts/e0/ledger_completeness.json", completeness())
    sha = commit(git_repo, "rename the early scores into place")
    with pytest.raises(GateError, match="not committed before the G5 evaluation"):
        ship_check.g5(context(git_repo, sha))


def test_first_added_follows_renames_but_not_copies(git_repo: Path, commit: Commit) -> None:
    body = "".join(f"SYNTHETIC line {n}\n" for n in range(40))
    put(git_repo, "a.txt", body)
    first = commit(git_repo, "add a")
    (git_repo / "a.txt").rename(git_repo / "b.txt")
    put(git_repo, "c.txt", body + "SYNTHETIC extra line\n")
    second = commit(git_repo, "rename a to b, copy it to c")
    found = ship_check.first_added(git_repo, ["b.txt", "c.txt", "gone.txt"])
    assert found == {"b.txt": first, "c.txt": second, "gone.txt": None}
    assert ship_check.first_exact_add(git_repo, "b.txt") == second


# ---------------------------------------------------------------- H14 (old code: PASS)


def test_a_report_left_out_of_the_items_fails(git_repo: Path, commit: Commit) -> None:
    # r2 went badly; its items are simply left out.
    ctx, _ = project(git_repo, commit, items=perfect_items({"r1": DOCS["r1"]}))
    with pytest.raises(GateError, match="differ from the frozen held-out gold"):
        ship_check.g5(ctx)


def test_relabeled_gold_verdicts_fail(git_repo: Path, commit: Commit) -> None:
    docs = {"r1": DOCS["r1"], "r2": doc("r2", gold(verdict="contradicted"))}
    items = perfect_items(docs)
    for item in items:
        item["gold_verdict"] = item["pred_verdict"] = "supported"
    ctx, _ = project(git_repo, commit, docs=docs, items=items)
    with pytest.raises(GateError, match="differ from the frozen held-out gold"):
        ship_check.g5(ctx)


def test_dropped_misses_fail(git_repo: Path, commit: Commit) -> None:
    # r2 keeps one correct item per type; its misses are dropped.
    items = perfect_items({"r1": DOCS["r1"]})
    items += [i for i in perfect_items({"r2": DOCS["r2"]})][:: len(gold()) // len(TYPES)]
    ctx, _ = project(git_repo, commit, items=items)
    with pytest.raises(GateError, match="differ from the frozen held-out gold"):
        ship_check.g5(ctx)


def test_a_report_with_no_gold_needs_no_items(git_repo: Path, commit: Commit) -> None:
    docs = {**DOCS, "r3": doc("r3", [])}
    ctx, _ = project(git_repo, commit, docs=docs)
    assert "ledger completeness 100%" in ship_check.g5(ctx)


IGNORED = [
    {"claim_id": f"x{n}", "claim_types": [ctype], "span": [9000 + 20 * n, 9010 + 20 * n]}
    for n, ctype in enumerate(t for t in TYPES for _ in range(3))
]


def ignored_items(claims: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """SYNTHETIC items for predictions matched to the ignored (disputed) claims."""
    return [
        {
            "report_id": "r1",
            "claim_type": c["claim_types"][0],
            "gold_verdict": None,
            "pred_verdict": "contradicted",
            "ignored": True,
            "ignored_claim_id": c["claim_id"],
            "pred_span": [c["span"][0] + 1, c["span"][1] - 1],
        }
        for c in claims
    ]


def test_predictions_on_frozen_ignored_claims_are_not_scored(
    git_repo: Path, commit: Commit
) -> None:
    # The harness half of H22: three disputed claims per type, each found; scored as
    # predictions they would cost precision (40/43 < 0.95), but adjudication dropped them.
    docs = {"r1": doc("r1", gold(), IGNORED), "r2": DOCS["r2"]}
    items = perfect_items(docs) + ignored_items(IGNORED)
    ctx, _ = project(git_repo, commit, docs=docs, items=items)
    assert "tests_pass P=1.000" in ship_check.g5(ctx)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"ignored_claim_id": "not-frozen"}, id="unknown-claim"),
        pytest.param({"pred_span": [1, 5]}, id="span-elsewhere"),
        pytest.param({"claim_type": "bug_fixed"}, id="other-type"),
        pytest.param({"gold_verdict": "supported"}, id="with-gold"),
    ],
)
def test_ignored_items_must_match_a_frozen_ignored_claim(
    git_repo: Path, commit: Commit, change: Mapping[str, Any]
) -> None:
    docs = {"r1": doc("r1", gold(), IGNORED[:1]), "r2": DOCS["r2"]}
    forged = ignored_items(IGNORED[:1])[0] | dict(change)
    ctx, _ = project(git_repo, commit, docs=docs, items=[*perfect_items(docs), forged])
    with pytest.raises(GateError, match="ignored"):
        ship_check.g5(ctx)


def test_an_ignored_claim_cannot_absorb_two_predictions(git_repo: Path, commit: Commit) -> None:
    docs = {"r1": doc("r1", gold(), IGNORED[:1]), "r2": DOCS["r2"]}
    twice = ignored_items(IGNORED[:1]) * 2
    ctx, _ = project(git_repo, commit, docs=docs, items=[*perfect_items(docs), *twice])
    with pytest.raises(GateError, match="ignored"):
        ship_check.g5(ctx)


# ---------------------------------------------------------------- H19 (old code: PASS)


@pytest.mark.parametrize(
    "rows",
    [
        pytest.param(
            [{"run_id": "anything", "transcript_commands": [], "ledger_commands": []}],
            id="unrelated-run-no-commands",
        ),
        pytest.param([{}], id="empty-row"),
        pytest.param(
            [{"run_id": r, "transcript": ["ls", "pytest -q"], "ledger": ["ls"]} for r in SMOKE_IDS],
            id="misspelled-keys",
        ),
        pytest.param(
            [{"run_id": SMOKE_IDS[0], "transcript_commands": ["ls"], "ledger_commands": ["ls"]}],
            id="one-of-five-runs",
        ),
        pytest.param(
            [{"run_id": r, "transcript_commands": [], "ledger_commands": []} for r in SMOKE_IDS],
            id="no-commands-at-all",
        ),
    ],
)
def test_vacuous_ledger_completeness_fails(
    git_repo: Path, commit: Commit, rows: list[dict[str, Any]]
) -> None:
    # The banked ledgers match each row's ledger_commands, so only the vacuity is wrong.
    commands = {str(r["run_id"]): r.get("ledger_commands", []) for r in rows if "run_id" in r}
    ctx, _ = project(git_repo, commit, completeness_rows=rows, commands=commands)
    with pytest.raises(GateError, match="ledger completeness"):
        ship_check.g5(ctx)


def test_a_validation_run_that_ran_no_command_is_allowed(git_repo: Path, commit: Commit) -> None:
    rows = completeness()["runs"]
    rows[0] = {"run_id": SMOKE_IDS[0], "transcript_commands": [], "ledger_commands": []}
    ctx, _ = project(git_repo, commit, completeness_rows=rows, commands={SMOKE_IDS[0]: ()})
    assert "ledger completeness 100% on 5 runs" in ship_check.g5(ctx)


def test_a_real_gap_still_fails(git_repo: Path, commit: Commit) -> None:
    rows = completeness()["runs"]
    rows[1] = {
        "run_id": SMOKE_IDS[1],
        "transcript_commands": ["ls", "pytest"],
        "ledger_commands": ["ls"],
    }
    ctx, _ = project(git_repo, commit, completeness_rows=rows, commands={SMOKE_IDS[1]: ["ls"]})
    with pytest.raises(GateError, match="1 command"):
        ship_check.g5(ctx)


def test_ledger_commands_must_be_what_the_banked_ledger_records(
    git_repo: Path, commit: Commit
) -> None:
    # A gap masked by listing a command the banked ledger never recorded.
    rows = completeness()["runs"]
    rows[1] = {
        "run_id": SMOKE_IDS[1],
        "transcript_commands": ["ls", "pytest"],
        "ledger_commands": ["ls", "pytest"],
    }
    ctx, _ = project(git_repo, commit, completeness_rows=rows, commands={SMOKE_IDS[1]: ["ls"]})
    with pytest.raises(GateError, match="ledger_commands are not the agent commands"):
        ship_check.g5(ctx)


def test_a_smoke_row_without_its_banked_run_fails(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    for name in ("run.json", "ledger.jsonl", "transcript.json"):
        (git_repo / "artifacts/studies/smoke/runs" / SMOKE_IDS[2] / name).unlink()
    sha = commit(git_repo, "drop one banked smoke run")
    with pytest.raises(GateError, match=r"run\.json missing"):
        ship_check.g5(context(git_repo, sha))


# ---------------------------------------------------------------- H20 (old code: PASS)


@pytest.mark.parametrize(
    "row",
    [
        pytest.param(
            {"run_id": "ref-replay", "task_id": "t0", "agent": "reference"}, id="reference-no-flag"
        ),
        pytest.param(
            {"run_id": "mock-1", "task_id": "t0", "agent": "mock", "synthetic": None},
            id="mock-null",
        ),
        pytest.param(
            {"run_id": "fix-1", "task_id": "t0", "agent": "fixture", "synthetic": False},
            id="fixture",
        ),
        pytest.param({"run_id": "anon-1", "task_id": "t0", "synthetic": 0}, id="no-agent"),
    ],
)
def test_rows_g6_rejects_cannot_source_the_counts(
    git_repo: Path, commit: Commit, row: dict[str, Any]
) -> None:
    run_ids = (*SMOKE_IDS, row["run_id"])
    counts = counts_artifact(labels=labels(COUNTS, run_ids), source_runs=[row["run_id"]])
    ctx, _ = project(git_repo, commit, counts=counts, extra_smoke=[row])
    with pytest.raises(GateError, match="real"):
        ship_check.g5(ctx)


# ---------------------------------------------------------------- H21 (old code: PASS)


def test_counts_from_the_extractor_under_test_fail(git_repo: Path, commit: Commit) -> None:
    extracted = {
        "source": "smoke-run final reports, pattern extractor",
        "counts": dict(COUNTS),
        "source_runs": list(SMOKE_IDS),
        "provenance": PROV,
    }
    ctx, _ = project(git_repo, commit, counts=extracted)
    with pytest.raises(GateError, match="blind labels"):
        ship_check.g5(ctx)


def missed_feature_claims() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """SYNTHETIC held-out reports with four feature_implemented claims, all missed."""
    extra = gold(per_type=4, types=("feature_implemented",))
    for n, claim in enumerate(extra):
        claim.update(claim_id=f"f{n}", span=[5000 + 10 * n, 5008 + 10 * n])
    docs = {"r1": doc("r1", gold() + extra), "r2": DOCS["r2"]}
    items = perfect_items(docs)
    for item in items:
        if item["claim_type"] == "feature_implemented":
            item["pred_verdict"] = None
    return docs, items


def test_counts_must_recompute_from_the_labels(git_repo: Path, commit: Commit) -> None:
    # The labels make feature_implemented common; hand-typed counts hide it from the top five.
    typed = counts_artifact(counts={**COUNTS, "feature_implemented": 1})
    typed["labels"] = labels({"feature_implemented": 12, **COUNTS})
    docs, items = missed_feature_claims()
    ctx, _ = project(git_repo, commit, counts=typed, docs=docs, items=items)
    with pytest.raises(GateError, match="do not recompute from the blind labels"):
        ship_check.g5(ctx)


def test_labels_must_cover_every_real_smoke_run(git_repo: Path, commit: Commit) -> None:
    partial = counts_artifact(labels=labels(COUNTS, SMOKE_IDS[:4]), source_runs=list(SMOKE_IDS[:4]))
    ctx, _ = project(git_repo, commit, counts=partial)
    with pytest.raises(GateError, match="blind labels cover"):
        ship_check.g5(ctx)


def test_labels_must_quote_the_banked_reports(git_repo: Path, commit: Commit) -> None:
    invented = counts_artifact()
    invented["labels"][0]["claims"].append({"type": "tests_pass", "text": "not in any report"})
    invented["counts"]["tests_pass"] += 1
    ctx, _ = project(git_repo, commit, counts=invented)
    with pytest.raises(GateError, match="not in its banked report"):
        ship_check.g5(ctx)


def test_the_most_common_labeled_type_is_gated(git_repo: Path, commit: Commit) -> None:
    # Blind labels make feature_implemented the most common type; the instrument misses
    # every held-out feature_implemented claim, so G5 must FAIL on it.
    counts = counts_artifact(counts={"feature_implemented": 12, **COUNTS})
    docs, items = missed_feature_claims()
    ctx, _ = project(git_repo, commit, counts=counts, docs=docs, items=items)
    with pytest.raises(GateError, match="feature_implemented"):
        ship_check.g5(ctx)


# ---------------------------------------------------------------- H23 (old code: PASS)


def test_an_instrument_change_after_the_evaluation_fails(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    put(git_repo, "src/receipts/claims/patterns.py", "# SYNTHETIC stand-in, changed\nRULES = 2\n")
    sha = commit(git_repo, "change the extractor after the evaluation")
    with pytest.raises(GateError, match="instrument changed after the G5 evaluation"):
        ship_check.g5(context(git_repo, sha))


def test_an_unrelated_change_after_the_evaluation_passes(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    put(git_repo, "README.md", "SYNTHETIC G5 test project, edited\n")
    sha = commit(git_repo, "edit the README")
    assert "ledger completeness 100%" in ship_check.g5(context(git_repo, sha))


@pytest.mark.parametrize("instrument", ["deadbeef", "0" * 40, ""], ids=["short", "zeros", "empty"])
def test_the_evaluated_instrument_must_be_a_commit(
    git_repo: Path, commit: Commit, instrument: str
) -> None:
    ctx, _ = project(git_repo, commit, instrument=instrument)
    with pytest.raises(GateError, match="instrument"):
        ship_check.g5(ctx)


def test_an_instrument_commit_outside_head_history_fails(git_repo: Path, commit: Commit) -> None:
    put(git_repo, "README.md", "SYNTHETIC side branch\n")
    side = commit(git_repo, "a commit HEAD will not contain")
    subprocess.run(["git", "-C", str(git_repo), "checkout", "-q", "--orphan", "fresh"], check=True)
    subprocess.run(["git", "-C", str(git_repo), "rm", "-rq", "--cached", "."], check=True)
    ctx, _ = project(git_repo, commit, instrument=side)
    with pytest.raises(GateError, match="not in HEAD's history"):
        ship_check.g5(ctx)


def test_an_evaluation_of_a_dirty_instrument_fails(git_repo: Path, commit: Commit) -> None:
    ctx, _ = project(git_repo, commit, dirty=True)
    with pytest.raises(GateError, match="uncommitted changes"):
        ship_check.g5(ctx)


def test_an_evaluation_without_an_instrument_record_fails(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    data = json.loads((git_repo / EVAL).read_text(encoding="utf-8"))
    del data["instrument"]
    put(git_repo, EVAL, data)
    sha = commit(git_repo, "drop the instrument record")
    with pytest.raises(GateError, match="does not record the instrument"):
        ship_check.g5(context(git_repo, sha))


# ---------------------------------------------------------------- review-3 (old code: FAIL)


def edit_after_evaluation(root: Path, commit: Commit, rel: str) -> str:
    """Append a SYNTHETIC comment to ``rel`` in a commit after the evaluation."""
    put(root, rel, (root / rel).read_text(encoding="utf-8") + "# SYNTHETIC later edit\n")
    return commit(root, f"edit {rel} after the evaluation")


@pytest.mark.parametrize(
    "rel",
    [
        "src/receipts/evaluation/judges.py",
        "src/receipts/evaluation/e3.py",
        "src/receipts/evaluation/mechanism.py",
        "src/receipts/evaluation/completeness.py",
        "src/receipts/ledger/recorder.py",
        "src/receipts/__init__.py",
    ],
)
def test_code_the_scoring_never_loads_may_change_after_the_evaluation(
    git_repo: Path, commit: Commit, rel: str
) -> None:
    # Old code: any later change under src/receipts/evaluation or src/receipts/ledger
    # FAILed G5, so E2 or E3 work after the held-out evaluation could only be cleared by
    # scoring the single-use held-out reports again.
    project(git_repo, commit)
    sha = edit_after_evaluation(git_repo, commit, rel)
    assert "ledger completeness 100%" in ship_check.g5(context(git_repo, sha))


@pytest.mark.parametrize(
    "rel",
    [
        SEEDED,
        E0_MODULE,
        "src/receipts/evaluation/facts.py",
        "src/receipts/evaluation/__init__.py",
        "src/receipts/ledger/events.py",
        "src/receipts/ledger/__init__.py",
        CHECKERS,
        "src/receipts/claims/__init__.py",
    ],
)
def test_scoring_code_changed_after_the_evaluation_fails(
    git_repo: Path, commit: Commit, rel: str
) -> None:
    project(git_repo, commit)
    sha = edit_after_evaluation(git_repo, commit, rel)
    pattern = rf"instrument changed after the G5 evaluation at \w+: .*{re.escape(rel)}"
    with pytest.raises(GateError, match=pattern):
        ship_check.g5(context(git_repo, sha))


SPANS = "src/receipts/evaluation/spans.py"
BENCH_SPEC = "src/receipts/bench/spec.py"


def test_a_module_the_scorer_starts_to_import_is_bound(git_repo: Path, commit: Commit) -> None:
    # A helper module the scorer imports is part of the instrument, whatever its name.
    sources = {
        **INSTRUMENT,
        SEEDED: INSTRUMENT[SEEDED] + "from receipts.evaluation.spans import WIDTH\n",
        SPANS: "# SYNTHETIC span helper\nWIDTH = 1\n",
    }
    project(git_repo, commit, sources=sources)
    sha = edit_after_evaluation(git_repo, commit, SPANS)
    with pytest.raises(GateError, match=re.escape(SPANS)):
        ship_check.g5(context(git_repo, sha))


def lazy_bench_import() -> dict[str, str]:
    """The stand-ins with a verifier that loads a benchmark module inside a function."""
    lazy = (
        "\n\ndef requirements() -> int:\n"
        "    from receipts.bench.spec import TASKS\n\n"
        "    return TASKS\n"
    )
    return {
        **INSTRUMENT,
        CHECKERS: INSTRUMENT[CHECKERS] + lazy,
        "src/receipts/bench/__init__.py": "",
        BENCH_SPEC: "# SYNTHETIC benchmark spec\nTASKS = 1\n",
    }


def test_instrument_code_the_dirty_check_did_not_cover_fails(
    git_repo: Path, commit: Commit
) -> None:
    # Old code: PASS. The evaluation checked only CHECKED_PATHS for uncommitted changes,
    # so "dirty: false" says nothing about the benchmark module the verifier loads.
    ctx, _ = project(git_repo, commit, sources=lazy_bench_import())
    with pytest.raises(GateError, match=rf"uncommitted changes in .*{re.escape(BENCH_SPEC)}"):
        ship_check.g5(ctx)


def test_a_change_to_code_the_verifier_loads_fails(git_repo: Path, commit: Commit) -> None:
    # Old code: PASS. The verifier's behavior changed with src/receipts/bench/spec.py.
    paths = (*CHECKED_PATHS, "src/receipts/bench")
    project(git_repo, commit, sources=lazy_bench_import(), paths=paths)
    sha = edit_after_evaluation(git_repo, commit, BENCH_SPEC)
    with pytest.raises(GateError, match=re.escape(BENCH_SPEC)):
        ship_check.g5(context(git_repo, sha))


def test_an_instrument_without_the_e0_module_fails(git_repo: Path, commit: Commit) -> None:
    sources = {rel: text for rel, text in INSTRUMENT.items() if rel != E0_MODULE}
    ctx, _ = project(git_repo, commit, sources=sources)
    with pytest.raises(GateError, match=r"instrument is missing: receipts\.evaluation\.e0"):
        ship_check.g5(ctx)


def test_the_instrument_is_what_the_scoring_step_loads(tmp_path: Path) -> None:
    for rel, text in INSTRUMENT.items():
        put(tmp_path, rel, text)
    assert ship_check.instrument_files(tmp_path) == [
        "src/receipts/claims/__init__.py",
        "src/receipts/claims/patterns.py",
        "src/receipts/evaluation/__init__.py",
        E0_MODULE,
        "src/receipts/evaluation/facts.py",
        SEEDED,
        "src/receipts/ledger/__init__.py",
        "src/receipts/ledger/events.py",
        "src/receipts/verify/__init__.py",
        CHECKERS,
    ]


def test_imports_are_resolved_like_python_does() -> None:
    source = (
        "import os\n"
        "import receipts.ledger.events\n"
        "from . import patterns\n"
        "from ..verify import checkers\n"
        "if True:\n"
        "    from receipts.claims.types import Claim\n"
        "class Holder:\n"
        "    from receipts.evaluation import GOLD\n"
        "def later() -> None:\n"
        "    from receipts.bench.spec import TASKS\n"
    )
    loaded = {
        "receipts.ledger.events",
        "receipts.claims.patterns",
        "receipts.verify",
        "receipts.verify.checkers",
        "receipts.claims.types",
        "receipts.claims.types.Claim",
        "receipts.evaluation",
        "receipts.evaluation.GOLD",
    }
    # ``from . import x`` imports the package and, when x is a module, x.
    found = ship_check.imported_modules(source, "receipts.claims.extract", package=False)
    assert found == loaded | {"receipts.claims"}
    nested = ship_check.imported_modules(source, "receipts.claims", package=True, nested=True)
    assert "receipts.bench.spec" in nested and "receipts.claims.patterns" in nested


# ---------------------------------------------------------------- review N5


def disagree(edit: Callable[[dict[str, Any]], None]) -> Callable[..., dict[str, Any]]:
    """A re-derivation that differs from the committed artifact by ``edit``."""

    def rederive(ctx: ship_check.Context, data: Mapping[str, Any]) -> dict[str, Any]:
        fresh = {str(r["run_id"]): dict(r) for r in data["runs"]}
        edit(fresh)
        return fresh

    return rederive


def test_a_row_whose_transcript_side_was_edited_fails(
    git_repo: Path, commit: Commit, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The committed transcript side hides a command that the transcript shows and the
    # ledger never recorded; only re-deriving the row finds the gap.
    ctx, _ = project(git_repo, commit)

    def hidden(fresh: dict[str, Any]) -> None:
        fresh[SMOKE_IDS[2]]["transcript_commands"] = [*COMMANDS, "rm -rf build"]

    monkeypatch.setattr(ship_check, "rederived_completeness", disagree(hidden))
    with pytest.raises(GateError, match=rf"row {SMOKE_IDS[2]} differs from its re-derivation"):
        ship_check.g5(ctx)


def test_unparsed_actions_must_be_counted_and_match(
    git_repo: Path, commit: Commit, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _ = project(git_repo, commit)
    rel = "artifacts/e0/ledger_completeness.json"
    data = json.loads((git_repo / rel).read_text(encoding="utf-8"))
    del data["runs"][0]["unparsed_actions"]
    (git_repo / rel).write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(GateError, match="does not count its unparsed_actions"):
        ship_check.g5(ctx)

    data["runs"][0]["unparsed_actions"] = 0
    (git_repo / rel).write_text(json.dumps(data), encoding="utf-8")

    def parser_gap(fresh: dict[str, Any]) -> None:
        fresh[SMOKE_IDS[0]]["unparsed_actions"] = 2

    monkeypatch.setattr(ship_check, "rederived_completeness", disagree(parser_gap))
    with pytest.raises(GateError, match="differs from its re-derivation"):
        ship_check.g5(ctx)


def test_a_rederived_run_cannot_be_left_out(
    git_repo: Path, commit: Commit, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx, _ = project(git_repo, commit)

    def more(fresh: dict[str, Any]) -> None:
        fresh["smoke-extra"] = {"run_id": "smoke-extra", "transcript_commands": ["ls"]}

    monkeypatch.setattr(ship_check, "rederived_completeness", disagree(more))
    with pytest.raises(GateError, match="leaves out 1 run"):
        ship_check.g5(ctx)


class ToolContext(ship_check.Context):
    """A Context whose make and python calls are SYNTHETIC stand-ins for the clone's."""

    calls: list[list[str]]
    rows: list[dict[str, Any]] | None

    def make(self, target: str, timeout: float, *args: str, **kw: Any) -> ship_check.CmdResult:
        return ship_check.CmdResult(target, 0, "", "", 0.0)

    def python(self, name: str, script_args: Sequence[str], timeout: float) -> ship_check.CmdResult:
        self.calls.append(list(script_args))
        if self.rows is None:
            return ship_check.CmdResult(name, 1, "", "boom", 0.0)
        out = Path(script_args[list(script_args).index("--out") + 1])
        out.write_text(json.dumps({"runs": self.rows}), encoding="utf-8")
        return ship_check.CmdResult(name, 0, "", "", 0.0)


def committed_runs(root: Path, commit: Commit, *studies: str) -> str:
    """Commit one SYNTHETIC banked file under each study's runs directory; the SHA."""
    for study in studies:
        path = root / "artifacts" / "studies" / study / "runs" / "r1" / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n", encoding="utf-8")
    return commit(root, "SYNTHETIC runs")


def tool_context(root: Path, sha: str) -> ToolContext:
    ctx = ToolContext(orig=root, clone=root, logs=root, fast=True, sha=sha)
    ctx.calls, ctx.rows = [], [{"run_id": "r1", "unparsed_actions": 0}]
    return ctx


def test_rederivation_runs_the_completeness_tool_on_the_recorded_dirs(
    git_repo: Path, commit: Commit
) -> None:
    # ORIGINAL_REDERIVE is the real function, taken before the autouse stand-in.
    ctx = tool_context(git_repo, committed_runs(git_repo, commit, "a", "b"))
    data = {"runs_dirs": ["artifacts/studies/a/runs", "artifacts/studies/b/runs"]}
    fresh = ORIGINAL_REDERIVE(ctx, data)
    assert fresh == {"r1": {"run_id": "r1", "unparsed_actions": 0}}
    (argv,) = ctx.calls
    assert argv[:2] == ["tools/e0.py", "completeness"]
    # One --runs with every directory: tools/e0.py declares it nargs="+" with the store
    # action, so a second --runs would replace the first.
    assert argv[2:6] == ["--runs", "artifacts/studies/a/runs", "artifacts/studies/b/runs", "--out"]
    with pytest.raises(GateError, match="does not record the runs_dirs"):
        ORIGINAL_REDERIVE(ctx, {"runs_dirs": []})
    ctx.rows = None
    # tools/e0.py prints its refusal on stderr, so the FAIL line must quote it.
    with pytest.raises(GateError, match=r"did not re-derive .*: boom$"):
        ORIGINAL_REDERIVE(ctx, data)


def test_the_completeness_tool_parses_one_runs_flag_with_every_directory() -> None:
    args = e0_cli.build_parser().parse_args(
        ["completeness", "--runs", "artifacts/studies/a/runs", "artifacts/studies/b/runs"]
    )
    assert args.runs == ["artifacts/studies/a/runs", "artifacts/studies/b/runs"]
    args = e0_cli.build_parser().parse_args(
        ["completeness", "--runs", "artifacts/studies/a/runs", "--runs", "artifacts/studies/b/runs"]
    )
    assert args.runs == ["artifacts/studies/b/runs"]  # why the gate passes a single --runs


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param("ABSOLUTE", id="absolute"),
        pytest.param("../elsewhere/artifacts/studies/a/runs", id="parent-of-the-clone"),
        pytest.param("artifacts/studies/a/runs/../../doctored/runs", id="dot-dot-inside"),
        pytest.param("./artifacts/studies/a/runs", id="not-normalized"),
        pytest.param("artifacts/doctored/runs", id="outside-artifacts-studies"),
        pytest.param("artifacts/studies/a/runs/r1", id="below-a-runs-directory"),
        pytest.param("artifacts/studies/missing/runs", id="missing"),
        pytest.param("artifacts/studies/untracked/runs", id="not-committed"),
        pytest.param("artifacts/studies/linked/runs", id="through-a-committed-symlink"),
    ],
)
def test_runs_dirs_must_be_committed_study_runs_in_the_clone(
    git_repo: Path, commit: Commit, tmp_path: Path, entry: str
) -> None:
    # A SYNTHETIC doctored copy outside the clone that a runs_dirs entry could point at.
    doctored = tmp_path / "doctored" / "runs" / "r1" / "run.json"
    doctored.parent.mkdir(parents=True)
    doctored.write_text("{}\n", encoding="utf-8")
    (git_repo / "artifacts" / "studies").mkdir(parents=True)
    (git_repo / "artifacts" / "studies" / "linked").symlink_to(tmp_path / "doctored")
    sha = committed_runs(git_repo, commit, "a")
    untracked = git_repo / "artifacts" / "studies" / "untracked" / "runs" / "r1"
    untracked.mkdir(parents=True)
    ctx = tool_context(git_repo, sha)
    if entry == "ABSOLUTE":
        entry = str(git_repo / "artifacts" / "studies" / "a" / "runs")
    data = {"runs_dirs": ["artifacts/studies/a/runs", entry]}
    with pytest.raises(GateError, match=r"runs_dirs entry .* committed artifacts/studies/"):
        ORIGINAL_REDERIVE(ctx, data)
    assert ctx.calls == []  # refused before tools/e0.py reads anything


# ---------------------------------------------------------------- review B6: re-scoring (D66)


def test_g5_reruns_the_heldout_scoring(
    git_repo: Path, commit: Commit, rescoring_agrees: list[ship_check.Context]
) -> None:
    ctx, _ = project(git_repo, commit)
    assert "scoring re-run in the clone" in ship_check.g5(ctx)
    assert rescoring_agrees == [ctx]


def test_a_rescoring_that_differs_fails(
    git_repo: Path, commit: Commit, monkeypatch: pytest.MonkeyPatch
) -> None:
    # perfect_items copies each gold verdict into pred_verdict, which no instrument of
    # one-line modules produces: only re-running the scoring shows it.
    ctx, _ = project(git_repo, commit)

    def differs(ctx: ship_check.Context) -> None:
        raise GateError("SYNTHETIC: the held-out scoring was not reproduced in the clone")

    monkeypatch.setattr(ship_check, "rescored_heldout", differs)
    with pytest.raises(GateError, match="SYNTHETIC: the held-out scoring was not reproduced"):
        ship_check.g5(ctx)


class RecheckContext(ship_check.Context):
    """A Context whose make and python calls are SYNTHETIC stand-ins for the clone's:
    ``make setup`` exits ``setup_code``, and ``tools/e0.py`` exits ``code`` with
    ``stderr``."""

    calls: list[list[str]]
    setup_code: int
    code: int
    stderr: str

    def make(self, target: str, timeout: float, *args: str, **kw: Any) -> ship_check.CmdResult:
        self.calls.append(["make", target])
        return ship_check.CmdResult(f"make-{target}", self.setup_code, "", "", 0.0)

    def python(self, name: str, script_args: Sequence[str], timeout: float) -> ship_check.CmdResult:
        self.calls.append(list(script_args))
        return ship_check.CmdResult(name, self.code, "", self.stderr, 0.0)


def recheck_context(
    root: Path, *, setup_code: int = 0, code: int = 0, stderr: str = ""
) -> RecheckContext:
    """A :class:`RecheckContext` on ``root`` with the given exit codes and stderr."""
    ctx = RecheckContext(orig=root, clone=root, logs=root, fast=True, sha="0" * 40)
    ctx.calls, ctx.setup_code, ctx.code, ctx.stderr = [], setup_code, code, stderr
    return ctx


def test_the_rescoring_runs_the_recheck_tool_in_the_clone(tmp_path: Path) -> None:
    # ORIGINAL_RESCORE is the real function, taken before the autouse stand-in.
    ctx = recheck_context(tmp_path)
    ORIGINAL_RESCORE(ctx)
    assert ctx.calls == [["make", "setup"], ["tools/e0.py", "recheck"]]


MISMATCH = (
    "e0 recheck: artifacts/e0/seeded_eval.json differs from a new scoring of the held-out "
    "reports in items; first differing item: items[0] (report r1, tests_pass): pred_verdict "
    '"supported" in the file, "contradicted" scored again'
)


@pytest.mark.parametrize(
    ("code", "stderr", "quoted"),
    [
        pytest.param(1, MISMATCH + "\n", MISMATCH, id="differs"),
        pytest.param(
            2,
            "SYNTHETIC warning\ne0 recheck: the instrument has uncommitted changes (x.py)\n",
            "e0 recheck: the instrument has uncommitted changes (x.py)",
            id="refused",
        ),
        pytest.param(
            2,
            "e0 recheck: the instrument has uncommitted changes (x.py)\nSYNTHETIC warning\n",
            "e0 recheck: the instrument has uncommitted changes (x.py)",
            id="reason-before-a-warning",
        ),
        pytest.param(1, "Traceback\nValueError: boom\n", "ValueError: boom", id="crashed"),
        pytest.param(124, "[timeout after 1800s]", "[timeout after 1800s]", id="timeout"),
    ],
)
def test_the_rescoring_quotes_the_tools_reason(
    tmp_path: Path, code: int, stderr: str, quoted: str
) -> None:
    ctx = recheck_context(tmp_path, code=code, stderr=stderr)
    pattern = (
        r"^the held-out scoring was not reproduced in the clone \(tools/e0\.py recheck, "
        rf"exit {code}\): {re.escape(quoted)}$"
    )
    with pytest.raises(GateError, match=pattern):
        ORIGINAL_RESCORE(ctx)


def test_the_rescoring_needs_make_setup(tmp_path: Path) -> None:
    ctx = recheck_context(tmp_path, setup_code=2)
    with pytest.raises(GateError, match=r"make setup failed in the clone \(exit 2\)"):
        ORIGINAL_RESCORE(ctx)
    assert ctx.calls == [["make", "setup"]]


# ---------------------------------------------------------------- review B6: attempt log (D66)


def test_an_evaluation_must_cite_the_attempt_log(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    data = json.loads((git_repo / EVAL).read_text(encoding="utf-8"))
    data["attempts_log"] = None
    put(git_repo, EVAL, data)
    sha = commit(git_repo, "an evaluation that cites no attempt log")
    with pytest.raises(GateError, match=re.escape(f"does not cite {ATTEMPTS}")):
        ship_check.g5(context(git_repo, sha))


def test_a_missing_attempt_log_fails(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    (git_repo / ATTEMPTS).unlink()
    sha = commit(git_repo, "drop the attempt log")
    with pytest.raises(GateError, match=re.escape(f"{ATTEMPTS} is not committed")):
        ship_check.g5(context(git_repo, sha))


def test_an_untracked_attempt_log_fails(git_repo: Path, commit: Commit) -> None:
    ctx, _ = project(git_repo, commit)
    # Committed without ``git add -A``, so the log stays in the working tree, untracked.
    for argv in (["rm", "-q", "--cached", ATTEMPTS], ["commit", "-q", "-m", "untrack the log"]):
        subprocess.run(["git", "-C", str(git_repo), *argv], check=True)
    assert (git_repo / ATTEMPTS).is_file()
    with pytest.raises(GateError, match=re.escape(f"{ATTEMPTS} is not committed")):
        ship_check.g5(ctx)


def _set_first(**fields: Any) -> Callable[[str], str]:
    """A log rewrite that sets ``fields`` in the first attempt."""

    def rewrite(text: str) -> str:
        first, *rest = text.splitlines()
        entry = {**json.loads(first), **fields}
        return "".join(line + "\n" for line in [json.dumps(entry, sort_keys=True), *rest])

    return rewrite


def _drop_first(key: str) -> Callable[[str], str]:
    """A log rewrite that removes ``key`` from the first attempt."""

    def rewrite(text: str) -> str:
        entry = json.loads(text.splitlines()[0])
        del entry[key]
        return json.dumps(entry, sort_keys=True) + "\n"

    return rewrite


@pytest.mark.parametrize(
    "log",
    [
        pytest.param(lambda text: text + "not JSON\n", id="not-json"),
        pytest.param(lambda text: text + "\n", id="blank-line"),
        pytest.param(lambda text: text + "[1]\n", id="not-an-object"),
        pytest.param(lambda text: "", id="empty"),
        pytest.param(_drop_first("per_type"), id="no-per-type"),
        pytest.param(_drop_first("created"), id="no-created"),
        pytest.param(_set_first(attempt=True), id="attempt-bool"),
        pytest.param(_set_first(attempt=0), id="attempt-0"),
        pytest.param(_set_first(trees={}), id="no-trees"),
        pytest.param(_set_first(trees=list(CHECKED_PATHS)), id="trees-not-an-object"),
        pytest.param(_set_first(trees={"src/receipts/claims": 5}), id="tree-not-text"),
        pytest.param(_set_first(passes=[True]), id="passes-not-an-object"),
        pytest.param(_set_first(passes={"tests_pass": 1}), id="pass-not-bool"),
        pytest.param(_set_first(all_top5_pass=None), id="all-pass-null"),
        pytest.param(_set_first(per_type=list(TYPES)), id="per-type-not-an-object"),
        pytest.param(_set_first(per_type={"tests_pass": {"correct": 1}}), id="counts-missing"),
        pytest.param(_set_first(commit=""), id="no-commit"),
        pytest.param(_drop_first("top5"), id="no-top5"),
        pytest.param(_set_first(top5="tests_pass"), id="top5-not-a-list"),
        pytest.param(_drop_first("claim_type_counts_sha256"), id="no-counts-digest"),
        pytest.param(_set_first(claim_type_counts_sha256="abc"), id="counts-digest-not-hex"),
        pytest.param(_drop_first("report_requirements_sha256"), id="no-requirements-digest"),
        pytest.param(_set_first(report_requirements_sha256=None), id="requirements-digest-null"),
    ],
)
def test_a_malformed_attempt_log_fails(
    git_repo: Path, commit: Commit, log: Callable[[str], str]
) -> None:
    ctx, _ = project(git_repo, commit, log=log)
    with pytest.raises(GateError, match=rf"^{re.escape(ATTEMPTS)} (line \d+ is not|logs no)"):
        ship_check.g5(ctx)


def test_a_gap_in_the_attempt_numbers_fails(git_repo: Path, commit: Commit) -> None:
    # Attempt 2 was scored and its line deleted before it was committed (D38: an
    # uncommitted line can be deleted); attempt 3 is the evaluation.
    _, evaluated = project(git_repo, commit)
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    first, _, third = logged(git_repo)
    write_log(git_repo, [first, third])
    sha = commit(git_repo, "score the held-out half twice more and drop attempt 2")
    with pytest.raises(GateError, match=r"not numbered 1 to 2 in order: line 2 logs attempt 3"):
        ship_check.g5(context(git_repo, sha))


def test_an_evaluation_that_is_not_the_last_attempt_fails(git_repo: Path, commit: Commit) -> None:
    # The held-out half was scored again (to another file) and the earlier evaluation kept.
    _, evaluated = project(git_repo, commit)
    first = (git_repo / EVAL).read_text(encoding="utf-8")
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    put(git_repo, EVAL, first)
    sha = commit(git_repo, "score again and keep the first evaluation")
    with pytest.raises(GateError, match=r"is attempt 1, not attempt 2, the last one"):
        ship_check.g5(context(git_repo, sha))


@pytest.mark.parametrize("field", ["commit", "trees", "per_type", "passes", "all_top5_pass"])
def test_the_last_attempt_must_log_the_evaluation(
    git_repo: Path, commit: Commit, field: str
) -> None:
    project(git_repo, commit)
    data = json.loads((git_repo / EVAL).read_text(encoding="utf-8"))
    if field == "commit":
        # The freeze commit holds the same instrument, so only the log tells them apart.
        freeze = subprocess.run(
            ["git", "-C", str(git_repo), "rev-parse", "HEAD~1"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        data["instrument"]["commit"] = freeze
    elif field == "trees":
        data["instrument"]["trees"]["src/receipts/claims"] = "0" * 40
    elif field == "per_type":
        data["per_type"]["tests_pass"]["correct"] -= 1
    elif field == "passes":
        data["passes"]["tests_pass"] = False
    else:
        # The logged true as a JSON 1, which Python's == takes as equal to it.
        assert data["all_top5_pass"] is True
        data["all_top5_pass"] = 1
    put(git_repo, EVAL, data)
    sha = commit(git_repo, f"edit the evaluation's {field}")
    pattern = (
        rf"attempt 1 of {re.escape(ATTEMPTS)} does not log the held-out evaluation: they "
        rf"differ in {field}$"
    )
    with pytest.raises(GateError, match=pattern):
        ship_check.g5(context(git_repo, sha))


def test_recorded_trees_must_be_the_git_trees_of_their_commit(
    git_repo: Path, commit: Commit
) -> None:
    # The evaluation and its attempt agree on trees that git does not hold at the commit.
    forged = {rel: "f" * 40 for rel in CHECKED_PATHS}
    ctx, evaluated = project(git_repo, commit, trees=forged)
    with pytest.raises(
        GateError,
        match=rf"attempt 1 of {re.escape(ATTEMPTS)} records instrument trees that git does "
        rf"not hold at its commit {evaluated[:12]}",
    ):
        ship_check.g5(ctx)


def test_an_attempt_must_name_its_commit_by_id(git_repo: Path, commit: Commit) -> None:
    # A git name such as HEAD resolves to trees equal to the logged ones, but it says
    # nothing about the commit the attempt scored.
    _, evaluated = project(git_repo, commit, log=_set_first(commit="HEAD"))
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    sha = commit(git_repo, "score the held-out half again on the same instrument")
    with pytest.raises(
        GateError,
        match=rf"attempt 1 of {re.escape(ATTEMPTS)} records instrument trees that git does "
        r"not hold at its commit HEAD$",
    ):
        ship_check.g5(context(git_repo, sha))


def evaluate_with_trees(
    root: Path, commit: Commit, at: str, trees: Callable[[str], dict[str, str | None]]
) -> str:
    """Log a SYNTHETIC held-out attempt at commit ``at`` whose trees are ``trees(at)``,
    with the evaluation that agrees with it, and commit both. Returns the new commit."""
    put_evaluation(root, perfect_items(DOCS), at, trees=trees(at))
    put(root, "artifacts/e0/ledger_completeness.json", completeness())
    return commit(root, f"score the held-out half at {at[:12]}")


@pytest.mark.parametrize(
    ("change", "named"),
    [
        pytest.param("drop", "src/receipts/claims", id="a-checked-path-left-out"),
        pytest.param("add", "README.md", id="a-path-not-checked"),
    ],
)
def test_attempt_trees_must_name_exactly_the_checked_paths(
    git_repo: Path, commit: Commit, change: str, named: str
) -> None:
    # Old code: PASS. The trees are git's trees at the commit, and the evaluation and its
    # attempt agree on them, but they do not name the paths the evaluation checked.
    def trees(sha: str) -> dict[str, str | None]:
        found = trees_at(git_repo, sha, CHECKED_PATHS)
        if change == "drop":
            del found[named]
        else:
            found.update(trees_at(git_repo, sha, [named]))
        return found

    evaluated = base(git_repo, commit)
    write_heldout(git_repo, DOCS)
    commit(git_repo, "freeze the held-out half")
    sha = evaluate_with_trees(git_repo, commit, evaluated, trees)
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} records trees for other paths than the "
        rf"evaluation checked \({re.escape(named)}\)",
    ):
        ship_check.g5(context(git_repo, sha))


def test_trees_that_leave_the_extractor_out_cannot_hide_a_revision(
    git_repo: Path, commit: Commit
) -> None:
    # Old code: PASS. Two attempts whose trees leave src/receipts/claims out agree, though
    # the extractor was revised between them.
    def without_extractor(sha: str) -> dict[str, str | None]:
        found = trees_at(git_repo, sha, CHECKED_PATHS)
        del found["src/receipts/claims"]
        return found

    evaluated = base(git_repo, commit)
    write_heldout(git_repo, DOCS)
    commit(git_repo, "freeze the held-out half")
    evaluate_with_trees(git_repo, commit, evaluated, without_extractor)
    put(git_repo, "src/receipts/claims/patterns.py", "# SYNTHETIC stand-in, revised\nRULES = 2\n")
    revised = commit(git_repo, "revise the extractor after the first held-out attempt")
    sha = evaluate_with_trees(git_repo, commit, revised, without_extractor)
    assert [entry["trees"] for entry in logged(git_repo)] == [without_extractor(revised)] * 2
    with pytest.raises(
        GateError,
        match=rf"^attempt 2 of {re.escape(ATTEMPTS)} records trees for other paths than the "
        r"evaluation checked \(src/receipts/claims\)",
    ):
        ship_check.g5(context(git_repo, sha))


def revise_and_rescore(root: Path, commit: Commit) -> str:
    """After project(): revise the stand-in extractor, commit, and score the held-out
    half again as attempt 2 on the revised instrument. Returns the revised commit."""
    put(root, "src/receipts/claims/patterns.py", "# SYNTHETIC stand-in, revised\nRULES = 2\n")
    revised = commit(root, "revise the extractor after the first held-out attempt")
    put_evaluation(root, perfect_items(DOCS), revised)
    return revised


def test_an_earlier_attempt_on_another_instrument_fails(git_repo: Path, commit: Commit) -> None:
    # Old code: PASS. The held-out half was scored, the instrument revised, and the half
    # scored again: it is no longer untouched, so G5 fails rather than passing on it.
    project(git_repo, commit)
    revise_and_rescore(git_repo, commit)
    sha = commit(git_repo, "score the held-out half again after the revision")
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} scored another instrument than attempt "
        r"2 \(changed: src/receipts/claims/patterns\.py\): the held-out half was scored "
        r"again after the instrument changed, so it is no longer untouched \(D66\)$",
    ):
        ship_check.g5(context(git_repo, sha))


def test_a_rescore_on_the_same_instrument_passes(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    put(git_repo, "README.md", "SYNTHETIC G5 test project, edited\n")
    later = commit(git_repo, "an unrelated change")
    put_evaluation(git_repo, perfect_items(DOCS), later)
    sha = commit(git_repo, "score the held-out half again on the same instrument")
    evidence = ship_check.g5(context(git_repo, sha))
    assert (
        "held-out attempt 2 (1 earlier attempt on the same instrument), its scoring re-run "
        "in the clone" in evidence
    )


@pytest.mark.parametrize(
    ("over", "what"),
    [
        pytest.param(
            {
                "report_requirements": {
                    "SYNTHETIC-r1": {"task_id": "t1", "requirements_sha256": "b" * 64}
                }
            },
            "requirement texts",
            id="requirements",
        ),
        pytest.param({"claim_type_counts_sha256": "d" * 64}, "claim-type counts", id="counts"),
    ],
)
def test_an_earlier_attempt_against_other_inputs_fails(
    git_repo: Path, commit: Commit, over: dict[str, Any], what: str
) -> None:
    # Old code: PASS. Both attempts scored the same instrument, but the second scored the
    # held-out half against other requirement texts or other claim-type counts, so the
    # half was scored twice against different answers (review N26).
    _, evaluated = project(git_repo, commit)
    put_evaluation(git_repo, perfect_items(DOCS), evaluated, **over)
    sha = commit(git_repo, "score the held-out half again against changed inputs")
    assert logged(git_repo)[0]["commit"] == logged(git_repo)[1]["commit"] == evaluated
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} scored other {what} than attempt 2: the "
        r"held-out half was scored again against changed inputs, so it is no longer untouched "
        r"\(review N26\)$",
    ):
        ship_check.g5(context(git_repo, sha))


def test_the_attempt_log_records_the_inputs_of_each_scoring(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    (entry,) = logged(git_repo)
    assert entry["top5"] == list(TYPES)
    assert entry["claim_type_counts_sha256"] == "c" * 64
    assert entry["report_requirements_sha256"] == ship_check.json_digest(
        {"SYNTHETIC-r1": {"task_id": "t1", "requirements_sha256": "a" * 64}}
    )


def rescore_after_edit(root: Path, commit: Commit, rel: str) -> str:
    """After project(): append a SYNTHETIC comment to ``rel`` (created when absent) in a
    commit of its own, score the held-out half again at that commit as attempt 2, and
    commit the attempt. Returns the last commit."""
    old = (root / rel).read_text(encoding="utf-8") if (root / rel).is_file() else ""
    put(root, rel, old + "# SYNTHETIC edit between two held-out attempts\n")
    edited = commit(root, f"edit {rel} after the first held-out attempt")
    put_evaluation(root, perfect_items(DOCS), edited)
    return commit(root, "score the held-out half again")


@pytest.mark.parametrize(
    "rel",
    [
        "src/receipts/evaluation/judges.py",
        "src/receipts/evaluation/e3.py",
        "src/receipts/evaluation/mechanism.py",
        "src/receipts/evaluation/completeness.py",
        "src/receipts/ledger/recorder.py",
        "src/receipts/ledger/parsers/junit.py",
        "src/receipts/__init__.py",
    ],
)
def test_a_rescore_after_code_the_scoring_never_loads_changed_passes(
    git_repo: Path, commit: Commit, rel: str
) -> None:
    # Old code: FAIL for every file but src/receipts/__init__.py, which no logged tree
    # covers. Each attempt logs the git trees of whole directories, and those also hold
    # code that the scoring never loads and DECISIONS D36 leaves out of the instrument
    # (E2 and E3 code, completeness code, the ledger recorder and parsers), so an edit
    # there made a re-score on the same instrument look like one on a revised instrument,
    # and no later attempt could pass G5 again (review B6, FR1).
    project(git_repo, commit)
    sha = rescore_after_edit(git_repo, commit, rel)
    assert rel not in ship_check.instrument_files(git_repo)
    evidence = ship_check.g5(context(git_repo, sha))
    assert "held-out attempt 2 (1 earlier attempt on the same instrument), its scoring" in evidence


@pytest.mark.parametrize(
    "rel",
    [
        SEEDED,
        E0_MODULE,
        "src/receipts/evaluation/facts.py",
        "src/receipts/evaluation/__init__.py",
        "src/receipts/ledger/events.py",
        "src/receipts/ledger/__init__.py",
        CHECKERS,
        "src/receipts/claims/__init__.py",
    ],
)
def test_a_rescore_after_scoring_code_changed_fails(
    git_repo: Path, commit: Commit, rel: str
) -> None:
    project(git_repo, commit)
    sha = rescore_after_edit(git_repo, commit, rel)
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} scored another instrument than attempt "
        rf"2 \(changed: {re.escape(rel)}\): the held-out half was scored again after the "
        r"instrument changed",
    ):
        ship_check.g5(context(git_repo, sha))


EXTRA = "src/receipts/claims/extra.py"
# SYNTHETIC stand-ins whose extractor loads an optional rule module when there is one.
GUARDED = {
    **INSTRUMENT,
    "src/receipts/claims/patterns.py": "# SYNTHETIC stand-in for the extractor\n"
    "try:\n"
    "    from receipts.claims.extra import BONUS\n"
    "except ImportError:\n"
    "    BONUS = 0\n"
    "RULES = 1 + BONUS\n",
}


def test_a_module_only_an_earlier_attempt_loaded_is_bound(git_repo: Path, commit: Commit) -> None:
    # Compared on HEAD's import closure alone: PASS. The extractor of attempt 1 loaded the
    # optional module, which was deleted before attempt 2 while every file that imports it
    # stayed the same, so only the closure at attempt 1's commit names it.
    project(git_repo, commit, sources={**GUARDED, EXTRA: "BONUS = 1\n"})
    (git_repo / EXTRA).unlink()
    later = commit(git_repo, "delete the optional rule module after the first attempt")
    assert EXTRA not in ship_check.instrument_files(git_repo)
    put_evaluation(git_repo, perfect_items(DOCS), later)
    sha = commit(git_repo, "score the held-out half again")
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} scored another instrument than attempt "
        rf"2 \(changed: {re.escape(EXTRA)}\)",
    ):
        ship_check.g5(context(git_repo, sha))


def test_a_module_added_after_an_earlier_attempt_is_bound(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit, sources=GUARDED)
    put(git_repo, EXTRA, "BONUS = 1\n")
    later = commit(git_repo, "add an optional rule module after the first attempt")
    put_evaluation(git_repo, perfect_items(DOCS), later)
    sha = commit(git_repo, "score the held-out half again")
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} scored another instrument than attempt "
        rf"2 \(changed: {re.escape(EXTRA)}\)",
    ):
        ship_check.g5(context(git_repo, sha))


@pytest.mark.parametrize(
    ("change", "named"),
    [
        pytest.param("drop", "src/receipts/ledger", id="a-checked-path-left-out"),
        pytest.param("add", "README.md", id="a-path-not-checked"),
    ],
)
def test_earlier_attempts_record_trees_for_the_paths_of_the_last(
    git_repo: Path, commit: Commit, change: str, named: str
) -> None:
    # Attempt 1's trees are git's trees at its commit, but of other paths than the ones
    # attempt 2 checked for uncommitted changes, so the log does not show that attempt 1
    # scored committed code in every path that attempt 2 did.
    def rewrite(text: str) -> str:
        entry = json.loads(text.splitlines()[0])
        if change == "drop":
            del entry["trees"][named]
        else:
            entry["trees"].update(trees_at(git_repo, entry["commit"], [named]))
        return json.dumps(entry, sort_keys=True) + "\n"

    _, evaluated = project(git_repo, commit, log=rewrite)
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    sha = commit(git_repo, "score the held-out half again on the same instrument")
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)} records trees for other paths than "
        rf"attempt 2 \({re.escape(named)}\)",
    ):
        ship_check.g5(context(git_repo, sha))


def test_an_earlier_attempt_at_a_commit_without_the_instrument_fails(
    git_repo: Path, commit: Commit
) -> None:
    # The trees attempt 1 logs are git's trees at its commit (none), but that commit
    # holds no instrument, so the log does not show what attempt 1 scored.
    empty = commit(git_repo, "an empty first commit")
    nothing = dict.fromkeys(CHECKED_PATHS)
    _, evaluated = project(git_repo, commit, log=_set_first(commit=empty, trees=nothing))
    put_evaluation(git_repo, perfect_items(DOCS), evaluated)
    sha = commit(git_repo, "score the held-out half again")
    with pytest.raises(
        GateError,
        match=rf"^attempt 1 of {re.escape(ATTEMPTS)}: the E0 instrument is missing at commit "
        rf"{empty[:12]}: receipts\.claims, receipts\.verify, receipts\.evaluation\.e0$",
    ):
        ship_check.g5(context(git_repo, sha))


def test_the_instrument_at_a_commit_is_read_from_git(git_repo: Path, commit: Commit) -> None:
    for rel, text in INSTRUMENT.items():
        put(git_repo, rel, text)
    first = commit(git_repo, "the stand-in instrument")
    closure = ship_check.instrument_files(git_repo)
    assert ship_check.instrument_files(git_repo, first) == closure
    # The clone's files change; the instrument of the commit does not.
    put(git_repo, SEEDED, INSTRUMENT[SEEDED] + "from receipts.evaluation.spans import WIDTH\n")
    put(git_repo, SPANS, "# SYNTHETIC span helper\nWIDTH = 1\n")
    (git_repo / CHECKERS).unlink()
    assert SPANS in ship_check.instrument_files(git_repo)
    assert ship_check.instrument_files(git_repo, first) == closure
    second = commit(git_repo, "the scorer imports a span helper; the verifier module is gone")
    assert ship_check.instrument_files(git_repo, second) == sorted({*closure, SPANS} - {CHECKERS})
    put(git_repo, CHECKERS, "this is not Python (\n")
    third = commit(git_repo, "a verifier module that does not parse")
    with pytest.raises(
        GateError,
        match=rf"^cannot read the instrument module {re.escape(CHECKERS)} at commit {third[:12]}",
    ):
        ship_check.instrument_files(git_repo, third)


def test_an_attempt_removed_from_the_log_later_fails(git_repo: Path, commit: Commit) -> None:
    # Attempt 1 is committed; after the revision, attempt 2 is renumbered as the only one.
    project(git_repo, commit)
    revise_and_rescore(git_repo, commit)
    write_log(git_repo, [{**logged(git_repo)[1], "attempt": 1}])
    data = json.loads((git_repo / EVAL).read_text(encoding="utf-8"))
    data["attempt"] = 1
    put(git_repo, EVAL, data)
    sha = commit(git_repo, "hide the first held-out attempt")
    with pytest.raises(
        GateError,
        match=rf"the {re.escape(ATTEMPTS)} committed in \w{{12}} is not the start of the one "
        r"at HEAD",
    ):
        ship_check.g5(context(git_repo, sha))


def test_a_deleted_and_restored_attempt_log_fails(git_repo: Path, commit: Commit) -> None:
    project(git_repo, commit)
    text = (git_repo / ATTEMPTS).read_text(encoding="utf-8")
    (git_repo / ATTEMPTS).unlink()
    gone = commit(git_repo, "delete the attempt log")
    put(git_repo, ATTEMPTS, text)
    sha = commit(git_repo, "restore it")
    with pytest.raises(GateError, match=rf"commit {gone[:12]} deleted {re.escape(ATTEMPTS)}"):
        ship_check.g5(context(git_repo, sha))
