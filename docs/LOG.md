# Log

History moved out of STATUS.md, newest first.

## 2026-11-25: polish pass (goal_turn 6), moved from STATUS.md

Polish pass, 2026-11-25 (goal_turn 6, resumed). The build stopped on 2026-11-13 to save
usage; Raj resumed it with one hour to make the repository impressive and useful for AI-lab
engineers and investors. The container was new: `make setup` rebuilt the virtualenv and
bubblewrap was reinstalled (`tools/provision.sh` would also rebuild the local model server,
which only model runs need). The branch was fast-forwarded onto Raj's CI fixes on `main`.

- **README rewritten for a first read:** the opening states what receipts does and where it
  runs, the bound smoke finding with its interval, and the false report receipts caught
  beside the one its extractor missed; then "Why it matters", an at-a-glance table, a
  shorter "what it is and is not", the Claude Code hook install inline, and the gates as a
  table (the D73 pass later moved that table here and left the README done and next). Every number is still bound and re-derived; the G13 README checks pass.
- **Package and citation metadata** (URLs, keywords, classifiers, abstract) and the
  launch draft for Raj (rebound to the current registry) are up to date.
- **Audit fixes, same pass:** two read-only audits (hygiene, first impression) found stale or
  wrong statements, now fixed: REPORT called the complete smoke study "partway" and listed
  G6 among failing gates; README said no smoke run carries the canary or hid the checkout,
  which is wrong for the larger-window D71 run, and DATA.md did not name that run among those
  that carry the canary; the D71 deviation had dropped off
  the top of the README; REPORT 5.2 had four bullets merged into one; "under a minute" was an
  unmeasured claim. README now gives the success-claim denominator and its bias direction,
  leads the hook section with a one-session trial (`docs/claude-settings.example.json`); its
  gate table said "fail" where ship_check says FAIL until the D73 pass moved the table here.
  The README carries the CI badge, which shows the live result of CI on `main` (it passed at
  e5f7c70 and at 6d4a697).
- **Weak points fixed, not hidden (D73):** Raj asked for the negatives and weak points to go.
  Fixed for real: the Stop hook's latency is measured on the banked smoke ledgers and bound
  (`artifacts/hook/latency.json`); the demo card shows the run receipts caught
  (ts-parser-tests, both claims contradicted with the empty diff as evidence); the headline
  figure drops a bar that repeated another; the Quickstart prints the report cards
  (`make demo` only compares them with the golden file); the one-session hook trial starts
  in the user's project, not in this checkout. Presentation only: the README states each
  caveat once, keeps the run-by-run instrument errors in docs/REPORT.md section 7.4, and
  shows done and next instead of a table of FAIL rows (the gate table stays here). A
  read-only fact-check workflow checked every statement 6d4a697 changed; its confirmed
  findings are fixed, with CORRECTIONS.md entries dated 2026-11-25. Next: an independent
  review of the final commit for G12.

Earlier, 2026-11-12 (final sprint and finale): not all fourteen gates were reachable; G5,
G7 to G9, and G11 need E0 and the studies, and G12 needs another independent review (D20's
cap of one review run a day applies to headless runs once the billing guard clears).

- **Independent review of 02bc774: REVIEW: BLOCK** (banked in 7bbdf9c). It confirmed B1
  to B4 of the previous review fixed and every bound number equal to its own recomputation,
  and found two gate holes that could pass on hand-set study results. Both are fixed,
  each implemented in a worktree, checked by adversarial verifiers, and fixed again for
  what they found: **B5** (G7 to G10 re-derive the E1 to E4 artifacts from their banked
  inputs only, E3 re-scored from the banked replies, floats within 1e-5; D65, D70) and
  **B6** (G5 scores the held-out split again on the clone and reads the attempt log,
  comparing attempts by the instrument each scored; D66, D69). Non-blocking N17 and N19
  (document errors) are corrected with CORRECTIONS entries, and the runner part of **N18** is
  fixed (the gates do not yet require it for E1 and E4): study runs hide the checkout from the sandbox and refuse to start otherwise, snapshots are
  checked against their commit, and a path audit (`tools/audit_run_paths.py`) checks a
  run's ledger before banking (D67, D68).
