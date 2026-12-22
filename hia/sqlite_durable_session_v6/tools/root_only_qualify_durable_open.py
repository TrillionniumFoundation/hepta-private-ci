#!/usr/bin/env python3
"""ROOT RUNNER ONLY: compile C durable-open v5 and run ten isolated fixtures.

This is qualification tooling, never installed in the product runtime. The child
agent does not execute this file, a C compiler, a native image or SQLite. The
Rust reconstruction proposals are retained as source, not compiled by this gate.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
CORE_SOURCE = "3f868d5235c14c741668462255d4b7a3cc0466988e66c88e959a5d6bde4a19b7"
def require(value, message):
    if not value:
        raise RuntimeError(message)
def digest(raw):
    return sha256(raw).hexdigest()
def ordinary(path):
    require(path.is_file() and not path.is_symlink(), "an actual ordinary file is required: " + str(path))
    return path.read_bytes()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct-policy-library", required=True, type=Path)
    parser.add_argument("--direct-policy-receipt", required=True, type=Path,
                        help="v3 resource-state-native-build.json from the actual root direct gate")
    parser.add_argument("--sqlite-library", required=True, type=Path,
                        help="Explicit actual locked SQLite provider shared library")
    parser.add_argument("--sqlite-header", required=True, type=Path)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "this bridge gate is Linux x86-64 only")
    policy_path = args.direct_policy_library.resolve()
    receipt_path = args.direct_policy_receipt.resolve()
    sqlite_path = args.sqlite_library.resolve()
    header_path = args.sqlite_header.resolve()
    compiler_found = shutil.which(args.cc)
    require(compiler_found is not None, "actual C compiler not found")
    compiler_path = Path(compiler_found).resolve()
    original = {p: ordinary(p) for p in (policy_path, receipt_path, sqlite_path, header_path, compiler_path)}
    require(digest(original[sqlite_path]) == "be040e540bd8ce74ec3d976834e98a2d7d0eed4b703b0cf3c0db964e92a35239"
        and digest(original[header_path]) == "d6c84557261893439b341d2e6c35187ae3ea24fbfd843ad94616f72d89242b8c",
        "the original admitted locked provider/header bytes must be used")
    receipt = json.loads(original[receipt_path])
    require(receipt["qualification"] == "DIRECT_NATIVE_PURE_POLICY_ONLY_NO_SQLITE_OR_PRODUCT_WRITER"
        and receipt["source_sha256"] == CORE_SOURCE and receipt["byte_abi_extent"] == 4096,
        "actual direct policy receipt must identify frozen v2")
    build_receipt = receipt["build_receipt"]
    require(build_receipt["ok"] is True and build_receipt["foreign_buffer_exports"] == [["sqlite_resource_state", 4096]]
        and build_receipt["target"] == "x86_64-unknown-linux-gnu"
        and build_receipt["artifact_sha256"] == digest(original[policy_path])
        and build_receipt["artifact_bytes"] == len(original[policy_path])
        and receipt["native_image_sha256"] == digest(original[policy_path]),
        "actual policy image differs from root's original build receipt")
    output = args.output.absolute()
    require(output.resolve() != ROOT and ROOT not in output.resolve().parents,
            "evidence must be new and outside this source candidate")
    output.mkdir(parents=True, exist_ok=False)
    support_sources = {}
    for name, expected_sha in (
        ("sqlite_resource_state_evidence.py", "34d4543e1fd21af11b9119ad9ecfb7643da60e0c5900516e461af7c7c67e2c31"),
        ("loader_environment.py", "e190708b796adcc4549e2b9f7c3e2ef98ed69d149045554d62321aec695a141b"),
        ("owned_child_commands.py", "29832d3598f7654e5dde81fb7c9dafe6a133d3e706af52fe832b7ef68bea88bb"),
    ):
        path = ROOT / "support" / name
        raw = ordinary(path)
        require(digest(raw) == expected_sha, "the reviewed qualification helper changed: " + name)
        support_sources[path] = raw
    sys.path.insert(0, str(ROOT / "support"))
    from sqlite_resource_state_evidence import EvidenceCapture
    capture = EvidenceCapture(output)
    capture.copy_file(Path(__file__), "source/root_only_qualify_durable_open.py")
    for path in support_sources:
        capture.copy_file(path, "source/" + path.name)
    identities_path = ROOT / "candidate-freeze-identities.json"
    identities_raw = ordinary(identities_path)
    require(len(identities_raw) == 5196
        and digest(identities_raw) == "f7444c534501196aca0b60647fb8cb9de166b3043fce2fc5c5e0b8afefa7cbae",
        "the fixed durable-open-v5 source manifest changed")
    source_identities = json.loads(identities_raw)
    require(source_identities["schema"] == "hepta.sqlite-durable-open.frozen-v5"
        and len(source_identities["files"]) == 28, "the fixed durable-open-v5 source inventory differs")
    source_before = {**support_sources, identities_path: identities_raw,
                     Path(__file__).resolve(): ordinary(Path(__file__).resolve())}
    for row in source_identities["files"]:
        path = ROOT / "candidate" / row["path"]
        raw = ordinary(path)
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "frozen bridge/test source changed")
        source_before[path] = raw
        capture.copy_file(path, "source/candidate/" + row["path"])
    capture.copy_file(ROOT / "candidate-freeze-identities.json", "source/candidate-freeze-identities.json")
    for label, path in (("direct-policy.so", policy_path), ("direct-policy-original-receipt.json", receipt_path),
                        ("sqlite-provider.so", sqlite_path), ("sqlite3.h", header_path), ("c-compiler.bin", compiler_path)):
        capture.copy_file(path, "actual-inputs/" + label)
    build = output / "build"
    build.mkdir()
    from loader_environment import prepare_loader_environment, LoaderEnvironmentRejected
    from owned_child_commands import OwnedChildCommands
    try:
        environment, loader_observation = prepare_loader_environment(
            dict(os.environ), policy_path.parent, sqlite_path.parent)
    except LoaderEnvironmentRejected as error:
        capture.write_json("control/loader-environment.json", error.record)
        raise
    capture.write_json("control/loader-environment.json", loader_observation)
    with OwnedChildCommands(capture, cwd=build, environment=environment,
                            timeout_seconds=60) as owned_commands:
        run = owned_commands.run
        run("compiler-version", [compiler_path, "--version"])
        native = ROOT / "candidate/native"
        tests = ROOT / "candidate/tests"
        common = [compiler_path, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pthread",
                  "-DHIA_SQLITE_BRIDGE_DIRECT_POLICY", "-I" + str(native), "-I" + str(header_path.parent)]
        # Actual preprocessing captures the selected provider header and C declaration
        # environment; this is not a home-grown parser standing in for compilation.
        run("actual-preprocess", [*common, "-E", "-P", native / "hia_sqlite_bridge.c",
                                   "-o", build / "bridge.preprocessed.c"])
        real = build / "real-sqlite-fixture"
        fake = build / "foreign-fault-fixture"
        typed_real = build / "typed-reconcile-data-fixture"
        typed_fake = build / "typed-reconcile-foreign-fault-fixture"
        error_real = build / "error-point-sqlite-fixture"
        error_fake = build / "error-point-foreign-fault-fixture"
        insert_real = build / "insert-observation-sqlite-fixture"
        insert_fake = build / "insert-observation-foreign-fault-fixture"
        durable_real = build / "durable-open-sqlite-fixture"
        durable_fake = build / "durable-open-foreign-fault-fixture"
        linking = [policy_path, "-Wl,-rpath," + str(policy_path.parent), "-Wl,-z,defs"]
        objects = []
        for label, source in (("bridge", native / "hia_sqlite_bridge.c"),
                              ("real-test", tests / "test_hia_sqlite_bridge_real.c"),
                              ("foreign-double", tests / "fake_sqlite_for_bridge.c"),
                              ("fault-test", tests / "test_hia_sqlite_bridge_faults.c"),
                              ("typed-real-test", tests / "test_hia_sqlite_reconcile_real.c"),
                              ("typed-fault-test", tests / "test_hia_sqlite_reconcile_faults.c"),
                              ("error-real-test", tests / "test_hia_sqlite_error_capture_real.c"),
                              ("error-fault-test", tests / "test_hia_sqlite_error_capture_faults.c"),
                              ("insert-real-test", tests / "test_hia_sqlite_insert_observation_real.c"),
                              ("insert-fault-test", tests / "test_hia_sqlite_insert_observation_faults.c"),
                              ("durable-real-test", tests / "test_hia_sqlite_durable_open_real.c"),
                              ("durable-fault-test", tests / "test_hia_sqlite_durable_open_faults.c")):
            target = build / (label + ".o")
            run("compile-" + label, [*common, "-c", source, "-o", target])
            objects.append(target)
        # All ten fixtures use this one actual bridge.o. No test variant replaces its
        # HIA request/ACK/handle code; only the linked foreign provider differs.
        run("link-real", [compiler_path, "-pthread", objects[0], objects[1],
            *linking, sqlite_path, "-Wl,-rpath," + str(sqlite_path.parent), "-o", real])
        run("link-faults", [compiler_path, "-pthread", objects[0], objects[2], objects[3],
            *linking, "-o", fake])
        run("link-typed-real", [compiler_path, "-pthread", objects[0], objects[4],
            *linking, sqlite_path, "-Wl,-rpath," + str(sqlite_path.parent), "-o", typed_real])
        run("link-typed-faults", [compiler_path, "-pthread", objects[0], objects[2], objects[5],
            *linking, "-o", typed_fake])
        run("link-error-real", [compiler_path, "-pthread", objects[0], objects[6],
            *linking, sqlite_path, "-Wl,-rpath," + str(sqlite_path.parent), "-o", error_real])
        run("link-error-faults", [compiler_path, "-pthread", objects[0], objects[2], objects[7],
            *linking, "-o", error_fake])
        run("link-insert-real", [compiler_path, "-pthread", objects[0], objects[8],
            *linking, sqlite_path, "-Wl,-rpath," + str(sqlite_path.parent), "-o", insert_real])
        run("link-insert-faults", [compiler_path, "-pthread", objects[0], objects[2], objects[9],
            *linking, "-o", insert_fake])
        run("link-durable-real", [compiler_path, "-pthread", objects[0], objects[10],
            *linking, sqlite_path, "-Wl,-rpath," + str(sqlite_path.parent), "-o", durable_real])
        run("link-durable-faults", [compiler_path, "-pthread", objects[0], objects[2], objects[11],
            *linking, "-o", durable_fake])
        capture.copy_file(build / "bridge.preprocessed.c", "actual-build/bridge.preprocessed.c")
        for path in objects:
            capture.copy_file(path, "actual-build/" + path.name)
        capture.copy_file(real, "actual-build/real-sqlite-fixture")
        capture.copy_file(fake, "actual-build/foreign-fault-fixture")
        capture.copy_file(typed_real, "actual-build/typed-reconcile-data-fixture")
        capture.copy_file(typed_fake, "actual-build/typed-reconcile-foreign-fault-fixture")
        capture.copy_file(error_real, "actual-build/error-point-sqlite-fixture")
        capture.copy_file(error_fake, "actual-build/error-point-foreign-fault-fixture")
        capture.copy_file(insert_real, "actual-build/insert-observation-sqlite-fixture")
        capture.copy_file(insert_fake, "actual-build/insert-observation-foreign-fault-fixture")
        capture.copy_file(durable_real, "actual-build/durable-open-sqlite-fixture")
        capture.copy_file(durable_fake, "actual-build/durable-open-foreign-fault-fixture")
        capture.manifest("before-fixture-execution.json", native_fixture_passed=False,
                         actual_c_compiler_used=True, product_writer_migrated=False)
        run("actual-fault-fixture", [fake], expected_marker="FAKE_FOREIGN_FACTS_WITH_ACTUAL_HIA_POLICY_ONLY_OK")
        database = build / "fresh-test-only.sqlite3"
        require(not database.exists(), "real fixture database must be a fresh O_EXCL path")
        run("actual-sqlite-fixture", [real, database],
            expected_marker="ACTUAL_SQLITE_AND_ACTUAL_HIA_POLICY_FIXTURE_ONLY_OK")
        run("actual-typed-fault-fixture", [typed_fake],
            expected_marker="FIXED_RECONCILE_DATA_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK")
        typed_database = build / "fresh-reconcile-data-only.sqlite3"
        require(not typed_database.exists(), "typed data fixture database must be a fresh O_EXCL path")
        run("actual-typed-sqlite-fixture", [typed_real, typed_database],
            expected_marker="ACTUAL_SQLITE_FIXED_RECONCILE_DATA_WITH_ACTUAL_HIA_ONLY_OK")
        run("actual-error-fault-fixture", [error_fake],
            expected_marker="SQLITE_ERROR_POINT_CAPTURE_WITH_ACTUAL_HIA_FOREIGN_FACTS_ONLY_OK")
        error_database = build / "fresh-error-point-only.sqlite3"
        require(not error_database.exists(), "error snapshot fixture requires a fresh O_EXCL path")
        run("actual-error-sqlite-fixture", [error_real, error_database],
            expected_marker="ACTUAL_SQLITE_ERROR_POINT_SNAPSHOT_WITH_ACTUAL_HIA_ONLY_OK")
        run("actual-insert-fault-fixture", [insert_fake],
            expected_marker="INSERT_OBSERVATION_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK")
        insert_database = build / "fresh-insert-observation-only.sqlite3"
        require(not insert_database.exists(), "INSERT observation fixture requires a fresh O_EXCL path")
        run("actual-insert-sqlite-fixture", [insert_real, insert_database],
            expected_marker="ACTUAL_SQLITE_INSERT_OBSERVATION_RAISE_IGNORE_WITH_ACTUAL_HIA_ONLY_OK")
        run("actual-durable-fault-fixture", [durable_fake],
            expected_marker="DURABLE_OPEN_PROFILE_FOREIGN_FACTS_WITH_ACTUAL_HIA_ONLY_OK")
        durable_database = build / "fresh-durable-open-only.sqlite3"
        require(not durable_database.exists(), "durable open fixture requires a fresh O_EXCL path")
        run("actual-durable-sqlite-fixture", [durable_real, durable_database],
            expected_marker="ACTUAL_SQLITE_DURABLE_OPEN_PROFILE_WITH_ACTUAL_HIA_ONLY_OK")
    for path, raw in {**source_before, **original}.items():
        require(path.read_bytes() == raw, "actual input changed during qualification: " + str(path))
    # All surviving outputs are retained; no cleanup deletes binaries or fixture DB.
    for path in sorted(build.iterdir()):
        if path.is_file():
            capture.copy_file(path, "actual-build/final/" + path.name)
    result = {"qualification": "DURABLE_OPEN_V5_C_BRIDGE_WITH_ACTUAL_HIA_POLICY_AND_ISOLATED_SQLITE_FIXTURES_ONLY",
              "policy_sha256": digest(original[policy_path]), "provider_sha256": digest(original[sqlite_path]),
              "actual_c_compiler_used": True, "actual_hia_policy_executed": True,
              "same_actual_bridge_object_linked_into_all_ten_fixtures": True,
              "actual_intermediate_objects_retained": True,
              "deterministic_foreign_fault_fixture_passed": True, "real_sqlite_fixture_passed": True,
              "typed_foreign_data_fault_fixture_passed": True, "typed_actual_sqlite_fixture_passed": True,
              "error_point_foreign_fault_fixture_passed": True, "error_point_actual_sqlite_fixture_passed": True,
              "insert_observation_foreign_fault_fixture_passed": True,
              "insert_observation_actual_sqlite_fixture_passed": True,
              "durable_open_foreign_fault_fixture_passed": True,
              "durable_open_actual_sqlite_fixture_passed": True,
              "actual_stage_count": 34,
              "existing_only_open_omits_original_pool_create_flag": True,
              "configuration_failure_separate_from_actual_open_return": True,
              "profile_applied_on_every_explicit_session_reopen": True,
              "original_opening_cancel_refusal_preserved": True,
              "automatic_open_or_business_retry_implemented": False,
              "original_sqlx_worker_pool_and_cache_parity": False,
              "original_sqlx_pragma_virtual_statement_lifecycle_parity": False,
              "effective_synchronous_setting_independently_attested": False,
              "historical_execution_append_preservation_proved": False,
              "original_durable_pool_create_missing_supported": False,
              "zero_changes_never_added_as_write_failure_predicate": True,
              "original_negative_changes_panic_behavior_matched": False,
              "durable_precommit_observation_retention_installed": False,
              "production_database_accessed": False, "product_dispatch_installed": False,
              "full_original_reconcile_transaction_implemented": False,
              "business_unknown_commit_readback_implemented": False,
              "full_sqlite_native_dependency_closure_admitted": False,
              "full_sqlx_error_display_and_store_wrapper_parity": False,
              "sqlx_allocation_panic_behavior_parity": False,
              "full_fetch_all_business_consumer_integrated": False,
              "rust_sqlx_error_reconstruction_compiled_or_executed": False,
              "original_cached_statement_reset_lifecycle_matched": False,
              "original_unlock_notify_retry_semantics_implemented": False,
              "source_and_native_inputs_unchanged": True}
    capture.write_json("bridge-gate-result.json", result)
    capture.manifest("capture-manifest.json", qualification=result["qualification"], product_writer_migrated=False)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
