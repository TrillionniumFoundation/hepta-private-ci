#!/usr/bin/env python3
"""Prepare fixed 930 after complete recovery of both fixed-59395 gates.

Arguments: work prior_artifacts new_artifacts target pack expected_549 handoff handoff_sha
No helper build, test, remote query, retry, reset, cleanup or signal handler.

The SHA-bound PRIOR_59395_GATES_COMPLETE_HANDOFF.json is produced only from
actual completed readbacks. Its schema is
hepta.ndu.completed-59395-gates-handoff.v2, with source_commit/source_tree,
source_manifest {bytes, sha256}, and gates keyed repaired_regressions and
capacity_diagnostic. Each gate contains result {bytes, sha256},
complete_readback_saved: true, saved_originals_bundle {filename, path, bytes,
sha256, storage_kind: operator_private_artifact_readback,
full_readback_verified: true},
and runtime {exit, witness, stdout, stderr}, each {path, bytes, sha256}.
The runtime files and the complete recovered bundle copy are checked on this
operator host. The bundle must be a 0600 regular file in prior_artifacts,
fully read back and compared before this handoff. This storage is an operator
private artifact copy; it is not a Library save or a local workspace recovery.

Preparation does not execute the helper. A prior helper missing with only
FileNotFoundError is recorded separately from the earlier successful gate
observations. Its presence and, when present, full identity must remain equal
before and after preparation. A fresh qualified helper build is still required
before any tests of the prepared source.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import traceback

BASE = "59395d7289d05f54dd4830a0a5c2d1843af79cd3"
BASE_TREE = "ebb3f3afdb65f217a43c0dbf047c202583f60734"
PARENT = "782467a03d22f1f5f132c29a6f701c1ece4a8f2b"
PARENT_TREE = "f7995defa113a67f046d4a2396f1acc6e0c5835c"
COMMIT = "930bc64fd0802318c3f744ffb446591d106fbd99"
TREE = "599eeb73b282b903135d3215c65fcfbe5d2bcaf7"
PACK = {"bytes": 134877, "sha256": "bf1446dcac50e721bb37d7a453bb114e880b2ff7bb870f7276e64025636427b3"}
STATIC_INPUTS = {"bytes": 104371, "sha256": "4d305d62958eedf7149d11c6ab4fca61ca23d2b5467b66aa2cd647f96960e7cb"}
LOCK_SHA = "6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997"
EVIDENCE_ROOT = "codex-rs/hepta-evidence/"
CHANGED_RUST = {EVIDENCE_ROOT + "src/" + name for name in ("schema_manifest.rs", "schema_manifest_tests.rs", "schema_validation.rs")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        digest = hashlib.sha256()
        while chunk := stream.read(1048576):
            digest.update(chunk)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, field) == getattr(after, field) for field in fields), f"file changed while reading: {path}")
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def helper_observation(path):
    try:
        observed = identity(path)
    except FileNotFoundError:
        try:
            path.lstat()
        except FileNotFoundError:
            return {"present": False, "observed_at_unix_ns": time.time_ns(), "missing_error_type": "FileNotFoundError"}
        raise RuntimeError("helper path still exists but could not be read; absence is not established")
    return {"present": True, "observed_at_unix_ns": time.time_ns(), "identity": observed}


def git(work, *args):
    # Keep the leading porcelain status column intact.
    return subprocess.check_output(["git", *args], cwd=work, text=True).rstrip("\n")


def save(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o600)
    return identity(path)


def source_snapshot(work, paths):
    return {
        "source_commit": git(work, "rev-parse", "HEAD"),
        "source_tree": git(work, "rev-parse", "HEAD^{tree}"),
        "git_status": git(work, "status", "--porcelain=v1", "--untracked-files=normal"),
        "files": [{"path": path, **identity(work / path)} for path in paths],
    }


def bound_json(path, expected):
    require(identity(path) == expected, f"identity mismatch: {path}")
    return json.loads(path.read_bytes())


def checked_identity(record):
    require(type(record["bytes"]) is int and record["bytes"] >= 0, "invalid byte count")
    require(re.fullmatch(r"[0-9a-f]{64}", record["sha256"]) is not None, "invalid SHA256")
    return {"bytes": record["bytes"], "sha256": record["sha256"]}


def verify_terminal(handoff, expected_exit, prior):
    require(handoff["complete_readback_saved"] is True, "prior originals are not saved")
    bundle = handoff["saved_originals_bundle"]
    checked_identity(bundle)
    require(bundle["bytes"] > 0, "empty saved-originals bundle")
    require(isinstance(bundle["filename"], str) and bundle["filename"], "missing recovery identity")
    require(bundle["storage_kind"] == "operator_private_artifact_readback", "recovery storage kind")
    require(bundle["full_readback_verified"] is True, "complete recovered bundle readback missing")
    bundle_path = Path(bundle["path"])
    require(bundle_path.is_absolute() and bundle_path.name == bundle["filename"], "invalid recovered bundle path")
    require(bundle_path.resolve().parent == prior.resolve(), "recovered bundle outside prior private artifacts")
    bundle_metadata = bundle_path.lstat()
    require(stat.S_ISREG(bundle_metadata.st_mode) and bundle_metadata.st_nlink == 1 and bundle_metadata.st_mode & 0o777 == 0o600, "recovered bundle must be a single-link 0600 regular file")
    require(identity(bundle_path) == checked_identity(bundle), "recovered bundle identity drift")
    runtime = handoff["runtime"]
    names = {"exit": "exit.json", "witness": "exit.witness.json", "stdout": "stdout.log", "stderr": "stderr.log"}
    require(set(runtime) == set(names), "incomplete prior runtime files")
    paths = {}
    for name, entry in runtime.items():
        path = Path(entry["path"])
        require(path.is_absolute() and path.name == names[name], "invalid prior runtime path")
        require(identity(path) == checked_identity(entry), f"prior {name} identity drift")
        paths[name] = path
    require(len({path.parent for path in paths.values()}) == 1, "mixed prior runtime jobs")
    terminal = json.loads(paths["exit"].read_bytes())
    witness = json.loads(paths["witness"].read_bytes())
    require(paths["exit"].parent.name == terminal["job_id"], "runtime directory/job mismatch")
    require(type(terminal["exit_code"]) is int and terminal["exit_code"] == expected_exit, "prior exit/result mismatch")
    require(terminal["output_complete"] is True and terminal["output_durable"] is True, "incomplete prior output")
    require(witness["job_id"] == terminal["job_id"] and witness["launch_nonce"] == terminal["launch_nonce"], "exit witness/job mismatch")
    require(witness["exit_sha256"] == runtime["exit"]["sha256"], "exit witness digest mismatch")
    require(witness["terminal_publication_protocol"] == terminal["terminal_publication_protocol"] == 1, "terminal publication protocol mismatch")
    for name in ("stdout", "stderr"):
        size = runtime[name]["bytes"]
        require(terminal["log_bytes"][name] == {"seen": size, "stored": size}, "incomplete prior log")
        require(terminal["log_truncated"][name] is False and terminal["log_errors"][name] is None, "prior log recovery incomplete")
        require(terminal["log_synced"][name] is True, "prior log not durable")
    return {"job_id": terminal["job_id"], "terminal": terminal, "witness": witness, "runtime_files": runtime, "saved_originals_bundle": bundle, "saved_originals_storage_kind": "operator_private_artifact_readback", "saved_originals_remote_copy_verified": True, "saved_originals_full_readback_acknowledged": True}


def verify_prior_gates(prior, handoff):
    require(handoff["schema"] == "hepta.ndu.completed-59395-gates-handoff.v2", "handoff schema")
    require(handoff["source_commit"] == BASE and handoff["source_tree"] == BASE_TREE, "handoff source")
    gates = handoff["gates"]
    require(set(gates) == {"repaired_regressions", "capacity_diagnostic"}, "incomplete prior gates")
    repaired_path = prior / "REPAIRED_REGRESSIONS_RESULT.json"
    repaired = bound_json(repaired_path, checked_identity(gates["repaired_regressions"]["result"]))
    require(repaired["source_commit"] == BASE and repaired["source_tree"] == BASE_TREE, "repaired source")
    require(repaired["source_and_helper_identity_unchanged"] is True, "repaired postflight failed")
    require(repaired["postflight"] == repaired["preflight"]["source"], "repaired source drift")
    post = repaired["postflight"]
    require(post["source_commit"] == BASE and post["source_tree"] == BASE_TREE and post["cargo_lock_sha256"] == LOCK_SHA, "repaired postflight binding")
    require(post["source_files_checked"] == 493 and post["changed_paths"] == [] and post["git_status"] == "", "repaired source postflight incomplete")
    require(repaired["helper_binary_after"] == repaired["preflight"]["helper_binary"], "repaired helper postflight mismatch")
    repaired_code = repaired["step"]["raw_just_returncode"]
    require(type(repaired_code) is int, "missing repaired returncode")
    capacity_path = prior / ("reservation_metrics_phase_" + BASE[:12]) / "CAPACITY_DIAGNOSTIC_RESULT.json"
    capacity = bound_json(capacity_path, checked_identity(gates["capacity_diagnostic"]["result"]))
    require(capacity["base_source_commit"] == BASE and capacity["base_source_tree"] == BASE_TREE, "capacity source")
    require(capacity["test_invocation_started"] is True, "capacity invocation missing")
    require(capacity["instrumented_source_and_helper_unchanged"] is True, "capacity postflight failed")
    require(capacity["original_uninstrumented_source_unchanged"] is True, "capacity original source drift")
    require(capacity["original_source_before"] == capacity["original_source_after"], "capacity original postflight mismatch")
    require(capacity["postflight"] == capacity["preflight"]["source"], "capacity instrumented postflight mismatch")
    for post in (capacity["postflight"], capacity["original_source_after"]):
        require(post["source_commit"] == BASE and post["source_tree"] == BASE_TREE and post["cargo_lock_sha256"] == LOCK_SHA, "capacity postflight binding")
        require(post["source_files_checked"] == 493 and post["changed_paths_against_expected_manifest"] == [], "capacity input postflight incomplete")
    require(capacity["original_source_after"]["git_status"] == "", "capacity original checkout is not clean")
    require(capacity["helper_binary_after"] == capacity["preflight"]["helper_binary"], "capacity helper postflight mismatch")
    capacity_code = capacity["driver_requested_exit_code"]
    require(type(capacity_code) is int and type(capacity["raw_just_returncode"]) is int, "missing capacity returncode")
    records = {
        "repaired_regressions": {"result": identity(repaired_path), "raw_just_returncode": repaired_code, **verify_terminal(gates["repaired_regressions"], repaired_code, prior)},
        "capacity_diagnostic": {"result": identity(capacity_path), "raw_just_returncode": capacity["raw_just_returncode"], **verify_terminal(gates["capacity_diagnostic"], capacity_code, prior)},
    }
    require(repaired["helper_binary_after"] == capacity["helper_binary_after"], "prior helper identity disagreement")
    return records, repaired["helper_binary_after"]


def main():
    os.umask(0o077)
    require(len(sys.argv) == 9, "expected 8 arguments; see module contract")
    work, prior, artifacts, target, pack, static_path, handoff_path = (Path(value) for value in sys.argv[1:8])
    handoff_sha = sys.argv[8]
    require(all(path.is_absolute() for path in (work, prior, artifacts, target, pack, static_path, handoff_path)), "absolute paths required")
    require(not artifacts.exists() and artifacts.parent.is_dir(), "new artifact directory must be absent")
    require(not artifacts.resolve().is_relative_to(work.resolve()) and not work.resolve().is_relative_to(artifacts.resolve()), "artifact/source overlap")
    require(not artifacts.resolve().is_relative_to(prior.resolve()) and not prior.resolve().is_relative_to(artifacts.resolve()), "old/new artifact overlap")
    require(Path(os.environ["CARGO_TARGET_DIR"]) == target, "target environment mismatch")
    require(identity(pack) == PACK, "930 pack identity")
    expected = bound_json(static_path, STATIC_INPUTS)
    require(expected["source_commit"] == COMMIT and expected["source_tree"] == TREE, "549 source identity")
    expected_files = expected["files"]
    paths = [row["path"] for row in expected_files]
    require(len(paths) == len(set(paths)) == 549 and paths == sorted(paths), "549 input set")
    require(all(not Path(path).is_absolute() and ".." not in Path(path).parts for path in paths), "invalid source path")
    evidence_paths = [path for path in paths if path.startswith(EVIDENCE_ROOT)]
    old_expected = [row for row in expected_files if not row["path"].startswith(EVIDENCE_ROOT)]
    require(len(evidence_paths) == 56 and len(old_expected) == 493, "493 plus evidence56 scope")
    require(re.fullmatch(r"[0-9a-f]{64}", handoff_sha) is not None, "handoff SHA256")
    require(identity(handoff_path)["sha256"] == handoff_sha, "handoff identity")
    handoff = json.loads(handoff_path.read_bytes())
    prior_manifest_path = prior / "PUBLISHED_SOURCE_MANIFEST.json"
    prior_manifest = bound_json(prior_manifest_path, checked_identity(handoff["source_manifest"]))
    require(prior_manifest["source_commit"] == BASE and prior_manifest["source_tree"] == BASE_TREE, "prior 493 manifest source")
    require(prior_manifest["files"] == old_expected, "prior 493 differs from 930 inherited inputs")
    old_paths = [row["path"] for row in old_expected]
    before = source_snapshot(work, old_paths)
    require(before["source_commit"] == BASE and before["source_tree"] == BASE_TREE and before["git_status"] == "", "prior checkout is not clean 59395")
    require(before["files"] == old_expected, "prior 493 bytes changed")
    prior_gates, old_binary = verify_prior_gates(prior, handoff)
    binary = target / "debug/codex"
    helper_before = helper_observation(binary)
    if helper_before["present"]:
        require(helper_before["identity"] == old_binary, "old helper changed after prior postflight")
    just = shutil.which("just")
    require(just is not None, "just unavailable")
    artifacts.mkdir(mode=0o700)
    result = {
        "schema": "hepta.ndu.evidence-930-preparation.v1",
        "target_source_commit": COMMIT,
        "target_source_tree": TREE,
        "previous_source_commit": BASE,
        "previous_source_tree": BASE_TREE,
        "driver": identity(Path(__file__)),
        "pack": identity(pack),
        "static_expected_inputs": identity(static_path),
        "prior_handoff": identity(handoff_path),
        "prior_manifest": identity(prior_manifest_path),
        "prior_gates": prior_gates,
        "prior_completed_gates_helper_binary": old_binary,
        "helper_before_preparation": helper_before,
        "fresh_qualified_helper_build_required_before_tests": True,
        "helper_build_executed": False,
        "tests_executed": False,
        "same_checkout_only_after_completed_prior_readbacks": True,
        "new_qualified_source_not_claimed": True,
        "steps": [],
    }
    save(artifacts / "PREVIOUS_59395_SOURCE.json", before)
    save(artifacts / "EXPECTED_930_INPUTS.json", expected)
    save(artifacts / "PREPARATION_PREFLIGHT.json", result)
    code = 1
    source_verified = False

    def step(name, argv, cwd, stdin=None):
        record = {"name": name, "argv": list(argv), "cwd": str(cwd), "started_unix_ns": time.time_ns()}
        print(json.dumps({"step_start": record}, sort_keys=True), flush=True)
        started = time.monotonic()
        try:
            record["returncode"] = subprocess.call(argv, cwd=cwd, stdin=stdin)
        finally:
            record["elapsed_seconds"] = time.monotonic() - started
            result["steps"].append(record)
            print(json.dumps({"step_end": record}, sort_keys=True), flush=True)
        if record["returncode"] != 0:
            raise subprocess.CalledProcessError(record["returncode"], argv)

    def check_rust_scope():
        changed = git(work, "diff", "--name-only", "--no-renames", PARENT, "--").splitlines()
        require(set(changed) == CHANGED_RUST and len(changed) == 3, "formatter scope escaped three Rust files")
        require(git(work, "ls-files", "--others", "--exclude-standard") == "", "untracked formatter inputs")

    try:
        with pack.open("rb") as stream:
            step("strict_exact_930_pack_import", ["git", "index-pack", "--strict", "--stdin"], work, stream)
        require(git(work, "rev-parse", COMMIT + "^{tree}") == TREE, "imported 930 tree")
        require(git(work, "rev-parse", PARENT + "^{tree}") == PARENT_TREE, "format parent tree")
        parent_delta = git(work, "diff", "--name-status", PARENT, COMMIT).splitlines()
        require(parent_delta == ["A\t" + EVIDENCE_ROOT + "src/schema_manifest.rs", "A\t" + EVIDENCE_ROOT + "src/schema_manifest_tests.rs", "M\t" + EVIDENCE_ROOT + "src/schema_validation.rs"], "930 parent delta")
        base_delta = git(work, "diff", "--name-only", BASE, COMMIT).splitlines()
        functional = [path for path in base_delta if path.startswith(("codex-rs/", "scripts/")) or path in ("AGENTS.md", "justfile")]
        require(set(functional) == CHANGED_RUST and len(functional) == 3, "unexpected source changes since 59395")
        result["base_to_target_changed_paths"] = base_delta
        result["parent_to_target_name_status"] = parent_delta
        step("clean_fixed_930_checkout", ["git", "checkout", "--detach", COMMIT], work)
        prepared = source_snapshot(work, paths)
        require(prepared["source_commit"] == COMMIT and prepared["source_tree"] == TREE and prepared["git_status"] == "", "930 checkout is not clean")
        require(prepared["files"] == expected_files, "930 full 549 input mismatch")
        require(git(work, "ls-files", "--", EVIDENCE_ROOT).splitlines() == evidence_paths, "tracked evidence56 scope mismatch")
        require(identity(work / "codex-rs/Cargo.lock")["sha256"] == LOCK_SHA, "930 lock drift")
        source_verified = True
        result["source_before"] = save(artifacts / "PREPARATION_SOURCE_BEFORE.json", prepared)
        check_rust_scope()
        # The original formatter sees only these three Rust paths. Its existing
        # rust_file_command keeps imports_granularity=Item,skip_children=true.
        step("initial_three_file_just_fmt", [just, "fmt", "--base", PARENT], work / "codex-rs")
        check_rust_scope()
        step("evidence_package_scoped_just_fix", [just, "fix", "-p", "codex-hepta-evidence"], work / "codex-rs")
        check_rust_scope()
        step("final_three_file_just_fmt", [just, "fmt", "--base", PARENT], work / "codex-rs")
        step("patch_whitespace_check", ["git", "diff", "--check", COMMIT], work)
        changed = git(work, "diff", "--name-only", COMMIT).splitlines()
        require(set(changed) <= CHANGED_RUST, "preparation changed an unrelated source")
        require(identity(work / "codex-rs/Cargo.lock")["sha256"] == LOCK_SHA, "preparation changed Cargo.lock")
        code = 0
    except subprocess.CalledProcessError as exc:
        result["preparation_failure"] = {"kind": type(exc).__name__, "returncode": exc.returncode, "argv": exc.cmd}
        code = exc.returncode if exc.returncode > 0 else 1
        traceback.print_exc()
    except Exception as exc:
        result["preparation_failure"] = {"kind": type(exc).__name__, "message": str(exc)}
        traceback.print_exc()
    finally:
        pending_exception = sys.exc_info()[0]
        postflight_errors = []
        try:
            after = source_snapshot(work, paths if source_verified else old_paths)
            result["source_after"] = save(artifacts / "PREPARATION_SOURCE_AFTER.json", after)
            result["source_after_file_count"] = len(after["files"])
            result["source_930_verified_before_preparation"] = source_verified
            if source_verified:
                patch = subprocess.check_output(["git", "diff", "--binary", COMMIT], cwd=work)
                patch_path = artifacts / "PREPARATION_FIX_FMT.patch"
                with patch_path.open("xb") as stream:
                    stream.write(patch)
                    stream.flush()
                    os.fsync(stream.fileno())
                patch_path.chmod(0o600)
                result["patch"] = identity(patch_path)
                result["changed_paths"] = git(work, "diff", "--name-only", COMMIT).splitlines()
                result["untracked_paths"] = git(work, "ls-files", "--others", "--exclude-standard").splitlines()
                result["matches_published_930_bytes"] = after["files"] == expected_files and after["git_status"] == ""
                result["requires_review_and_published_successor"] = not result["matches_published_930_bytes"]
                require(set(result["changed_paths"]) <= CHANGED_RUST and not result["untracked_paths"], "unexpected final source scope")
                require(git(work, "ls-files", "--", EVIDENCE_ROOT).splitlines() == evidence_paths, "final evidence input set drift")
                require(identity(work / "codex-rs/Cargo.lock")["sha256"] == LOCK_SHA, "final lock drift")
        except Exception as exc:
            postflight_errors.append({"stage": "source_and_patch", "kind": type(exc).__name__, "message": str(exc)})
            traceback.print_exc()
        try:
            helper_after = helper_observation(binary)
            result["helper_after_preparation"] = helper_after
            result["helper_presence_and_identity_unchanged"] = (
                helper_after["present"] == helper_before["present"]
                and (not helper_before["present"] or helper_after["identity"] == helper_before["identity"])
            )
            require(result["helper_presence_and_identity_unchanged"], "preparation changed helper presence or identity")
            require(identity(pack) == PACK and identity(static_path) == STATIC_INPUTS, "preparation input drift")
            require(identity(handoff_path)["sha256"] == handoff_sha, "handoff drift")
            require(identity(prior_manifest_path) == checked_identity(handoff["source_manifest"]), "prior manifest drift")
        except Exception as exc:
            postflight_errors.append({"stage": "retained_inputs_and_helper", "kind": type(exc).__name__, "message": str(exc)})
            traceback.print_exc()
        if postflight_errors:
            result["postflight_errors"] = postflight_errors
            if code == 0:
                code = 3
        if pending_exception is not None and not issubclass(pending_exception, Exception):
            result["propagating_base_exception"] = pending_exception.__name__
            result["driver_requested_exit_code"] = None
        else:
            result["driver_requested_exit_code"] = code
        save(artifacts / "PREPARATION_RESULT.json", result)
        print(json.dumps(result, sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
