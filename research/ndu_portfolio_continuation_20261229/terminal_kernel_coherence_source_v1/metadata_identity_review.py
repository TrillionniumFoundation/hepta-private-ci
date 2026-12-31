#!/usr/bin/env python3
"""Text/JSON/hash identity work only; never import or execute candidate code."""
from pathlib import Path
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
checks = []

def record(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append({"name": name, "pass": True})

def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest(),
        "lines": len(data.decode("utf-8").splitlines()),
    }

def text(relative):
    return (ROOT / relative).read_text(encoding="utf-8")

def write_json(relative, value):
    (ROOT / relative).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

basis_bytes = (ROOT / "basis/D2_CONTROLLER_PACKET_V1.json").read_bytes()
record("exact immutable prerequisite packet", identity(basis_bytes)["git_blob"] == "f65d3c2d550409ca2e0021c4f64c5a3762309226")
basis = json.loads(basis_bytes)
record("39 prerequisite members", basis["file_count"] == len(basis["files"]) == 39)
members = {item["path"]: item for item in basis["files"]}
record("unique prerequisite member paths", len(members) == 39)
for item in basis["files"]:
    actual = identity(item["content"].encode("utf-8"))
    for key in ("bytes", "sha256", "git_blob", "lines"):
        record("prerequisite " + item["path"] + " " + key, item[key] == actual[key])

before_rel = "before/codex-rs/hepta-bellman-operator/src/lib.rs"
after_rel = "after/codex-rs/hepta-bellman-operator/src/lib.rs"
expected_before = members["basis/occupancy/after/lib.rs"]["content"] + "\n" + members["LIB_EXPORTS.fragment"]["content"]
record("derived before lib exact composition", text(before_rel) == expected_before)
record("after lib exact append only", text(after_rel) == expected_before + "\n" + text("LIB_EXPORTS.fragment"))
src_prefix = "overlay/codex-rs/hepta-bellman-operator/src/"
sources = [
    "research_terminal_kernel.rs",
    "research_terminal_kernel_driver.rs",
    "research_terminal_kernel_check.rs",
    "research_terminal_kernel_tests.rs",
    "research_terminal_kernel_test_fixtures.rs",
]
source_text = {name: text(src_prefix + name) for name in sources}
contract = json.loads(text("INTEGRATION_CONTRACT_V1.json"))
record("new source count", len(sources) == contract["changes"]["new_rust_files"] == 5)
record("no production source contains NUL", all("\0" not in content for content in source_text.values()))
record("no production dynamic Vec allocation", all("Vec::" not in source_text[name] for name in sources[:3]))
record("explicit private root module", "mod research_terminal_kernel;" in text("LIB_EXPORTS.fragment"))
record("new root has independent test path", '#[path = "research_terminal_kernel_tests.rs"]' in source_text[sources[0]])
record("source execution declarations zero", all(value == 0 for value in contract["source_execution"].values()))
line_counts = {name: len(content.splitlines()) for name, content in source_text.items()}
record("all source files below 500 lines", max(line_counts.values()) < 500)
record("new Rust total 787", sum(line_counts.values()) == 787)
lib_added = len(text(after_rel).splitlines()) - len(text(before_rel).splitlines())
record("lib added lines 11", lib_added == 11)
record("total code delta 798", sum(line_counts.values()) + lib_added == 798)
groups = {
    "api_and_driver": line_counts[sources[0]] + line_counts[sources[1]],
    "integer_check": line_counts[sources[2]],
    "independent_tests_and_fixtures": line_counts[sources[3]] + line_counts[sources[4]],
}
record("all logical source groups below 500", all(value < 500 for value in groups.values()))
record("group line contract exact", groups == {group["name"]: group["lines"] for group in contract["source_groups"]})
names = re.findall(r"(?m)^fn ([a-z_][a-z0-9_]*)\(", source_text["research_terminal_kernel_tests.rs"])
plan = contract["qualification"]
record("14 unique test function names", len(names) == len(set(names)) == plan["test_functions"] == 14)
record("exact qualification named functions", set(names) == {item["name"] for item in plan["items"]})
for item_key, total_key in (("wrapper_entries", "wrapper_entries"), ("controller_started", "controller_started"), ("controller_completed", "controller_completed")):
    record("qualification arithmetic " + total_key, sum(item[item_key] for item in plan["items"]) == plan[total_key])
record("planned wrapper outcome accounting", plan["wrapper_entries"] == plan["wrapper_success"] + plan["wrapper_failure"])
record("planned failures accounting", plan["wrapper_failure"] == plan["failures_before_controller"] + plan["failures_in_controller"])
record("planned child failure accounting", plan["controller_started"] - plan["controller_completed"] == plan["failures_in_controller"])

