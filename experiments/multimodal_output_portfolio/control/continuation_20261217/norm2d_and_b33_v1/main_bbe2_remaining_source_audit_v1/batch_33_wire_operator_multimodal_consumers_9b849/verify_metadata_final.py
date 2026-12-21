"""Metadata-only B33 verification; no audited-source execution, imports or tests."""
import collections
import copy
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
AUDIT = ROOT.parent
PRIOR = AUDIT / "batch_32_provider_evidence_handoff_consumers_9b849"
TREE_PATH = AUDIT / "batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json"
CHECKS = 0


def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def pinned(path, blob):
    data = path.read_bytes()
    need(identity(data)["git_blob"] == blob, "pinned " + str(path))
    return data


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def exclusive(name, data):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        need(p.read_bytes() == data, "existing identical " + name)
    else:
        with p.open("xb") as f:
            f.write(data)
    need(p.read_bytes() == data, "output complete byte equality " + name)
    return {"file": name, **identity(data)}


tree_bytes = pinned(TREE_PATH, "dd2065c4d76fe919e0f649046336ae1fd76b380a")
tree = json.loads(tree_bytes)
fixed = {r["path"]: r for r in tree["entries"] if r["type"] == "blob"}
prior_bytes = pinned(PRIOR / "CURRENT_COVERAGE.json", "2d229bac1e3c257eeb8bfacad8af49dc655de837")
prior = json.loads(prior_bytes)
prior_map = {r["path"]: r for r in prior["current_reviewed_files"]}
receipt = json.loads(pinned(PRIOR / "ROOT_REVIEW.json", "5b465e210bd273ab655d62bc52517bf3f19d6785"))
dd_receipt = json.loads(pinned(PRIOR / "ROOT_DD25_TRANSFER_REVIEW.json", "e5ffb1514a8fd9971232c5e131388485684988e5"))
dd_bytes = pinned(PRIOR / "ROOT_CURRENT_COVERAGE_DD25.json", "bcb3856f703a1425eb432e3d8eff8576b3762d90")
dd = json.loads(dd_bytes)
dd_map = {r["path"]: r for r in dd["current_reviewed_files"]}
transition_bytes = pinned(PRIOR / "DD25_TREE_TRANSITION_PROOF.actual.json", "290d327d44097f7da1f6ca7942a703872cadd311")
transition = json.loads(transition_bytes)
scope = json.loads(pinned(ROOT / "FIXED_SCOPE_INPUT.json", "c2b20c2d7884d6af8cf2dd6623fb82b6b2c10a13"))
reading = json.loads(pinned(ROOT / "COMPLETE_READ_INPUT.json", "df8db9d935c2764d72de2b5713dd86f0a0e5bfa5"))
fetches = json.loads(pinned(ROOT / "SOURCE_FETCH_LEDGER.actual.json", "76dd62845883bbbba3ecac87667693abfd7ebd3a"))
context = json.loads(pinned(ROOT / "CONTEXT_INPUT.json", "09f6469e9531b432de26baaaa374b5c2a4ebae2d"))
next_scope = json.loads(pinned(ROOT / "NEXT_SCOPE_PLAN.final.json", "590ec52b03065036fb38250433059d2178b6b6aa"))
formal = json.loads(pinned(ROOT / "FINAL_PREDECESSOR.ROOT_ACCEPTED.json", "6ff0d55e5539064f53a79394e7b441244a098e55"))
categories = json.loads((ROOT / "SOURCE_CLASSIFICATION.json").read_bytes())["categories"]
plans = []
for name in ["RANGE_PLAN.json", "RANGE_PLAN_SUPPLEMENT.json"]:
    loaded = json.loads((ROOT / name).read_bytes())
    plans.extend(loaded if isinstance(loaded, list) else loaded["replacements"])
