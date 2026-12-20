#!/usr/bin/env python3
"""Run the three declared fixture regressions once on a fixed published source.

The source, helper result, observer and native launcher are bound before running
the original just test recipe. This driver does not change assertions, retries,
watchdogs or signal handlers. Its postflight can fail separately from just.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

OBSERVER_SHA = "ab3ff2d60217b415151d9054d45da0ac299a38ff118a6e717f3bc6bdfe3aa92b"
LAUNCHER_SHA = "45c4e35d1ff24840d9e1e05331af0b89475bfe1aec3231afc56fecb8cea66127"
LOCK_SHA = "6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997"
SELECTIONS = {'repaired_regressions': ['-p', 'codex-hepta-infer-core', '-p', 'codex-hepta-agentd', '-E', 'test(=durable_control::reservation_merge_tests::four_pending_journals_replay_and_release_only_their_own_reservations) | test(=durable_control::reservation_merge_tests::mixed_reservations_bound_admission_but_allow_all_four_terminal_writes) | test(=intelligence_product::tests::signed::intuition_cannot_select_an_ndu_rejected_candidate)']}


def identity(path):
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        digest = hashlib.sha256()
        while chunk := f.read(1048576):
            digest.update(chunk)
        after = os.fstat(f.fileno())
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), str(path)
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True, indent=2)
        f.write("\n")
    path.chmod(0o600)


def main():
    os.umask(0o077)
    worktree, artifacts, target, observer = (Path(value) for value in sys.argv[1:5])
    commit, tree, manifest_sha, helper_sha, selection = sys.argv[5:]
    assert selection in SELECTIONS
    manifest_path = artifacts / "PUBLISHED_SOURCE_MANIFEST.json"
    helper_path = artifacts / "PUBLISHED_HELPER_RESULT.json"
    raw_returns = artifacts / (selection.upper() + "_CHILD_RETURNS.jsonl")
    preflight_path = artifacts / (selection.upper() + "_PREFLIGHT.json")
    result_path = artifacts / (selection.upper() + "_RESULT.json")
    assert not raw_returns.exists() and not preflight_path.exists() and not result_path.exists()
    manifest_bytes = manifest_path.read_bytes()
    assert hashlib.sha256(manifest_bytes).hexdigest() == manifest_sha
    manifest = json.loads(manifest_bytes)
    assert manifest["source_commit"] == commit and manifest["source_tree"] == tree
    assert manifest["files"]
    helper_bytes = helper_path.read_bytes()
    assert hashlib.sha256(helper_bytes).hexdigest() == helper_sha
    helper = json.loads(helper_bytes)
    assert helper["source_commit"] == commit and helper["source_tree"] == tree
    assert helper["step"]["returncode"] == 0
    assert helper["step"]["cwd_relative_to_checkout"] == "codex-rs"
    assert helper["source_identity_unchanged"]
    assert helper["postflight"]["changed_paths"] == []
    assert helper["postflight"]["git_status"] == ""
    assert helper["binary"]["built_from_source_commit"] == commit
    assert identity(observer) == {"bytes": 4130, "sha256": OBSERVER_SHA}
    assert identity(worktree / "scripts/run-nextest.py")["sha256"] == LAUNCHER_SHA
    assert Path(os.environ["CARGO_TARGET_DIR"]) == target

    def git(args):
        return subprocess.check_output(["git", *args], cwd=worktree, text=True).strip()

    def source_identity():
        changed = [
            row["path"] for row in manifest["files"]
            if identity(worktree / row["path"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}
        ]
        return {
            "source_commit": git(["rev-parse", "HEAD"]),
            "source_tree": git(["rev-parse", "HEAD^{tree}"]),
            "source_files_checked": len(manifest["files"]),
            "source_manifest_sha256": manifest_sha,
            "changed_paths": changed,
            "git_status": git(["status", "--porcelain=v1", "--untracked-files=normal"]),
            "cargo_lock_sha256": identity(worktree / "codex-rs/Cargo.lock")["sha256"],
        }

    before = source_identity()
    assert before["source_commit"] == commit and before["source_tree"] == tree
    assert before["changed_paths"] == [] and before["git_status"] == ""
    assert before["cargo_lock_sha256"] == LOCK_SHA
    binary = target / "debug/codex"
    binary_before = identity(binary)
    assert binary_before == {"bytes": helper["binary"]["bytes"], "sha256": helper["binary"]["sha256"]}
    just = shutil.which("just")
    assert just is not None
    command = [just, "--set", "python", shlex.join([sys.executable, str(observer)]), "test", *SELECTIONS[selection], "--test-threads", "1", "--retries", "0"]
    env = os.environ.copy()
    env["HEPTA_COGNITIVE_TEST_CODEX_EXE"] = str(binary)
    env["HEPTA_NATIVE_OBSERVER_SCRIPT_SHA256"] = LAUNCHER_SHA
    env["HEPTA_NATIVE_CHILD_RETURN_LOG"] = str(raw_returns)
    preflight = {
        "schema": "hepta.ndu.native-v2-qualification-preflight.v1",
        "selection": selection, "source": before, "helper_binary": binary_before,
        "helper_result_sha256": helper_sha, "observer_sha256": OBSERVER_SHA,
        "unchanged_repository_launcher_sha256": LAUNCHER_SHA,
        "command": command, "cwd_relative_to_checkout": "codex-rs",
        "test_threads": 1, "retries": 0, "instrumentation_overlay": False,
        "source_and_test_configuration_mutated": False,
        "signal_handlers_installed_by_driver": False,
    }
    save(preflight_path, preflight)
    print(json.dumps({"stage": "gate_begin", **preflight}, sort_keys=True), flush=True)
    began = time.monotonic()
    process = subprocess.run(command, cwd=worktree / "codex-rs", env=env)
    step = {"selection": selection, "raw_just_returncode": process.returncode, "wall_seconds": time.monotonic() - began}
    print(json.dumps(step, sort_keys=True), flush=True)
    after = source_identity()
    binary_after = identity(binary)
    observer_after = identity(observer)
    diagnostic = {"available": raw_returns.is_file()}
    if diagnostic["available"]:
        raw = raw_returns.read_bytes()
        diagnostic.update({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        try:
            events = [json.loads(line) for line in raw.splitlines()]
            diagnostic["events"] = events
            diagnostic["call_returns"] = [event for event in events if event.get("event") == "call_returned"]
        except (UnicodeError, ValueError) as exc:
            diagnostic["parse_error_type"] = type(exc).__name__
    unchanged = after == before and binary_after == binary_before and observer_after == {"bytes": 4130, "sha256": OBSERVER_SHA}
    result = {
        "schema": "hepta.ndu.native-v2-qualification-gate.v1",
        "source_commit": commit, "source_tree": tree, "selection": selection,
        "preflight": preflight, "step": step, "postflight": after,
        "helper_binary_after": binary_after, "observer_after": observer_after,
        "source_and_helper_identity_unchanged": unchanged,
        "raw_child_return_observation": diagnostic,
        "automatic_test_retry_performed": False,
        "instrumentation_overlay": False,
        "old_7fc_exit_254_root_cause": "undetermined; this gate cannot establish its cause",
        "old_331_results_are_separate": True,
        "fix_and_format_are_not_tests": True,
    }
    save(result_path, result)
    print(json.dumps(result, sort_keys=True), flush=True)
    if not unchanged:
        raise SystemExit(3)
    raise SystemExit(process.returncode)


if __name__ == "__main__":
    main()

