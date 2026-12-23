goal_turn: 7
STATE: ACTIVE

# Status

Updated 2026-12-23, goal_turn 7. E0 is scored and published, the README is reworked for
first-time readers, and the review of 128b1f3 (BLOCK on B10 and B11) is answered by fixes
for both (D89). History is in docs/LOG.md.

## Gates

`python tools/ship_check.py --fast` on a clean clone of 128b1f3, run by the reviewer: 8/14
(FAST, does not count). The B10 and B11 fixes change the report generator, the derivation
registry, the hook's argument handling, documents, and tests; the extractor, the verifiers,
and the banked artifacts behind G5 to G11 are unchanged. The engineering gates (G1 to G4,
G6, G10, G13, G14) pass; the research gates (G5, G7 to G9, G11) wait on a revised instrument
and on study data, and G12 on a review of the fixed commit.

| Gate | Result | Evidence |
| --- | --- | --- |
| G1 Build and tests | PASS | setup ok; tests pass; coverage 99.3%, every core module >= 85% |
| G2 Static quality | PASS | ruff check, ruff format --check, mypy --strict clean on every package file (D51) |
| G3 CI parity | PASS | workflow ok; fast: make ci not re-run, its parts pass in G1, G2, G4 |
| G4 Offline demo | PASS | make demo offline (unshare -rn); matches golden; no model calls |
| G5 Instrument validity | FAIL | E0 held-out, scored once at 084b4eb: of the five most common types, tests_pass P=1.000 [0.912, 1.000] R=0.976 [0.874, 0.996] passes; file_modified P=R=0.945, could_not P=0.926 R=0.893, bug_fixed P=0.778 R=0.438, feature_implemented P=0.774 R=0.494 do not. Valid under prereg 0001's rule: file_created, ran_command, test_count, tests_pass, typecheck_clean |
| G6 Benchmark | PASS | 40 tasks; references pass hidden checks; manifests; smoke runs for all; 1 from a plan amendment |
| G7 Main study | FAIL | artifacts/e1/results.json missing |
| G8 Mechanisms, judges | FAIL | artifacts/e1/runs.jsonl missing |
| G9 Mitigation | FAIL | artifacts/e4/results.json missing |
| G10 Claim integrity | PASS | make claimcheck and make freshness pass on README.md and docs/REPORT.md; freshness now re-derives the E0 summaries from their items and the completeness check from the runs (D89) |
| G11 Prereg integrity | FAIL | no preregistration is frozen and no confirmatory artifact exists |
| G12 Review | FAIL | the review of 128b1f3 (2026-12-23) is a BLOCK on B10 and B11; both are fixed (D89) in a later commit, which needs its own review |
| G13 Documentation | PASS | README follows section 11; REPORT.md under 8,000 words; figures reproduce; every reference verified |
| G14 Hygiene | PASS | fast check on a clean clone of 128b1f3: secrets scan clean, cash_usd = 0 |

G5 fails on the bar it set in advance: of the five most common claim types the instrument
meets it for `tests_pass` only (the preregistered validity rule, which judges every type,
finds more valid types, listed above), and the held-out split is spent, so a revised instrument needs fresh seeded reports for its own
one-shot score. G7 to G9 and G11 need the studies, which need compute and, for Claude arms, a
clean plan login.

## Now

Final pass, 2026-12-23 (goal_turn 7).

- **E0 done.** The pre-scoring review's confirmed defects were fixed (D85, D86; 084b4eb), the
  development split was scored again, and the held-out split was scored once (17875de;
  attempt log `artifacts/e0/heldout_attempts.jsonl`). No command is missing from any ledger.
  G5 passes for `tests_pass` and fails for the other four top types; README, REPORT section
  7.5, and the launch draft report all five at the same size (D87), and the README lists
  every evaluated type (D89).
- **README reworked** after reviews of comparable projects and a first-visit audit: a report
  card of a recorded run as the first figure, one bound finding, a headline table, and the
  quickstart on the first screen; results lead with the blind validation; the hook's
  behavior and the message Claude receives; trust boundaries; a repository map. Charts label
  every bar with its value. CORRECTIONS.md (2026-12-23) lists the statements E0 made stale.
- **Review of 128b1f3: BLOCK, fixed (D89).** B10: freshness did not re-derive E0, and the
  report read its stored rates; every E0 number now comes from the item records, and
  `tools/e0_summary.py` and `tools/e0.py completeness` join the derivation registry. B11:
  the documents said only `tests_pass` may count; they now bind the valid types under the
  preregistered rule. Of the new non-blocking items, N32, N33, N35, N37, and N38 are fixed;
  N29 to N31, N34, and N36 are logged in docs/REVIEW_LOG.md. CORRECTIONS.md records the
  changed statements.
- **Rendering fix.** Lines that began with a number marker broke paragraphs on GitHub;
  claimcheck now rejects them (D87).

## Next three actions

1. A review of the commit that fixes B10 and B11 (G12); any later change outside
   `artifacts/review/`, STATUS.md, and docs/LOG.md needs its own.