plan_map = {r["planned_id"]: r for r in plans}
notes = reading["notes"]
rows = reading["reads"]
accepted = [r for r in rows if r["read_credit"] == 1]
rejected = reading["rejected"]
row_map = {r["id"]: r for r in rows}
note_map = {r["path"]: r for r in notes}
fetch_map = {r["path"]: r for r in fetches}
scope_map = {r["path"]: r for r in scope["files"]}
need(tree["commit"] == scope["source_commit"] == "9b849ab60cb26677831b3fcac409317093e9585e", "fixed commit")
need(tree["root_tree"] == scope["source_tree"] == "87bc796d1993c52fb13ebd1a45edd7b0cc446af2", "fixed root tree")
need(tree["complete"] is True and len(fixed) == 12636, "complete fixed metadata")
need(len(prior_map) == len(prior["current_reviewed_files"]) == 1593, "1593 formal prior fixed")
need(receipt["normal"] is True and receipt["cumulative_accepted_paths"] == 1593, "ROOT fixed acceptance")
need(dd_receipt["normal"] is True and dd_receipt["current_accepted_live_paths"] == 1595, "ROOT DD25 acceptance")
need(len(dd_map) == len(dd["current_reviewed_files"]) == 1595, "DD25 complete accepted set")
need(formal["formal_fixed_paths"] == 1593 and formal["formal_dd25_paths"] == 1595, "final formal status")
need(formal["b33_candidate"]["root_acceptance_pending"] is True, "new batch still pending ROOT")
need(len(note_map) == len(notes) == len(fetch_map) == len(fetches) == len(scope_map) == 50, "50 unique complete sources")
need(set(note_map) == set(scope_map) == set(fetch_map) == set(categories), "source-set equality")
need(not set(note_map).intersection(prior_map), "all 50 unread against accepted prior")
need(len(rows) == len(row_map) == len(plans) == len(plan_map) == 174, "174 unique planned/display attempts")
need(set(row_map) == set(plan_map), "display attempt identities")
need(len(accepted) == 172 and len(rejected) == 2, "172 complete and two zero-credit displays")
need(all(not r["complete_display_pending"] for r in rows), "no pending display")
need(reading["source_execution"] is False and reading["tests_execution"] is False, "static scope")
for old in prior["current_reviewed_files"]:
    f = fixed.get(old["path"])
    need(f is not None and old["git_blob"] == f["sha"], "same-blob inherited " + old["path"])
    if "bytes" in old:
        need(old["bytes"] == f["size"], "inherited size " + old["path"])

source_bytes = {}
for path, note in note_map.items():
    s = scope_map[path]
    f = fixed[path]
    raw = (ROOT / "sources" / path).read_bytes()
    pin = identity(raw)
    lines = raw.splitlines(keepends=True)
    source_bytes[path] = raw
    need(pin["git_blob"] == s["git_blob"] == note["git_blob"] == f["sha"], "source Git " + path)
    need(pin["bytes"] == s["bytes"] == note["bytes"] == f["size"], "source bytes " + path)
    need(pin["sha256"] == note["sha256"], "source SHA256 " + path)
    need(len(lines) == note["lines"], "source line count " + path)
    need(note["semantic_read_complete"] is True and note["read_credit"] == 1, "completed semantic note " + path)
    need(note["normal_full_git_fetch"] is True and note["local_exact"] is True, "normal full fetch " + path)
    need(note["class"] == categories[path] and note["hepta"] == path.startswith("codex-rs/hepta-"), "inherited class " + path)
    need(pathlib.Path(note["local_path"]) == ROOT / "sources" / path, "exact local raw path " + path)
    need(bool(note["semantic_summary_zh"]) and bool(note["product_chain_zh"]), "substantive semantic notes " + path)
    fetch = fetch_map[path]
    for key in ["bytes", "lines", "sha256", "git_blob"]:
        need(fetch[key] == note[key], "transport original identity " + key)
    need(fetch["read_credit"] == 0 and fetch["semantic_read_complete"] is False, "transport alone has zero semantic credit")
    spans = sorted([r for r in accepted if r["path"] == path], key=lambda r: r["start_line"])
    cursor = 1
    for r in spans:
        need(r["start_line"] == cursor and r["end_line"] >= cursor, "no source gap/overlap " + path)
        cursor = r["end_line"] + 1
    need(cursor == len(lines) + 1, "complete EOF " + path)
    need(note["read_ids"] == [r["id"] for r in spans], "note complete range IDs")
    need(note["read_ranges"] == [[r["start_line"], r["end_line"]] for r in spans], "note complete ranges")

