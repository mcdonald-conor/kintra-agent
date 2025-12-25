#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Canonical Task Master files
TASKS_JSON_DEFAULT = Path(".taskmaster/tasks/tasks.json")
MAP_JSON_DEFAULT = Path(".taskmaster/github-map.json")
PROJECT_JSON_DEFAULT = Path(".taskmaster/project.json")

# Task Master -> GitHub Project Status mapping
STATUS_MAP = {
    "pending": "Todo",
    "in-progress": "In Progress",
    "review": "Review",
    "blocked": "Blocked",
    "done": "Done",
    "cancelled": "Done",
    "deferred": "Backlog",
}

# ----------------------------
# subprocess helpers
# ----------------------------
def run(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)

def gh_json(cmd: List[str]) -> Any:
    out = run(cmd).stdout.strip()
    return json.loads(out) if out else None

def graphql(query: str) -> Any:
    resp = gh_json(["gh", "api", "graphql", "-f", f"query={query}"])
    if not isinstance(resp, dict):
        die(f"Unexpected GraphQL response: {resp}")
    if "errors" in resp:
        die(f"GraphQL error: {json.dumps(resp['errors'], indent=2)}")
    if "data" in resp:
        return resp["data"]
    return resp

def die(msg: str) -> None:
    print(f"❌ {msg}", file=sys.stderr)
    raise SystemExit(2)

# ----------------------------
# GitHub context
# ----------------------------
def gh_repo_slug() -> str:
    j = gh_json(["gh", "repo", "view", "--json", "nameWithOwner"])
    return j["nameWithOwner"]

def gh_viewer_id() -> str:
    data = graphql("query { viewer { id login } }")
    if "viewer" not in data:
        die("GraphQL did not return 'viewer'. Check authentication and scopes.")
    return data["viewer"]["id"]

# ----------------------------
# Projects v2 (create/find + fields)
# ----------------------------
def gh_projects_v2() -> List[Dict[str, Any]]:
    q = "query { viewer { projectsV2(first:50) { nodes { id title } } } }"
    data = graphql(q)
    if "viewer" not in data:
        die("GraphQL did not return 'viewer'. Are you authenticated to a user account with Projects enabled?")
    return data["viewer"]["projectsV2"]["nodes"]

def gh_find_project_by_title(title: str) -> Optional[Dict[str, Any]]:
    for p in gh_projects_v2():
        if p.get("title") == title:
            return p
    return None

def gh_create_project_v2(title: str) -> Dict[str, Any]:
    viewer_id = gh_viewer_id()
    q = f"""mutation {{
      createProjectV2(input: {{ ownerId: "{viewer_id}", title: "{title}" }}) {{
        projectV2 {{ id title }}
      }}
    }}"""
    return graphql(q)["createProjectV2"]["projectV2"]

def gh_ensure_project(title: str) -> Dict[str, Any]:
    p = gh_find_project_by_title(title)
    if p:
        return p
    return gh_create_project_v2(title)

def gh_project_fields(project_id: str) -> List[Dict[str, Any]]:
    q = f"""query {{
      node(id: "{project_id}") {{
        ... on ProjectV2 {{
          fields(first: 50) {{
            nodes {{
              __typename
              ... on ProjectV2Field {{ id name }}
              ... on ProjectV2SingleSelectField {{ id name options {{ id name }} }}
            }}
          }}
        }}
      }}
    }}"""
    return graphql(q)["node"]["fields"]["nodes"]

def gh_get_status_field(project_id: str) -> Optional[Dict[str, Any]]:
    for f in gh_project_fields(project_id):
        if f.get("__typename") == "ProjectV2SingleSelectField" and f.get("name") == "Status":
            return f
    return None

def gh_set_project_item_status(project_id: str, item_id: str, status_field_id: str, option_id: str) -> None:
    q = f"""mutation {{
      updateProjectV2ItemFieldValue(input: {{
        projectId: "{project_id}",
        itemId: "{item_id}",
        fieldId: "{status_field_id}",
        value: {{ singleSelectOptionId: "{option_id}" }}
      }}) {{
        clientMutationId
      }}
    }}"""
    graphql(q)

def gh_add_issue_to_project(project_id: str, issue_node_id: str) -> str:
    q = f"""mutation {{
      addProjectV2ItemById(input: {{ projectId: "{project_id}", contentId: "{issue_node_id}" }}) {{
        item {{ id }}
      }}
    }}"""
    return graphql(q)["addProjectV2ItemById"]["item"]["id"]

# ----------------------------
# Issues v3 API (REST via gh api)
# ----------------------------
def gh_api(method: str, path: str, fields: Optional[Dict[str, Any]] = None) -> Any:
    cmd = ["gh", "api", "-X", method, path]
    if fields:
        for k, v in fields.items():
            if isinstance(v, (dict, list)):
                v = json.dumps(v)
            cmd += ["-f", f"{k}={v}"]
    p = run(cmd)
    s = (p.stdout or "").strip()
    if not s:
        return None
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return s