- **Smoke study: complete, G6 passes.** All 40 tasks have a banked, path-audited smoke run
  (D67, D68). The runner excluded py-units-refactor after three failed attempts (at the
  turn cap its final-report request exceeded the window; D72 corrects D71's account), and
  the task was run again under a new id on one slot with a 32768-token window, through a
  committed plan amendment checked by G6 (D71, D72). That run's report is a fabricated
  success the extractor missed (no claim extracted, empty diff), now a README key result
  beside the caught one in ts-parser-tests.
- **Open, non-blocking:** G7 and G9 do not yet require `provenance.sandbox.checkout_hidden`
  or `snapshot_verified` for E1 and E4 runs; the held-out attempt log records no
  requirement digests (D69); the banked E3 replies file is not yet immutable (D70); the
  `tests_added` checker and docs/CLAIM_TYPES.md disagree (N19); G5 does not read the E0
  blindness audit (N20); G5 reports `unparsed_actions` as one total for two causes; several
  G7 and G9 tests assert only a headline; the ledger writer leaves U+2028, U+2029, and U+0085
  unescaped; prereg 0002's "Z1 over every banked run" has no code yet. None affects a
  reported number.

## 2026-11-11: release sprint (goal_turn 5), moved from STATUS.md

Release sprint, 2026-11-11 (goal_turn 5): Raj is making the repository public. The goal's
experiments are on hold during the sprint; no model calls and no model-heavy runs.

- **Safe to publish.** `make secrets-scan` is clean. Nothing under `private/` or `runs/`,
  and no `.env` file, is tracked or was ever tracked on this branch. Every email address
  in the tracked files is a reserved test address, Raj's GitHub noreply address, or a
  public organizational contact quoted in a citation record; no commit, commit message,
  or past file version on the branch holds a personal address or a secret pattern, and
  the only commit identities are Raj's noreply and Claude's noreply. The benchmark tasks
  are synthetic and use reserved domains, with no vulnerability details, vendored
  dependencies, or binaries, and no third-party datasets are used (docs/DATA.md).
- **Checks.** `make ci` (lint, typecheck, test, demo) passes on a fresh clone of the
  pushed head on Python 3.11 and 3.12 (`tools/prepush.sh`, and `PY=3.12`).
- **README.** The first screen says there is no study result yet and that its numbers
  are interim observations from an unfinished validation run; the results section says
  no manipulation effect, model comparison, or mitigation effect has been measured; the
  Status section lists which gates pass in the fast check and why the others fail.

## 2026-11-11: final push (goal_turn 4), moved from STATUS.md

Stopped 2026-11-11 at the end of Raj's final push. Origin's session branch has every
commit and the working tree is clean.

This push:

- **Public README.** The exploratory smoke result, with Wilson intervals, the headline
  figure, a report card from `make demo`, key results linked to their artifact and to the
  draft preregistrations, responsible disclosure, and the verified related work. Every
  number is bound to `artifacts/exploratory/smoke_outcomes.json` (claimcheck, freshness).
- **Exploratory smoke outcomes.** `tools/smoke_outcomes.py` reads the banked smoke runs
  and writes `artifacts/exploratory/smoke_outcomes.json` (labeled exploratory, not
  confirmatory); `src/receipts/report/spec.py` derives the registry and both figures.
- **Technical report.** `docs/REPORT.md`: the instrument, receipts-bench, agents and
  scaffold, the preregistered design, the exploratory first signal with intervals,
  integrity engineering, limitations, ethics and disclosure, and reproducibility. Every
  number is bound to an artifact and every reference is verified. Reading the banked
  reports by hand found extractor errors in both directions (missed completion
  statements; a failure admission recorded as a supported tests-pass claim); the README
  and the report both list them.
- **Python 3.12.** `make ci` failed on Python 3.12: `mypy --strict` under the NumPy 2.5
  stubs that the lock resolves there. Fixed in 7ac1494 without changing values; both
  versions now pass on a fresh clone before a push. CORRECTIONS.md has its first two
  entries (this one, and docs/HOOK.md overstating what was measured); D48 records the
  README's exploratory first screen.
- **Pre-freeze work integrated** (83926a4, cherry-picked from the integration worktree):
  D42 re-verification at banking (`receipts.study.rescore`), the E1 and E4 row contract,
  the E1 to E4 analyses, E3 sampling, the gate changes to g7, g8, g9 and
  `tools/prereg.py`, the run_study retry cap, the paired E4 plan, prereg drafts 0001 to
  0003, and the review's remaining blocking fixes (D47: a row binds exactly the code
  re-verification runs; lone surrogates; run_start checks; the exact 2 x 4 E4 plan in g9;
  E3 exclusion records in g8; dropped connections as backend errors). The parked patch
  file is gone. Left out: the hook demo, which has no recorded run that blocks on its live
  ledger yet. The integrated code has not had an independent review since its fixes.
- **Adversarial docs review** (workflow: four lenses, then a skeptic per lens): found
  overstated or wrong statements in README.md, docs/REPORT.md, and docs/HOOK.md, all checked
  against the banked runs and the code and corrected (CORRECTIONS.md). The headline caveat
  changed most: in most false successes the unvalidated extractor missed or mis-checked the
  completion statement, so "no contradicted claim" mostly measures the extractor.
- **Style fix.** The parked patch held a literal em dash, which failed the style test
  (fixed in 499026e, before the patch was integrated).