for r in rows:
    p = plan_map[r["id"]]
    for key in ["path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"]:
        need(r[key] == p[key], "planned range agrees " + r["id"] + " " + key)
    raw = source_bytes[r["path"]]
    part = b"".join(raw.splitlines(keepends=True)[r["start_line"] - 1:r["end_line"]])
    need(len(part) == r["range_bytes"] and hashlib.sha256(part).hexdigest() == r["range_sha256"], "complete bytes of range " + r["id"])
    need(bool(r["tool_chunk_id"]), "display tool identity " + r["id"])
    if r["read_credit"] == 1:
        need(r["display_complete"] is True and not r["complete_display_pending"], "accepted visible range " + r["id"])
    else:
        need(r["display_complete"] is False and r["read_credit"] == 0, "rejected range zero credit " + r["id"])

need({r["id"] for r in rejected} == {r["id"] for r in rows if r["read_credit"] == 0}, "all rejected preserved")
replacement_count = 0
for r in rejected:
    original = row_map[r["id"]]
    need(r["read_credit"] == 0 and r["display_complete"] is False, "rejection zero credit")
    need(bool(r["rejection_reason"]) and bool(r["replaced_by"]), "rejection explanation and replacements")
    for key in ["path", "git_blob", "start_line", "end_line", "range_bytes", "range_sha256"]:
        need(r[key] == original[key], "rejected original identity " + key)
    selected = [row_map[key] for key in r["replaced_by"]]
    cursor = r["start_line"]
    combined = b""
    for s in selected:
        need(s["read_credit"] == 1 and s["display_complete"] is True, "replacement complete")
        need(s["path"] == r["path"] and s["git_blob"] == r["git_blob"], "replacement same source")
        need(s["start_line"] == cursor, "replacement continuous")
        cursor = s["end_line"] + 1
        combined += b"".join(source_bytes[s["path"]].splitlines(keepends=True)[s["start_line"]-1:s["end_line"]])
    need(cursor == r["end_line"] + 1, "replacement full endpoint")
    need(len(combined) == r["range_bytes"] and hashlib.sha256(combined).hexdigest() == r["range_sha256"], "replacement exact whole rejected range")
    replacement_count += len(selected)
need(replacement_count == 4, "four complete replacement segments")
need(sum(n["bytes"] for n in notes) == 762263, "new byte count")
need(sum(n["lines"] for n in notes) == 21338, "new line count")
counts = dict(collections.Counter(n["class"] for n in notes))
need(counts == {"implementation_candidate": 24, "test_or_test_support_source": 26}, "new category totals")
context_map = {r["path"]: r for r in context["sources"]}
need(len(context_map) == len(context["sources"]) == 7 and len(context["reads"]) == 9, "seven context identities and nine explicit spans")
need(context["coverage_credit"] == 0 and not set(context_map).intersection(note_map), "context zero new-source credit")
for path, c in context_map.items():
    raw = (ROOT / c["file"]).read_bytes()
    pin = identity(raw)
    need(pin["git_blob"] == c["git_blob"] == fixed[path]["sha"], "context fixed blob")
    need(pin["sha256"] == c["sha256"] and pin["bytes"] == c["bytes"] == fixed[path]["size"], "context exact bytes")
    need(c["normal_full_git_fetch"] is True and c["new_coverage_credit"] == 0, "context normal but no new credit")
    need(len(raw.splitlines()) == c["lines"], "context line count")
for r in context["reads"]:
    c = context_map[r["path"]]
    raw = (ROOT / c["file"]).read_bytes()
    part = b"".join(raw.splitlines(keepends=True)[r["start_line"]-1:r["end_line"]])
    need(len(part) == r["range_bytes"] and hashlib.sha256(part).hexdigest() == r["range_sha256"], "context displayed bytes " + r["id"])
    need(r["git_blob"] == c["git_blob"] and r["display_complete"] is True, "context display identity")
    need(r["complete_display_pending"] is False and r["new_coverage_credit"] == 0, "context span zero credit")

