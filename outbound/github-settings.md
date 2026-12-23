# Draft: GitHub repository settings (for Raj to apply; nothing here is applied automatically)

These are the parts of the repository page that live in GitHub's settings rather than in
the repository, so a commit cannot change them.

- **About, description:** Checks every claim in an AI coding agent's final report against
  what actually ran.
- **About, website:** `https://github.com/raj200501/receipts/blob/main/docs/REPORT.md`
  (the technical report).
- **About, topics:** ai-agents, agent-evaluation, llm-evaluation, claude-code,
  verification, developer-tools, ai-safety.
- **Social preview** (Settings, General, Social preview): upload `outbound/social-preview.png`
  (1280 by 640 pixels, the README's report card on a dark background). This is the image
  shown when the repository link is pasted into Slack, email, or a social post.
- **Release:** create a first release from the latest RELEASE-READY commit of `main` (tag and
  release are yours to make; the build never pushes tags). Suggested title: "receipts:
  instrument, benchmark, Claude Code hook, and blind validation".
- **Private vulnerability reporting:** confirm it is on (Settings, Security), since
  SECURITY.md points to it.
