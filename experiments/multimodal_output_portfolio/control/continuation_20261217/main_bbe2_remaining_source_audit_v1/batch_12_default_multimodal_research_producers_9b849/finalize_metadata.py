"""Metadata only: validate exact immutable source bytes, read coverage, and semantic metadata.
No project import, AST, compiler, Rust/Torch execution, H/cloud operation, or ref update.
"""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_12_default_multimodal_research_producers_9b849")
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
verify(len(old) == SPEC["expected"]["prior_paths"], "544 prior paths")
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

verify(sum(item["bytes"] for item in identities) == SPEC["expected"]["new_bytes"], "1268346 source bytes")
verify(sum(item["lines"] for item in identities) == SPEC["expected"]["new_lines"], "34148 source lines")
verify(classes == {"implementation_candidate": 45, "test_or_test_support_source": 5}, "45 implementation 5 tests")
verify(hepta_classes == {}, "no new Hepta-prefix source credits")
failed = [segment for segment in SPEC["read_segments"] if not segment["complete"]]
verify(len(failed) == 2 and {segment["read_id"] for segment in failed} == {"b12r035", "b12r065"} and all(segment["truncated_display"] for segment in failed),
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
verify(len(current) == len({item["path"] for item in current}) == 594, "594 unique cumulative paths")
coverage = {
    "schema": "hepta-fixed-tree-semantic-coverage-batch12-v1",
    "source_commit": SPEC["source_commit"], "source_tree": SPEC["source_tree"],
    "prior_coverage_git_blob": SPEC["prior_coverage_git_blob"],
    "same_blob_inherited_count": len(inherited), "new_full_read_count": len(new_records),
    "new_full_lines": 34148, "new_full_bytes": 1268346,
    "new_class_counts": classes, "new_hepta_class_counts": hepta_classes,
    "new_full_read_files": new_records, "current_reviewed_path_count": len(current),
    "current_reviewed_files": current,
    "remaining_repository_class_counts": remaining, "remaining_hepta_class_counts": remaining_hepta,
    "hepta_directory_counts": directory_counts,
    "scope": "544 inherited exact-blob full semantic reads plus 50 entirely read sources. Class counts inherit the frozen prior inventory on the same complete tree; no fresh classification census. Original48-file selection remains immutable; actual Session constructor and audio preparation are two explicit necessary additions. All50 paths are outside Hepta-prefix directories, so those residual counts remain unchanged. Full static reading does not imply runtime integration or executed tests. Both truncated displays are retained without credit and replaced by bounded complete reads. No project imports, AST, compilation, tests, science, H/cloud, or Git ref changes.",
    "repository_code_executed": False, "tests_executed": False, "ref_updated": False,
}
save("CURRENT_COVERAGE.json", coverage)
save("SOURCE_IDENTITIES.json", {"count": 50, "bytes": 1268346, "lines": 34148, "records": identities})
save("SOURCE_READ_NOTES.json", {"source_commit": SPEC["source_commit"], "notes": SPEC["notes"]})
save("READ_SEGMENTS.json", {"segments": SPEC["read_segments"], "truncated_reads_receive_credit": False})

save("METADATA_VALIDATION.json", {
    "schema": "hepta-static-audit-batch12-metadata-validation-v1",
    "status": "PASS", "check_count": len(checks), "checks": checks,
    "source_count": 50, "source_bytes": 1268346, "source_lines": 34148,
    "inherited_paths": 544, "new_paths": 50, "total_paths": 594,
    "metadata_only": True, "repository_code_executed": False,
    "tests_compiled": False, "tests_executed": False, "h_or_cloud_called": False,
    "scientific_package_modified": False, "ref_updated": False,
})
print(json.dumps({"status": "PASS", "checks": len(checks), "new_sources": 50,
                  "bytes": 1268346, "lines": 34148, "cumulative_paths": 594,
                  "project_code_executed": False}))