remaining = copy.deepcopy(prior["remaining_repository_class_counts"])
hepta_remaining = copy.deepcopy(prior["remaining_hepta_class_counts"])
dirs = copy.deepcopy(prior["hepta_directory_counts"])
hepta_counts = dict(collections.Counter(n["class"] for n in notes if n["hepta"]))
need(hepta_counts == {"implementation_candidate": 16, "test_or_test_support_source": 14}, "Hepta classes")
for kind, count in counts.items():
    remaining[kind] -= count
for kind, count in hepta_counts.items():
    hepta_remaining[kind] -= count
for n in notes:
    if n["hepta"]:
        directory = "/".join(n["path"].split("/")[:2])
        dirs[directory]["unread"][n["class"]] -= 1
        need(dirs[directory]["unread"][n["class"]] >= 0, "nonnegative directory remainder")
need(sum(remaining.values()) == 12636 - 1643, "repository residual exact")
need(hepta_remaining["implementation_candidate"] == 84 and hepta_remaining["test_or_test_support_source"] == 49, "hepta residual implementations/tests")
current = list(prior["current_reviewed_files"]) + [{**n, "scope": "new_full_semantic_coverage_same_blob_9b849"} for n in notes]
current.sort(key=lambda r: r["path"])
need(len(current) == len({r["path"] for r in current}) == 1643, "exact unique fixed union")
coverage = {
    "schema": "hepta-cumulative-full-source-coverage-batch33-v1",
    "source_commit": prior["source_commit"], "source_tree": prior["source_tree"],
    "prior_coverage_git_blob": "2d229bac1e3c257eeb8bfacad8af49dc655de837",
    "same_blob_inherited_count": 1593,
    "formal_prior_coverage_git_blob": "2d229bac1e3c257eeb8bfacad8af49dc655de837",
    "prior_root_review_git_blob": "5b465e210bd273ab655d62bc52517bf3f19d6785",
    "formal_inherited_count": 1593, "inherited_pending_root_count": 0,
    "new_full_read_count": 50, "new_full_lines": 21338, "new_full_bytes": 762263,
    "new_class_counts": counts, "new_hepta_class_counts": hepta_counts,
    "new_full_read_files": notes, "current_reviewed_path_count": 1643,
    "current_reviewed_files": current, "root_formally_accepted_at_delivery": 1593,
    "new_50_root_review_pending": True, "remaining_repository_class_counts": remaining,
    "remaining_hepta_class_counts": hepta_remaining, "hepta_directory_counts": dirs,
    "scope": "Full fixed-source semantic reading only. Fetches, duplicate paths and truncated displays earn no credit. Context paths add zero credit. Whole repository remains incomplete.",
    "repository_code_executed": False, "tests_executed": False, "ref_updated": False}
changed = {}
for level in transition["levels"]:
    for r in level["changed"]:
        if r["old"]["type"] == "blob":
            changed[r["path"]] = r
need(len(changed) == 4 and not set(note_map).intersection(changed), "all new paths unchanged in DD25")
need(transition["old_commit"] == tree["commit"] and transition["new_commit"] == "dd25ea192c1be82044066706d38d894f74865ee6", "DD25 transition commits")
need(transition["old_tree"] == tree["root_tree"] and transition["new_tree"] == "7dbed7e359f00a64af682449c248624fe734c2d7", "DD25 transition roots")
for path, r in changed.items():
    need(fixed[path]["sha"] == r["old"]["sha"] and fixed[path]["size"] == r["old"]["size"], "transition old leaf")
for path, r in dd_map.items():
    expected = changed[path]["new"] if path in changed else fixed[path]
    need(r["git_blob"] == expected["sha"], "accepted DD25 leaf")
need(not set(note_map).intersection(dd_map), "new paths not previously accepted on DD25")
dd_transfer = {
    "schema": "hepta-batch33-dd25-explicit-same-blob-transfer-candidate-v1",
    "fixed_commit": tree["commit"], "fixed_tree": tree["root_tree"],
    "dd25_commit": transition["new_commit"], "dd25_tree": transition["new_tree"],
    "root_prior_dd25_coverage": {"file": str(PRIOR / "ROOT_CURRENT_COVERAGE_DD25.json"), **identity(dd_bytes)},
    "root_prior_dd25_review_git_blob": "e5ffb1514a8fd9971232c5e131388485684988e5",
    "tree_transition_proof_git_blob": identity(transition_bytes)["git_blob"],
    "accepted_prior_paths": 1595, "new_same_blob_paths": 50, "candidate_paths": 1645,
    "new_paths": [{"path": n["path"], "git_blob": n["git_blob"], "bytes": n["bytes"]} for n in notes],
    "changed_prompt_blobs_inherited_as_new": False, "root_acceptance_pending": True,
    "whole_repository_complete": False, "project_execution": False}
