"""Metadata only: validate exact immutable source bytes, read coverage, and proposal delta.
No project import, AST, compiler, Rust/Torch execution, H/cloud operation, or ref update.
"""
import copy
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_11_request_boundary_eval_training_9b849")
SPEC = json.loads((ROOT / "FINALIZE_SPEC.json").read_text())
checks = []


def verify(condition, label):
    if not condition:
        raise AssertionError(label)
    checks.append(label)


def pin_bytes(raw):
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }


def read_pin(path):
    return pin_bytes(path.read_bytes())


def save(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


prior_raw = Path(SPEC["prior_coverage_path"]).read_bytes()
prior_pin = pin_bytes(prior_raw)
verify(prior_pin["git_blob"] == SPEC["prior_coverage_git_blob"], "prior coverage exact Git blob")
verify(prior_pin["sha256"] == SPEC["prior_coverage_sha256"], "prior coverage exact SHA256")
prior = json.loads(prior_raw)
verify(prior["source_commit"] == SPEC["source_commit"], "prior same frozen commit")
verify(prior["source_tree"] == SPEC["source_tree"], "prior same frozen tree")
old = prior["current_reviewed_files"]
verify(len(old) == SPEC["expected"]["prior_paths"], "494 prior paths")
old_by_path = {item["path"]: item for item in old}
verify(len(old_by_path) == len(old), "prior paths unique")
tree = {item["path"]: item for item in SPEC["tree_subset"]}
verify(len(tree) == len(SPEC["tree_subset"]), "tree subset paths unique")
for item in old:
    entry = tree[item["path"]]
    verify(entry["sha"] == item["git_blob"], "inherited exact blob " + item["path"])
    verify(entry.get("size") == item["bytes"], "inherited exact size " + item["path"])

notes = {item["path"]: item for item in SPEC["notes"]}
verify(len(notes) == 50 == len(SPEC["notes"]), "50 independent semantic notes")
selected = SPEC["sources"]
verify(len(selected) == 50 == len({item["path"] for item in selected}), "50 unique selected source paths")
verify(set(notes) == {item["path"] for item in selected}, "notes cover precisely selected sources")
verify(not set(notes).intersection(old_by_path), "no new path duplicates prior coverage")

identities, new_records = [], []
classes, hepta_classes = {}, {}
directory_counts = copy.deepcopy(prior["hepta_directory_counts"])
for source in selected:
    path = source["path"]
    raw = (ROOT / "sources" / path).read_bytes()
    identity = pin_bytes(raw)
    text = raw.decode("utf-8")
    line_count = text.count("\n") + int(bool(text) and not text.endswith("\n"))
    verify(identity["git_blob"] == source["git_blob"] == tree[path]["sha"], "new exact Git blob " + path)
    verify(identity["bytes"] == source["bytes"] == tree[path]["size"], "new exact source size " + path)
    verify(notes[path]["git_blob"] == identity["git_blob"] and notes[path]["whole_read"] is True,
           "new note binds exact whole source " + path)
    covered = set()
    read_chunks = []
    for segment in SPEC["read_segments"]:
        if not segment["complete"]:
            continue
        for read in segment["files"]:
            if read["path"] != path:
                continue
            verify(1 <= read["start"] <= read["end"] <= line_count, "valid read range " + path)
            covered.update(range(read["start"], read["end"] + 1))
            read_chunks.append(segment["read_id"] + " " + str(read["start"]) + "-" + str(read["end"]))
    verify(covered == set(range(1, line_count + 1)), "complete nontruncated source coverage " + path)
    identities.append({**source, **identity, "lines": line_count})
    new_records.append({
        "path": path, **identity, "lines": line_count,
        "scope": "new_entire_file_static_semantics_no_execution",
        "read_ranges": "entire file", "read_chunks": read_chunks,
        "finding": notes[path]["semantics"],
    })
    category = source["class"]
    classes[category] = classes.get(category, 0) + 1
    if source["hepta"]:
        hepta_classes[category] = hepta_classes.get(category, 0) + 1
        prefix = "/".join(path.split("/")[:2])
        verify(directory_counts[prefix]["unread"].get(category, 0) > 0, "inherited Hepta category available " + path)
        directory_counts[prefix]["unread"][category] -= 1
        if directory_counts[prefix]["unread"][category] == 0:
            del directory_counts[prefix]["unread"][category]

verify(sum(item["bytes"] for item in identities) == SPEC["expected"]["new_bytes"], "653560 source bytes")
verify(sum(item["lines"] for item in identities) == SPEC["expected"]["new_lines"], "18015 source lines")
verify(classes == {"implementation_candidate": 41, "test_or_test_support_source": 9}, "41 implementation 9 tests")
verify(hepta_classes == {"implementation_candidate": 22, "test_or_test_support_source": 8}, "22 Hepta implementation 8 tests")
failed = [segment for segment in SPEC["read_segments"] if not segment["complete"]]
verify(len(failed) == 1 and failed[0]["read_id"] == "b11r048" and failed[0]["truncated_display"],
       "truncated display retained without coverage credit")

remaining = copy.deepcopy(prior["remaining_repository_class_counts"])
remaining_hepta = copy.deepcopy(prior["remaining_hepta_class_counts"])
for category, count in classes.items():
    remaining[category] -= count
for category, count in hepta_classes.items():
    remaining_hepta[category] -= count
verify(all(count >= 0 for count in remaining.values()), "repository residual counts nonnegative")
verify(all(count >= 0 for count in remaining_hepta.values()), "Hepta residual counts nonnegative")
inherited = [{**item, "scope": "inherited_full_semantic_coverage_same_blob_9b849"} for item in old]
current = sorted(inherited + new_records, key=lambda item: item["path"])
verify(len(current) == len({item["path"] for item in current}) == 544, "544 unique cumulative paths")
coverage = {
    "schema": "hepta-fixed-tree-semantic-coverage-batch11-v1",
    "source_commit": SPEC["source_commit"], "source_tree": SPEC["source_tree"],
    "prior_coverage_git_blob": SPEC["prior_coverage_git_blob"],
    "same_blob_inherited_count": len(inherited), "new_full_read_count": len(new_records),
    "new_full_lines": 18015, "new_full_bytes": 653560,
    "new_class_counts": classes, "new_hepta_class_counts": hepta_classes,
    "new_full_read_files": new_records, "current_reviewed_path_count": len(current),
    "current_reviewed_files": current,
    "remaining_repository_class_counts": remaining, "remaining_hepta_class_counts": remaining_hepta,
    "hepta_directory_counts": directory_counts,
    "scope": "494 inherited exact-blob full semantic reads plus 50 entirely read sources. Class counts incrementally inherit the frozen prior inventory on the same complete tree; no fresh classification census is claimed. Original 49-file selection remains immutable; one necessary root test module is added explicitly. Read coverage does not imply runtime integration or executed tests. One existing-test attachment proposal is retained separately. No project imports, AST, compilation, tests, science, H/cloud, or Git ref changes.",
    "repository_code_executed": False, "tests_executed": False, "ref_updated": False,
}
save("CURRENT_COVERAGE.json", coverage)
save("SOURCE_IDENTITIES.json", {"count": 50, "bytes": 653560, "lines": 18015, "records": identities})
save("SOURCE_READ_NOTES.json", {"source_commit": SPEC["source_commit"], "notes": SPEC["notes"]})
save("READ_SEGMENTS.json", {"segments": SPEC["read_segments"], "truncated_reads_receive_credit": False})

proposal_path = "codex-rs/hepta-kg/src/prompt_factor.rs"
before = (ROOT / "sources" / proposal_path).read_bytes()
after = (ROOT / "proposal" / proposal_path).read_bytes()
suffix = b'\n#[cfg(test)]\n#[path = "prompt_factor_tests.rs"]\nmod tests;\n'
verify(after == before + suffix, "proposal only exact four-line appended suffix")
verify(after[:-len(suffix)] == before, "proposal inverse restores original byte-for-byte")
verify(pin_bytes(before)["git_blob"] == "7b2b4468dc1095a257d2d910569d12c9d282d420", "proposal fixed preimage")
test_path = ROOT / "sources/codex-rs/hepta-kg/src/prompt_factor_tests.rs"
test_raw = test_path.read_bytes()
verify(pin_bytes(test_raw)["git_blob"] == "017fe5d9983a0e7a984948d66ac2c91a16b26279", "existing tests unchanged")
verify(test_raw.count(b"#[test]") == 3, "three existing tests only")
patch = "".join(difflib.unified_diff(
    before.decode().splitlines(keepends=True), after.decode().splitlines(keepends=True),
    fromfile="a/" + proposal_path, tofile="b/" + proposal_path))
(ROOT / "PROMPT_FACTOR_TEST_LINKAGE_PROPOSAL.patch").write_text(patch)
save("PROPOSAL_SOURCE_IDENTITIES.json", {
    "preimage": {"path": proposal_path, **pin_bytes(before)},
    "candidate": {"path": "proposal/" + proposal_path, **pin_bytes(after)},
    "existing_tests": {"path": "codex-rs/hepta-kg/src/prompt_factor_tests.rs", **pin_bytes(test_raw)},
    "production_bytes_preserved": True, "existing_test_bodies_preserved": True,
    "applied": False, "compiled": False, "executed": False,
})
save("METADATA_VALIDATION.json", {
    "schema": "hepta-static-audit-batch11-metadata-validation-v1",
    "status": "PASS", "check_count": len(checks), "checks": checks,
    "source_count": 50, "source_bytes": 653560, "source_lines": 18015,
    "inherited_paths": 494, "new_paths": 50, "total_paths": 544,
    "metadata_only": True, "repository_code_executed": False,
    "tests_compiled": False, "tests_executed": False, "h_or_cloud_called": False,
    "scientific_package_modified": False, "ref_updated": False,
})
print(json.dumps({"status": "PASS", "checks": len(checks), "new_sources": 50,
                  "bytes": 653560, "lines": 18015, "cumulative_paths": 544,
                  "proposal_applied": False, "project_code_executed": False}))
