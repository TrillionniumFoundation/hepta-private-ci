"""Replay a frozen public push-history panel. No future or forecast queries.

Default use is offline. The optional --recheck REPO mode uses read-only gh api
GET queries scoped to the 24 frozen commit identities, not a moving branch.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "history_design.json").read_bytes())
CUTOFF = DESIGN["cutoff_exclusive_utc"]
SINCE = DESIGN["activity_since_utc"]
MINIMUM = DESIGN["minimum_history"]
FIELDS = {"run_id", "run_number", "attempt", "sha", "created_at", "updated_at", "y"}


def require(condition, name):
    if not condition:
        raise ValueError(name)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def key(e):
    return (e["created_at"], e["run_id"])


def valid_event(e, commits):
    require(set(e) == FIELDS, "event fields")
    require(e["sha"] in commits and e["attempt"] == 1 and e["y"] in (0, 1), "event identity")
    for field in ("run_id", "run_number", "attempt", "y"):
        require(type(e[field]) is int and (e[field] > 0 or field == "y"), field)
    for field in ("created_at", "updated_at"):
        require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", e[field]), field)
        datetime.fromisoformat(e[field])
    require(e["created_at"] <= e["updated_at"] < CUTOFF, "historical boundary")


def choose(candidates):
    active = [c for c in candidates if c["n"] >= MINIMUM and c["latest"] >= SINCE]
    return min(active, key=lambda c: (-c["n"], c["workflow"])) if active else None


def reduce_streams(source, raw):
    by_workflow = defaultdict(list)
    runs = set()
    for entry in raw:
        e = entry.copy()
        workflow = e.pop("workflow")
        require(type(workflow) is int and workflow > 0 and e["run_id"] not in runs, "workflow run")
        runs.add(e["run_id"])
        valid_event(e, source["commits"])
        by_workflow[workflow].append(e)
    candidates, streams = [], {}
    for workflow, items in sorted(by_workflow.items()):
        distinct = {}
        for e in sorted(items, key=key):
            distinct.setdefault(e["sha"], e)
        stream = list(distinct.values())
        streams[workflow] = stream
        candidates.append(dict(workflow=workflow, n=len(stream), latest=stream[-1]["created_at"],
                               digest=digest(stream)))
    selected = choose(candidates)
    output = None
    if selected:
        workflow = selected["workflow"]
        output = dict(repo=source["repo"], branch=source["branch"], workflow=workflow, events=streams[workflow])
    return candidates, output


def check_design():
    for line in (HERE / "HISTORY_FREEZE.sha256").read_text().splitlines():
        h, file = line.split()
        require(hashlib.sha256((HERE / file).read_bytes()).hexdigest() == h, "history design changed")


def build(inputs):
    check_design()
    panel, sources = [], []
    for frozen, raw in zip(DESIGN["repositories"], inputs, strict=True):
        require(frozen["repo"] == raw["repo"], "candidate order")
        src = dict(**frozen, commits=raw["commits"], queries=raw["queries"])
        if raw.get("error"):
            require(raw["error"] in {"delivery", "cap", "identity", "bad_run", "count", "short_page",
                                      "missing_page", "transport", "commits"}, "error category")
            src.update(error=raw["error"], candidates=[])
        else:
            candidates, row = reduce_streams(src, raw["events"])
            src.update(candidates=candidates, retried=raw["retried"])
            if row:
                panel.append(row)
        sources.append(src)
    verify(panel, sources)
    for name, data in (("history.json", panel), ("history_sources.json", sources)):
        with (HERE / name).open("x") as f:
            f.write(json.dumps(data, separators=(",", ":")) + "\n")


def verify(panel, sources):
    check_design()
    expected, runs = [], set()
    rows = {r["repo"]: r for r in panel}
    for frozen, src in zip(DESIGN["repositories"], sources, strict=True):
        require(all(src[k] == v for k, v in frozen.items()) and src["visibility"] == "public", "fixed source")
        commits = src["commits"]
        require(len(set(commits)) == len(commits) == DESIGN["default_branch_commits"]
                and all(re.fullmatch("[a-f0-9]{40}", h) for h in commits), "commit identities")
        if src.get("error"):
            require(not src["candidates"] and 0 <= src["queries"] <= len(commits), "incomplete source")
            continue
        require(src["queries"] == len(commits), "required queries")
        require(len({x["workflow"] for x in src["candidates"]}) == len(src["candidates"]), "workflow IDs")
        for c in src["candidates"]:
            require(1 <= c["n"] <= len(commits) and c["latest"] < CUTOFF, "candidate size or time")
        pick = choose(src["candidates"])
        if not pick:
            continue
        expected.append(src["repo"])
        row = rows[src["repo"]]
        require(set(row) == {"repo", "branch", "workflow", "events"} and row["branch"] == src["branch"]
                and row["workflow"] == pick["workflow"], "selected identity")
        events = row["events"]
        require(len(events) == len({e["sha"] for e in events}) == pick["n"]
                and digest(events) == pick["digest"] and sorted(events, key=key) == events
                and events[-1]["created_at"] == pick["latest"], "selected history")
        for e in events:
            valid_event(e, commits)
            require(e["run_id"] not in runs, "reused run number")
            runs.add(e["run_id"])
    require(expected == [r["repo"] for r in panel], "selection or order")
    return dict(candidates=len(sources), selected=len(expected), events=len(runs),
                incomplete=sum("error" in s for s in sources), cutoff_exclusive_utc=CUTOFF)


def github(repo, endpoint, **params):
    url = "repos/" + repo + "/" + endpoint + "?" + urlencode(params)
    # Read only. Never echo a response or store raw payloads.
    return json.loads(subprocess.check_output(["gh", "api", "--method", "GET", url],
                                               stderr=subprocess.DEVNULL))


def historical_run(x, src, sha):
    created, updated = x.get("created_at"), x.get("updated_at")
    if not created or not updated or not created <= updated < CUTOFF:
        return None
    if (x["event"] != "push" or x["head_sha"] != sha or x["head_branch"] != src["branch"]
            or str(x["repository"]["id"]) != src["repository_id"]
            or x["repository"]["full_name"].lower() != src["repo"].lower()
            or x.get("run_attempt") != 1 or x["status"] != "completed"
            or x["conclusion"] not in ("failure", "success")):
        return None
    return dict(workflow=x["workflow_id"], run_id=x["id"], run_number=x["run_number"],
                attempt=x["run_attempt"], sha=sha, created_at=created, updated_at=updated,
                y=int(x["conclusion"] == "failure"))


def recheck(src):
    repo = src["repo"]
    # Compare the current commit listing to the frozen list. Evaluate the frozen SHAs even on drift.
    current = github(repo, "commits", sha=src["branch"], until=CUTOFF,
                     per_page=DESIGN["default_branch_commits"], page=1)
    unchanged = [c["sha"] for c in current] == src["commits"]
    raw = []
    for sha in src["commits"]:
        reply = github(repo, "actions/runs", event="push", head_sha=sha, per_page=100, page=1)
        require(reply["total_count"] == len(reply["workflow_runs"]) < 100, "unresolved page")
        for x in reply["workflow_runs"]:
            record = historical_run(x, src, sha)
            if record is not None:
                raw.append(record)
    candidates, _ = reduce_streams(src, raw)
    return dict(repo=repo, same_commits=unchanged, same_historical_runs=candidates == src["candidates"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true", help="consume sanitized JSON lines on stdin")
    mode.add_argument("--recheck", choices=[r["repo"] for r in DESIGN["repositories"]])
    flags = parser.parse_args()
    if flags.build:
        build([json.loads(line) for line in sys.stdin])
    panel = json.loads((HERE / "history.json").read_bytes())
    sources = json.loads((HERE / "history_sources.json").read_bytes())
    print(json.dumps(verify(panel, sources)))
    if flags.recheck:
        print(json.dumps(recheck(next(s for s in sources if s["repo"] == flags.recheck))))
