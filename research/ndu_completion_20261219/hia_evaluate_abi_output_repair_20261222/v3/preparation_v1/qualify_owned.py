"""Run only the fixed 31-method fake-process regression in a verified complete tree."""
import time
STARTED = time.monotonic_ns()
DEADLINE = time.monotonic() + 120
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

ROOT = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3")
if len(sys.argv) != 3:
    raise SystemExit("expected execution-binding and actual-materialization RESULT SHA256")
raw_binding = (ROOT / "preparation_v1/EXECUTION_BINDINGS.json").read_bytes()
if sha256(raw_binding).hexdigest() != sys.argv[1]:
    raise SystemExit("execution binding identity mismatch")
binding = json.loads(raw_binding)
for name, pin in binding["files"].items():
    path = ROOT / name
    if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != pin["sha256"]:
        raise SystemExit("pre-import qualification identity mismatch: " + name)
sys.path.insert(0, str(ROOT / "preparation_v1"))
from byte_inputs import (COMMIT, PYTHON, METADATA_LIMIT, require, check_time,
    write_json, file_identity, source_identities, tree_identities)
from owned_command import run

TREE = ROOT / "isolated_checkout_v1"
MAT = ROOT / "materialization_v1"
OUTPUT = ROOT / "qualification_run_v2"


def read_pinned(path, expected, deadline):
    before = file_identity(path, deadline, METADATA_LIMIT)
    require(before == expected, "actual_materialization_input_identity")
    raw = path.read_bytes()
    require(len(raw) == expected["bytes"] and sha256(raw).hexdigest() == expected["sha256"],
            "materialization_read_bytes")
    require(file_identity(path, deadline, METADATA_LIMIT) == before, "materialization_read_stable")
    return json.loads(raw)


def tree_summary(expected, deadline):
    actual = tree_identities(TREE, expected, deadline)
    raw = json.dumps(actual, sort_keys=True, separators=(",", ":")).encode()
    return {"files": len(actual), "bytes": sum(row["bytes"] for row in actual.values()),
            "all_actual_identities_sha256": sha256(raw).hexdigest(), "all_files_compared": True}


def main():
    started = STARTED
    deadline = DEADLINE
    OUTPUT.mkdir(mode=0o700)
    result = {"schema": "ndu.hia.whole-tree-isolated-qualification.v2",
        "passed": False, "parent_commit": COMMIT, "first_error": None,
        "binding_sha256": sys.argv[1], "actual_materialization_sha256": sys.argv[2],
        "planned_methods": 31, "planned_external_Core_Native_HIA_calls": 0}
    before = expected = receipt_pin = materialized = None
    try:
        require(Path(sys.executable).resolve() == PYTHON, "fixed_qualification_python")
        before = source_identities(binding, deadline)
        result["source_identities_before"] = before
        receipt_pin = file_identity(MAT / "RESULT.json", deadline, METADATA_LIMIT)
        require(receipt_pin["sha256"] == sys.argv[2], "root_bound_actual_materialization")
        materialized = read_pinned(MAT / "RESULT.json", receipt_pin, deadline)
        require(materialized["passed"] is True and materialized["parent_commit"] == COMMIT
                and materialized["binding_sha256"] == sys.argv[1]
                and materialized["tree_root"] == str(TREE)
                and materialized["source_identities_before"] == materialized["source_identities_after"],
                "full_materialization_admitted")
        expected = read_pinned(MAT / "PATCHED_TREE_MANIFEST.json", materialized["patched_manifest"], deadline)
        require(len(expected) == materialized["patched_files"], "complete_materialized_inventory")
        result["whole_tree_before"] = tree_summary(expected, deadline)
        logs, temp = OUTPUT / "commands", OUTPUT / "tmp"
        logs.mkdir(mode=0o700)
        temp.mkdir(mode=0o700)
        child = run([str(PYTHON), "-I", "-S", "-B", str(ROOT / "tests_v1/run_isolated.py"),
            str(TREE), str(ROOT / "tests_v1")], TREE,
            {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "TMPDIR": str(temp)},
            logs, "fixed_31_methods", deadline, 4 * 1024 ** 2, stderr_limit=4 * 1024 ** 2)
        result["child_actual"] = child["receipt"]
        records = child["stdout"].splitlines()
        require(len(records) == 1, "one_complete_child_summary")
        summary = json.loads(records[0])
        result["child_summary"] = summary
        require(summary["passed"] is True and summary["methods"] == 31
                and summary["errors"] == summary["failures"] == summary["skipped"] == 0
                and summary["source_identities_equal"] is True and summary["pinned_inputs"] == 13,
                "all_31_methods_success")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        try:
            require(before is not None and expected is not None, "prechecks_completed_for_final_comparison")
            result["whole_tree_after"] = tree_summary(expected, deadline)
            result["source_identities_after"] = source_identities(binding, deadline)
            require(result["whole_tree_before"] == result["whole_tree_after"]
                    and before == result["source_identities_after"], "whole_tree_and_entry_unchanged")
            require(file_identity(MAT / "RESULT.json", deadline, METADATA_LIMIT) == receipt_pin
                    and file_identity(MAT / "PATCHED_TREE_MANIFEST.json", deadline, METADATA_LIMIT)
                    == materialized["patched_manifest"], "materialization_evidence_unchanged")
        except BaseException as exc:
            error = {"type": type(exc).__name__, "message": str(exc)}
            result["first_error"] = result["first_error"] or error
            result["final_identity_error"] = error
            result["passed"] = False
    result["elapsed_ns_before_result"] = time.monotonic_ns() - started
    write_json(OUTPUT / "RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "methods": result.get("child_summary", {}).get("methods"),
                     "result": str(OUTPUT / "RESULT.json")}, sort_keys=True), flush=True)
    check_time(deadline)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
