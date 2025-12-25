# 🧭 Engineering Workflow — Getting Started

This repository uses a **spec-driven, AI-assisted development workflow** designed to:

- Reduce ambiguity before writing code
- Keep design and intent explicit and reviewable
- Use AI to *augment planning and breakdown*, not replace engineering judgment
- Maintain a clear, auditable trail from idea → spec → task → code → delivery

The goal is: **fewer wrong builds, smaller diffs, better decisions, and predictable delivery.**

---

## 1️⃣ Core concepts

### Spec-driven development
Before writing code, we write:
- **PRODUCT.md** — what problem we are solving and why
- **TECH_SPEC.md** — how we intend to solve it
- **DECISIONS/** — architectural and design decisions (ADRs)

Only after these are reasonably clear do we generate tasks and start coding.

---

### Task Master = planning engine
Task Master reads PRODUCT.md and turns it into:
- structured, dependency-aware tasks
- with priorities and statuses

It is the **source of truth for work planning**.

---

### GitHub = execution + collaboration UI
GitHub is used for:
- Issues (one per task)
- Project board (visual state of work)
- Pull requests + reviews

It is a **view and collaboration layer**, not the planning source.

---

### `rs` = workflow CLI
`rs` is the front-door for this workflow:

- `rs new` → create a new project with the standard scaffold
- `rs sync` → sync Task Master → GitHub (Issues + Project)

You should almost never call internal scripts directly.

---

## 2️⃣ Prerequisites

Install:

```bash
brew install gh jq python3
pip install task-master
```

Authenticate GitHub CLI with project scopes:

```bash
gh auth login
gh auth refresh -s repo,read:org,read:project,project
```

---

## 3️⃣ Creating a new project

```bash
rs new my-project --private --desc "Short description" --python
cd my-project
```

This:

creates the repo

adds standard docs and rules

initialises Task Master

creates a GitHub Project and stores its ID

---

## 4️⃣ Kickoff workflow

### Step 1 — Write the spec

Edit:

- **PRODUCT.md** — define problem, goals, non-goals, success criteria
- **TECH_SPEC.md** — define architecture, interfaces, risks
- **AGENTS.md** — check commands and DoD make sense

### Step 2 — Generate tasks

```bash
task-master parse-prd --input=PRODUCT.md --num-tasks=12
task-master generate
task-master analyze-complexity
task-master expand --all
task-master list
```

### Step 3 — Sync to GitHub

```bash
rs sync --dry-run
rs sync
```

This:

creates or updates GitHub Issues

adds them to the Project board

maps Task Master status → Project Status

---

## 5️⃣ Daily execution loop

Repeat per task:

```bash
task-master next
```

or pick from GitHub Project.

Then:

```bash
git checkout -b task/3-short-name
# implement
git commit
git push
# open PR, review, merge
```

After merge:

```bash
task-master set-status --id=3 --status=done
rs sync --close-done
```

---

## 6️⃣ Command reference

### Planning

| Command | Purpose |
|---------|---------|
| `task-master parse-prd` | Generate tasks from PRODUCT.md |
| `task-master expand` | Break tasks into subtasks |
| `task-master list` | View tasks |
| `task-master next` | Suggest next task |

### Sync

| Command | Purpose |
|---------|---------|
| `rs sync` | Sync tasks → GitHub |
| `rs sync --dry-run` | Preview changes |
| `rs sync --close-done` | Close issues for done tasks |

### Repo lifecycle

| Command | Purpose |
|---------|---------|
| `rs new` | Create a new governed repo |
| `rs sync --bootstrap-project` | Recreate GitHub project linkage |

## 7️⃣ Design principles

- Specs before code
- Small diffs > big refactors
- One task per branch
- Explicit decisions > implicit assumptions
- Human judgment > AI output
- Tools serve engineers, not the other way around

---

## 8️⃣ Mental model

Think of the system as:

```
Idea
  ↓
PRODUCT.md
  ↓
TECH_SPEC.md
  ↓
Task Master (tasks.json)
  ↓
GitHub Issues + Project
  ↓
Code + PRs + Reviews
```

Each layer refines the previous one.

---

## 9️⃣ When to update what

| Change | Update |
|--------|--------|
| New requirement | PRODUCT.md |
| Design change | TECH_SPEC.md or ADR |
| Scope change | PRODUCT.md + regenerate tasks |
| Task sequencing change | Task Master |
| Execution status | Task Master + rs sync |

---

## 🔟 Final note
This workflow is intentionally opinionated.

If it ever feels like bureaucracy instead of leverage, simplify it.

The goal is clarity and momentum, not process for its own sake.