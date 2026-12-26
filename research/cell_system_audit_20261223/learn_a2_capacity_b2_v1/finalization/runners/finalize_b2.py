#!/usr/bin/env python3
"""Finalize the tested B2 research example only; never rerun build or models."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy
import difflib
import time
import traceback

ORIGINAL_COMMON = Path("/home/alex/work/cell-fcf2-learn-a2-capacity-b2-runners-20261223-v1/common_b2.py")
ORIGINAL_COMMON_SHA = "12b8672f23d46ec48ae1eb5bc63ef5cd7ae09960cbaa1a44127662e4bf83376d"
if hashlib.sha256(ORIGINAL_COMMON.read_bytes()).hexdigest() != ORIGINAL_COMMON_SHA:
    raise RuntimeError("original frozen B2 orchestration changed")
C = runpy.run_path(str(ORIGINAL_COMMON))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})
FINALIZERS = Path(__file__).resolve().parent
QUALIFIED_SHA = "209a37ed854ced8104afdd9b0ad2a549c7fe825d98efe05c9d7f105ea6f9b5ce"
OBSERVED_SHA = "e4c7a05022525946eebbd0f1b7a8f13deacfdc2f18cde64b984ada8e16c08bb2"
BINARY_SHA = "616fe5a91a02414d93540da1113477342f711ef411d4862b9f2cfd6779dde8ac"


def own_guard():
    raw = read(FINALIZERS / "FINALIZERS_MANIFEST_B2.json")
    manifest = json.loads(raw)
    require(manifest["source_manifest_sha256"] == SOURCE_SHA
            and manifest["original_runner_manifest_sha256"] == runner_guard()
            and manifest["original_common_sha256"] == ORIGINAL_COMMON_SHA,
            "exact finalizer/source/original-runner relationship")
    for name, expected in manifest["files"].items():
        require(identity(read(FINALIZERS / name)) == expected, "finalizer identity: " + name)
    return sha(raw)


def qualification_guard():
    wraw = read(EVIDENCE / "CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json")
    oraw = read(EVIDENCE / "CAPACITY_OBSERVED_INTERVAL_B2.json")
    require(sha(wraw) == QUALIFIED_SHA and sha(oraw) == OBSERVED_SHA,
            "unchanged actual capacity qualification originals")
    w, o = json.loads(wraw), json.loads(oraw)
    r, t = w["original_result"], w["original_terminal_deadline_gate"]
    require(w["status"] == r["status"] == t["status"] == o["status"] == "PASS"
            and w["original_child"]["returncode"] == 0
            and o["within_original_deadline_after_result"] is True
            and r["actual_a2_child_attempts"] == 6 and r["actual_reader_calls"] == 17
            and r["unknown_reader_upper"] == 0 and w["source_manifest_sha256"] == SOURCE_SHA
            and w["binary_sha256"] == BINARY_SHA,
            "actual six-CLI/17-Reader qualification and complete original deadline gates")
    build = load(EVIDENCE / "BUILD_RESULT_B2.json")
    require(build["status"] == "SUCCEEDED" and build["returncode"] == 0
            and build["source_manifest_sha256"] == SOURCE_SHA
            and build["binary"]["sha256"] == BINARY_SHA,
            "the unique actual B2 build")
    require(identity(read(Path(build["binary"]["path"]), 128 * 1048576)) == {
        key: build["binary"][key] for key in ("bytes", "sha256", "git_blob")},
        "retained qualified binary, never rebuild formatted sources")
    return {"wrapper_sha256": QUALIFIED_SHA, "observed_sha256": OBSERVED_SHA,
            "binary_sha256": BINARY_SHA}


def stage_go(stage, expected_sha):
    raw = read(EVIDENCE / ("ROOT_" + stage.upper() + "_GO_B2.json"))
    require(sha(raw) == expected_sha, "actual root stage GO bytes")
    value = json.loads(raw)
    require(value["status"] == "GO" and value["stage"] == stage
            and value["product_head"] == HEAD and value["product_tree"] == TREE
            and value["source_manifest_sha256"] == SOURCE_SHA
            and value["original_runner_manifest_sha256"] == runner_guard()
            and value["finalizers_manifest_sha256"] == own_guard()
            and value["tool_observation_sha256"]
            == sha(read(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json"))
            and value["capacity_wrapper_sha256"] == QUALIFIED_SHA
            and value["capacity_observed_sha256"] == OBSERVED_SHA
            and value["binary_sha256"] == BINARY_SHA
            and value["tests_builds_models_after_fix_started"] == 0
            and value["automatic_retries"] == 0,
            "root-reviewed exact finalization stage, no subsequent qualification")
    terminal = value["original_capacity_terminal"]
    require(terminal["job_id"] == "1a2a6328db9-d253-17ed4"
            and terminal["launch_nonce"] == "945e713b7d7d581fc529a96b4957b4d6"
            and terminal["state"] == "succeeded" and terminal["exit_code"] == 0
            and terminal["timed_out"] is False and terminal["cancelled"] is False
            and terminal["output_complete"] is True and terminal["output_durable"] is True,
            "root-bound original authoritative capacity terminal")
    return {"path": str(EVIDENCE / ("ROOT_" + stage.upper() + "_GO_B2.json")),
            "bytes": len(raw), "sha256": sha(raw)}


def snapshot(label):
    directory = EVIDENCE / label
    directory.mkdir()
    rows = {}
    for name in sorted(dirty()):
        raw = read(ROOT / name)
        write(directory / name, raw)
        rows[name] = identity(raw)
    save(directory / "FILES.json", rows)
    return rows


def finalize(stage, go_pin):
    names = candidates(frozen())
    if stage == "fix":
        before = guards()
        original = snapshot("PRE_FIX_SOURCE_B2")
        command = run("FIX_B2", FIX)
        post = snapshot("POST_FIX_DIRTY_SOURCE_B2")
        error = None
        try:
            require(command["returncode"] == 0, "scoped fix failed")
            guards(exact_candidates=False)
        except BaseException:
            error = traceback.format_exc()
        result = {"status": "PASS" if error is None else "FAILED_SCOPE_OR_COMMAND",
                  "root_go": go_pin, "original_command": command, "error": error,
                  "source_before": before, "original_candidates": original,
                  "actual_post_fix_dirty": post,
                  "outside_candidate_paths": sorted(set(post) - set(names)),
                  "tests_builds_models_after_fix_started": 0}
        save(EVIDENCE / "FIX_RESULT_B2.json", result)
        require(error is None, "preserve command/scope failure and stop; no automatic restore or retry")
        return
    fixed = load(EVIDENCE / "FIX_RESULT_B2.json")
    if fixed["status"] != "PASS":
        restored = load(EVIDENCE / "ROOT_SCOPE_RESTORATION_B2.json")
        require(restored["status"] == "RESTORED_EXACT_PUBLISHED_BASELINE"
                and restored["product_head"] == HEAD
                and restored["source_manifest_sha256"] == SOURCE_SHA
                and restored["original_fix_result_sha256"] == sha(read(EVIDENCE / "FIX_RESULT_B2.json"))
                and fixed["original_command"]["returncode"] == 0,
                "separately root-approved exact scope restoration; no fix rerun")
    guards(exact_candidates=False)
    pre_fmt = snapshot("PRE_FMT_SOURCE_B2")
    command = run("FMT_B2", FMT)
    post = snapshot("POST_FMT_DIRTY_SOURCE_B2")
    require(command["returncode"] == 0, "fmt failure: preserve and stop")
    guards(exact_candidates=False)
    diff_check = run("DIFF_CHECK_B2", ["/usr/bin/git", "diff", "--check"], cwd=ROOT)
    require(diff_check["returncode"] == 0, "tracked whitespace check")
    final_root = EVIDENCE / "FINAL_SOURCE_B2"
    final_root.mkdir()
    difference, rows = [], {}
    for name in sorted(names):
        final = read(ROOT / name)
        tested = read(SOURCE / "source" / name)
        write(final_root / name, final)
        rows[name] = {"tested": names[name], "final": identity(final), "new_path_on_parent": True}
        difference.extend(difflib.unified_diff(tested.decode().splitlines(True),
                                              final.decode().splitlines(True),
                                              fromfile="TESTED/" + name, tofile="FINAL/" + name))
    write(EVIDENCE / "FINAL_VS_TESTED_B2.diff", "".join(difference).encode())
    result = {"schema": "hepta.research.har.a2-final-sources.b2",
              "status": "FORMAT_COMPLETE_STATIC_REVIEW_REQUIRED",
              "product_head": HEAD, "product_tree": TREE, "source_manifest_sha256": SOURCE_SHA,
              "original_runner_manifest_sha256": runner_guard(), "finalizers_manifest_sha256": own_guard(),
              "root_go": go_pin, "files": rows, "source_files": len(rows),
              "format_command": command, "diff_check": diff_check, "pre_fmt": pre_fmt,
              "actual_post_fmt_dirty": post, "all_existing_product_files_unchanged": True,
              "tests_builds_models_after_fix_started": 0,
              "qualified_binary_remains_bound_to_tested_bytes_not_rebuilt_final_bytes": True}
    save(EVIDENCE / "FINAL_SOURCE_MANIFEST_B2.json", result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fix", "fmt"])
    parser.add_argument("--go-sha256", required=True)
    args = parser.parse_args()
    start = time.monotonic_ns()
    own_guard()
    require_tools()
    limits = cgroup_limits(4 * 1024**3, 2)
    go_pin = stage_go(args.stage, args.go_sha256)
    qualification_guard()
    error = None
    try:
        finalize(args.stage, go_pin)
        qualification_guard()
    except BaseException:
        error = traceback.format_exc()
    end = time.monotonic_ns()
    save(EVIDENCE / ("FINALIZE_" + args.stage.upper() + "_OBSERVED_B2.json"), {
        "schema": "hepta.research.har.a2-finalize-observed.b2",
        "status": "PASS" if error is None else "FAILED", "stage": args.stage,
        "original_monotonic_start_ns": start, "actual_monotonic_end_ns": end,
        "observed_elapsed_ns": end - start, "root_go": go_pin, "error": error,
        "actual_cgroup_limits": limits, "finalizers_manifest_sha256": own_guard(),
        "original_runner_manifest_sha256": runner_guard(),
        "original_source_manifest_sha256": SOURCE_SHA,
        "scope": "engineering finalization, including original guards and final-source retention",
        "do_not_add_nested_command_timer": True, "full_historical_total_active_ns": None,
        "bootstrap_before_main_included": False, "final_interval_receipt_write_included": False,
        "tests_builds_models_after_fix_started": 0, "automatic_retries": 0})
    require(error is None, "retained finalization failure")


if __name__ == "__main__":
    main()
