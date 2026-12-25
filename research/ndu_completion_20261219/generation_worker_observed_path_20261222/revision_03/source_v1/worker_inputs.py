"""Fixed actual built parent, literal overlay, and a separately closed dependency copy."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
from byte_inputs import (ROOT, SOURCE, require, raw_file, read_file, file_identity,
                         tree_identities, pinned_json, write_new, exact_patch, safe_relative,
                         check_time, stamp, close_one)

BASE_TREE = ROOT / "checkout_v1"
RUN_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v3")
TREE = RUN_ROOT / "checkout_v1"
OUTPUT = RUN_ROOT / "validation_run_v1"
DEPS = RUN_ROOT / "dependency_run_v1"
CACHE = DEPS / "cargo_home"
PRIOR = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json")
PRIOR_PIN = {"bytes": 6025693, "sha256": "fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd"}
MAT = ROOT / "materialization_v1"
META_BYTES = 8 * 1024 ** 2
META_WRITTEN = 0
CACHE_PASSES = []
INPUTS = {}


def metadata(path, value):
    global META_WRITTEN
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= META_BYTES - META_WRITTEN, "cumulative_new_metadata_limit")
    META_WRITTEN += len(raw)
    write_new(path, raw)
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def closed_h(h):
    require(type(h.get("exit_code")) is int and h["exit_code"] == 0 and
            all(h.get(k) is True for k in
                ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")) and
            h.get("timed_out") is False and h.get("cancelled") is False and
            type(h.get("job_id")) is str and type(h.get("request_digest")) is str,
            "actual_closed_dependency_H")


def actual_parent(deadline):
    prior = pinned_json(PRIOR, PRIOR_PIN, deadline)
    INPUTS["prior_result"] = PRIOR_PIN
    require(prior["passed"] is True and prior["first_error"] is None and
            prior["source_tree_before"] == prior["source_tree_after"] and
            len(prior["source_tree_after"]) == 10453 and
            prior["source_before"] == prior["source_after"], "original_actual_v5_success")
    mat_pin = prior["lineage"]["materialization_result"]
    mat = pinned_json(MAT / "RESULT.json", mat_pin, deadline)
    require(mat["passed"] is True and mat["first_error"] is None and
            mat["tree_root"] == str(BASE_TREE), "actual_materialized_parent")
    compiler = pinned_json(MAT / "COMPILER_PROFILE.json", mat["artifacts"]["COMPILER_PROFILE.json"], deadline)
    cache = pinned_json(MAT / "CACHE_MANIFEST.json", mat["artifacts"]["CACHE_MANIFEST.json"], deadline)
    INPUTS["materialization_result"] = mat_pin
    INPUTS["materialization_artifacts"] = mat["artifacts"]
    return prior, compiler, cache


RETAINED_V2 = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2")
V2_RESULT = {"bytes": 2387061, "sha256": "5c84ff5f4c263c86adeefa94fade375a83a1edf0143d6577ef50162a59268d48"}
V2_MANIFEST = {"bytes": 120, "sha256": "452494fa684efb28994aed96886d0586f40b150a9d9e754360f837eb2c0fee00"}
V2_H = {"job_id": "1a2ac34f445-d253-24746",
    "request_digest": "aaac638ca4187cc272f7b61e1f41f60b610225a04da198db6e7b56ea1ca83e3e",
    "exit_code": 1, "complete": True, "durable": True, "terminal_confirmed": True,
    "stdout_eof": True, "stderr_eof": True, "timed_out": False, "cancelled": False}


def retained_v2_failure(authority, deadline):
    require(authority["retained_v2_H"] == V2_H and
            authority["retained_v2_result"] == V2_RESULT and
            authority["retained_v2_manifest"] == V2_MANIFEST, "exact_closed_v2_failure_authority")
    manifest = pinned_json(RETAINED_V2 / "validation_run_v1/OUTPUT_MANIFEST.json", V2_MANIFEST, deadline)
    require(manifest == {"files": {"RESULT.json": V2_RESULT}}, "complete_original_v2_manifest")
    failure = pinned_json(RETAINED_V2 / "validation_run_v1/RESULT.json", V2_RESULT, deadline)
    require(failure["schema"] == "ndu.worker.observed-path-real-fourteen.v2" and
            failure["passed"] is False and failure["passed_cases"] == 0 and failure["commands"] == [] and
            failure["source_freeze_sha256"] == "67bf8fc153fdd6b19c6c012763c9181d961fcd3a3b931d350136a7ed93f40c38" and
            failure["source_before"] == failure["source_after"] and
            failure["phases"] == dict(admission="incomplete", copy="not_run", profile="not_run",
                compile="not_run", borrow="not_run", runtime="not_run") and
            failure["first_error"] == {"type": "PermissionError",
                "message": "[Errno 13] Permission denied: '/proc/2433/cwd'"},
            "original_v2_admission_failure_no_child")
    rows = failure["current_old_process_observations"]
    require(len(rows) == 1 and rows[0]["complete"] is False and
            rows[0]["historical_process_group_absent"] is False and
            rows[0]["readlink_attempts"] == 1 and rows[0]["readlink_returns"] == 0,
            "v2_incomplete_observation_preserved")
    return {"root": str(RETAINED_V2), "result": V2_RESULT, "manifest": V2_MANIFEST,
            "actual_H": V2_H, "actual_cases": 0, "historical_process_group_absent": False}


def dependent_cache(authority, deadline):
    from worker_cache_reuse import prepare
    return prepare(authority, deadline)


def cache_snapshot(manifest, deadline):
    require(len(CACHE_PASSES) < 2, "two_new_cache_boundary_reads")
    state = {"complete": False, "files": {}, "bytes": 0}
    CACHE_PASSES.append(state)
    pairs = {r["primary"]: r["alias"] for r in
             json.loads(raw_file(SOURCE / "CACHE_LINK_PAIRS.json", deadline))["pairs"]}
    before = None if len(CACHE_PASSES) == 1 else CACHE_PASSES[0]
    require(before is None or before["complete"], "new_cache_first_pass_complete")
    for rel, pin in manifest["files"].items():
        safe_relative(rel)
        require(pin["bytes"] <= 384 * 1024 ** 2 - state["bytes"], "fixed_cache_payload_cap")
        path = CACHE / rel
        st = path.lstat()
        if rel in pairs and st.st_nlink == 2:
            alias = CACHE / pairs[rel]
            require(alias.resolve(strict=True) == alias and stamp(alias.lstat()) == stamp(st),
                    "two_exact_owned_git_pack_names")
            require(file_identity_for_pair(alias, deadline) == pin, "new_owned_pack_alias_bytes")
        else:
            require(st.st_nlink == 1, "single_new_cache_file")
        actual, _, identity = read_file(path, deadline, single=(st.st_nlink == 1))
        if before is not None and rel not in pairs:
            require(identity == before["files"][rel]["metadata"], "new_cache_same_run_metadata")
        require(actual == pin, "new_cache_input_bytes:" + rel)
        state["files"][rel] = {"pin": actual, "metadata": identity}
        state["bytes"] += actual["bytes"]
    for suffix in ("config", "config.toml", "credentials", "credentials.toml"):
        require(not os.path.lexists(CACHE / suffix), "no_undeclared_cargo_home_configuration")
    state["complete"] = True
    return state


def file_identity_for_pair(path, deadline):
    return read_file(path, deadline, single=False)[0]


def copy_parent(prior, deadline):
    expected = prior["source_tree_after"]
    tree_identities(BASE_TREE, expected, deadline)
    wrapper = json.loads(raw_file(SOURCE / "WRAPPER_BINDINGS.json", deadline))
    changes = {
        wrapper["production"]["path"]: ("model_worker_generation.rs", "OBSERVED_PATH.patch"),
        wrapper["validation_overlay"]["parent_test_path"]: ("generation_execution.rs", "TEST_ATTACH.patch"),
    }
    profile = json.loads(raw_file(SOURCE / "PROFILE_OVERLAY.json", deadline))
    require(profile["schema"] == "ndu.worker.explicit-profile-overlay.v1" and
            len(profile["files"]) == 5, "five_fixed_profile_overlays")
    for row in profile["files"]:
        rel = row["path"]
        require(rel in expected and rel not in changes and
                {k: expected[rel][k] for k in ("bytes", "sha256")} == row["parent"],
                "profile_overlay_exact_built_parent")
        require(file_identity(SOURCE / row["name"], deadline) == row["candidate"],
                "profile_overlay_fixed_full_source")
        changes[rel] = (row["name"], row["patch"].encode("utf-8"))
    memory = json.loads(raw_file(SOURCE / "MEMORY_OVERLAY.json", deadline))
    require(memory["schema"] == "ndu.worker.ordinary-total-memory-overlay.v1" and
            len(memory["files"]) == 2, "two_fixed_memory_overlays")
    for row in memory["files"]:
        rel = row["path"]
        require(rel in expected and rel not in changes and
                {k: expected[rel][k] for k in ("bytes", "sha256")} == row["parent"],
                "memory_overlay_exact_built_parent")
        require(file_identity(SOURCE / row["name"], deadline) == row["candidate"],
                "memory_overlay_fixed_full_source")
        changes[rel] = (row["name"], row["patch"].encode("utf-8"))
    observed = {}
    INPUTS["copy_progress"] = {"complete": False, "active": None, "files": 0, "bytes": 0}
    TREE.mkdir(mode=0o700)
    for rel, pin in expected.items():
        safe_relative(rel)
        INPUTS["copy_progress"]["active"] = rel
        old, dest = BASE_TREE / rel, TREE / rel
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        check_time(deadline)
        if pin["mode"] == "120000":
            before = old.lstat()
            require(stat.S_ISLNK(before.st_mode), "parent_link_kind")
            raw = os.readlink(old).encode()
            require(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"] and
                    stamp(before) == stamp(old.lstat()), "parent_link_bytes")
            os.symlink(raw.decode("utf-8", "strict"), dest)
            observed[rel] = pin
            INPUTS["copy_progress"]["files"] += 1
            INPUTS["copy_progress"]["bytes"] += pin["bytes"]
            continue
        if rel in changes:
            name, patch = changes[rel]
            original = raw_file(old, deadline)
            candidate = raw_file(SOURCE / name, deadline)
            patch_raw = patch if isinstance(patch, bytes) else raw_file(SOURCE / patch, deadline)
            require(exact_patch(original, patch_raw, rel) == candidate,
                    "literal_original_overlay_bytes")
            write_new(dest, candidate)
            actual = {"bytes": len(candidate), "sha256": sha256(candidate).hexdigest()}
        else:
            stream, primary = dest.open("xb"), None
            try:
                actual, _, _ = read_file(old, deadline, dest=stream)
                require(actual == {k: pin[k] for k in ("bytes", "sha256")}, "copied_parent_full_identity")
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                primary = exc
                raise
            finally:
                close_one(stream, primary)
        os.chmod(dest, 0o755 if pin["mode"] == "100755" else 0o644)
        observed[rel] = dict(actual, mode=pin["mode"])
        INPUTS["copy_progress"]["files"] += 1
        INPUTS["copy_progress"]["bytes"] += actual["bytes"]
    rel = wrapper["validation_overlay"]["new_module_path"]
    require(rel not in expected, "new_only_test_module")
    dest = TREE / rel
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw = raw_file(SOURCE / "observed_path_tests.rs", deadline)
    write_new(dest, raw)
    os.chmod(dest, 0o644)
    observed[rel] = {"mode": "100644", "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    require(len(observed) == 10454 and sum(r["bytes"] for r in observed.values()) == 110242354,
            "exact_successor_tree_count_bytes")
    tree_identities(TREE, observed, deadline)
    for directory in TREE.parents:
        for suffix in (".cargo/config", ".cargo/config.toml"):
            require(not os.path.lexists(directory / suffix), "new_checkout_ancestor_config_absent")
    metadata(OUTPUT / "PATCHED_TREE_MANIFEST.json", observed)
    INPUTS["copy_progress"].update(complete=True, active=None, files=len(observed),
                                  bytes=sum(r["bytes"] for r in observed.values()))
    return observed
