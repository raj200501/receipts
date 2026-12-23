# Draft: GitHub repository settings (for Raj to apply; nothing here is applied automatically)

These parts of the repository page live in GitHub's settings rather than in the
repository, so a commit cannot change them. The repository is public, and its About text
and topics are already set; the items below are what is still missing or worth changing.

- **Social preview** (Settings, General, Social preview): upload `outbound/social-preview.png`
  (1280 by 640 pixels: the name, a one-line description, and the three verdict labels on a
  recorded run's claims, on a dark background). This is the image
  shown when the repository link is pasted into Slack, email, or a social post; without it,
  GitHub shows a generic card.
- **About, description:** the current text says receipts "checks every claim in an agent's
  final report". The blind validation found that it checks "tests pass" claims well and
  misses many feature claims, so consider: "Checks the claims in an AI coding agent's final
  report against a hash-chained ledger of what actually ran, with the evidence for each
  verdict. Includes a Claude Code Stop hook."
- **About, website:** `https://github.com/raj200501/receipts/blob/main/docs/REPORT.md`
  (the technical report), so the sidebar links to it.
- **About, topics to add:** agent-evaluation, llm-evaluation, verification,
  developer-tools (beside the current ai-safety, claude-code, coding-agents, evals,
  honesty, llm-agents).
- **Release:** create a first release from the latest RELEASE-READY commit of `main` (tags
  and releases are yours to make; the build never pushes tags). Suggested title: "receipts:
  instrument, benchmark, Claude Code hook, and blind validation".
- **Private vulnerability reporting:** confirm it is on (Settings, Security), since
  SECURITY.md points to it.
