#!/usr/bin/env python3
"""Run two approved phase diagnostics on a separate, explicitly instrumented tree."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
import traceback

COMMIT = "054cc78a4c32295b627f464f465b5c44ebefd54d"
TREE = "f060280a92bba94f7b4be2ef5ddb76e6cba2e198"
BASE_MANIFEST_SHA = "640908a848a6d68f6238a00f7c29fc7a347016216c63686381e2f95ee65f7d7d"
PATCH_SHA = "965f82c0cf016afa2dbc74cf04349ecf0fde4a08a0530306683fc2dca95b47f4"
OVERLAY_MANIFEST_SHA = "79ccc689dc22c9b3b65c90397b47706a454bd59bb7c2a64df2689297607f2ac0"
OBSERVER_SHA = "ab3ff2d60217b415151d9054d45da0ac299a38ff118a6e717f3bc6bdfe3aa92b"
LAUNCHER_SHA = "45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127"
LOCK_SHA = "6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997"
PROTOCOL = Path("research/ndu_completion_20261219/main_integration_20261220/native_gate_20261220/objective_phase_diagnostic_20261220")
TESTS = [
    "authbus_dispatch::tests::objective_input_tests::objective_input_capture_bounds_before_clone_and_preserves_durable_replay",
    "authbus_dispatch::tests::objective_input_tests::replay::objective_input_replay_keeps_real_provenance_and_current_explicit_permission",
]


def identity(path):
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        digest = hashlib.sha256()
        while chunk := stream.read(1048576):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), str(path)
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def git(where, *args):
    return subprocess.check_output(["git", *args], cwd=where, text=True).strip()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
    path.chmod(0o600)


def source_identity(worktree, files):
    changed = [row["path"] for row in files if identity(worktree / row["path"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}]
    return {
        "source_commit": git(worktree, "rev-parse", "HEAD"),
        "source_tree": git(worktree, "rev-parse", "HEAD^{tree}"),
        "source_files_checked": len(files),
        "changed_paths_against_expected_manifest": changed,
        "git_status": git(worktree, "status", "--porcelain=v1", "--untracked-files=all"),
        "cargo_lock_sha256": identity(worktree / "codex-rs/Cargo.lock")["sha256"],
    }


def main():
    os.umask(0o077)
    source, artifacts, target, observer = (Path(value) for value in sys.argv[1:5])
    helper_sha = sys.argv[5]
    assert Path(os.environ["CARGO_TARGET_DIR"]) == target
    assert identity(observer) == {"bytes": 4130, "sha256": OBSERVER_SHA}
    base_manifest_bytes = (artifacts / "PUBLISHED_SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(base_manifest_bytes).hexdigest() == BASE_MANIFEST_SHA
    base_manifest = json.loads(base_manifest_bytes)
    assert base_manifest["source_commit"] == COMMIT and base_manifest["source_tree"] == TREE
    assert len(base_manifest["files"]) == 493
    original_before = source_identity(source, base_manifest["files"])
    assert original_before["source_commit"] == COMMIT and original_before["source_tree"] == TREE
    assert original_before["changed_paths_against_expected_manifest"] == []
    assert original_before["git_status"] == "" and original_before["cargo_lock_sha256"] == LOCK_SHA
    helper_bytes = (artifacts / "PUBLISHED_HELPER_RESULT.json").read_bytes()
    assert hashlib.sha256(helper_bytes).hexdigest() == helper_sha
    helper = json.loads(helper_bytes)
    assert helper["source_commit"] == COMMIT and helper["source_tree"] == TREE
    assert helper["helper_qualified_for_tests"] and helper["step"]["returncode"] == 0
    binary = target / "debug/codex"
    binary_before = identity(binary)
    assert binary_before == {"bytes": helper["binary"]["bytes"], "sha256": helper["binary"]["sha256"]}
    prior_gates = {}
    for name in ["INFER_PAIR", "SIGNED_REGRESSION"]:
        path = artifacts / (name + "_RESULT.json")
        prior = json.loads(path.read_bytes())
        assert prior["source_commit"] == COMMIT and prior["source_tree"] == TREE
        assert prior["source_and_helper_identity_unchanged"]
        assert isinstance(prior["step"]["raw_just_returncode"], int)
        prior_gates[name] = {"result": identity(path), "raw_just_returncode": prior["step"]["raw_just_returncode"]}
    root = artifacts / "objective_phase_diagnostic_054cc"
    assert not root.exists()
    root.mkdir(mode=0o700)
    worktree = root / "worktree"
    result = {
        "schema": "hepta.ndu.objective-phase-diagnostic.v1",
        "base_source_commit": COMMIT, "base_source_tree": TREE,
        "instrumented_source": True, "tests_started": False,
        "driver": identity(Path(__file__)), "prior_uninstrumented_gates": prior_gates,
        "original_source_before": original_before, "steps": [],
        "diagnostic_does_not_reclassify_old_331_results": True,
        "original_7fc_exit_254_root_cause": "undetermined",
        "automatic_test_retry_performed": False,
    }
    code = 1

    def run_step(name, args, cwd, env=None):
        record = {"name": name, "argv": args, "cwd": str(cwd)}
        print(json.dumps({"step_start": record}), flush=True)
        began = time.monotonic()
        process = subprocess.run(args, cwd=cwd, env=env)
        record.update({"raw_returncode": process.returncode, "elapsed_seconds": time.monotonic() - began})
        result["steps"].append(record)
        print(json.dumps({"step_end": record}), flush=True)
        return process.returncode

    def run_required_step(name, args, cwd):
        status = run_step(name, args, cwd)
        if status != 0:
            raise subprocess.CalledProcessError(status, args)

    try:
        run_required_step("isolated_local_shared_clone", ["git", "clone", "--shared", "--no-checkout", str(source), str(worktree)], root)
        run_required_step("fixed_base_checkout", ["git", "checkout", "--detach", COMMIT], worktree)
        assert source_identity(worktree, base_manifest["files"]) == original_before
        patch = worktree / PROTOCOL / "objective_input_phase_timing.patch"
        overlay_manifest_path = worktree / PROTOCOL / "SOURCE_MANIFEST.json"
        assert identity(patch) == {"bytes": 18144, "sha256": PATCH_SHA}
        assert identity(overlay_manifest_path) == {"bytes": 1766, "sha256": OVERLAY_MANIFEST_SHA}
        overlay = json.loads(overlay_manifest_path.read_bytes())
        assert len(overlay["files"]) == 4
        for row in overlay["files"]:
            path = worktree / row["path"]
            if row["before"] is None:
                assert not path.exists()
            else:
                assert identity(path) == row["before"]
        run_required_step("overlay_apply_check", ["git", "apply", "--check", "--whitespace=error", str(patch)], worktree)
        run_required_step("apply_approved_overlay", ["git", "apply", "--whitespace=error", str(patch)], worktree)
        just = shutil.which("just")
        assert just is not None
        run_required_step("required_scoped_format", [just, "fmt", "--base", COMMIT], worktree / "codex-rs")
        expected = {row["path"]: dict(row) for row in base_manifest["files"]}
        for row in overlay["files"]:
            assert identity(worktree / row["path"]) == row["after"], row["path"]
            expected[row["path"]] = {"path": row["path"], **row["after"]}
        expected_files = [expected[path] for path in sorted(expected)]
        assert len(expected_files) == 494
        actual_status = subprocess.check_output(["git", "status", "--porcelain=v1", "--untracked-files=all"], cwd=worktree, text=True).rstrip("\n")
        statuses = {line[3:]: line[:2] for line in actual_status.splitlines()}
        assert statuses == {row["path"]: ("??" if row["before"] is None else " M") for row in overlay["files"]}
        before = source_identity(worktree, expected_files)
        assert before["changed_paths_against_expected_manifest"] == []
        assert before["source_commit"] == COMMIT and before["source_tree"] == TREE
        assert before["cargo_lock_sha256"] == LOCK_SHA
        assert identity(worktree / "scripts/run-nextest.py")["sha256"] == LAUNCHER_SHA
        manifest = {"base_source_commit": COMMIT, "base_source_tree": TREE, "instrumented_source": True, "overlay_patch_sha256": PATCH_SHA, "files": expected_files}
        manifest_path = root / "INSTRUMENTED_SOURCE_MANIFEST.json"
        save(manifest_path, manifest)
        raw_returns = root / "PHASE_CHILD_RETURNS.jsonl"
        assert not raw_returns.exists()
        selector = " | ".join("test(=" + name + ")" for name in TESTS)
        command = [just, "--set", "python", shlex.join([sys.executable, str(observer)]), "test", "-p", "codex-hepta-agentd", "-E", selector, "--success-output", "final", "--test-threads", "1", "--retries", "0"]
        env = os.environ.copy()
        env["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(binary)
        env["HEPTA_NATIVE_OBSERVER_SCRIPT_SHA256"] = LAUNCHER_SHA
        env["HEPTA_NATIVE_CHILD_RETURN_LOG"] = str(raw_returns)
        preflight = {
            "instrumented_source": True, "base_source_commit": COMMIT,
            "overlay_patch": identity(patch), "source": before,
            "source_manifest": identity(manifest_path), "helper_binary": binary_before,
            "helper_result_sha256": helper_sha, "observer_sha256": OBSERVER_SHA,
            "unchanged_repository_launcher_sha256": LAUNCHER_SHA,
            "command": command, "cwd_relative_to_checkout": "codex-rs",
            "selection": TESTS, "test_threads": 1, "retries": 0,
            "success_output": "final", "failure_output": "unchanged default",
            "watchdog_and_assertions_unchanged": True,
            "signal_handlers_installed_by_driver": False,
        }
        save(root / "PHASE_PREFLIGHT.json", preflight)
        result["preflight"] = preflight
        result["tests_started"] = True
        code = run_step("instrumented_two_case_just_test", command, worktree / "codex-rs", env)
        result["raw_just_returncode"] = code
        after = source_identity(worktree, expected_files)
        result["postflight"] = after
        result["helper_binary_after"] = identity(binary)
        result["observer_after"] = identity(observer)
        result["instrumented_source_and_helper_unchanged"] = after == before and result["helper_binary_after"] == binary_before and result["observer_after"] == {"bytes": 4130, "sha256": OBSERVER_SHA}
        observation = {"available": raw_returns.is_file()}
        if observation["available"]:
            raw = raw_returns.read_bytes()
            observation.update({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            try:
                events = [json.loads(line) for line in raw.splitlines()]
                observation["events"] = events
                observation["call_returns"] = [event for event in events if event.get("event") == "call_returned"]
            except (UnicodeError, ValueError) as exc:
                observation["parse_error_type"] = type(exc).__name__
        result["raw_child_return_observation"] = observation
        if not result["instrumented_source_and_helper_unchanged"]:
            code = 3
    except Exception as exc:
        result["driver_exception"] = {"type": type(exc).__name__, "message": str(exc)}
        traceback.print_exc()
        code = 1
    finally:
        original_after = source_identity(source, base_manifest["files"])
        result["original_source_after"] = original_after
        result["original_uninstrumented_source_unchanged"] = original_after == original_before
        if not result["original_uninstrumented_source_unchanged"]:
            code = 3
        result["driver_requested_exit_code"] = code
        save(root / "PHASE_DIAGNOSTIC_RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())



