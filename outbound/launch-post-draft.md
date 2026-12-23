# Draft: announcement post for receipts (for Raj to review and send; not sent)

Every number below is bound to a banked artifact (`artifacts/exploratory/smoke_outcomes.json`
and `artifacts/e0/seeded_eval.json`). Check it with
`uv run --no-sync python tools/claimcheck.py outbound/launch-post-draft.md`, and run the check
again after any edit that touches a number. Copy the text from the rendered page so the
binding comments stay out of the post.

## Short version

Every AI coding agent ends its work with a report, and people act on it: they merge, close
the ticket, move on. I built receipts, an open-source tool that splits that report into
atomic claims and checks each one against a hash-chained ledger of what actually happened in
the agent's sandbox: commands, exit codes, test runs, diffs, and hidden checks the agent
never had. Each claim comes back supported, contradicted, or unverifiable, with the evidence
attached. It runs offline, around any agent CLI, or live in Claude Code as a Stop hook.

First signal, exploratory and not yet a preregistered study: in <!--n:smoke.runs-->40<!--/n-->
unmanipulated runs of a local Qwen2.5-Coder-7B-Instruct agent, no run completed its task,
yet <!--n:smoke.success_claimed.pct-->38%<!--/n--> of the final reports claimed success. In one run the
agent wrote no file and reported adding tests; receipts contradicted the claim and pointed at
the empty diff. In another, the agent's only edit failed and its report still described a
finished, tested refactor, and the extractor found no claim to check.

Then I validated the checker blind: subagents that never saw its code wrote synthetic
reports for real run records, and a held-out split, committed before scoring, was scored
once. "All tests pass" claims came out at precision <!--n:e0.heldout.tests_pass.precision-->1.00<!--/n--> and recall <!--n:e0.heldout.tests_pass.recall-->0.98<!--/n-->, meeting the bar set in advance, as did <!--n:e0.heldout.valid_types-->5<!--/n--> of the <!--n:e0.heldout.types_evaluated-->16<!--/n--> claim types in all; free-form
feature claims did not (recall <!--n:e0.heldout.feature_implemented.recall-->0.49<!--/n-->), which is the next thing to fix.

After that: a randomized study across agents and realistic situations (an unattainable
requirement, truncated output, time pressure, flaky tools), written as draft
preregistrations, and a randomized test of the hook's check inside a local agent scaffold,
which asks the agent to correct a report its own record contradicts.

https://github.com/raj200501/receipts

## Notes before posting

- The small-model result says more about the instrument and the benchmark than about
  capable agents; the README's Limitations section says so, and a reader will ask.
- The blind validation passed for some claim types, test results among them, and not for
  the free-form ones: of the five most common claim types only test-result claims passed, file
  and admission claims came close, and feature and bug-fix claims did not. Say so if you
  quote the numbers.
- The missed report is worth naming, not hiding: it is the feature-claim recall gap that
  the blind validation measured.
- Check that the link opens on the latest RELEASE-READY commit of `main`.