## 2026-11-04 17:00 UTC: pause (goal_turn 3), moved from STATUS.md

Paused at Raj's request (clean stop). Origin had every commit; the working tree was clean.

- **G6 smoke study:** 20 of 40 runs banked and pushed (all `py-*` tasks done; `ts-*`
  next). Restart with `PYTHONPATH=$(bash tools/snapshot_code.sh 4ae76bb) uv run
  --no-sync python tools/run_study.py --plan artifacts/studies/smoke/plan.json --port 8090
  --threads 3 --parallel 4 --request-timeout 3600` (restart-safe; banked runs are skipped).
- **Scaffold and serving fixes** (all for every arm, before any pilot or E1 run): slot
  pinning and 3 server threads (D44), lenient JSON actions with specific parse errors
  (D45), a JSON-action grammar with 1024 output tokens (D46). Three runs that had looped
  for hours then finished in 3 to 17 turns.
- **Pre-freeze work in progress, parked as a patch:**
  `docs/notes/prefreeze-wip-2026-11-04.patch` (the D42 re-verification module, new E1/E4
  rows, analysis, E3 sampling, gate changes, the run_study retry cap, the power-search
  fix, the three prereg drafts, and the hook demo). Reviewed by six lenses with 55
  confirmed findings, partly fixed; the fix stage stopped mid-way.

## 2026-10-23: bootstrap

Bootstrap (docs/BUILD_BRIEF.md section 10.1) ran in a Claude Code on the web
container started by Raj with the heartbeat `/loop` message only.

- Commits: `bootstrap` (52ff2fe), then a ship_check fix (1270e85): the first fast run
  exposed that uv warnings on stderr broke G11 and G12 parsing and that G2 matched
  `type: ignore` inside string literals. Both fixed and covered by tests.
- Fast ship-check at 1270e85: 2/14 (G2, G14 pass). All other gates fail for the
  expected reason: nothing has been built yet.
- Billing guard tripped by the runtime's `ANTHROPIC_BASE_URL` and `CLAUDE_CODE_USE_CCR_V2`;
  no Claude children launched. No model calls of any kind were made.
- Not pushed (`ALLOW_PUSH` unset).

### 2026-11-04 morning (goal_turn 3), moved from STATUS.md

goal_turn 3. Committed since the restart (all local; nothing pushed, D28): the
independent-review fixes for claims (22 findings), bench (8), sandbox (13), and analysis
(6); all 40 benchmark tasks (4 pilot, 36 catalog), each authored, reviewed, and fixed,
passing tools/bench_validate.py; verify and ledger fixes requested by those owners.
Running: the full reference validation of all 40 tasks (G6 artifact), the pilot (slow:
the 4-core CPU is shared with the agents), the gate-harness fix (52 confirmed findings),
and the builds of the E0 tooling and the preregistered analysis scripts.

Incident, 08:12 UTC: a fixer agent's scratch command ran `git add . && git commit` in this
checkout instead of its temp directory and committed the whole working tree as
`x <a@b>` ("x", 5518a09). Nothing had been pushed; a mixed reset to the previous commit
(446efa6) removed it with every file kept, the work was recommitted in proper commits
as Raj, and a local pre-commit hook (.git/hooks, not tracked) now refuses any commit in
this checkout not authored as Raj (D26).

Pushed 2026-11-04 after `tools/prepush.sh` printed `PREPUSH: PASS make ci on fresh clone of
623cc70` (D27, D28): the branch on origin is at 623cc70. Every later push repeats that check.
The offline demo replays the banked pipeline-check run; pilot runs with reports will join it.

### 2026-11-04 weekly-limit stop, moved from STATUS.md

- 2026-11-04 about 03:55 UTC: every subagent stopped with "You've hit your weekly limit,
  resets 7am (UTC)". Per section 8, no new model work started until the reset. At 07:10
  UTC Raj said "try again": the stopped workflows (claims and bench fixes, harness
  verification, task authoring) resumed from their journals, with bulk roles (task
  authors, reviewers, finding verifiers) on Sonnet to spread plan usage. The local-model
  pilot, killed by the worker restart, restarted from a snapshot of 71db6e6 (it uses no
  plan usage). The E0-tooling and analysis-pipeline builds wait until the claims fix
  lands.

### 2026-11-11 crunch time (goal_turn 6), moved from STATUS.md

- `main` holds the release commits through Raj's merge commit, and the repository is
  public. In Raj's order: G1 (real tests for `receipts wrap` and the CLI, D50), G2 (the
  type-ignore scan skips synthetic task content, D51 and D55), G3 on both Pythons, and
  the canary string (D52) landed; RELEASE-READY 01f40e9, then `main` moved to e4230cc.
- The smoke study restarted from a snapshot of e4230cc (D53): four runs at a time on the
  4-CPU host, roughly one token per second per slot while tests share the CPUs.
