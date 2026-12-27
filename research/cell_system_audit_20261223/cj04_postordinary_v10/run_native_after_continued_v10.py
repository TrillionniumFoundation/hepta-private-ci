#!/usr/bin/env python3
"""Run the single explicitly ignored real-MEM fixture once, then inspect originals."""
from pathlib import Path
import sys

from confirmed_continued_ordinary_v10 import confirmed_ordinary
from nextest_records_v3 import run_tests
from validation_common_v3 import check, command, dump, execute, guard, read_json, require

TEST = "native::shared_sequence_real_mem_native_qualification"


def native(folder, request, source, env):
    confirmed_ordinary(folder, request)
    guard(folder, "BEFORE", request, source, env)
    root = Path(request["native_root"])
    require(root.parent == Path(request["task_root"]) and root.name == "native-original-v1" and
            not root.exists(), "one new original native evidence directory")
    artifacts = request["native_artifacts"]
    for key in ("library", "bridge"):
        check(artifacts[key]["path"], artifacts[key])
    protocol = read_json(request["static_protocol"]["path"])
    check(request["static_protocol"]["path"], request["static_protocol"])
    require(protocol["native"]["planned_success_totals"] ==
            {"f0": 16, "reader_forwards": 4, "vm": 0, "new_training": 0, "new_datasets": 0},
            "frozen native roster")
    require(artifacts["library"]["sha256"] == protocol["native"]["library_sha256"] and
            artifacts["bridge"]["sha256"] == protocol["native"]["bridge_sha256"], "native artifact mismatch")
    env = {**env, "HEPTA_SHARED_SEQUENCE_ROOT": str(root),
           "HEPTA_SHARED_SEQUENCE_LIBRARY": artifacts["library"]["path"],
           "HEPTA_SHARED_SEQUENCE_BRIDGE": artifacts["bridge"]["path"]}
    dump(folder / "NATIVE_CONTRACT.json", {"artifacts": artifacts, "root": str(root),
         "planned_f0": 16, "planned_reader_forwards": 4, "planned_vm": 0,
         "automatic_retry": False, "known_or_unknown_partial_outcomes_remain_original": True})
    argv = ["just", "test", "-p", "codex-hepta-agentd", "--test", "sequence_shared",
            "--locked", "--retries", "0", "--test-threads", "1", "--run-ignored", "only",
            "-E", "test(=" + TEST + ")"]
    checker = Path(request["task_root"]) / "verify_native_evidence_v1.py"
    try:
        run = run_tests(folder, "native-once", argv, request, env, [TEST.split("::")[-1]], True)
        output = folder / "INDEPENDENT_ARTIFACT_CHECK.json"
        command(folder, "verify-native-artifacts", [sys.executable, str(checker),
                "--root", str(root), "--output", str(output)], Path(request["task_root"]), env)
        result = read_json(output)
        require(result["status"] == "PASS_ARTIFACT_ONLY" and result["artifacts_unchanged"] is True and
                result["actual_f0_calls"] == 16 and result["actual_vm"] == 0, "artifact check failed")
        return {"composition_manifest": request["composition_manifest"], "run": run,
                "artifact_check": str(output), "actual_f0": 16, "actual_reader_forwards": 4,
                "actual_vm": 0, "scope": "fixed source/scorer/signer fixtures; no independent task reward"}
    except BaseException:
        if root.exists():
            command(folder, "partial-census-artifacts", [sys.executable, str(checker),
                    "--root", str(root), "--output", str(folder / "PARTIAL_CENSUS.json"), "--partial"],
                    Path(request["task_root"]), env)
        raise
    finally:
        guard(folder, "AFTER", request, source, env)
        for key in ("library", "bridge"):
            check(artifacts[key]["path"], artifacts[key])


if __name__ == "__main__":
    execute("native", native)
