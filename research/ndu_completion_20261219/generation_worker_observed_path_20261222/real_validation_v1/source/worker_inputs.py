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
RUN_ROOT = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1")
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


def dependent_cache(authority, deadline):
    closed_h(authority["dependency_H"])
    result = pinned_json(DEPS / "RESULT.json", authority["dependency_result"], deadline)
    require(result["schema"] == "ndu.worker.dependency-copy.v1" and result["passed"] is True and
            result["first_error"] is None and result["cache_root"] == str(CACHE) and
            result["source_freeze_sha256"] == file_identity(SOURCE / "SOURCE_FREEZE.json", deadline)["sha256"] and
            result["registry_packages"] == 1087 and result["copied_files"] == 2268 and
            result["model_calls"] == result["compiler_calls"] == 0 and
            result["lock_sha256"] == "71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756",
            "actual_complete_worker_dependency_copy")
    require(not os.path.lexists(DEPS / "FINALIZATION_FAILED.json"), "no_dependency_late_failure")
    manifest = pinned_json(DEPS / "CACHE_MANIFEST.json", result["cache_manifest"], deadline)
    plan = json.loads(raw_file(SOURCE / "DEPENDENCY_PLAN.json", deadline))
    require(manifest["schema"] == "ndu.worker.fixed-cache-files.v1" and
            manifest["plan_sha256"] == file_identity(SOURCE / "DEPENDENCY_PLAN.json", deadline)["sha256"] and
            set(manifest["files"]) == set(plan["copied_files"]) and
            manifest["cache_root"] == str(CACHE), "exact_complete_cache_names")
    for rel, row in manifest["files"].items():
        expected = plan["copied_files"][rel]
        require(row["sha256"] == expected["sha256"] and
                (expected.get("bytes") is None or row["bytes"] == expected["bytes"]) and
                type(row["bytes"]) is int and 0 <= row["bytes"] <= 64 * 1024 ** 2,
                "fixed_archive_or_original_input_hash")
    INPUTS["dependency_authority"] = authority
    INPUTS["dependency_result_pin"] = authority["dependency_result"]
    INPUTS["dependency_manifest_pin"] = result["cache_manifest"]
    return manifest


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
            require(exact_patch(original, raw_file(SOURCE / patch, deadline), rel) == candidate,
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
    require(len(observed) == 10454 and sum(r["bytes"] for r in observed.values()) == 110228477,
            "exact_successor_tree_count_bytes")
    tree_identities(TREE, observed, deadline)
    for directory in TREE.parents:
        for suffix in (".cargo/config", ".cargo/config.toml"):
            require(not os.path.lexists(directory / suffix), "new_checkout_ancestor_config_absent")
    metadata(OUTPUT / "PATCHED_TREE_MANIFEST.json", observed)
    INPUTS["copy_progress"].update(complete=True, active=None, files=len(observed),
                                  bytes=sum(r["bytes"] for r in observed.values()))
    return observed