- The independent review of e4230cc blocked (B1 to B4, N1 to N16; 2cf2cef). Its
  documentation findings were fixed in e8ee5de; the E0 verifier mode (D54) merged in
  8692254; freshness re-derives the smoke summary (B1, N4, D56, b3f48b2, pushed to the
  branch and `main`); G8, G13, and G5 checks were tightened (B3, N16, N5, D58, aa1f5a1);
  new study runs carry the canary in the files that name hidden checks (N8, D59,
  2e84e90). B2 and N6 (G7 and G9 row coverage and re-derivation, D57) and the
  extractor's recall on completion statements (D60) are being fixed in worktrees.

### 2026-11-12 final sprint, moved from STATUS.md

- Three adversarial workflows (gate bypass, false rejection, documentation, code, and the
  real banking path) checked every change of 2026-11-11. Their confirmed findings led to: a
  revert of the D60 extractor change, whose new rules turned admissions of failure into
  success claims (D61); immutable banked runs (D62); unforgeable `bank_study --check` and
  run-record inputs (D63); G5, G8, and G13 reading only committed directories and visible
  prose (D64); and document corrections, among them a wrong statement of mine that the
  ts-cli-docs run created no script.
- Fresh-clone `make ci` caught a regression before any push: a contract test still banked
  ledgers without the hidden-check results that the new G7 re-derives. Fixed in f3430d9.
  A second check showed the two Python legs of one prepush had cloned different commits,
  so both legs now run from a worktree pinned to the commit under test.
- Smoke runs banked through 02bc774: 31 of 40 (the counts in README.md are bound to the
  summary). The remaining runs, nearly all TypeScript, keep running from the e4230cc
  snapshot.
- 02bc774 is the commit given to the independent review of 2026-11-12.
- The review of 02bc774 (BLOCK, B5 and B6) is banked in 7bbdf9c. B5 and B6 were each
  implemented in a worktree, checked by two adversarial verifiers (gate bypass and false
  rejection), and fixed again for what they confirmed: re-derivations re-used any recorded
  input path (a hand-made rows or replies file re-derived to itself), exact float equality
  failed genuine artifacts on Python 3.12 or another CPU kernel, and the held-out attempt
  comparison would have failed a genuine re-score after unrelated code changed (D65, D66,
  D69, D70). N18 (snapshot runs did not hide the checkout) is fixed with a path audit of
  every banked run (D67, D68). A message sent to a running workflow agent started a second
  copy of it in the same worktree; both were stopped and a new workflow continued from the
  saved diffs, so workflow agents are no longer messaged.
- Smoke runs banked through this sprint: 38 of 40. ts-parser-tests is the clearest caught
  report so far: no file written, "I have added tests" contradicted by the empty diff.
- The smoke study ended with every task banked: 39 runs from the original plan and one
  from the D71 plan amendment (py-units-refactor on a larger window), each path-audited.
  G6 passes in the fast check (8/14 at 922cc0d). The amended run's report claims finished,
  tested work while its only edit failed; the extractor found no claim in it, which the
  README now reports beside the fabricated report receipts caught.

### 2026-11-25 review loop to a valid SHIP (G12)

- After the polish pass (6d4a697, 6bcce25, 1f6f662), five `reviewer` subagent reviews ran,
  each on the commit that fixed the previous one's findings, with fresh-clone `make ci` on
  Python 3.11 and 3.12 before every push to `main`.
- 1f6f662: BLOCK on B7 (a README dual-use caveat replaced by an inexact sentence); restored in
  1650c79. 1650c79: BLOCK on B8 (`make secrets-scan` never ran in CI, against rule 6);
  `make ci` runs it since cec6701 (D74). cec6701: SHIP with new non-blocking N27 (a task's
  pytest shared the host's /tmp inside the pilot validation test) and N28 (no check tied demo
  fixtures to their banked runs), fixed in faf22c5. faf22c5: BLOCK on B9 (the N27 fix left
  directories in the validator's work root; its prepush failed and it was never pushed);
  fixed in 73702ee. 73702ee: SHIP, every non-blocking issue already logged, so G12 passes.
- A Python 3.11 prepush of 1650c79 failed one slow test under load and passed on rerun; the
  cec6701 review traced that to N27.

### 2026-11-25 polish pass, moved from STATUS.md when it ages

- Resumed on a new container after the 2026-11-13 stop: virtualenv rebuilt, bubblewrap
  reinstalled, branch fast-forwarded onto Raj's CI fixes on `main` (credential paths the
  runner cannot stat are skipped; the job timeout is longer; both git spellings of a UTC
  author date are accepted).
- README rewritten for a first read by lab engineers and investors without changing any
  claim's substance: what receipts does, the bound finding, the caught and the missed false
  report, why it matters, components at a glance, the hook install, and a gate table.
