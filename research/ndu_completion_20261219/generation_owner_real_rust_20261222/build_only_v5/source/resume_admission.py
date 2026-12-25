"""Admit the owned materialization, three closed failures, and the original link observation."""
from hashlib import sha1, sha256
from pathlib import Path
import json
import re
import stat

from byte_inputs import ROOT, PYTHON, require, pinned_json, read_file, raw_file
from cargo_disk import ASSETS, LINK

OLD_FREEZE = "f9366d2159951f0549a54e19217675080e7f843185ae45efd2329d474d7dd6a4"
OLD_AUTH = {"bytes": 1013, "sha256": "6e09063fdf4a22afd85aa3207c3763355954a87316b8f7796ee4551542cc7c69"}
OLD_RESULT = {"bytes": 513843, "sha256": "ee20d226f7604390b40537cb438645dbcbb9688c399c89e894ea58dc4e9a8ca8"}
FAILED_RESULT = {"bytes": 3577517, "sha256": "043cc7172b9f38efe7d955dd9250d0857cebeb27e42c25d19b5e588fb69eb6ec"}
CACHE_FAILURE_ROOT = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v3")
CACHE_FAILURE_RESULT = {"bytes": 3605923, "sha256": "00ae9af415ccb92933146daf1bc685d42b38c240af884d72c27094c1533ebe0c"}
CACHE_FAILURE_FREEZE = "db6c323e988540f9d6a8c98b72fb79de02637f19d170ed77835bbbff837d0832"
CACHE_FAILURE_AUTH = "90f927a730ab0123dc6d0e7d899d280833b02c9720bf85af01a9d8a3cee1fbb4"
MISSING_CACHE_ROOT = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v4")
MISSING_CACHE_RESULT = {"bytes": 3653915, "sha256": "589e507fddaded699004b95ed5a55f26ddae5560c63a692c830d295170be6617"}
MISSING_CACHE_FREEZE = "ad65e5bec4ca5f378cb479ac701bf73530361898360118d0dec55f71fa6c020d"
MISSING_CACHE_AUTH = "45cf66ecaba63c799fedbd160711b0b2b1cba1af9be710228b818c4ca4abe5a9"
FAILED_RECEIPT = {"bytes": 925, "sha256": "6b33eeebea69a6c9a80ef24eb0c78cc415da5c2bff301fca9fad005af1f206d7"}
INSPECTION = {"bytes": 3376, "sha256": "3e10e82d52da899b2b64ca05580e0d10d457c9f80b3ed91ae243264db86a1942"}
REV = "4253de9faabb4e5c6d81d946a5e35a90f87347ee"
CHECKOUT = ASSETS / "cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9"
TARGET_PIN = {"bytes": 16725, "sha256": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5"}
TARGET_BLOB = "a612ad9813b006ce81d1ee438dd784da99a54007"
LINK_BLOB = "ea5b60640b01f74e295037aa8a6b7d4ea278a739"


def h_gate(h, code, job, digest=None):
    require(type(h["exit_code"]) is int and h["exit_code"] == code and
            h["job_id"] == job and isinstance(h["request_digest"], str) and
            re.fullmatch("[0-9a-f]{64}", h["request_digest"]) and
            all(h[k] is True for k in ("output_complete", "durable", "terminal_confirmed",
                                       "stdout_eof", "stderr_eof")),
            "actual_closed_lineage_H")
    require(digest is None or h["request_digest"] == digest, "fixed_lineage_request_digest")


def old_request(stage, authority):
    return {"host": "rog", "executable": str(PYTHON),
        "args": ["-I", "-S", "-B", str(ROOT / "source_v1/run_stage.py"),
                 OLD_FREEZE, stage, authority], "cwd": str(ROOT), "timeout_seconds": 600,
        "memory_max_bytes": 2147483648 if stage == "materialize" else 4294967296,
        "cpu_quota_percent": 200, "idempotency_key":
        "ndu-generation-owner-source-materialize-282018167c22-v2" if stage == "materialize"
        else "ndu-generation-owner-rust-eight-tests-282018167c22-v2"}


def cache_failure_request():
    return {"host": "rog", "executable": str(PYTHON),
        "args": ["-I", "-S", "-B", str(CACHE_FAILURE_ROOT / "source_v1/run_stage.py"),
                 CACHE_FAILURE_FREEZE, "build", CACHE_FAILURE_AUTH],
        "cwd": str(CACHE_FAILURE_ROOT), "timeout_seconds": 600,
        "memory_max_bytes": 4294967296, "cpu_quota_percent": 200,
        "idempotency_key": "ndu-generation-owner-rust-eight-tests-282018167c22-v3"}


def missing_cache_request():
    request = cache_failure_request()
    request.update(cwd=str(MISSING_CACHE_ROOT),
                   idempotency_key="ndu-generation-owner-rust-eight-tests-282018167c22-v4")
    request["args"] = ["-I", "-S", "-B", str(MISSING_CACHE_ROOT / "source_v1/run_stage.py"),
                       MISSING_CACHE_FREEZE, "build", MISSING_CACHE_AUTH]
    return request


def admit(auth, freeze_sha, deadline):
    require(auth["schema"] == "ndu.owner.build-only-owned-snapshot-admission.v5" and
            auth["source_freeze_sha256"] == freeze_sha, "build_only_authority")
    prior = pinned_json(ROOT / "transport_v1/BUILD_AUTH.json", OLD_AUTH, deadline)
    require(prior["schema"] == "ndu.owner.actual-materialization-admission.v1" and
            prior["source_freeze_sha256"] == OLD_FREEZE and
            prior["materialization_result"] == OLD_RESULT, "original_materialization_authority")
    h_gate(prior["materialization_H"], 0, "1a2aad27db9-d253-2204f",
           "70345e60169985d9a14e70762834ed67bc503e797634fd9eb223b4c7ba9f6432")
    require(prior["materialization_H"]["request"] == old_request("materialize", "-"),
            "original_materialization_request")
    h_gate(auth["failed_build_H"], 1, "1a2aada80ac-d253-220fe")
    require(auth["failed_build_H"]["request"] == old_request("build", OLD_AUTH["sha256"]),
            "original_failed_build_request")
    h_gate(auth["cache_failure_H"], 1, "1a2ab0f545c-d253-22672",
           "0070ff3baf6191ce460d387125ca5300431cb1377675cf542eed0033673bfb8f")
    require(auth["cache_failure_H"]["request"] == cache_failure_request(),
            "original_v3_cache_failure_request")
    h_gate(auth["missing_cache_H"], 1, "1a2ab243d8b-d253-228ae",
           "4d45d940a228074a4586cb6fc4463df6f0e9c02d11a2f80c98f68e75965e0018")
    require(auth["missing_cache_H"]["request"] == missing_cache_request(),
            "original_v4_missing_cache_request")
    failed = pinned_json(MISSING_CACHE_ROOT / "build_run_v1/RESULT.json",
                         MISSING_CACHE_RESULT, deadline)
    old = failed["lineage"]
    missing_relative = "registry/cache/index.crates.io-1949cf8c6b5b557f/fiat-crypto-0.3.0.crate"
    require(failed["schema"] == "ndu.owner.real-crate-eight-tests.build-only-v4"
            and failed["passed"] is False and failed["source_freeze_sha256"] == MISSING_CACHE_FREEZE
            and failed["first_error"]["type"] == "FileNotFoundError"
            and "/home/qian-qi/.cargo/" + missing_relative in failed["first_error"]["message"]
            and failed["final_error"] == {"type": "RuntimeError",
                                        "message": "cache_first_pass_must_be_complete"}
            and failed["phases"] == {name: "not_run" for name in
                ("nucleo_tree", "rustc_version", "cargo_version", "compile", "tests")}
            and failed["cleanup_errors"] == [] and failed["materialization_replayed"] is False
            and failed["source_before"] == failed["source_after"]
            and failed["source_tree_before"] == failed["source_tree_after"]
            and len(failed["source_tree_after"]) == 10453, "closed_v4_missing_cache_failure_preserved")
    checks = failed["owned_cache_checks"]
    require(len(checks) == 2 and all(row["complete"] is False for row in checks)
            and checks[0]["active_relative"] == missing_relative
            and checks[0]["copied_checked"] == 49 and checks[0]["personal_sources_checked"] == 48
            and len(checks[0]["owned_pairs"]) == 10 and len(checks[0]["personal_reads"]) == 49
            and len(checks[0]["historical_drift_relatives"]) == 28
            and checks[1]["copied_checked"] == checks[1]["personal_sources_checked"] == 0
            and checks[1]["owned_pairs"] == checks[1]["personal_reads"] == [],
            "exact_v4_partial_owned_and_personal_observations")
    last = checks[0]["personal_reads"][-1]
    require(last["relative"] == missing_relative and last["read_attempted"] is True
            and last["read_returned"] is False and last["observed_pin"] is None
            and last["observed_metadata"] is None, "actual_v4_missing_read_not_returned")
    legacy = old["cache_failure_work"]
    require(old["cache_failure_H"] == auth["cache_failure_H"]
            and old["cache_failure_result"] == CACHE_FAILURE_RESULT
            and legacy["first_error"] == legacy["final_error"] ==
                {"type": "RuntimeError", "message": "original_cache_input_unchanged"}
            and legacy["phases"] == {name: "not_run" for name in
                ("nucleo_tree", "rustc_version", "cargo_version", "compile", "tests")},
            "original_v3_failure_via_complete_v4_result")
    old_checks = legacy["owned_cache_checks"]
    require(len(old_checks) == 2 and all(row["complete"] is False
            and row["active_relative"] == "registry/cache/index.crates.io-1949cf8c6b5b557f/allocator-api2-0.2.21.crate"
            and row["copied_checked"] == 21 and row["personal_sources_checked"] == 20
            and len(row["owned_pairs"]) == 10 for row in old_checks)
            and old_checks[0]["owned_pairs"] == old_checks[1]["owned_pairs"],
            "exact_v3_partial_cache_observations")
    require(old["original_materialization_authority"] == OLD_AUTH
            and old["materialization_result"] == OLD_RESULT
            and old["failed_build_H"] == auth["failed_build_H"]
            and old["failed_build_result"] == FAILED_RESULT
            and old["failed_build_phases"] == {"cargo_version": "completed", "compile": "incomplete",
                "rustc_version": "completed", "tests": "not_run"}
            and old["inspection_H"] == auth["inspection_H"]
            and old["inspection_stdout"] == INSPECTION,
            "original_v2_failure_and_probe_via_complete_v4_lineage")
    receipt = pinned_json(ROOT / "build_run_v1/commands/compile_real_crate.receipt.json",
                          FAILED_RECEIPT, deadline)
    require(receipt["first_error"] == {"type": "RuntimeError", "message": "owned_file_symlink"}
            and receipt["returncode"] == -9 and receipt["cleanup_error"] is None
            and receipt["passed"] is False and
            all(receipt[k] is True for k in ("wait_returned", "waitpid_ECHILD",
                                             "process_group_absent")) and
            receipt["eof"] == {"stdout": True, "stderr": True}, "original_failed_owner_closed")
    require(old["failed_compile_receipt"] == receipt, "original_v2_receipt_same_saved_lineage")
    h_gate(auth["inspection_H"], 0, "1a2aaec3a80-d253-22292",
           "a1c45bb1f9eddc2ba9d3d8ab0de2ed303c0980d99c8888aa3b85b6362d833e1c")
    inspection_root = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v3/inspection_v1")
    expected_request = {"host": "rog", "executable": str(PYTHON),
        "args": ["-I", "-S", "-B", str(inspection_root / "inspect_owned_links.py")],
        "cwd": str(inspection_root), "timeout_seconds": 30, "memory_max_bytes": 268435456,
        "cpu_quota_percent": 100,
        "idempotency_key": "ndu-generation-owner-cargo-links-inspection-282018167c22-v1"}
    require(auth["inspection_H"]["request"] == expected_request, "original_inspection_request")
    require(isinstance(auth["inspection_stdout_utf8"], str), "original_inspection_bytes_required")
    raw = auth["inspection_stdout_utf8"].encode("utf-8")
    require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == INSPECTION,
            "complete_original_inspection_stdout")
    observed = json.loads(raw)
    require(observed["schema"] == "ndu.owner.cargo-link-metadata-inspection.v1" and
            observed["root"] == str(ASSETS) and observed["scan_verified_before_stdout"] is True and
            observed["first_error"] is None and observed["cleanup_errors"] == [] and
            observed["ancestor_identities_before"] == observed["ancestor_identities_after"] and
            observed["root_metadata_before"] == observed["root_metadata_after"] and
            len(observed["links"]) == 1, "complete_original_link_inspection")
    link = observed["links"][0]
    require(link["relative"] == LINK and link["type"] == "symlink" and
            link["raw_readlink_text"] == "../LICENSE" and
            link["raw_readlink_hex"] == "2e2e2f4c4943454e5345" and
            link["raw_readlink_bytes"] == 10 and
            link["metadata_before"] == link["metadata_after"] and
            link["metadata_before"]["nlink"] == 1, "one_original_license_relation")
    pin, target_raw, target_metadata = read_file(CHECKOUT / "LICENSE", deadline, 32768, keep=True)
    require(pin == TARGET_PIN and stat.S_ISREG(target_metadata[2]) and
            target_metadata[5] == 1 and
            sha1(b"blob 16725\0" + target_raw).hexdigest() == TARGET_BLOB,
            "ordinary_owned_license_full_bytes")
    require(raw_file(CHECKOUT / ".git/HEAD", deadline) == b"ref: refs/heads/master\n" and
            raw_file(CHECKOUT / ".git/refs/heads/master", deadline) == (REV + "\n").encode(),
            "exact_original_nucleo_checkout_head")
    commit = raw_file(ROOT / "materialization_v1/commands/cache_commit_nucleo.stdout.bin", deadline)
    require(sha1(b"commit " + str(len(commit)).encode() + b"\0" + commit).hexdigest() == REV,
            "fixed_materialized_nucleo_commit")
    return prior, link["metadata_before"], target_metadata, {
        "original_materialization_authority": OLD_AUTH, "materialization_result": OLD_RESULT,
        "failed_build_H": auth["failed_build_H"], "failed_build_result": FAILED_RESULT,
        "failed_build_phases": old["failed_build_phases"], "failed_compile_receipt": receipt,
        "cache_failure_H": auth["cache_failure_H"], "cache_failure_result": CACHE_FAILURE_RESULT,
        "cache_failure_work": legacy,
        "missing_cache_H": auth["missing_cache_H"], "missing_cache_result": MISSING_CACHE_RESULT,
        "missing_cache_work": {key: failed[key] for key in ("first_error", "final_error",
            "phases", "owned_cache_checks", "IO", "IO_before_result", "wall_ns_before_result")},
        "inspection_H": auth["inspection_H"], "inspection_stdout": INSPECTION,
        "inspection_counts": observed["counts"], "license_target": TARGET_PIN,
        "license_target_metadata": target_metadata, "nucleo_commit": REV}


def tree_argv():
    return ["/usr/bin/git", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
        "-c", "core.hooksPath=" + str(ROOT / "materialization_v1/empty"),
        "-c", "core.fsmonitor=false",
        "--git-dir=" + str(ASSETS / "cargo_home/git/db/nucleo-425d994cd74b3654"),
        "ls-tree", "-r", "-z", "--full-tree", REV, "--", "LICENSE", "matcher/LICENSE"]


def tree_gate(raw):
    expected = (b"100644 blob " + TARGET_BLOB.encode() + b"\tLICENSE\0" +
                b"120000 blob " + LINK_BLOB.encode() + b"\tmatcher/LICENSE\0")
    require(raw == expected, "fixed_commit_two_complete_license_mode_blob_rows")
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
            "commit": REV, "paths": ["LICENSE", "matcher/LICENSE"],
            "target_mode": "100644", "target_blob": TARGET_BLOB,
            "link_mode": "120000", "link_blob": LINK_BLOB}
