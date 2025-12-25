# Project Workflow Checklist — kintra-agent

## A) Kickoff
- [ ] Fill in README quick start commands
- [ ] Complete PRODUCT.md (goals, non-goals, acceptance, constraints)
- [ ] Complete TECH_SPEC.md (architecture, interfaces, testing, security)
- [ ] Confirm AGENTS.md commands + DoD

## B) Task planning (Task Master)
- [ ] task-master parse-prd --input=PRODUCT.md --num-tasks=12
- [ ] task-master generate
- [ ] task-master analyze-complexity
- [ ] task-master expand --all
- [ ] task-master list / next / show

## C) Execution loop (repeat per task)
- [ ] Create branch: task/<id>-short-name
- [ ] Implement only that task
- [ ] Write/extend tests
- [ ] Run checks locally
- [ ] Update docs if behavior changed
- [ ] PR summary includes: what/why/risk/how-to-test
- [ ] Merge, close task, delete branch

## D) Ship
- [ ] All tasks closed
- [ ] CI green on main
- [ ] Release notes (if applicable)
- [ ] Reflection captured in Obsidian (what to template next)