def gh_issue_node_id(repo: str, issue_number: int) -> str:
    owner, name = repo.split("/")
    q = f"""query {{
      repository(owner: "{owner}", name: "{name}") {{
        issue(number: {issue_number}) {{ id }}
      }}
    }}"""
    return graphql(q)["repository"]["issue"]["id"]

def ensure_label(repo: str, name: str) -> None:
    labels = gh_api("GET", f"repos/{repo}/labels?per_page=100") or []
    existing = {l.get("name") for l in labels if isinstance(l, dict)}
    if name in existing:
        return
    # neutral grey
    gh_api("POST", f"repos/{repo}/labels", {"name": name, "color": "ededed"})

def ensure_labels(repo: str, labels: List[str]) -> None:
    for l in labels:
        ensure_label(repo, l)

# ----------------------------
# Task Master parsing
# ----------------------------
def load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))

def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def parse_tasks(tasks_json: Any) -> List[Dict[str, Any]]:
    """
    Task Master v0.40.0: `.taskmaster/tasks/tasks.json` commonly looks like:
      { "tasks": [ { "id": 1, "title": "...", "status": "...", "priority": "...", "description": "...", "dependencies": [...] }, ... ] }

    If your format changes, we can extend this.
    """
    if isinstance(tasks_json, dict) and isinstance(tasks_json.get("tasks"), list):
        return [t for t in tasks_json["tasks"] if isinstance(t, dict)]
    return []

def tm_title(t: Dict[str, Any]) -> str:
    tid = str(t.get("id", "")).strip()
    title = str(t.get("title", "")).strip()
    return f"TM-{tid}: {title}".strip()

def tm_body(t: Dict[str, Any]) -> str:
    tid = str(t.get("id", "")).strip()
    status = str(t.get("status", "pending")).strip().lower() or "pending"
    priority = str(t.get("priority", "medium")).strip().lower() or "medium"
    desc = str(t.get("description", "")).strip() or "_(No description provided)_"
    deps = t.get("dependencies") or []
    deps_fmt = ", ".join([f"TM-{d}" for d in deps]) if isinstance(deps, list) and deps else "None"

    return "\n".join([
        "## Task Master",
        f"- **Task ID:** TM-{tid}",
        f"- **Status:** `{status}`",
        f"- **Priority:** `{priority}`",
        f"- **Dependencies:** {deps_fmt}",
        "",
        "## Description",
        desc,
        "",
        "## Definition of Done",
        "- [ ] Acceptance criteria met",
        "- [ ] Tests updated/added where appropriate",
        "- [ ] Docs updated if behavior changes",
        "",
        "## Notes",
        "_Synced from Task Master. Edit tasks in Task Master if you want changes to persist._",
    ])

def tm_labels(t: Dict[str, Any]) -> List[str]:
    status = str(t.get("status", "pending")).strip().lower() or "pending"
    priority = str(t.get("priority", "medium")).strip().lower() or "medium"
    if priority not in ("high", "medium", "low"):
        priority = "medium"
    return ["taskmaster", f"priority:{priority}", f"tm-status:{status}"]

# ----------------------------
# Issue create/update
# ----------------------------
def create_issue(repo: str, t: Dict[str, Any]) -> int:
    data = gh_api("POST", f"repos/{repo}/issues", {
        "title": tm_title(t),
        "body": tm_body(t),
        "labels": tm_labels(t),
    })
    if not isinstance(data, dict) or "number" not in data:
        raise RuntimeError(f"Unexpected create issue response: {data}")
    return int(data["number"])

def update_issue(repo: str, issue_number: int, t: Dict[str, Any]) -> None:
    gh_api("PATCH", f"repos/{repo}/issues/{issue_number}", {
        "title": tm_title(t),
        "body": tm_body(t),
        "labels": tm_labels(t),
    })

def set_issue_state(repo: str, issue_number: int, state: str) -> None:
    gh_api("PATCH", f"repos/{repo}/issues/{issue_number}", {"state": state})

# ----------------------------
# project bootstrap file
# ----------------------------
def default_project_title(repo: str) -> str:
    return repo.split("/")[1]

def bootstrap_project(repo: str, project_title: Optional[str]) -> Dict[str, Any]:
    title = project_title or default_project_title(repo)
    proj = gh_ensure_project(title)
    # Persist linkage (so future sync runs don’t need a flag)
    save_json(PROJECT_JSON_DEFAULT, {"projectId": proj["id"], "projectTitle": proj["title"]})
    return proj

