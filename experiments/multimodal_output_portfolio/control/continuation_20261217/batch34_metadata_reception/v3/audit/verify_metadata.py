"""B34 metadata-only receiver. Never import or execute an audited source."""
import collections
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
CHECKS = 0

def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)

def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }

def read_json(name):
    return json.loads((ROOT / name).read_bytes())

def require_pin(path, expected):
    data = path.read_bytes()
    got = identity(data)
    for key in ("bytes", "sha256", "git_blob"):
        if key in expected:
            need(got[key] == expected[key], "pin " + key + " " + str(path))
    return data

inputs = read_json("VERIFICATION_INPUTS.json")
for row in inputs["files"]:
    require_pin(ROOT / row["file"], row)
scope = read_json("FIXED_SCOPE_INPUT.json")
reading = read_json("COMPLETE_READ_INPUT.json")
notes = reading["notes"]
rows = reading["reads"]
rejected = reading["rejected"]
plans = read_json("RANGE_PLAN.json") + read_json("RANGE_PLAN_SUPPLEMENT.final.json")["replacements"]
fetches = read_json("SOURCE_FETCH_LEDGER.actual.json")
categories = read_json("SOURCE_CLASSIFICATION.final.json")["categories"]
coverage = read_json("CURRENT_COVERAGE.json")
transfer = read_json("DD25_SAME_BLOB_TRANSFER.json")
context = read_json("CONTEXT_INPUT.json")
future = read_json("NEXT_SCOPE_PLAN.json")
prior_input = inputs["prior_coverage"]
prior = json.loads(require_pin(ROOT / prior_input["relative_path"], prior_input))
fixed_input = inputs["fixed_tree"]
tree = json.loads(require_pin(ROOT / fixed_input["relative_path"], fixed_input))
fixed = {r["path"]: r for r in tree["entries"] if r["type"] == "blob"}
prior_map = {r["path"]: r for r in prior["current_reviewed_files"]}
scope_map = {r["path"]: r for r in scope["files"]}
note_map = {r["path"]: r for r in notes}
fetch_map = {r["path"]: r for r in fetches}
row_map = {r["id"]: r for r in rows}
plan_map = {r["planned_id"]: r for r in plans}
accepted = [r for r in rows if r["read_credit"] == 1]
need(tree["complete"] is True and len(fixed) == 12636, "complete fixed tree")
need(scope["source_commit"] == tree["commit"] == "9b849ab60cb26677831b3fcac409317093e9585e", "fixed commit")
need(scope["source_tree"] == tree["root_tree"] == "87bc796d1993c52fb13ebd1a45edd7b0cc446af2", "fixed tree")
need(len(prior_map) == len(prior["current_reviewed_files"]) == 1643, "candidate B33 prior")
need(len(note_map) == len(notes) == len(scope_map) == len(fetch_map) == 50, "50 unique source files")
need(set(note_map) == set(scope_map) == set(fetch_map) == set(categories), "exact source sets")
need(not set(note_map).intersection(prior_map), "no repeated source credit")
need(len(rows) == len(row_map) == len(plans) == len(plan_map) == 204, "204 attempts")
need(set(row_map) == set(plan_map), "all planned attempts")
need(len(accepted) == 199 and len(rejected) == 5, "199 complete and 5 zero credit")
need(all(r["complete_display_pending"] is False for r in rows), "no pending range")
need(reading["source_execution"] is False and reading["tests_execution"] is False, "no project execution")
source_bytes = {}
for path, note in note_map.items():
    raw = (ROOT / "sources" / path).read_bytes()
    source_bytes[path] = raw
    got = identity(raw)
    src = scope_map[path]
    fetch = fetch_map[path]
    need(got["git_blob"] == src["git_blob"] == note["git_blob"] == fixed[path]["sha"], "source Git " + path)
    need(got["bytes"] == src["bytes"] == note["bytes"] == fixed[path]["size"], "source bytes " + path)
    need(got["sha256"] == note["sha256"], "source SHA " + path)
    need(len(raw.splitlines(keepends=True)) == note["lines"], "source lines " + path)
    need(note["semantic_read_complete"] is True and note["read_credit"] == 1, "full semantic note")
    need(note["normal_full_git_fetch"] is True and note["local_exact"] is True, "original source identity")
    need(fetch["read_credit"] == 0 and fetch["semantic_read_complete"] is False, "fetch no semantic credit")
    for key in ("bytes", "sha256", "git_blob", "lines"):
        need(fetch[key] == note[key], "normal source fetch pin")
    need(note["class"] == categories[path] and note["hepta"] is False, "classification")
    spans = sorted((r for r in accepted if r["path"] == path), key=lambda r: r["start_line"])
    next_line = 1
    for r in spans:
        need(r["start_line"] == next_line and r["end_line"] >= next_line, "source complete span")
        next_line = r["end_line"] + 1
    need(next_line == note["lines"] + 1, "source EOF")
    need(note["read_ids"] == [r["id"] for r in spans], "exact note IDs")
    need(note["read_ranges"] == [[r["start_line"], r["end_line"]] for r in spans], "exact note ranges")
