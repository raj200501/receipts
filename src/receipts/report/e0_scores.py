"""E0 scores recomputed from the item-level records of an evaluation (DECISIONS D89).

``tools/e0.py evaluate`` banks, with each seeded evaluation, the items it scored (one per
gold claim, ignored claim, and unmatched prediction) and a summary of them: ``per_type``,
``thresholds``, ``passes``, and ``all_top5_pass``. :func:`summary` recomputes that summary
from the items with the code the evaluation scored with
(:func:`receipts.evaluation.seeded.score` and :func:`receipts.evaluation.e0.type_entry`).
The report generator reads its E0 numbers from :func:`summary`, never from the stored
rates, and ``tools/e0_summary.py`` writes an evaluation again with its summary recomputed
(:func:`resummarized`), which ``make freshness`` compares with the committed file
(``receipts.report.derived``). Neither scores a report again: the held-out reports are
scored once, and gate G5 re-scores them with the evaluated commit's code
(``tools/e0.py recheck``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from receipts.evaluation.e0 import PRECISION_MIN, RECALL_MIN, TOP_N, type_entry
from receipts.evaluation.seeded import TypeScore, score

#: The keys of an evaluation that :func:`summary` recomputes from its items.
SUMMARY_KEYS = ("per_type", "thresholds", "passes", "all_top5_pass")


class NoItemsError(ValueError):
    """The evaluation holds no item-level records (or no top-five list) to score."""


def summary(evaluation: Mapping[str, Any]) -> dict[str, Any]:
    """The summary that ``evaluation``'s items give, as ``tools/e0.py evaluate`` writes it.

    ``per_type`` has an entry for every type an item names and for every ``top5`` type;
    a top-five type passes with predictions and gold claims, precision of at least
    :data:`PRECISION_MIN`, and recall of at least :data:`RECALL_MIN`; all pass only when
    five types were counted.

    Raises:
        NoItemsError: ``items`` is not a list of objects, or ``top5`` not a list of names.
    """
    items = evaluation.get("items")
    top5 = evaluation.get("top5")
    if not isinstance(items, list) or not all(isinstance(item, Mapping) for item in items):
        raise NoItemsError("the evaluation holds no list of scored items")
    if not isinstance(top5, list) or not all(isinstance(name, str) for name in top5):
        raise NoItemsError("the evaluation holds no list of its five most common types")
    scores = score(items)
    for name in top5:
        scores.setdefault(name, TypeScore(name, 0, 0, 0))
    per_type = {name: type_entry(result) for name, result in sorted(scores.items())}
    passes = {name: bool(per_type[name]["meets_thresholds"]) for name in top5}
    return {
        "per_type": per_type,
        "thresholds": {"precision": PRECISION_MIN, "recall": RECALL_MIN},
        "passes": passes,
        "all_top5_pass": len(top5) == TOP_N and all(passes.values()),
    }


def resummarized(evaluation: Mapping[str, Any]) -> dict[str, Any]:
    """``evaluation`` with each key of :data:`SUMMARY_KEYS` that it stores recomputed from
    its items (:func:`summary`), and every other key as it is. An evaluation that stores no
    summary (a test's stub holding only items) has nothing to recompute; the report
    generator still reads every number from :func:`summary`, never from a stored value."""
    stored = [key for key in SUMMARY_KEYS if key in evaluation]
    if not stored:
        return dict(evaluation)
    fresh = summary(evaluation)
    return {**evaluation, **{key: fresh[key] for key in stored}}
