"""Source, protocol and qualification gates; all before numerical-library import."""
from pathlib import Path
import re

import hcsn_io as io
from actual_bindings import PINS

CORE_SHA = "abc525457126f96fd618fbb48b5260f5e00ddd3d06d67840ada3c09d7f2f76ac"
CLEANUP_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"
QUAL_PROFILE = {"wall_seconds": 60, "cpu_soft_seconds": 30, "cpu_hard_seconds": 31,
    "address_space_bytes": 536870912, "file_bytes": 8388608}
ACTUAL_PROFILE = {"wall_seconds": 240, "cpu_soft_seconds": 210, "cpu_hard_seconds": 211,
    "address_space_bytes": 536870912, "file_bytes": 8388608}
CASE_NAMES = [
    "exact_binary_and_decimal_codecs", "nearest_even_and_signed_interval_oracle",
    "query_and_complete_seven_observations", "one_positive_7D_affine_trajectory",
    "overwide_interval_no_commit", "observed_asset_prefix_and_class_restore",
    "journal_start_zero_oracle", "primary_oracle_secondary_journal"]

def read_freeze(base, path, expected_sha, progress):
    io.need(path.resolve() == (base / "SOURCE_FREEZE_V1.json").resolve(), "fixed source-freeze path")
    io.need(type(expected_sha) is str and re.fullmatch("[0-9a-f]{64}", expected_sha), "expected freeze SHA")
    raw = io.read_raw(path, 65536, progress, "source_freeze")
    io.need(io.identity(raw)["sha256"] == expected_sha, "source-freeze identity")
    freeze = io.parse_json(raw)
    io.need(type(freeze) is dict and freeze.get("schema") == "hepta.hcsn.async.source-freeze.v1",
            "source-freeze schema")
    files = freeze.get("files")
    io.need(type(files) is dict and 1 <= len(files) <= 59, "frozen source roster plus five admission members")
    for name, record in files.items():
        io.relative(name); io.file_record(record)
    required = set(PINS) | {"FIXED_DEPENDENCIES_V1.json", "exact_async_core.py",
        "exact_endpoint_codec.py", "observed_point.py", "actual_bindings.py", "hcsn_io.py",
        "run_contract.py", "run_hcsn_async.py", "bounded_process.py", "wire_process_cleanup_v2.py",
        "test_stub_qualification.py", "stub_support.py", "qualify_hcsn_stub.py",
        "PROTOCOL_V1.json", "QUALIFICATION_PROTOCOL_V1_ZH.md"}
    io.need(required <= set(files), "complete execution and qualification dependency roster")
    io.need(files["exact_async_core.py"]["sha256"] == CORE_SHA and
            files["wire_process_cleanup_v2.py"]["sha256"] == CLEANUP_SHA, "approved core/cleanup identities")
    io.need(all(files[name] == pin for name, pin in PINS.items()), "fixed historical dependency identities")
    return freeze, io.identity(raw)

def protocol_contract(protocol):
    wanted = {"schema": "hepta.hcsn.async.protocol.v1", "target": "clean_d2",
        "mode": "one_serial_process_seven_logical_owners",
        "dimension": 7, "B": 7, "tau": 6, "epoch_events": 13, "max_events": 130,
        "max_graph_observations": 141, "extra_startup_observations": 0,
        "rho": ["1", "100000"], "q": ["3", "10"], "epsilon": ["1", "100000000000000"],
        "root_tolerance": ["1", "10000000000"], "initial_envelope": ["1", "140000"],
        "grid_bits": 48, "mpmath_version": "1.3.0", "interval_decimal_precision": 80,
        "internal_wall_seconds": 180, "whole_point_cache": False, "automatic_retries": 0,
        "Hessian_calls": 0, "old_solver_calls": 0, "TRUTHS_reads": 0,
        "actual_profile": ACTUAL_PROFILE, "qualification_profile": QUAL_PROFILE,
        "bundle_archive_cap": 2097152, "bundle_unpacked_cap": 8388608,
        "bundle_member_cap": 64, "collected_artifact_cap": 25165824,
        "colab_executable_source_hard_cap": 262144,
        "physical_network_measured": False,
        "provider_policy": "root chooses one normal HeptaRuntime Colab task after source and qualification review"}
    io.need(protocol == wanted, "exact fixed protocol; no silent budget/algorithm changes")
    return protocol