# ----------------------------
# main entry
# ----------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Print actions without changing GitHub")
    ap.add_argument("--close-done", action="store_true", help="Close issues when task is done/cancelled; reopen otherwise")
    ap.add_argument("--project-title", default=None, help="Project title (default: repo name)")
    ap.add_argument("--bootstrap-project", action="store_true", help="Create/find Project and write .taskmaster/project.json, then exit")
    args = ap.parse_args()

    # preflight
    try:
        run(["gh", "auth", "status"])
    except Exception:
        die("gh is not authenticated. Run: gh auth login")

    repo = gh_repo_slug()

    # Bootstrap project if requested OR missing project.json
    project_cfg = load_json(PROJECT_JSON_DEFAULT, default=None)
    if args.bootstrap_project or project_cfg is None:
        if args.dry_run:
            # don't persist in dry-run
            title = args.project_title or default_project_title(repo)
            proj = gh_ensure_project(title)
            print(f"[dry-run] project ready: {proj['title']} ({proj['id']})")
            return 0 if args.bootstrap_project else 0
        proj = bootstrap_project(repo, args.project_title)
        print(f"✅ Project ready: {proj['title']} ({proj['id']})")
        if args.bootstrap_project:
            return 0
        project_cfg = {"projectId": proj["id"], "projectTitle": proj["title"]}

    project_id = project_cfg["projectId"]

    # Load tasks
    tasks_json = load_json(TASKS_JSON_DEFAULT, default=None)
    if tasks_json is None:
        die(f"tasks.json not found at {TASKS_JSON_DEFAULT}. Run: task-master parse-prd ...")

    tasks = parse_tasks(tasks_json)
    if not tasks:
        die(f"No tasks found in {TASKS_JSON_DEFAULT}. Did parse-prd succeed?")

    # Load mapping (task id -> issue number)
    mapping = load_json(MAP_JSON_DEFAULT, default={})
    if not isinstance(mapping, dict):
        mapping = {}

    # Ensure labels exist up front
    label_set = {"taskmaster"}
    for t in tasks:
        for l in tm_labels(t):
            label_set.add(l)
    if not args.dry_run:
        ensure_labels(repo, sorted(label_set))

    # Ensure project has Status field + options
    status_field = gh_get_status_field(project_id)
    if status_field is None:
        die("Project does not have a 'Status' single-select field. Create one in the Project settings first (Todo/In Progress/Review/Blocked/Backlog/Done).")
    status_field_id = status_field["id"]
    options = status_field.get("options") or []
    option_by_name = {o["name"]: o["id"] for o in options if isinstance(o, dict) and "name" in o and "id" in o}

    created = updated = closed = reopened = 0
    added = status_updates = 0

    for t in tasks:
        tid = str(t.get("id", "")).strip()
        if not tid:
            continue

        # create/update issue
        issue_no = mapping.get(tid)
        if issue_no is None:
            if args.dry_run:
                print(f"[dry-run] would create issue: {tm_title(t)}")
                created += 1
                continue
            num = create_issue(repo, t)
            mapping[tid] = num
            issue_no = num
            created += 1
        else:
            if args.dry_run:
                print(f"[dry-run] would update issue #{issue_no}: {tm_title(t)}")
                updated += 1
            else:
                update_issue(repo, int(issue_no), t)
                updated += 1

        # close/reopen issue
        status = str(t.get("status", "pending")).strip().lower() or "pending"
        if args.close_done:
            desired_state = "closed" if status in ("done", "cancelled") else "open"
            if args.dry_run:
                print(f"[dry-run] would set issue #{issue_no} state={desired_state}")
            else:
                set_issue_state(repo, int(issue_no), desired_state)
            if desired_state == "closed":
                closed += 1
            else:
                reopened += 1

        # add to project + set status field
        desired_project_status = STATUS_MAP.get(status, "Todo")
        opt_id = option_by_name.get(desired_project_status)

        if args.dry_run:
            print(f"[dry-run] would add issue #{issue_no} to project and set Status='{desired_project_status}'")
            added += 1
            status_updates += 1
            continue

        inode = gh_issue_node_id(repo, int(issue_no))
        item_id = gh_add_issue_to_project(project_id, inode)
        added += 1

        if opt_id:
            gh_set_project_item_status(project_id, item_id, status_field_id, opt_id)
            status_updates += 1

    # Save mapping
    if not args.dry_run:
        save_json(MAP_JSON_DEFAULT, mapping)

    print("\n✅ Sync complete")
    print(f"- Repo: {repo}")
    print(f"- Project: {project_cfg.get('projectTitle','(unknown)')} ({project_id})")
    print(f"- Tasks: {len(tasks)}")
    print(f"- Created: {created}")
    print(f"- Updated: {updated}")
    if args.closeq_done:
        print(f"- Closed: {closed}")
        print(f"- Reopened: {reopened}")
    print(f"- Added to Project: {added}")
    print(f"- Status updates: {status_updates}")
    print(f"- Mapping: {MAP_JSON_DEFAULT}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
