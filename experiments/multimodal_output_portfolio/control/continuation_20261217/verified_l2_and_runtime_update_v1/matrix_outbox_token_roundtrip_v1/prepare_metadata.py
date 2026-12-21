#!/usr/bin/env python3
"""Validate immutable repair text and generate a patch; never execute project code."""
import difflib
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/matrix_outbox_token_roundtrip_v1")
TREE = pathlib.Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/main_bbe2_remaining_source_audit_v1/batch_08_objective_artifact_plasticity_9b849/RECOVERY_INPUTS/FULL_TREE_9B849.json")
INPUT_SHA = "4573c0d94443dfed00fee202e05a48a3922b0b0506c703a79920c43a3988fb3d"
TREE_GIT = "dd2065c4d76fe919e0f649046336ae1fd76b380a"
checks = 0


def need(value, label):
    global checks
    checks += 1
    if not value:
        raise ValueError(label)


def identity(data):
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
    }


def exact_read(path, expected_git, expected_bytes=None, expected_sha=None):
    data = pathlib.Path(path).read_bytes()
    pin = identity(data)
    need(pin["git_blob"] == expected_git, "Git identity " + str(path))
    if expected_bytes is not None:
        need(pin["bytes"] == expected_bytes, "length " + str(path))
    if expected_sha is not None:
        need(pin["sha256"] == expected_sha, "SHA " + str(path))
    return data


def write_new(name, data):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(path.read_bytes() == data, "existing output differs " + name)
    else:
        with path.open("xb") as handle:
            handle.write(data)
    need(path.read_bytes() == data, "output readback " + name)
    return {"file": name, **identity(data)}


def reconstruct(before, diff):
    """Apply only generated unified-text hunks in memory, not to a checkout."""
    original = before.splitlines(keepends=True)
    lines = diff.splitlines(keepends=True)
    need(len(lines) >= 3 and lines[0].startswith("--- ") and lines[1].startswith("+++ "), "diff headers")
    output = []
    position = 0
    cursor = 2
    while cursor < len(lines):
        match = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n", lines[cursor])
        need(match is not None, "hunk header")
        old_start = int(match.group(1))
        old_count = int(match.group(2) or 1)
        new_count = int(match.group(4) or 1)
        target = old_start - 1 if old_count else old_start
        need(position <= target <= len(original), "hunk position")
        output.extend(original[position:target])
        position = target
        cursor += 1
        consumed = produced = 0
        while cursor < len(lines) and not lines[cursor].startswith("@@ "):
            line = lines[cursor]
            marker = line[0]
            value = line[1:]
            if marker in (" ", "-"):
                need(position < len(original) and original[position] == value, "exact hunk preimage")
                position += 1
                consumed += 1
            else:
                need(marker == "+", "diff line marker")
            if marker in (" ", "+"):
                output.append(value)
                produced += 1
            cursor += 1
        need((consumed, produced) == (old_count, new_count), "hunk counts")
    output.extend(original[position:])
    return "".join(output)


