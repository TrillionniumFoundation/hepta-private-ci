"""Create byte-only metadata for the static TaskFlow recovery proposal.

Does not import, parse, compile, or execute any Rust/project source.
All writes are within this isolated proposal directory.
"""

import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
TREE_FILE = (
    BASE
    / "main_bbe2_remaining_source_audit_v1"
    / "batch_08_objective_artifact_plasticity_9b849"
    / "RECOVERY_INPUTS/FULL_TREE_9B849.json"
)
FIXED = "9b849ab60cb26677831b3fcac409317093e9585e"
TREE = "87bc796d1993c52fb13ebd1a45edd7b0cc446af2"
CHECKS = []


def need(condition, label):
    if not condition:
        raise ValueError(label)
    CHECKS.append(label)


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def identity(path):
    data = path.read_bytes()
    return {
        "bytes": len(data),
        "lines": len(data.splitlines()),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob": git_blob(data),
    }


def write_new_or_identical(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError("different existing metadata: " + path.name)
    else:
        with path.open("xb") as handle:
            handle.write(data)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def replace_one(text, before, after):
    need(text.count(before) == 1, "unique preimage fragment: " + before[:72])
    return text.replace(before, after)


tree_bytes = TREE_FILE.read_bytes()
need(git_blob(tree_bytes) == "dd2065c4d76fe919e0f649046336ae1fd76b380a", "fixed tree byte identity")
tree_data = json.loads(tree_bytes)
need(tree_data["commit"] == FIXED, "fixed tree commit")
need(tree_data["root_tree"] == TREE, "fixed root tree")
tree = {row["path"]: row for row in tree_data["entries"]}
need(len(tree) == len(tree_data["entries"]), "tree paths unique")

preimages = json.loads((ROOT / "PREIMAGES.json").read_text())
need(preimages["fixed_commit"] == FIXED, "preimage fixed commit")
old_rows = {row["repo_path"]: row for row in preimages["entries"]}
need(len(old_rows) == 5, "five original target files")
new_relative = "codex-rs/hepta-automation/src/taskflow_kernel_tests.rs"
need(new_relative not in tree, "new unit module absent in fixed tree")
expected_paths = set(old_rows) | {new_relative}
actual_paths = {
    str(path.relative_to(ROOT / "proposed"))
    for path in (ROOT / "proposed").rglob("*")
    if path.is_file()
}
need(actual_paths == expected_paths, "exact six proposed paths")

changes = []
patch_parts = []
for rel in sorted(expected_paths):
    proposed_path = ROOT / "proposed" / rel
    new = proposed_path.read_bytes()
    need(new.endswith(b"\n"), "newline: " + rel)
    need(b"\r" not in new, "LF text: " + rel)
    if rel in old_rows:
        pin = old_rows[rel]
        old = (ROOT / "original" / rel).read_bytes()
        original_identity = identity(ROOT / "original" / rel)
        for key in ("bytes", "lines", "sha256", "git_blob"):
            need(original_identity[key] == pin[key], "original " + key + ": " + rel)
        need(tree[rel]["sha"] == pin["git_blob"], "tree blob: " + rel)
        need(tree[rel]["size"] == pin["bytes"], "tree bytes: " + rel)
        need(Path(pin["source_path"]).read_bytes() == old, "accepted source untouched: " + rel)
        need(old != new, "actual change: " + rel)
        old_text = old.decode()
        new_text = new.decode()
        if rel.endswith("/src/automation_taskflow.rs"):
            expected = replace_one(
                old_text,
                ".is_some_and(|generation| lease.lease_generation > generation)",
                ".is_some_and(|generation| current_fence.generation > generation)",
            )
            need(new_text == expected, "only encoded-generation comparison changed")
        elif rel.endswith("/src/taskflow.rs"):
            before = """              AND o.attempt = a.attempt
             WHERE a.owner_agent_id = ? AND a.run_id = ?
               AND (o.observation IS NULL OR o.observation != 'proven_absent')"""
            after = """              AND o.attempt = a.attempt
             LEFT JOIN taskflow_effect_dispatch_reconciliations r
               ON r.owner_agent_id = a.owner_agent_id
              AND r.run_id = a.run_id
              AND r.step_id = a.step_id
              AND r.attempt = a.attempt
             WHERE a.owner_agent_id = ? AND a.run_id = ?
               AND (COALESCE(r.observation, o.observation) IS NULL
                    OR COALESCE(r.observation, o.observation) != 'proven_absent')"""
            need(new_text == replace_one(old_text, before, after), "only effective-observation query changed")
        elif rel.endswith("/src/taskflow_kernel.rs"):
            before = "TaskFlowRunState::Queued | TaskFlowRunState::Running"
            after = (
                "TaskFlowRunState::Queued\n"
                "                    | TaskFlowRunState::Running\n"
                "                    | TaskFlowRunState::Indeterminate"
            )
            need(old_text.count(before) == 2, "two replay branch fragments")
            expected = old_text.replace(before, after)
            expected = replace_one(
                expected,
                "provider-absence requeue requires queued or running state",
                "provider-absence requeue requires queued, running, or indeterminate state",
            )
            expected = replace_one(
                expected,
                "provider-absence cancellation requires queued or running state",
                "provider-absence cancellation requires queued, running, or indeterminate state",
            )
            expected += '\n#[cfg(test)]\n#[path = "taskflow_kernel_tests.rs"]\nmod tests;\n'
            need(new_text == expected, "only replay domain/messages/test declaration changed")
        else:
            need(new.startswith(old), "existing tests unchanged byte prefix: " + rel)
            suffix = new[len(old):].decode()
            need(suffix.count("#[tokio::test]") == 1, "one appended integration regression: " + rel)
        original = original_identity
    else:
        old = b""
        original = None
        need(new.count(b"#[tokio::test]") == 1, "one qualification unit test with two transitions")
        need(b"for cancel in [false, true]" in new, "two absence replay cases")
        need(b"sqlx::" not in new, "unit fixture uses real writer without direct row fabrication")

    diff = "".join(
        difflib.unified_diff(
            old.decode().splitlines(keepends=True),
            new.decode().splitlines(keepends=True),
            fromfile="a/" + rel if original else "/dev/null",
            tofile="b/" + rel,
        )
    )
    need(bool(diff), "nonempty diff: " + rel)
    patch_parts.append(diff)
    changes.append({
        "repo_path": rel,
        "kind": "modified" if original else "added",
        "original": original,
        "proposed": identity(proposed_path),
    })

patch = "".join(patch_parts).encode()
write_new_or_identical(ROOT / "PATCH.diff", patch)
write_new_or_identical(
    ROOT / "CHANGES.json",
    json_bytes({
        "schema": "hepta.automation.taskflow-recovery.changes.v1",
        "source_commit": FIXED,
        "source_tree": TREE,
        "files": changes,
        "patch": {
            "bytes": len(patch),
            "sha256": hashlib.sha256(patch).hexdigest(),
            "git_blob": git_blob(patch),
        },
        "project_execution": False,
        "tests_executed": False,
    }),
)

context_map = {
    "AGENTS.md": "AGENTS.md",
    "Cargo.toml": "codex-rs/hepta-automation/Cargo.toml",
    "BUILD.bazel": "codex-rs/hepta-automation/BUILD.bazel",
    "lib.rs": "codex-rs/hepta-automation/src/lib.rs",
    "justfile": "justfile",
}
contexts = []
for name, rel in context_map.items():
    path = ROOT / "context" / name
    row = identity(path)
    need(row["git_blob"] == tree[rel]["sha"], "context fixed blob: " + rel)
    need(row["bytes"] == tree[rel]["size"], "context fixed size: " + rel)
    contexts.append({"repo_path": rel, "local_path": str(path), **row})

read_relatives = {
    "effect_dispatch_ledger.rs": [(159, 241)],
    "authorized_effect.rs": [(663, 714), (1131, 1179), (1373, 1460)],
    "lifecycle.rs": [(311, 405)],
    "store.rs": [(514, 645)],
    "scheduler.rs": [(147, 225)],
    "taskflow_step.rs": [(516, 710)],
}
b27_sources = (
    BASE / "main_bbe2_remaining_source_audit_v1"
    / "batch_27_taskflow_memory_actual_consumers_9b849/sources"
)
for name, ranges in read_relatives.items():
    rel = "codex-rs/hepta-automation/src/" + name
    path = b27_sources / rel
    row = identity(path)
    need(row["git_blob"] == tree[rel]["sha"], "context accepted source: " + rel)
    need(row["bytes"] == tree[rel]["size"], "context accepted size: " + rel)
    contexts.append({
        "repo_path": rel,
        "local_path": str(path),
        **row,
        "purpose_ranges": ranges,
        "new_whole_source_credit": 0,
        "basis": "previous accepted B27 full-file review; supplemental patch-context reads",
    })
write_new_or_identical(
    ROOT / "CONTEXT_IDENTITIES.json",
    json_bytes({
        "schema": "hepta.automation.taskflow-recovery.context.v1",
        "source_commit": FIXED,
        "entries": contexts,
        "new_semantic_coverage_credit": 0,
    }),
)

result = {
    "schema": "hepta.automation.taskflow-recovery.metadata-result.v1",
    "status": "BYTE_AND_DELTA_VERIFIED_STATIC_PROPOSAL",
    "checks": len(CHECKS),
    "check_labels": CHECKS,
    "changed_paths": len(changes),
    "existing_preimages": len(old_rows),
    "new_unit_modules": 1,
    "default_new_test_functions": 2,
    "qualification_new_test_functions": 1,
    "planned_case_count": 5,
    "rust_execution": False,
    "rust_parse_ast_compile": False,
    "tests_executed": False,
    "H_calls": False,
    "refs_changed": False,
    "new_semantic_coverage_credit": 0,
}
write_new_or_identical(ROOT / "METADATA_CHECKS.json", json_bytes(result))
print(json.dumps({key: value for key, value in result.items() if key != "check_labels"}))