future = next_scope["files"]
need(len(future) == len({r["path"] for r in future}) == 50, "next 50 distinct")
need(not {r["path"] for r in future}.intersection({r["path"] for r in current}), "next 50 all unread")
for r in future:
    f = fixed[r["path"]]
    need(r["git_blob"] == f["sha"] and r["bytes"] == f["size"], "next fixed identity")
    need(r["read_credit"] == 0, "next no premature credit")
need(sum(r["bytes"] for r in future) == next_scope["total_bytes"] == 873201, "next byte count")
need(next_scope["previous_paths_formally_root_accepted"] == 1593 and next_scope["previous_paths_after_batch33_candidate"] == 1643, "next formal versus candidate distinction")
pins = []
pins.append(exclusive("predecessor/ROOT_REVIEW.json", (PRIOR / "ROOT_REVIEW.json").read_bytes()))
pins.append(exclusive("predecessor/ROOT_DD25_TRANSFER_REVIEW.json", (PRIOR / "ROOT_DD25_TRANSFER_REVIEW.json").read_bytes()))
pins.append(exclusive("DD25_TREE_TRANSITION_PROOF.actual.json", transition_bytes))
pins.append(exclusive("CURRENT_COVERAGE.json", encode(coverage)))
pins.append(exclusive("DD25_SAME_BLOB_TRANSFER.json", encode(dd_transfer)))
pins.append(exclusive("FULL_READ_MANIFEST.json", encode({
    "schema": "hepta-batch33-full-read-manifest-v1", "source_commit": tree["commit"],
    "source_tree": tree["root_tree"], "new_files": notes,
    "files": 50, "bytes": 762263, "lines": 21338, "complete_segments": 172,
    "rejected_segments": 2, "rejected_credit": 0, "complete_replacement_segments": 4,
    "context_new_credit": 0, "project_execution": False, "tests_execution": False})))
pins.append(exclusive("READ_LEDGER.json", encode({
    "schema": "hepta-batch33-visible-read-ledger-v1", "rows": rows,
    "rejected": rejected, "attempts": 174, "complete": 172,
    "rejected_credit": 0, "all_rejected_replaced_completely": True})))
pins.append(exclusive("SOURCE_IDENTITIES.json", encode([
    {key: n[key] for key in ["path", "bytes", "lines", "sha256", "git_blob", "local_path", "class"]}
    for n in notes])))
result = {
    "schema": "hepta-batch33-metadata-validation-v1", "normal": True,
    "checks": CHECKS, "source_files": 50, "source_bytes": 762263, "source_lines": 21338,
    "complete_display_segments": 172, "rejected_display_segments": 2,
    "complete_replacement_segments": 4, "rejected_credit": 0, "context_new_credit": 0,
    "formal_prior_fixed": 1593, "formal_prior_dd25": 1595,
    "candidate_fixed": 1643, "candidate_dd25": 1645,
    "root_new_batch_acceptance_pending": True, "next_source_files": 50,
    "next_source_bytes": 873201, "remaining_repository_class_counts": remaining,
    "remaining_hepta_class_counts": hepta_remaining, "output_pins": pins,
    "execution_kind": "metadata only: bytes, hashes, JSON, ranges, exact sets",
    "audited_source_imported_or_executed": False, "tests_or_science_executed": False,
    "H_or_remote_process_called": False, "Git_refs_written": False}
receipt_pin = exclusive("METADATA_VALIDATION.actual.json", encode(result))
print(json.dumps({"normal": True, "checks": result["checks"], "receipt": receipt_pin,
                  "output_pins": pins, "project_execution": False}, ensure_ascii=False))
