"""Read and bind original receipts only; never import numerical/science modules."""
import ast
import hashlib
import json
from pathlib import Path
import re
import zipfile


ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT.parent
ART = ROOT / "original_outputs/artifacts"
canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
sha = lambda raw: hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def main():
    plan = read_json(PACKAGE / "plan_admission_r1/PLAN.stdout.txt")["result"]
    executed = read_json(ROOT / "EXECUTE.stdout.txt")["result"]
    collected = read_json(ROOT / "COLLECT.stdout.txt")["result"]
    assert executed["intent"] == collected["intent"] == plan["intent"]
    assert executed["digest"] == collected["digest"] == plan["digest"] == sha(canonical(plan["intent"]))
    assert collected["request_id"] == plan["request_id"] == "b949-quadratic-independent-colab-20261230-r1"
    assert collected["state"] == "COLLECTED"
    assert collected["outcome"]["provider_terminal_state"] == "failed"
    assert collected["outcome"]["compute_succeeded"] is False
    outputs = collected["outputs"]
    files = {row["name"]: row for row in outputs["files"]}
    assert len(files) == len(outputs["files"]) == 13
    expected = collected["intent"]["artifacts"]
    assert len(expected) == len(set(expected)) == 29
    missing = sorted(set(expected) - files.keys())
    assert missing == outputs["missing_expected_artifacts"]
    assert missing == sorted(f"quadratic_{seed}_{suffix}" for seed in (2941, 2942, 2943, 2944)
                             for suffix in ("STATUS.json", "moments.npz", "readout.npz", "validation.npz"))
    matrix = []
    for name in expected:
        path = ART / name
        if name not in files:
            assert not path.exists()
            matrix.append(dict(name=name, received=False, status="NOT_PRODUCED_IN_FAILED_ATTEMPT"))
            continue
        raw = path.read_bytes()
        entry = files[name]
        assert len(raw) == entry["bytes"] == collected["artifact_manifest"][name]["size"]
        assert sha(raw) == entry["sha256"] == collected["artifact_manifest"][name]["sha256"]
        matrix.append(dict(name=name, received=True, status="ORIGINAL_BYTES_VERIFIED",
                           bytes=len(raw), sha256=sha(raw)))
    for stream, row in outputs["logs"].items():
        raw = (ROOT / "original_outputs/logs" / (stream + ".log")).read_bytes()
        assert row["complete"] is True and len(raw) == row["bytes"] and sha(raw) == row["sha256"]

    index = read_json(ROOT / "ORIGINAL_OUTPUT_INDEX.json")
    archive = (ROOT / "ORIGINAL_OUTPUTS.zip").read_bytes()
    assert sha(archive) == index["archive_sha256"] and len(archive) == index["archive_bytes"]
    with zipfile.ZipFile(ROOT / "ORIGINAL_OUTPUTS.zip") as source:
        assert source.testzip() is None
        assert source.namelist() == [row["path"] for row in index["files"]]
        for row in index["files"]:
            raw = source.read(row["path"])
            assert raw == (ROOT / "original_outputs" / row["path"]).read_bytes()
            assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
            assert hashlib.sha1(b"blob " + str(len(raw)).encode() + bytes([0]) + raw).hexdigest() == row["git_blob_sha1"]

    binding = collected["private_input_execution"]
    identity = {key: binding[key] for key in ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")}
    attestation = read_json(ART / "hepta-input-attestation.json")
    assert {key: attestation[key] for key in identity} == identity
    assert attestation["router_binding"] == binding["private_inputs"]["router_binding"]
    assert attestation["router_binding"]["task_id"] == collected["request_id"]
    assert attestation["router_binding"]["intent_sha256"] == plan["digest"]
    assert attestation["files"] == plan["intent"]["private_input_files"]
    assert attestation["manifest_sha256"] == plan["intent"]["private_input_manifest_sha256"]
    assert attestation["all_file_bytes_verified_before_child"] is True
    assert attestation["all_file_bytes_unchanged_after_child"] is True

    resource = read_json(ART / "hepta-process-resources.json")
    assert resource["identity"] == identity and resource["code_sha256"] == plan["intent"]["source_sha256"]
    assert resource["profile"] == plan["intent"]["colab_private_input_protocol"]["process_profile"]
    assert resource["actual_rlimits"] == {"AS": [16 << 30, 16 << 30], "CPU": [550, 560],
                                           "FSIZE": [4 << 20, 4 << 20], "NOFILE": [64, 64], "CORE": [0, 0]}
    assert resource["affinity"] == [0] and resource["nice"] == 15 and resource["cgroup_enforced"] is False
    assert resource["source_imports_before_limits"] is False
    bootstrap = read_json(ART / "quadratic_BOOTSTRAP.json")
    assert bootstrap["request_id"] == "b949-quadratic-frozen-four-seed-20261230-v1"
    assert bootstrap["status"] == "verified_private_inputs"
    assert bootstrap["cloud_entry_sha256"] == plan["intent"]["source_sha256"]
    before = dict(attestation, all_file_bytes_unchanged_after_child=None)
    assert sha(canonical(before)) == bootstrap["input_attestation_sha256_at_entry"]
    original_inputs = read_json(PACKAGE / "evidence/sdk_input_snapshot.stdout.txt")["files"]
    for row in bootstrap["archives"]:
        previous = original_inputs[row["file"]]
        assert row["bytes"] == previous["bytes"] and row["sha256"] == previous["sha256"]
        assert row["members"] == previous["members"]
    assert [len(row["members"]) for row in bootstrap["archives"]] == [29, 14]

    qualification = read_json(ART / "quadratic_QUALIFICATION.json")
    log = (ART / "quadratic_qualification.stderr.txt").read_text()
    passed = re.findall(r"^(test_[^ ]+) \(([^)]+)\) \.\.\. ok$", log, re.MULTILINE)
    assert len(passed) == len(set(passed)) == 18 and "Ran 18 tests in 0.569s\n\nOK\n" in log
    assert qualification["accepted"] is True and qualification["exit_code"] == 0
    assert qualification["encoder_forward_calls"] == qualification["natural_text_quadratic_fits"] == 0
    assert qualification["command"] == ["/usr/bin/python3", "-B", "-m", "unittest", "-v",
                                          "test_quadratic_readout", "test_replay_identity", "test_execution_contract"]

    result = read_json(ART / "quadratic_RESULTS.json")
    preflight = read_json(ART / "quadratic_PREFLIGHT.json")
    supervisor = read_json(ART / "quadratic_SUPERVISOR.json")
    progress = read_json(ART / "quadratic_PROGRESS.json")
    gate = result["file_gate"]
    assert gate["matched_files"] == gate["required_files"] == len(gate["files"]) == 28
    assert all(row["matched"] and row["actual"] == row["expected"] for row in gate["files"])
    assert result["status"] == "failed_not_complete" and result["error_type"] == "IdentityFailure"
    assert result["error"] == result["error_gate"]["gate"] == "actual BLAS threads equal two"
    assert preflight["error_gate"] == result["error_gate"] and len(result["error_gate"]["observed"]) == 1
    assert result["error_gate"]["observed"][0]["num_threads"] == 1
    assert result["runs"] == [] and result["quadratic_fit_attempts"] == 0
    assert preflight["seeds"] == progress["preflight"] == []
    assert preflight["all_four_passed_before_any_quadratic_fit"] is False
    assert result["resources"]["forward_attempts"] == {} and result["resources"]["retained_hidden_cache_bytes"] == 0
    assert result["encoder_training"] is result["new_test_evaluation"] is result["new_hyperparameter_selection"] is False
    assert supervisor["status"] == "failed_not_complete" and supervisor["science_started"] is True
    assert supervisor["complete_four_seed_comparison"] is False and supervisor["runtime_dependencies_installed"] is False
    assert supervisor["provider_limits_modified"] is False
    assert supervisor["stages"][0] == qualification
    worker = supervisor["stages"][1]
    assert worker["exit_code"] == 2 and worker["status"] == "exited" and worker["accepted"] is False
    assert supervisor["elapsed_seconds"] < 570
    assert all(row["observed_child_peak_rss_bytes"] <= 1 << 30 and row["supervisor_maximum_rss_bytes"] <= 1 << 30
               and row["peak_working_file_bytes"] <= 128 << 20 for row in supervisor["stages"])
    inventory = read_json(ART / "quadratic_ARTIFACTS.json")
    assert len(inventory["files"]) == 26 and inventory["excludes_provider_owned_attestations"] is True
    scientific_bytes = 0
    for row in inventory["files"]:
        assert row["present"] == (row["file"] in files)
        if row["present"]:
            raw = (ART / row["file"]).read_bytes()
            assert len(raw) == row["bytes"] <= 4 << 20 and sha(raw) == row["sha256"]
            scientific_bytes += len(raw)
    assert scientific_bytes == inventory["total_bytes_excluding_this_inventory"] == 40412
    scientific_bytes += (ART / "quadratic_ARTIFACTS.json").stat().st_size
    assert scientific_bytes <= 32 << 20

    release = collected["receipts"]["release"]
    assert release["phase"] == "released" and release["owned_kernel"] is release["owned_runtime"] is True
    assert release["release_submit_attempts"] == release["runtime_submit_attempts"] == release["kernel_submit_attempts"] == 1
    assert release["key"] == plan["provision_key"] and release["endpoint"] == binding["endpoint"] and release["kernel_id"] == binding["kernel_id"]
    assert release["resource_contract"] == plan["intent"]["colab_resource_contract"]
    assert collected["effects"]["release"]["status"] == "confirmed"
    receipt = dict(schema="hepta.quadratic.r1.original-result-joint-verification.v1",
        evidence_integrity="PASS", scientific_status="FAILED_BEFORE_FIRST_SEED_PREFLIGHT_NO_NATURAL_TEXT_FIT",
        first_error=result["error_gate"], request_id=collected["request_id"], plan_digest=plan["digest"],
        provider_state=collected["outcome"]["provider_terminal_state"], collection_state=collected["state"],
        requested_artifacts=29, received_artifacts=13, missing_seed_artifacts=16,
        controls_passed=18, controls_failed=0, controls_unittest_seconds=0.569,
        controls_child_wall_seconds=qualification["wall_seconds"], controls_encoder_forward_calls=0,
        original_input_files_matched=28, original_archive_members_matched=43,
        seed_preflights_started=0, seed_preflights_passed=0, actual_encoder_forward_calls=0,
        natural_text_quadratic_fit_attempts=0, natural_text_validation_metrics_produced=False,
        worker_exit_code=2, worker_wall_seconds=worker["wall_seconds"], total_inner_elapsed_seconds=supervisor["elapsed_seconds"],
        worker_observed_peak_rss_bytes=worker["observed_child_peak_rss_bytes"],
        actual_python=resource["python"], actual_python_executable=resource["python_executable"],
        actual_rlimits=resource["actual_rlimits"], actual_affinity=resource["affinity"], actual_nice=resource["nice"],
        source_imports_before_limits=False, target_torch_and_threadpoolctl_import_reached=True,
        torch_numpy_distribution_versions_not_recorded_before_failure=True,
        input_before_and_after_verified=True, entry_attestation_digest_reconstructed_exact=True,
        scientific_output_bytes=scientific_bytes, original_output_zip_sha256=index["archive_sha256"],
        release_phase=release["phase"], release_submit_attempts=1,
        dependency_installation=False, scientific_retries=0, old_request_reexecutions=0,
        no_performance_or_bp_superiority_inference=True)
    for name, value in (("ARTIFACT_ACCEPTANCE_29.json", matrix), ("JOINT_VERIFICATION.json", receipt)):
        with (ROOT / name).open("x") as handle:
            handle.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
