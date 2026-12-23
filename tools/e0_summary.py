"""Write an E0 seeded evaluation again with its summary recomputed from its items (D89).

    python tools/e0_summary.py [--split heldout|dev] --out FILE

Reads the committed ``artifacts/e0/seeded_eval.json`` (``--split heldout``, the default)
or ``artifacts/e0/seeded_eval_dev.json`` (``--split dev``) and writes it to FILE with its
``per_type``, ``thresholds``, ``passes``, and ``all_top5_pass`` recomputed from its
``items`` (:func:`receipts.report.e0_scores.resummarized`), every other key as it is.
``make freshness`` runs it (``receipts.report.derived``) and requires the committed file
to agree, so no stored count, rate, interval, or pass can be typed in. It scores no
report, calls no model, and writes nothing but FILE.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from receipts.report.e0_scores import NoItemsError, resummarized

ROOT = Path(__file__).resolve().parents[1]
#: The committed evaluation of each split.
SPLITS = {
    "heldout": "artifacts/e0/seeded_eval.json",
    "dev": "artifacts/e0/seeded_eval_dev.json",
}


def main(argv: Sequence[str] | None = None, *, root: Path = ROOT) -> int:
    """Write the evaluation of ``--split`` again to ``--out``; 2 when it cannot."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--split", choices=sorted(SPLITS), default="heldout")
    parser.add_argument("--out", required=True, help="output file")
    args = parser.parse_args(argv)
    source = root / SPLITS[args.split]
    try:
        evaluation = json.loads(source.read_text(encoding="utf-8"))
        if not isinstance(evaluation, dict):
            raise NoItemsError("the evaluation is not a JSON object")
        data = resummarized(evaluation)
    except (OSError, ValueError) as exc:  # NoItemsError and invalid JSON are ValueErrors
        print(f"e0_summary: {SPLITS[args.split]}: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out}: the {args.split} evaluation, its summary recomputed from its items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