def main():
    raw_input = (ROOT / "INPUTS.json").read_bytes()
    need(hashlib.sha256(raw_input).hexdigest() == INPUT_SHA, "frozen input document")
    inputs = json.loads(raw_input)
    tree = json.loads(exact_read(TREE, TREE_GIT))
    need(tree["commit"] == inputs["source_commit"], "fixed commit")
    need(tree["root_tree"] == inputs["source_tree"], "fixed tree")
    leaves = {row["path"]: row for row in tree["entries"] if row["type"] == "blob"}
    source = inputs["changed_paths"][0]
    new_test = inputs["changed_paths"][1]
    need(leaves[source["path"]]["sha"] == source["preimage_git"], "production tree preimage")
    need(new_test["path"] not in leaves, "test path absent in original tree")
    before = exact_read(ROOT / source["preimage"], source["preimage_git"]).decode()
    after = exact_read(ROOT / source["postimage"], source["postimage_git"]).decode()
    test = exact_read(ROOT / new_test["postimage"], new_test["postimage_git"]).decode()
    replacements = json.loads(exact_read(ROOT / "TEXT_REPLACEMENTS.json", "42ada26f9c1ae8746f8daf865668f4e1c7623781"))
    rebuilt = before
    for replacement in replacements:
        need(rebuilt.count(replacement["before"]) == 1, "unique replacement " + replacement["id"])
        rebuilt = rebuilt.replace(replacement["before"], replacement["after"], 1)
    need(after == rebuilt, "exactly the two intended production replacements")
    need([row["id"] for row in replacements] == ["F29-01", "F29-02"], "repair scope")

    context_pins = []
    for row in inputs["unchanged_context"]:
        data = exact_read(row["local_path"], row["git_blob"], row["bytes"])
        need(leaves[row["path"]]["sha"] == row["git_blob"], "context tree pin")
        context_pins.append({"path": row["path"], **identity(data)})
    refs = []
    for row in inputs["unchanged_source_references"]:
        data = exact_read(row["local_path"], row["git_blob"], row["bytes"], row["sha256"])
        need(leaves[row["path"]]["sha"] == row["git_blob"], "consumer tree pin")
        refs.append({"path": row["path"], **identity(data)})

    test_names = re.findall(r"#\[tokio::test\]\nasync fn ([a-z0-9_]+)\(", test)
    need(test_names == [
        "waiting_edit_does_not_displace_an_independent_due_message_after_reopen",
        "retrying_root_keeps_its_edit_idle_and_root_failure_still_terminalizes_it",
        "v2_opaque_tokens_roundtrip_through_checkpoint_and_cold_recovery",
        "opaque_cursor_boundaries_and_exact_checkpoint_fences_remain_enforced",
    ], "four normal regression definitions")
    for forbidden in ["#[ignore", ".expect(", ".unwrap(", "std::process", "set_var(", "sqlx::query"]:
        need(forbidden not in test, "no added prohibited test shortcut " + forbidden)
    need(test.count(".apply_sync_decision_v2(") == 1, "one typed fixture delegate")
    need("async fn commit(" in test and "async fn checkpoint(" in test, "typed fixture reuse")
    need("matrix_sendable_outbox_v2 AS outbox" in after, "same sendable view")
    need("matrix_dispatch_legacy_content_holds AS hold" in after, "same legacy hold")
    need("LogicalStreamDependency::Waiting => continue" in after, "final original helper retained")
    need("root_message.state IN ('pending', 'in_flight', 'retry_scheduled')" in replacements[0]["after"], "waiting-only states")
    need("current_txn.revision != root_txn.revision" in replacements[0]["after"], "root itself remains eligible")
    need("NOT EXISTS" in replacements[0]["after"], "missing lineage is not inner-joined out of candidates")
    need("sync_v2_tombstone::valid_sync_token(value)" in replacements[1]["after"], "existing V2 validator reused")
    predicate_path = next(row["local_path"] for row in inputs["unchanged_source_references"] if row["path"].endswith("/sync_v2_tombstone.rs"))
    predicate = pathlib.Path(predicate_path).read_text()
    need("pub(super) fn valid_sync_token" in predicate, "parent store can call existing helper")
    need("(b' '..=b'~').contains(&byte)" in predicate, "same inclusive token contract")
    store_cargo = (ROOT / "context/codex-rs/hepta-matrix-store/Cargo.toml").read_text()
    defs = (ROOT / "context/defs.bzl").read_text()
    need("autotests = false" not in store_cargo, "Cargo integration discovery retained")
    need('for test in native.glob(["tests/*.rs"], allow_empty = True):' in defs, "Bazel integration discovery retained")
    need('crate_root = test,' in defs, "Bazel uses discovered test source")
    need('expect_used = "deny"' in (ROOT / "context/codex-rs/Cargo.toml").read_text(), "workspace lint context")

    sections = []
    stats = []
    for path, old, new, old_git, new_git in [
        (source["path"], before, after, source["preimage_git"], source["postimage_git"]),
        (new_test["path"], "", test, None, new_test["postimage_git"]),
    ]:
        diff = "".join(difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile="a/" + path if old_git else "/dev/null",
            tofile="b/" + path,
        ))
        need(reconstruct(old, diff) == new, "diff reconstructs exact postimage")
        prefix = "diff --git a/" + path + " b/" + path + "\n"
        if old_git is None:
            prefix += "new file mode 100644\n"
        prefix += "index " + (old_git or "0" * 40) + ".." + new_git + (" 100644" if old_git else "") + "\n"
        sections.append(prefix + diff)
        added = sum(line.startswith("+") and not line.startswith("+++") for line in diff.splitlines())
        removed = sum(line.startswith("-") and not line.startswith("---") for line in diff.splitlines())
        stats.append({"path": path, "added_lines": added, "removed_lines": removed, "preimage_git": old_git, "postimage_git": new_git})
    patch_pin = write_new("PATCH.diff", "".join(sections).encode())
    result = {
        "schema": "hepta-f29-metadata-validation-v1",
        "normal": True,
        "checks": checks,
        "source_commit": inputs["source_commit"],
        "source_tree": inputs["source_tree"],
        "changed_files": stats,
        "new_tests_defined": test_names,
        "new_tests_executed": False,
        "context_pins": context_pins,
        "consumer_pins": refs,
        "patch": patch_pin,
        "project_source_import_or_execution": False,
        "SQL_execution": False,
        "Rust_parse_compile_format_or_test": False,
        "H_calls": 0,
        "git_refs_changed": False,
        "coverage_added": 0,
        "qualification_lease_owner_fence_UNKNOWN_semantics_not_relaxed": True,
    }
    result_pin = write_new("METADATA_VALIDATION.json", (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    print(json.dumps({"normal": True, "checks_before_output_readback": result["checks"], "checks_total": checks, "changed_files": stats, "patch": patch_pin, "validation": result_pin, "tests_executed": False}))


if __name__ == "__main__":
    main()
