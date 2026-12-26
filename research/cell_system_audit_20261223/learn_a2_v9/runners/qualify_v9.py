#!/usr/bin/env python3
"""One finite artificial qualification, including original-deadline postprocessing gates."""
from pathlib import Path
import runpy
import traceback
C = runpy.run_path(str(Path(__file__).with_name("common_v9.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def main():
    before = guards()
    require_tools()
    build_path = EVIDENCE / "BUILD_RESULT_V9.json"
    build_raw = read(build_path)
    build_sha = sha(build_raw)
    build = json.loads(build_raw)
    original_runner_sha = runner_guard()
    require(build["status"] == "SUCCEEDED" and build["source_manifest_sha256"] == SOURCE_SHA
            and build["runner_manifest_sha256"] == original_runner_sha
            and build["product_head"] == HEAD, "one successful exact build")
    binary = build["binary"]
    require(identity(read(binary["path"], 512 * 1024 * 1024)) == {
        key: binary[key] for key in ("bytes", "sha256", "git_blob")}, "actual retained executable")
    root_go("ROOT_QUALIFICATION_GO_V9.json", "qualification",
            {"build_result_sha256": build_sha, "binary_sha256": binary["sha256"]})
    limits = cgroup_limits(2 * 1024 * 1024 * 1024, 1)
    output = EVIDENCE / "artificial-qualification"
    require(not output.exists() and not TRANSPORT.exists(), "new output/socket roots; no retry")
    command = ["/usr/bin/python3", "-B", str(SOURCE / "qualification/qualify.py"),
               "--binary", binary["path"], "--binary-sha256", binary["sha256"],
               "--source-root", str(SOURCE), "--source-manifest", str(MANIFEST),
               "--source-manifest-sha256", SOURCE_SHA, "--build-receipt", str(build_path),
               "--build-receipt-sha256", build_sha,
               "--output", str(output), "--transport-root", str(TRANSPORT)]
    returned = run("QUALIFICATION_V9", command, cwd=SOURCE / "qualification")
    after = check = terminal = final_gate_ns = None
    error = None
    try:
        after = guards()
        check = load(output / "RESULT.json")
        terminal = load(output / "TERMINAL_DEADLINE_GATE.json")
        require(returned["returncode"] == 0 and check["status"] == terminal["status"] == "PASS",
                "complete finite qualification and post-RESULT terminal gate returned PASS")
        require(check["confirmed_reader_calls_from_original_checked_artifacts"] == 133
                and check["phase_checks_completed"] == 30
                and check["unverified_phase"] is None
                and check["active_or_unknown_process"] is None
                and check["native_calls"] == check["dataset_rows"] == check["training_updates"] == 0,
                "original finite roster and scope")
        require(check["original_deadline_ns"] - check["original_started_ns"] == 600_000_000_000
                and terminal["original_started_ns"] == check["original_started_ns"]
                and terminal["original_deadline_ns"] == check["original_deadline_ns"]
                and terminal["original_result_status"] == "PASS"
                and terminal["reader_reexecutions"] == 0,
                "one original600s budget, unchanged by child or wrapper")
        require(runner_guard() == original_runner_sha and sha(read(build_path)) == build_sha,
                "same original runner and build after all retained checks")
        final_gate_ns = time.monotonic_ns()
        require(check["original_started_ns"] <= check["actual_end_ns"]
                <= terminal["after_result_write_ns"] <= final_gate_ns
                < check["original_deadline_ns"],
                "original600s includes child RESULT write and complete wrapper postprocessing")
    except BaseException:
        error = traceback.format_exc()
    result = {"schema": "hepta.research.har.a2-qualification-wrapper.v9",
              "status": "PASS" if error is None else "FAIL", "error": error,
              "source_manifest_sha256": SOURCE_SHA, "runner_manifest_sha256": original_runner_sha,
              "source_before": before, "source_after": after, "actual_cgroup_limits": limits,
              "original_child": returned, "original_result": check,
              "original_terminal_deadline_gate": terminal,
              "wrapper_after_all_verification_ns": final_gate_ns,
              "build_result_sha256": build_sha, "binary_sha256": binary["sha256"],
              "model_reexecution_by_wrapper": 0, "automatic_retries": 0}
    save(EVIDENCE / "QUALIFICATION_WRAPPER_RESULT_V9.json", result)
    print(json.dumps({"path": str(EVIDENCE / "QUALIFICATION_WRAPPER_RESULT_V9.json"),
                      "status": result["status"], **identity(read(EVIDENCE / "QUALIFICATION_WRAPPER_RESULT_V9.json"))}), flush=True)
    require(error is None, "qualification failed; original partial work retained, stop this version")

if __name__ == "__main__":
    main()
