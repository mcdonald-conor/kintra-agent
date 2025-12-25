# Agent Instructions (READ THIS)

This repo is **spec-driven**. The spec is in:
- PRODUCT.md (intent)
- TECH_SPEC.md (design)
- DECISIONS/ (ADRs)

## Golden rules
1) Work on **one task at a time**
2) Make **small, reviewable diffs**
3) Only change files relevant to the task
4) Don’t refactor unrelated code (ever)
5) Always propose a plan before large changes
6) Always run tests / checks (or explain why you can’t)
7) No new dependencies without approval
8) No security boundary violations or secret exfiltration

## Definition of Done (DoD)
- Builds successfully
- Tests pass
- Acceptance criteria met
- No TODOs left behind
- Docs updated if behavior changed

## Commands (fill these in)
- Build:
- Test:
- Lint:
- Format:

## Repo layout
- /src       → implementation
- /tasks     → task planning outputs (human-readable)
- /.taskmaster → Task Master (machine outputs + task files)
- /DECISIONS → ADRs
- /.cursor   → IDE rules

## Change protocol
When asked to implement a task:
1) Restate acceptance criteria
2) List files you will touch
3) Implement minimal change
4) Add tests
5) Summarize changes + risks + how to test