def qualification_contract(controls, receipt, freeze_sha):
    io.need(controls.get("schema") == "hepta.hcsn.async.stub-controls.v1" and
            controls.get("source_freeze_sha256") == freeze_sha and
            controls.get("attempted") == controls.get("passed") == 8, "eight stub groups passed")
    io.need([x.get("name") for x in controls.get("cases", [])] == CASE_NAMES and
            all(x.get("passed") is True and x.get("completed") is True for x in controls["cases"]),
            "fixed finite stub case roster")
    for name in ("real_graph_imports", "real_graph_calls", "Hessian_calls", "old_target_solver_calls",
                 "TRUTHS_files_read", "actual_runs", "cloud_runs"):
        io.need(controls.get(name) == 0, "stub isolation: " + name)
    io.need(controls.get("real_numeric_library_imported") is False and
            controls.get("core_run_attempts") == 6 and
            type(controls.get("stub_oracle_calls")) is int and controls["stub_oracle_calls"] <= 146,
            "finite six core invocations with no numeric library")
    io.need(receipt.get("schema") == "hepta.hcsn.async.stub-operator.v1" and
            receipt.get("status") == "passed" and receipt.get("source_freeze_sha256") == freeze_sha and
            receipt.get("source_unchanged") is True and not receipt.get("errors"),
            "qualification operator gate")
    io.need(receipt.get("process", {}).get("known_successful_exit") is True,
            "qualified child known terminal")

def admission_contract(base, authorization_path, expected_sha, freeze_sha, progress):
    io.need(authorization_path.resolve() ==
            (base / "admission/ACTUAL_AUTHORIZATION_V1.json").resolve(), "fixed authorization path")
    raw = io.read_raw(authorization_path, 65536, progress, "actual_authorization")
    io.need(io.identity(raw)["sha256"] == expected_sha, "actual-authorization identity")
    authorization = io.parse_json(raw)
    io.need(type(authorization) is dict and set(authorization) == {
        "schema", "request_id", "source_freeze_sha256", "root_review", "qualification",
        "actual_runs_authorized", "method"}, "authorization fields")
    io.need(authorization["schema"] == "hepta.hcsn.async.authorization.v1" and
            authorization["source_freeze_sha256"] == freeze_sha and
            authorization["actual_runs_authorized"] == 1 and
            authorization["method"] == "root-reviewed-single-dispatch" and
            type(authorization["request_id"]) is str and
            re.fullmatch("[a-z0-9][a-z0-9_-]{0,95}", authorization["request_id"]),
            "one independently reviewed actual request")
    qualification = authorization["qualification"]
    io.need(set(qualification) == {"admission/STUB_CONTROLS.json", "admission/STUB_OPERATOR_RECEIPT.json"},
            "two qualification evidence files")
    review = authorization["root_review"]
    io.need(type(review) is dict and set(review) == {"admission/ROOT_ACTUAL_REVIEW.md"},
            "one explicit root review")
    entries = qualification | review
    found, cached, errors = io.scan(base, entries, progress, "admission", cache=entries)
    io.need(not errors and len(found) == 3, "qualification and root-review evidence identities")
    controls = io.parse_json(cached["admission/STUB_CONTROLS.json"])
    receipt = io.parse_json(cached["admission/STUB_OPERATOR_RECEIPT.json"])
    io.need(receipt["artifacts"]["STUB_CONTROLS.json"] ==
            qualification["admission/STUB_CONTROLS.json"], "operator binds exact controls")
    qualification_contract(controls, receipt, freeze_sha)
    io.need(bool(cached["admission/ROOT_ACTUAL_REVIEW.md"].strip()), "nonempty explicit root review")
    return authorization, io.identity(raw), found