for r in rows:
    p = plan_map[r["id"]]
    for key in ("path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"):
        need(r[key] == p[key], "range plan " + key)
    raw = source_bytes[r["path"]]
    part = b"".join(raw.splitlines(keepends=True)[r["start_line"] - 1:r["end_line"]])
    need(len(part) == r["range_bytes"] and hashlib.sha256(part).hexdigest() == r["range_sha256"], "visible range bytes")
    if r["read_credit"] == 1:
        need(r["display_complete"] is True and not r.get("display_rejected", False), "visible complete")
        need(bool(r.get("tool_chunk_id")) or bool(r.get("cached_display_id") and r.get("display_transport")), "explicit display provenance")
    else:
        need(r["read_credit"] == 0 and r["display_complete"] is False and r["display_rejected"] is True, "rejected zero")
replacements = 0
for r in rejected:
    need(row_map[r["id"]]["read_credit"] == 0, "rejected stays zero")
    next_line = r["start_line"]
    for rid in r["replaced_by"]:
        q = row_map[rid]
        need(q["read_credit"] == 1 and q["path"] == r["path"] and q["start_line"] == next_line, "replacement continuity")
        need(plan_map[rid]["replaces"] == r["id"], "explicit old display")
        next_line = q["end_line"] + 1
        replacements += 1
    need(next_line == r["end_line"] + 1, "replacement EOF")
need(replacements == 7, "seven completed replacements")
need(sum(n["bytes"] for n in notes) == 873201 and sum(n["lines"] for n in notes) == 24146, "source totals")
need(dict(collections.Counter(n["class"] for n in notes)) == {"implementation_candidate": 19, "test_or_test_support_source": 31}, "19 implementation 31 test")
for old in prior["current_reviewed_files"]:
    need(fixed[old["path"]]["sha"] == old["git_blob"], "inherited fixed identity")
expected = {**prior_map, **note_map}
actual = {r["path"]: r for r in coverage["current_reviewed_files"]}
need(len(actual) == len(coverage["current_reviewed_files"]) == 1693 and set(actual) == set(expected), "exact candidate union")
for path, row in actual.items():
    need(row["git_blob"] == expected[path]["git_blob"], "union same blob")
need(coverage["root_formally_accepted_at_delivery"] == 1593 and coverage["inherited_pending_root_count"] == 50, "no premature ROOT acceptance")
need(sum(coverage["remaining_repository_class_counts"].values()) == 12636 - 1693, "repository incomplete exact residual")
for src in context["sources"]:
    raw = require_pin(ROOT / "context_sources" / src["path"], src)
    need(src["full_file_coverage_credit"] == 0, "context zero full-file credit")
    for r in (r for r in context["reads"] if r["path"] == src["path"]):
        part = b"".join(raw.splitlines(keepends=True)[r["start_line"] - 1:r["end_line"]])
        need(len(part) == r["range_bytes"] and hashlib.sha256(part).hexdigest() == r["range_sha256"], "context displayed bytes")
        need(r["display_complete"] is True and r["new_coverage_credit"] == 0, "context display credit")
transition = read_json("DD25_TREE_TRANSITION_PROOF.actual.json")
changed = {r["path"]: r for level in transition["levels"] for r in level["changed"] if r["old"]["type"] == "blob"}
need(len(changed) == 4 and not set(note_map).intersection(changed), "new 50 unchanged on DD25")
need(transfer["accepted_prior_paths"] == 1595 and transfer["pending_prior_same_blob_paths"] == 50, "DD25 formal versus pending")
need(transfer["candidate_paths"] == 1695 and transfer["root_acceptance_pending"] is True, "DD25 candidate only")
need(len(future["files"]) == len({r["path"] for r in future["files"]}) == 50, "next 50")
for r in future["files"]:
    need(r["path"] not in actual and r["read_credit"] == 0, "next remains unread")
    need(r["git_blob"] == fixed[r["path"]]["sha"] and r["bytes"] == fixed[r["path"]]["size"], "next fixed leaf")
need(sum(r["bytes"] for r in future["files"]) == future["total_bytes"] == 391075, "next bytes")
print(json.dumps({
    "normal": True, "checks": CHECKS, "execution_kind": "metadata only",
    "source_files": 50, "source_bytes": 873201, "source_lines": 24146,
    "complete_segments": 199, "rejected_segments": 5, "rejected_credit": 0,
    "candidate_fixed": 1693, "candidate_dd25": 1695,
    "formal_fixed_at_freeze": 1593, "formal_dd25_at_freeze": 1595,
    "project_execution": False, "tests_or_science_execution": False,
    "H_called": False, "refs_written": False,
}, ensure_ascii=False))
