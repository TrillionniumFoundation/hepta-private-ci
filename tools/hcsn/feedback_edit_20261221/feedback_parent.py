"""Verify sealed v3 observations without executing a model or regression solve."""

import csv
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import struct
import zipfile

import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _archive(blob):
    archive = zipfile.ZipFile(io.BytesIO(blob))
    names = archive.namelist()
    _require(len(names) == len(set(names)), "duplicate archive member")
    for item in archive.infolist():
        path = PurePosixPath(item.filename)
        _require(not path.is_absolute() and ".." not in path.parts
                 and "\\" not in item.filename, "unsafe archive member")
        _require(not stat.S_ISLNK(item.external_attr >> 16), "symlink archive member")
        _require(item.file_size <= 32 * 1024 * 1024, "oversized archive member")
    return archive


def _parameters(blob):
    _require(len(blob) == 1526 and blob[:8] == b"HCSNQ001", "unexpected checkpoint")
    _require(struct.unpack_from(">5I", blob, 8) == (1, 1, 7, 166, 1), "checkpoint schema")
    _require(struct.unpack_from(">6H", blob, 28) == (8, 4, 5, 10, 40, 8), "checkpoint dimensions")
    result = np.frombuffer(blob[-166 * 8:], dtype="<f8").copy()
    _require(np.isfinite(result).all(), "nonfinite checkpoint parameters")
    return result


def _saved_metrics(blob, labels, parameters, reported, validation):
    rows = list(csv.reader(io.StringIO(blob.decode("utf-8"))))
    header = ["sample", "label"] + [f"f{i}" for i in range(8)] + [f"l{i}" for i in range(10)]
    _require(rows[0] == header and len(rows) == 257, "unexpected saved fit table")
    values = np.asarray(rows[1:], dtype=np.float64)
    _require(values.shape == (256, 20) and np.isfinite(values).all(), "invalid saved values")
    panel = (37 * np.arange(256) + 17) % 1000
    _require(np.array_equal(values[:, 0], panel), "saved fit panel mismatch")
    _require(np.array_equal(values[:, 1], labels[panel]), "saved fit labels mismatch")
    logits = values[:, 10:]
    reconstructed = values[:, 2:10] @ parameters[76:156].reshape(8, 10) + parameters[156:]
    error = np.abs(logits - reconstructed)
    scaled_error = float(np.max(error / (1.0 + np.maximum(np.abs(logits), np.abs(reconstructed)))))
    _require(scaled_error <= validation["head_logits_scaled_tolerance"], "saved fixed-head logits mismatch")
    losses = []
    for row, label in zip(logits, labels[panel], strict=True):
        maximum = float(max(row))
        # Cancel the common logit offset before adding the small log-sum term.
        losses.append(math.log(math.fsum(math.exp(float(x) - maximum) for x in row))
                      - (float(row[int(label)]) - maximum))
    mean_ce = math.fsum(losses) / len(losses)
    correct = int(np.count_nonzero(np.argmax(logits, axis=1) == labels[panel]))
    _require(reported["operation"] == "features" and reported["dataset"] == "fit_panel"
             and reported["examples"] == 256, "saved metric scope mismatch")
    _require(math.isfinite(reported["mean_ce"]) and
             abs(mean_ce - reported["mean_ce"]) <= validation["saved_ce_absolute_tolerance"],
             "saved CE mismatch")
    _require(correct == reported["correct"] and correct / 256 == reported["accuracy"],
             "saved correct/accuracy mismatch")
    return {"examples": 256, "mean_ce": mean_ce, "correct": correct,
            "accuracy": correct / 256, "maximum_head_logit_absolute_error": float(np.max(error)),
            "maximum_head_logit_scaled_error": scaled_error}