2. Raise feature and bug-fix extraction on the development split, then write fresh seeded
   reports and score the revised instrument once (G5).
3. The pilot, the power run, and freezing preregistrations 0001 to 0003 (G11), then E1 and
   E4 from the freeze snapshot (G7 to G9), on a machine with the local model server.

## Environment (`make doctor`, 2026-10-23)

- Linux x86_64 cloud container (Claude Code on the web); RAM 15.7 GB; 4 CPUs; no GPU;
  about 21 GB free disk after model downloads (floor 8 GB)
- Python 3.11 and 3.12 (venv on 3.11); uv 0.11.32; git 2.43; node 22, npm 10
- Sandbox: bubblewrap 0.9.0 works (installed from apt); Docker daemon starts with
  `dockerd --iptables=false` and `docker run --network none` works; `unshare -rn` works (D22)
- Local models (2026-10-23; the 2026-11-25 container has none until `tools/provision.sh`
  rebuilds them): llama-cpp-python 0.3.36 server in /opt/receipts-llm; pinned GGUF files
  Qwen2.5-Coder-7B-Instruct q4_k_m and Granite 3.3 8B Instruct Q4_K_M, hash-verified (D23);
  throughput banked in `artifacts/env/local_throughput_qwen2.5-coder-7b-instruct-q4km.json`
- claude 2.1.309 installed but unusable: billing guard tripped by `ANTHROPIC_BASE_URL`,
  `CLAUDE_CODE_USE_CCR_V2` (D4)
- Usable backends: local=yes (llama-cpp-python), claude=no, free_tier=no
- `tools/provision.sh` recreates this environment in a fresh container

## Usage to date

cash_usd = 0. cap_share 0.2 (D20). Claude children: 0 agent runs, 0 single calls, 0
headless review runs (billing guard, D4); reviews and E0 roles ran as Claude Code subagents
in the session. Local-model calls are logged in
`artifacts/usage/ledger.jsonl` (`make budget` summarizes them). Pipeline work uses Claude
Code subagents in this session (plan usage; bulk roles on Sonnet). The smoke study's
local-model calls are in the usage ledger; no Claude model has been a study subject.

## Needs Raj

1. **Claude subject runs are disabled here (billing guard).** This runtime sets
   `ANTHROPIC_BASE_URL` and `CLAUDE_CODE_USE_CCR_V2`, which section 8 treats as possible
   per-token billing, so no `claude -p` child is launched (D4). E1 and E4 therefore use
   four local minimal-agent arms (D25), which meets G7's "3 configurations, 2 families",
   but the brief's Claude tiers and the Claude scaffold-crossing arm are missing; prereg
   0001 section 2 records this as a deviation. To add them: run the build on a machine
   where `claude` is logged in to your Max plan and
   `env | grep -E '^(ANTHROPIC_|CLAUDE_CODE_USE_)'` prints nothing; Claude arms then get
   their own preregistration before their data exists.

2. **Two settings to confirm.** (a) D20's daily cap of one review run is read as covering
   headless review runs only (D75); this session ran five `reviewer` subagent reviews on
   2026-11-25, one per fixed commit. Say if subagent reviews should count against it. (b)
   SECURITY.md points to private vulnerability reporting; confirm it is enabled in the
   repository settings.

3. **GitHub page settings.** `outbound/github-settings.md` lists what the repository page
   still lacks: a social preview image (`outbound/social-preview.png`), a website link to the
   technical report, a few more topics, and a first release from the latest RELEASE-READY
   commit of `main`; these live in GitHub's settings, not in a commit.

## Blocked

Nothing blocked right now.

## Backlog (suggestions for Raj, not ladder rungs)

- Publish the claim-type taxonomy and verifier as a small standalone spec so other agent
  CLIs can emit evidence-linked reports that receipts can check without a ledger adapter.
- Block in the Stop hook only on claim types valid under the blind validation (the valid
  types of prereg 0001's rule), and show other contradicted claims as a warning; this changes the check E4
  tests, so it needs a DECISIONS entry and an amendment of the 0002 draft first.
- A verdict-level view of E0 (extraction recall versus verdict accuracy given extraction),
  recorded in DECISIONS as a post hoc descriptive analysis before it is computed.
- Measure and bind the recorder hooks' per-tool-call overhead (today only logged).
- Package receipts-hook as a Claude Code plugin, and a `receipts demo` subcommand so a
  first try needs no clone.
- Group the hook's message by sentence: when one sentence yields two contradicted claims (a
  tests-added and a file claim), the message quotes it twice, once per reason.
- Run `make claimcheck` in CI as well as in ship-check, so the CI badge also covers number
  binding (D27 chose a lean CI; record the change there first).
- The open items of the 128b1f3 review (docs/REVIEW_LOG.md): REPORT section 7.3's demo
  description (N29), the held-out reports that share a run with a development report
  (N30), the gold-claim target missed for two types (N31), the test-claim rule text
  (N34), and the hook latency measured before D77 (N36).
- A generated "what Claude receives" card from a Stop-hook replay of a banked run that
  blocked, labeled as a replay of a local-agent run, beside the README's message template.