target_prefix = "codex-rs/hepta-bellman-operator/src/"
before = {target_prefix + "lib.rs": text(before_rel)}
after = {target_prefix + "lib.rs": text(after_rel)}
after.update({target_prefix + name: content for name, content in source_text.items()})
patch_parts = []
for path in sorted(after):
    old = before.get(path, "")
    new = after[path]
    patch_parts.extend(difflib.unified_diff(
        old.splitlines(keepends=True), new.splitlines(keepends=True),
        fromfile="a/" + path if path in before else "/dev/null", tofile="b/" + path,
    ))
patch = "".join(patch_parts)
(ROOT / "SOURCE_PATCH.diff").write_text(patch, encoding="utf-8")

# Reconstruct complete before/after texts in memory; this is not code execution.
lines = patch.splitlines(keepends=True)
reconstructed = {}
index = 0
while index < len(lines):
    record("diff starts with before header " + str(index), lines[index].startswith("--- "))
    old_name = lines[index][4:].strip()
    index += 1
    record("diff after header " + str(index), lines[index].startswith("+++ b/"))
    path = lines[index][6:].strip()
    index += 1
    old_lines = before.get(path, "").splitlines(keepends=True)
    record("diff before name " + path, old_name == ("a/" + path if path in before else "/dev/null"))
    output = []
    cursor = 0
    while index < len(lines) and lines[index].startswith("@@ "):
        header = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n", lines[index])
        record("diff hunk syntax " + path + " " + str(index), header is not None)
        old_start = int(header[1])
        old_count = int(header[2] or "1")
        new_start = int(header[3])
        new_count = int(header[4] or "1")
        position = old_start - 1 if old_count else old_start
        record("diff forward before position " + path, cursor <= position <= len(old_lines))
        output.extend(old_lines[cursor:position])
        cursor = position
        record("diff after position " + path, len(output) == (new_start - 1 if new_count else new_start))
        removed = added = 0
        index += 1
        while index < len(lines) and not lines[index].startswith(("--- ", "@@ ")):
            line = lines[index]
            if line[0] in " -":
                record("diff source context " + path + " " + str(index), cursor < len(old_lines) and old_lines[cursor] == line[1:])
                cursor += 1
                removed += 1
            if line[0] in " +":
                output.append(line[1:])
                added += 1
            record("diff legal line prefix " + str(index), line[0] in " +-")
            index += 1
        record("diff hunk sizes " + path, (removed, added) == (old_count, new_count))
    output.extend(old_lines[cursor:])
    reconstructed[path] = "".join(output)
record("full patch reconstruction exact", reconstructed == after)
record("six changed target paths", len(after) == 6)

changes = []
for path in sorted(after):
    old_identity = identity(before[path].encode("utf-8")) if path in before else None
    changes.append({
        "path": path, "change": "append_only" if path in before else "new_file",
        "before": old_identity, "after": identity(after[path].encode("utf-8")),
        "before_source": before_rel if path in before else None,
        "after_source": after_rel if path in before else src_prefix + path.rsplit("/", 1)[1],
    })
candidate = {
    "schema": "hepta.terminal-kernel.source-candidate.v1",
    "status": "SOURCE_ONLY_ROOT_REVIEW_REQUIRED",
    "prerequisite_packet": identity(basis_bytes),
    "base_commit": basis["base_commit"],
    "baseline_kind": "derived occupancy lib plus exact D2 export fragment; no observed-HEAD claim",
    "changes": changes,
    "source_patch": identity(patch.encode("utf-8")),
    "new_rust_line_counts": line_counts,
    "logical_groups": groups,
    "source_execution": contract["source_execution"],
}
write_json("SOURCE_CANDIDATE_V1.json", candidate)
inventory = []
for path in sorted(ROOT.rglob("*")):
    if path.is_file() and path.name not in {
        "METADATA_VALIDATION_V1.json", "SOURCE_FREEZE_V1.json", "COMPLETE_PACKET_V1.json",
        "BLOB_MAP_V1.json", "IMMUTABLE_READBACK_V1.json",
    }:
        inventory.append({"path": path.relative_to(ROOT).as_posix(), **identity(path.read_bytes())})
report = {
    "schema": "hepta.terminal-kernel.metadata-review.v1",
    "status": "TEXT_METADATA_CHECKS_PASS_NOT_COMPILATION_OR_TESTS",
    "checks_count": len(checks),
    "checks": checks,
    "prerequisite_member_count": len(members),
    "inventory": inventory,
    "source_execution": contract["source_execution"],
    "qualification_execution": {"test_functions": 0, "wrapper_entries": 0, "controller_started": 0, "controller_completed": 0},
}
write_json("METADATA_VALIDATION_V1.json", report)
print(json.dumps({
    "status": report["status"], "metadata_checks": len(checks),
    "prerequisite_identity": identity(basis_bytes),
    "new_rust_lines": sum(line_counts.values()), "lib_added_lines": lib_added,
    "patch_targets": len(after), "qualification_plan": {
        key: plan[key] for key in ("test_functions", "wrapper_entries", "controller_started", "controller_completed")
    }, "source_execution": contract["source_execution"],
}, ensure_ascii=False))
