#!/usr/bin/env python3
"""One exact Cargo build, only after the root's source/tool/runner-bound GO."""
from pathlib import Path
import runpy
import traceback
C = runpy.run_path(str(Path(__file__).with_name("common_b2.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def main():
    observed_start = time.monotonic_ns()
    observer_boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    observer_namespace = os.readlink("/proc/self/ns/time")
    before = guards()
    tools = require_tools()
    go = root_go("ROOT_BUILD_GO_B2.json", "build")
    require(go["shared_target_release_confirmed"] is True, "root-confirmed target handoff; A1 first")
    limits = cgroup_limits(4 * 1024 * 1024 * 1024, 2)
    require(not (EVIDENCE / "BUILD_B2.BEGIN.json").exists(), "no retry or duplicate build")
    command = run("BUILD_B2", BUILD)
    after = None
    error = None
    binary = None
    original_binary = None
    try:
        after = guards()
        require(command["returncode"] == 0, "original compiler returned nonzero")
        actual = TARGET / "debug/examples/learn_r1_a2"
        data = read(actual, 512 * 1024 * 1024)
        original_binary = {"path": str(actual), **identity(data)}
        retained = EVIDENCE / "binary/learn_r1_a2"
        write(retained, data)
        retained.chmod(0o700)
        binary = {"path": str(retained), **identity(read(retained, 512 * 1024 * 1024))}
        require(binary["sha256"] == original_binary["sha256"], "exact isolated executable copy")
    except BaseException:
        error = traceback.format_exc()
    result = {"schema": "hepta.research.har.a2-build.b2",
              "status": "SUCCEEDED" if error is None else "FAILED",
              "source_manifest_sha256": SOURCE_SHA, "product_head": HEAD, "product_tree": TREE,
              "runner_manifest_sha256": runner_guard(), "command": BUILD, "cwd": str(ROOT / "codex-rs"),
              "actual_environment": tools, "actual_cgroup_limits": limits,
              "source_before": before, "source_after": after, "error": error,
              "binary": binary, "original_target_binary": original_binary,
              "returncode": command["returncode"], "original_command_receipt": command,
              "raw_stdout": str(EVIDENCE / "BUILD_B2.stdout.log"),
              "raw_stderr": str(EVIDENCE / "BUILD_B2.stderr.log"),
              "cargo_build_attempts": 1, "automatic_retry": False,
              "reader_calls": 0, "native_calls": 0, "dataset_rows": 0, "training_updates": 0}
    save(EVIDENCE / "BUILD_RESULT_B2.json", result)
    print(json.dumps({"path": str(EVIDENCE / "BUILD_RESULT_B2.json"), "status": result["status"],
                      **identity(read(EVIDENCE / "BUILD_RESULT_B2.json"))}), flush=True)
    observed_end = time.monotonic_ns()
    save(EVIDENCE / "BUILD_OBSERVED_INTERVAL_B2.json", {
        "schema": "hepta.research.har.a2-build-observed-interval.b2",
        "original_monotonic_start_ns": observed_start,
        "actual_monotonic_end_ns": observed_end,
        "observed_elapsed_ns": observed_end - observed_start,
        "clock_id": "CLOCK_MONOTONIC|" + observer_boot + "|" + observer_namespace,
        "scope": "guards, actual build, binary identity/copy and BUILD_RESULT retention",
        "bootstrap_before_main_included": False,
        "final_interval_receipt_write_included": False,
        "full_historical_total_active_ns": None,
        "physical_bytes_written": None,
        "is_nested_with_original_cargo_command": True,
        "do_not_add_nested_timers": True,
        "engineering_stage": "new B2 research-binary build",
        "returncode": command["returncode"],
    })
    require(error is None, "one build failed; original compiler logs and result retained")

if __name__ == "__main__":
    main()
