#!/usr/bin/env python3
"""Verify retained bytes and admission gates; never import or rerun scientific code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require(ok, label):
    if not ok:
        raise ValueError(label)

def read_zip(name, expected_sha, expected_count):
    raw = (ROOT / name).read_bytes()
    require(sha(raw) == expected_sha, name + " SHA256")
    with zipfile.ZipFile(ROOT / name) as archive:
        info = archive.infolist()
        names = [item.filename for item in info]
        require(len(names) == len(set(names)) == expected_count, name + " exact unique roster")
        for item in info:
            path = PurePosixPath(item.filename)
            require(not path.is_absolute() and ".." not in path.parts and not item.is_dir(),
                    name + " safe file name")
        require(archive.testzip() is None, name + " CRC")
        members = {name: archive.read(name) for name in names}
    return raw, members

def identity(name, raw):
    return {"relative_path": name, "bytes": len(raw), "sha256": sha(raw)}

def require_reference(row, files, label):
    name = row["relative_path"]
    require(name in files and row == identity(name, files[name]), label + " " + name)

def mapping(files):
    return {name: {"bytes": len(raw), "sha256": sha(raw)} for name, raw in files.items()}

def main():
    meta = json.loads((ROOT / "READBACK_INPUT.json").read_bytes())
    approved = meta["approved_run"]
    supervisor = meta["supervisor"]
    status = meta["original_status"]
    original_read = meta["original_read"]
    approved_raw = meta["approved_run_text"].encode("utf-8")
    request_sha = sha(approved_raw)
    require(request_sha == "00584d675bd47bc481b5b869df84b245546f35850d07feb0a43e457ab989826f",
            "exact approved request")
    require(approved["run_admitted"] is True and
            approved["review_status"] == "ROOT_FINAL_RUN_REVIEW_PASSED", "admission")
    require(status["job_id"] == "1a2c9c6db28-13a23-1f9" and status["state"] == "succeeded"
            and status["exit_code"] == 0 and status["timed_out"] is False
            and status["automatic_retry"] is False and status["output_complete"] is True
            and status["output_durable"] is True
            and all(value is False for value in status["log_truncated"].values()),
            "original Runtime terminal")
    require(meta["scientific_request"]["idempotency_key"] ==
            approved["runtime_idempotency_key"] ==
            "b949-finite-v2-scientific-28case-20261230-r1", "one original request key")
    require(supervisor["request_sha256"] == request_sha and supervisor["intake_passed"] is True
            and supervisor["process_exit_code"] == 0
            and meta["process_exit"]["process_exit_code"] == 0, "supervisor/child exits")
    stdout = original_read["stdout"]
    stderr = original_read["stderr"]
    require(stdout["eof"] and stderr["eof"] and stdout["offset"] == stderr["offset"] == 0
            and stdout["next_offset"] == stdout["size"] == 127
            and stderr["next_offset"] == stderr["size"] == 0, "complete original logs")
    require(bytes.fromhex(stdout["bytes_hex"]).decode() == stdout["text"]
            and bytes.fromhex(stderr["bytes_hex"]).decode() == stderr["text"], "raw log bytes")
    emitted = json.loads(stdout["text"])
    require(emitted["event"] == "supervisor_result_retained"
            and emitted["intake_passed"] is True and emitted["process_exit_code"] == 0,
            "final emitted gate")
    require(0 <= supervisor["elapsed_seconds_after_archive"] <= emitted["elapsed_seconds"] < 90,
            "archive/report 90-second gates")

    source_raw, source = read_zip("FROZEN_SOURCE_ORIGINAL.zip",
        approved["archive_sha256"], 47)
    require(len(source_raw) == 139029 and sum(map(len, source.values())) == 383944,
            "original source byte counts")
    require(mapping(source) == supervisor["source_before"] == supervisor["source_after"],
            "all 47 source identities before/after")
    freeze_raw = source["SOURCE_FREEZE_V2.json"]
    require(sha(freeze_raw) == approved["freeze_sha256"], "freeze identity")
    freeze = json.loads(freeze_raw)
    require(freeze["status"] == "SOURCE_ONLY" and freeze["update_calls"] == 0
            and freeze["reference_evaluations"] == 0, "historical source metadata unchanged")

    allow_raw = (ROOT / "LITERAL_ARTIFACT_ALLOWLIST.json").read_bytes()
    transport_raw = (ROOT / "SOURCE_TRANSPORT_MANIFEST.json").read_bytes()
    require(sha(allow_raw) == approved["allowlist_sha256"], "allowlist pin")
    require(sha(transport_raw) == approved["transport_manifest_sha256"], "transport manifest pin")
    allow = json.loads(allow_raw)
    archive_expected = supervisor["retention"]["archive"]
    output_raw, files = read_zip("SCIENCE_OUTPUT_ORIGINALS.zip",
                                archive_expected["sha256"], 111)
    require(len(output_raw) == archive_expected["bytes"] == 139489, "output ZIP byte count")
    for chunk in meta["archive_chunks"]:
        part = output_raw[chunk["offset"]:chunk["next_offset"]]
        require(sha(part) == chunk["chunk_sha256"], "actual transported chunk SHA")
    require(set(files) == set(allow["normal_completion_expected_names"]),
            "exact 111-name normal roster")
    require(len(files) <= allow["maximum_files_in_any_actual_output"] == 128
            and max(map(len, files.values())) <= allow["maximum_file_bytes"] == 2097152,
            "file/individual byte caps")
    total_bytes = sum(map(len, files.values()))
    require(total_bytes == 1618392 and
            total_bytes <= allow["maximum_bytes_including_artifact_manifest"] == 33554432,
            "inclusive output byte cap")
    manifest_raw = files["ARTIFACT_MANIFEST.json"]
    manifest = json.loads(manifest_raw)
    expected_rows = [identity(name, files[name]) for name in sorted(files)
                     if name != "ARTIFACT_MANIFEST.json"]
    require(manifest["files_excluding_self"] == expected_rows
            and manifest["files_including_self"] == len(files)
            and manifest["bytes_excluding_self"] == total_bytes - len(manifest_raw)
            and manifest["bytes_including_self"] == total_bytes
            and manifest["self_identity_external"] is True, "inclusive artifact manifest")
    require(manifest == meta["output_manifest"], "separately read manifest")
    require(supervisor["retention"]["files"] ==
            [identity(name, files[name]) for name in sorted(files)],
            "supervisor all-member identities")
    require(supervisor["retention"]["total_bytes"] == total_bytes
            and all(supervisor["retention"]["gates"].values()), "original retention gates")

    qualification = json.loads(files["QUALIFICATION.json"])
    terminal = json.loads(files["TERMINAL_GATE.json"])
    require(qualification == meta["qualification"] and terminal == meta["terminal_gate"],
            "separately read reports match archive")
    require(qualification["passed"] is True and terminal["passed"] is True
            and qualification["deadline_expired"] is False
            and terminal["deadline_expired"] is False and qualification["primary"] is None
            and not qualification["secondary"] and not qualification["io_retention_errors"],
            "scientific and terminal gates")
    require_reference(terminal["qualification"], files, "terminal qualification pin")
    require(0 <= qualification["elapsed_seconds_including_retention_before_report"] < 60,
            "original internal deadline")
    result = qualification["result"]
    work = qualification["work_at_end"]
    require(result["passed"] is True and result["update_calls"] == work["update_calls"] == 28
            and result["independent_integer_cases"] == work["reference_cases"] == 8
            and result["expected_rejections"] == 20
            and result["functional_or_contract_results"] == 8
            and result["extra_update_calls_for_P07"] == 0, "fixed 28/8/20 counts")
    require(qualification["durable_candidate_results"] == 28
            and qualification["durable_reference_results"] == 28,
            "28 candidate and 28 check records, not 28 integer references")
    ids = [f"P{i:02d}" for i in range(1, 9)] + [f"R{i:02d}" for i in range(1, 21)]
    require([row["case_id"] for row in result["case_checks"]] == ids
            and all(row["passed"] is True for row in result["case_checks"]), "28 frozen case checks")

    input_seal = json.loads(files["INPUT_SEAL.json"])
    output_seal = json.loads(files["CANDIDATE_OUTPUT_SEAL.json"])
    require(input_seal["stage"] == "BEFORE_FIRST_UPDATE" and input_seal["update_calls"] == 0
            and len(input_seal["cases"]) == 28, "input seal order")
    require(input_seal["manual_plan_sha256"] ==
            sha(source["core_basis/MANUAL_CASE_PLAN_V1.json"]), "original manual plan")
    for row in input_seal["cases"]:
        require_reference(row, files, "input seal")
    require({row["relative_path"] for row in input_seal["cases"]} ==
            {f"cases/{case_id}/INPUT.json" for case_id in ids}, "sealed exact input set")
    require(output_seal["stage"] == "ALL_CANDIDATE_OUTPUTS_BEFORE_INDEPENDENT_REFERENCE"
            and output_seal["update_calls"] == 28, "candidate seal order")
    for row in output_seal["files"]:
        require_reference(row, files, "candidate output seal")
    require({f"cases/{case_id}/CANDIDATE.json" for case_id in ids}.issubset(
            {row["relative_path"] for row in output_seal["files"]}), "all candidates sealed")
    for case_id in ids:
        candidate = json.loads(files[f"cases/{case_id}/CANDIDATE.json"])
        check = json.loads(files[f"cases/{case_id}/REFERENCE_CHECK.json"])
        require(candidate["case_id"] == check["case_id"] == case_id and check["passed"] is True
                and check["output_seal_sha256"] == sha(files["CANDIDATE_OUTPUT_SEAL.json"]),
                "per-case source/check binding")
        if case_id.startswith("P"):
            require("independent" in check and "manual" in check
                    and check["independent"] == check["manual"], "retained integer/reference agreement")
        else:
            require("independent" not in check and "error" in check, "expected rejection record")
    mutation = json.loads(files["cases/P07/EXTERNAL_MUTATION.json"])
    require(mutation["update_calls_added"] == 0, "no extra mutation update")

    for name in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"):
        observed = json.loads(files[name])
        require(observed["files_read"] == 43 and len(observed["files"]) == 43
                and observed["source_freeze_sha256"] == approved["freeze_sha256"],
                "scientific source count")
        for row in observed["files"]:
            require_reference(row, source, "scientific source identity")
        require(observed["bytes_read"] == sum(row["bytes"] for row in observed["files"]),
                "scientific source byte count")
    require(json.loads(files["SOURCE_BEFORE.json"]) == qualification["source_before"]
            and json.loads(files["SOURCE_AFTER.json"]) == qualification["source_after"]
            and qualification["source_before"] == qualification["source_after"],
            "43 scientific source identities equal")
    environment = qualification["environment"]
    runtime_identity = supervisor["runtime_identity"]
    require(runtime_identity["interpreter_sha256"] == approved["interpreter"]["sha256"]
            and runtime_identity["real_executable"] == approved["interpreter"]["actual"]
            and runtime_identity["executable"] == approved["interpreter"]["entry"]
            and runtime_identity["pid"] == runtime_identity["pgid"] == runtime_identity["sid"],
            "actual approved interpreter and original group")
    require(environment["python"] == "3.14.4" and environment["affinity_actual"] == [0]
            and environment["as_actual"] == [268435456, 268435456]
            and environment["cpu_seconds_limit"] == [60, 65]
            and environment["file_size_limit"] == 2097152
            and environment["fresh_child_processes_created_by_qualification"] == 0,
            "actual scientific resource limits")
    unknown = ["natural_kernel_error", "learned_prior_error", "calibration_coverage",
               "physical_cost", "integer_limb_work"]
    require(all(result[name] is None for name in unknown), "unknowns remain null")
    require(result["scope"] == "EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY"
            and result["actual_encoder_connected"] is False and result["critic_evaluated"] is False
            and all(result[name] == 0 for name in
                    ["model_calls", "native_calls", "weight_updates", "numerical_root_calls"]),
            "scope retained")

    extraction = ROOT / "originals"
    for name, raw in files.items():
        path = extraction / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    report = {
        "schema": "hepta.finite-belief.independent-original-readback.v1",
        "passed": True,
        "verification_scope": "Read/hash/CRC/roster/seal/source/counter/gate verification only. No scientific import, case construction, update, reference or model execution.",
        "original_job_id": status["job_id"],
        "approved_run_sha256": request_sha,
        "source_archive_sha256": sha(source_raw),
        "output_archive_sha256": sha(output_raw),
        "output_archive_bytes": len(output_raw),
        "source_members": len(source),
        "output_members": len(files),
        "output_bytes_including_manifest": total_bytes,
        "original_runtime_exit_code": status["exit_code"],
        "original_child_exit_code": meta["process_exit"]["process_exit_code"],
        "all_acceptance_gates": True,
        "qualification_passed": qualification["passed"],
        "terminal_passed": terminal["passed"],
        "case_count": 28,
        "case_checks_passed": 28,
        "update_calls": result["update_calls"],
        "independent_integer_cases": result["independent_integer_cases"],
        "expected_rejections": result["expected_rejections"],
        "durable_reference_check_records": 28,
        "extra_P07_update_calls": 0,
        "source_before_after_match": True,
        "original_source_only_metadata_unchanged": True,
        "scientific_elapsed_before_report_seconds": qualification["elapsed_seconds_including_retention_before_report"],
        "supervisor_elapsed_after_archive_seconds": supervisor["elapsed_seconds_after_archive"],
        "supervisor_emitted_elapsed_seconds": emitted["elapsed_seconds"],
        "scope": result["scope"],
        "unknown_quantities": {name: result[name] for name in unknown},
        "physical_cost_inferred_from_elapsed": False,
        "scientific_rerun_performed": False,
        "originals": [identity(name, files[name]) for name in sorted(files)],
    }
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with (ROOT / "INDEPENDENT_READBACK.json").open("xb") as stream:
        stream.write(raw)
    print(json.dumps({key: value for key, value in report.items() if key != "originals"},
                     sort_keys=True))
    print(json.dumps({"report_bytes": len(raw), "report_sha256": sha(raw)}, sort_keys=True))

if __name__ == "__main__":
    main()