def _phase_costs(phases):
    records = []
    for phase in phases:
        if phase.get("status", "completed") != "completed":
            _require("wall_seconds" not in phase and "cpu_seconds" not in phase,
                     "unexpected timing on unstarted phase")
            continue
        wall, cpu = phase["wall_seconds"], phase["cpu_seconds"]
        _require(math.isfinite(wall) and wall >= 0 and math.isfinite(cpu) and cpu >= 0,
                 "invalid parent phase timing")
        records.append({key: phase[key] for key in ("phase", "exit_code", "wall_seconds", "cpu_seconds")})
    return {"phases": records, "known_phase_wall_seconds": math.fsum(p["wall_seconds"] for p in records),
            "known_phase_cpu_seconds": math.fsum(p["cpu_seconds"] for p in records)}


def _parent_costs(source, specification, results, execution, protocol):
    references = specification["parent_cost_references"]
    prefix = "tools/hcsn/reachable_inverse_20261221/"
    first_blob = source[prefix + "PREEXEC_BUILD_FAILURE.zip"]
    second_blob = source["executor/PREEXEC_DISK_FAILURE.zip"]
    first_identity = json.loads(source[prefix + "PREEXEC_BUILD_FAILURE_IDENTITY.json"])
    second_identity = json.loads(source["executor/PREEXEC_DISK_FAILURE_IDENTITY.json"])
    for blob, identity, reference in (
        (first_blob, first_identity, references["v3_first_compile_failure"]),
        (second_blob, second_identity, references["v3_second_disk_failure"]),
    ):
        _require(hashlib.sha256(blob).hexdigest() == identity["sha256"] == reference["archive_sha256"]
                 and len(blob) == identity["bytes"], "failed-attempt archive identity mismatch")
        _require(reference["scientific_executions"] == 0, "failure reference claims scientific execution")
    with _archive(first_blob) as first:
        first_execution = json.loads(first.read("EXECUTION.json"))
        _require(not any(name.startswith("inverse_output/") for name in first.namelist()),
                 "unexpected first-attempt model output")
    with _archive(second_blob) as second:
        original_truncated = second.read("execution/EXECUTION.json").decode("utf-8")
        recovery = json.loads(second.read("RECOVERY_REPORT.json"))
        _require(not any(name.startswith("execution/inverse_output/") for name in second.namelist()),
                 "unexpected second-attempt model output")
    _require(first_execution["all_phases_succeeded"] is False
             and first_execution["phases"][-1]["status"] == "not started because a build failed",
             "first attempt status mismatch")
    _require(recovery["model_or_owner_started"] is False
             and second_identity["scientific_execution_started"] is False, "second attempt status mismatch")
    try:
        json.loads(original_truncated)
    except json.JSONDecodeError:
        pass
    else:
        raise ValueError("expected preserved truncated second-attempt receipt")
    # Preserve the broken receipt; compare only its already complete phases array.
    start = original_truncated.index('"phases":') + len('"phases":')
    phases, _ = json.JSONDecoder().raw_decode(original_truncated[start:].lstrip())
    second_cost = _phase_costs(phases)
    _require(second_cost["phases"] == recovery["observed_terminal_phases"], "recovery phase mismatch")
    _require(phases[-1]["status"] == "not started because a build failed", "second attempt was started")
    first_cost, success_cost = _phase_costs(first_execution["phases"]), _phase_costs(execution["phases"])
    _require([p["exit_code"] for p in first_cost["phases"]] == [0, 1]
             and [p["exit_code"] for p in second_cost["phases"]] == [0, -6]
             and [p["exit_code"] for p in success_cost["phases"]] == [0, 0, 0], "parent exit codes mismatch")
    _require(first_identity["executor_wall_seconds_through_archive"] ==
             references["v3_first_compile_failure"]["executor_wall_seconds_through_archive"],
             "first-attempt outer timing mismatch")
    _require([p["wall_seconds"] for p in second_cost["phases"]] ==
             references["v3_second_disk_failure"]["known_compile_wall_seconds"], "second compile timing mismatch")
    _require(references["v3_second_disk_failure"]["executor_total_wall_seconds"] is None
             and references["v3_second_disk_failure"]["unknown_is_not_zero"] is True,
             "unknown parent cost cannot be zero")
    _require(success_cost["phases"][-1]["wall_seconds"] ==
             references["v3_success"]["scientific_process_wall_seconds"], "successful owner timing mismatch")
    _require(references["v3_success"]["archive_sha256"] == specification["parent_v3"]["archive_sha256"],
             "successful archive reference mismatch")
    v2_hash = references["v2"]["archive_sha256"]
    _require(protocol["continuation"]["parent_results_archive_sha256"] == v2_hash
             and protocol["baseline_reverse"]["results_archive_sha256"] == v2_hash
             and execution["baseline_archive_sha256"] == v2_hash, "v2 parent reference mismatch")
    attempts = {"first_compile_failure": first_cost, "second_disk_failure": second_cost,
                "successful_attempt": success_cost}
    return {"parent_cost_references": references, "attempts": attempts,
            "known_phase_wall_seconds": math.fsum(x["known_phase_wall_seconds"] for x in attempts.values()),
            "known_phase_cpu_seconds": math.fsum(x["known_phase_cpu_seconds"] for x in attempts.values()),
            "complete_end_to_end_wall_seconds": None,
            "unknown_fields": ["second failed attempt full execution/recovery/archive wall time",
                               "complete cumulative v2-to-v4 end-to-end elapsed time"],
            "v3_worker_counters": results["worker_counters"], "v3_worker_calls": results["worker_calls"],
            "v3_owner_timing": json.loads(source["inverse_output/TIMING.json"]),
            "v2_timing_scope": "inherited references; v2 archive not reopened by this helper",
            "v3_success_archive_timing_scope": "protocol reference; final archive receipt is outside its own ZIP",
            "aggregation": "phase sums exclude nested outer timers; unknown totals remain null; no baseline rerun"}


def load_parent(archive_path, specification, raw_model_path, fit_input_path,
                parent_output_dir, effective_coefficients):
    """Return verified reused arrays/observations and copy sealed evidence to a new directory."""
    archive_blob = Path(archive_path).read_bytes()
    parent = specification["parent_v3"]
    _require(hashlib.sha256(archive_blob).hexdigest() == parent["archive_sha256"]
             and len(archive_blob) == parent["archive_bytes"], "parent ZIP identity mismatch")
    prefix = "inverse_output/"
    candidate_prefix = prefix + "round_0/candidate_3/"
    expected = {"EXECUTION.json", "INPUT_MANIFEST.json"} | {
        prefix + name for name in ("INPUT_RECEIPT.json", "PROTOCOL.json", "RESULTS.json", "TIMING.json",
                                  "raw_parameters.json", "initial_fit_features.csv")
    } | {candidate_prefix + name for name in (
        "CANDIDATE.json", "effective_coefficients.txt", "candidate.hcsnq", "fit_features.csv")}
    _require(set(parent["member_sha256"]) == expected, "parent member whitelist mismatch")
    extras = {prefix + "final.hcsnq", "executor/PREEXEC_DISK_FAILURE.zip",
              "executor/PREEXEC_DISK_FAILURE_IDENTITY.json",
              "tools/hcsn/reachable_inverse_20261221/PREEXEC_BUILD_FAILURE.zip",
              "tools/hcsn/reachable_inverse_20261221/PREEXEC_BUILD_FAILURE_IDENTITY.json"}
    with _archive(archive_blob) as archive:
        source = {name: archive.read(name) for name in sorted(expected | extras)}
    identities = {name: {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob),
                         "individually_pinned": name in expected} for name, blob in source.items()}
    for name, expected_hash in parent["member_sha256"].items():
        _require(identities[name]["sha256"] == expected_hash, f"parent member mismatch: {name}")
    raw_blob, fit_blob = Path(raw_model_path).read_bytes(), Path(fit_input_path).read_bytes()
    raw_hash, fit_hash = hashlib.sha256(raw_blob).hexdigest(), hashlib.sha256(fit_blob).hexdigest()
    _require(raw_hash == specification["model"]["sha256"] and fit_hash == specification["data"]["fit_sha256"],
             "current raw model / fit identity mismatch")
    count = specification["data"]["fit_examples"]
    _require(count == 5999 and fit_blob[:8] == b"HCSNI01\0" and
             struct.unpack_from(">3I", fit_blob, 8) == (count, 8, 10)
             and len(fit_blob) == 20 + count * 8 * 5 * 4 + count, "unexpected fit binary")
    labels = np.frombuffer(fit_blob[-count:], dtype=np.uint8)
    _require(np.all(labels < 10) and specification["data"]["fit_panel_size"] == 256,
             "invalid fit labels or panel size")
    raw_parameters = _parameters(raw_blob)
    stored_raw = json.loads(source[prefix + "raw_parameters.json"])
    saved_parameters = np.asarray(stored_raw["parameters"], dtype="<f8")
    _require(stored_raw["operation"] == "inspect" and saved_parameters.shape == (166,)
             and saved_parameters.tobytes() == raw_parameters.tobytes(), "raw parameter bits mismatch")
    _require(source[prefix + "final.hcsnq"] == raw_blob, "parent final checkpoint differs from raw")
    candidate_blob = source[candidate_prefix + "candidate.hcsnq"]
    candidate_parameters = _parameters(candidate_blob)
    allowed = np.zeros(166, dtype=bool)
    allowed[24:28] = allowed[36:44] = allowed[48:68] = True
    changed = candidate_parameters.view("<u8") != raw_parameters.view("<u8")
    _require(candidate_blob[:198] == raw_blob[:198] and not np.any(changed & ~allowed)
             and int(np.count_nonzero(changed & allowed)) == 32, "parent candidate support / frozen134 mismatch")
    raw_coefficients = np.asarray(effective_coefficients(raw_parameters), dtype=np.float64)
    candidate_coefficients = np.loadtxt(io.StringIO(source[candidate_prefix + "effective_coefficients.txt"].decode()))
    restored_coefficients = np.asarray(effective_coefficients(candidate_parameters), dtype=np.float64)
    _require(raw_coefficients.shape == candidate_coefficients.shape == restored_coefficients.shape == (4, 8)
             and np.isfinite(raw_coefficients).all() and np.isfinite(candidate_coefficients).all()
             and np.isfinite(restored_coefficients).all(), "invalid effective coefficients")
    coefficient_error = float(np.max(np.abs(candidate_coefficients - restored_coefficients)))
    validation = specification["reuse_validation"]
    _require(coefficient_error <= validation["effective_coefficient_absolute_tolerance"],
             "parent effective coefficients mismatch checkpoint")
    _require(np.all(candidate_coefficients[:, 6:] >= specification["direction"]["effective_gain_lower_bound"]),
             "invalid parent positive gains")
    direction = candidate_coefficients - raw_coefficients
    _require(np.isfinite(direction).all() and np.any(direction != 0), "invalid inherited direction")
    results, protocol, input_receipt, execution, candidate = [json.loads(source[name]) for name in (
        prefix + "RESULTS.json", prefix + "PROTOCOL.json", prefix + "INPUT_RECEIPT.json", "EXECUTION.json",
        candidate_prefix + "CANDIDATE.json")]
    _require(results["execution_completed"] is True and results["accepted_rounds"] == 0
             and results["candidate_count"] == 4 and results["stop_reason"] == "no_acceptable_candidate"
             and results["mutable_parameter_changes"] == results["frozen_parameter_changes"] == 0
             and results["final_model_sha256"] == raw_hash, "parent result status mismatch")
    _require(results["baseline_reexecuted"] is False and results["body_bp_or_jvp_calls"] == 0
             and results["development_evaluations"] == 1 and execution["all_phases_succeeded"] is True,
             "parent execution scope mismatch")
    _require(candidate["index"] == parent["candidate_index"] == 3 and candidate["round"] == 0
             and candidate["scale"] == parent["parent_scale"] == 0.125
             and candidate["acceptable"] is False and candidate["status"] == "rejected_free_fit_metrics"
             and candidate["patch"]["mutable_parameters"] == 32 and candidate["patch"]["forbidden_changes"] == 0,
             "parent positive reference mismatch")
    _require(len(results["rounds"]) == 1 and results["rounds"][0]["candidates"][3] == candidate
             and results["rounds"][0]["chosen_candidate"] is None
             and results["initial_fit"] == results["final_fit"] == candidate["baseline_fit"],
             "parent saved summary disagreement")
    for key, expected_hash in (("raw_model", raw_hash), ("fit_inputs", fit_hash)):
        _require(input_receipt["inputs"][key]["sha256"] == expected_hash
                 and input_receipt["inputs"][key]["matches_protocol"] is True, "parent input receipt mismatch")
    _require(protocol["data"]["fit_sha256"] == fit_hash and protocol["model"]["sha256"] == raw_hash
             and input_receipt["protocol_sha256"] == identities[prefix + "PROTOCOL.json"]["sha256"]
             and input_receipt["official_test_opened"] is False, "parent protocol/input identity mismatch")
    manifest = json.loads(source["INPUT_MANIFEST.json"])
    _require(manifest == execution["input_manifest"] and len({x["path"] for x in manifest}) == len(manifest),
             "parent input manifest mismatch")
    manifest_hashes = {item["path"]: item["sha256"] for item in manifest}
    _require(manifest_hashes["data/fit_inputs.bin"] == fit_hash and
             manifest_hashes["codex-rs/hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq"] == raw_hash,
             "parent manifest data identity mismatch")
    for name, expected_hash in specification["sealed_sources"].items():
        _require(manifest_hashes[name] == expected_hash, f"parent source identity mismatch: {name}")
    raw_fit = results["initial_fit"]
    raw_check = _saved_metrics(source[prefix + "initial_fit_features.csv"], labels, raw_parameters, raw_fit, validation)
    positive_check = _saved_metrics(source[candidate_prefix + "fit_features.csv"], labels, candidate_parameters,
                                    candidate["fit"], validation)
    _require(raw_check["correct"] == specification["selection"]["correct_reference"] == 195
             and candidate["correct_change"] == positive_check["correct"] - raw_check["correct"],
             "parent fit correct-change mismatch")
    _require(abs(candidate["ce_decrease"] - (raw_fit["mean_ce"] - candidate["fit"]["mean_ce"]))
             <= validation["saved_ce_absolute_tolerance"], "parent fit CE-change mismatch")
    costs = _parent_costs(source, specification, results, execution, protocol)
    receipt = {"schema": "hcsn.feedback.parent-verification.v1", "verified": True,
               "parent_archive_sha256": parent["archive_sha256"], "parent_archive_bytes": len(archive_blob),
               "members": identities, "raw_model_sha256": raw_hash, "fit_inputs_sha256": fit_hash,
               "raw_parameters_bitwise_match": True, "parent_final_checkpoint_bitwise_raw": True,
               "parent_candidate_changed32": True, "parent_candidate_frozen134_bitwise": True,
               "maximum_effective_coefficient_error": coefficient_error,
               "raw_fit_recomputed": raw_check, "positive_reference_recomputed": positive_check,
               "new_model_evaluations": 0, "new_regression_solves": 0,
               "official_test_opened": False, "development_logits_used_for_selection": False}
    output = Path(parent_output_dir)
    _require(not output.is_symlink() and (not output.exists() or (output.is_dir() and not any(output.iterdir()))),
             "parent snapshot output must be a new or empty directory")
    output.mkdir(parents=True, exist_ok=True)
    for name, blob in source.items():
        destination = output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(blob)
    save_json(output / "PARENT_SNAPSHOT.json", {
        "raw_parameters": raw_parameters.tolist(), "raw_coefficients": raw_coefficients.tolist(),
        "direction": direction.tolist(), "raw_fit": raw_fit, "positive_reference": candidate,
        "parent_costs": costs})
    save_json(output / "PARENT_RECEIPT.json", receipt)
    return {"raw_parameters": raw_parameters, "raw_coefficients": raw_coefficients, "direction": direction,
            "raw_fit": raw_fit, "positive_reference": candidate, "parent_costs": costs, "receipt": receipt}
