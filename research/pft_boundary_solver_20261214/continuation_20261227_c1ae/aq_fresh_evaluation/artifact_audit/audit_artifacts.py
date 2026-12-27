#!/usr/bin/env python3
"""Read-only scalar audit of nine completed Stage AQ evaluation artifacts.

No model, evaluator import, NumPy/SciPy, validation access, network, or output-file
writes. All scientific gates retain the original frozen protocol thresholds.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import array
import ast
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import time
import zipfile

PINS = json.loads(r'''
{
  "AQ_full_state": "22c279a3b4c549c4672a3ceb7a4d0f776b6a72a6c5d2e8e93a9eefe65a61fbf0",
  "AQ_identity": {
    "candidate": "AQ",
    "factors_file": {
      "bytes": 404380,
      "sha256": "2e935068173cd00681c7387c89d098007d92570a31dd7dc76d90fafcd4bfff7a"
    },
    "head_array": {
      "bytes": 25755648,
      "dtype": "<f4",
      "sha256": "fd27d33a6feec7db2c65948455df51f893d98d1770b20ed93166ce186bf0707b",
      "shape": [
        50304,
        128
      ]
    },
    "head_file": {
      "bytes": 15214913,
      "sha256": "609d8fde9e91c3d55bf7ed72a888110932b3484e5e98d95387d06b5273518da4"
    },
    "no_new_validation_reads": true
  },
  "binding": {
    "AQ_array_sha256": "fd27d33a6feec7db2c65948455df51f893d98d1770b20ed93166ce186bf0707b",
    "construction_files": {
      "AQ_HEAD.npz": {
        "bytes": 15214913,
        "sha256": "609d8fde9e91c3d55bf7ed72a888110932b3484e5e98d95387d06b5273518da4"
      },
      "CANDIDATE_IDENTITY.json": {
        "bytes": 504,
        "sha256": "4179aa69d7a36a6fa3e507edad40297e504f0b82be5b1853dc69bf9361f78bc3"
      },
      "COMPLETION.json": {
        "bytes": 1809,
        "sha256": "26dc82fdf98b56bade6f5d150a69aa5ef418d2945707200bf519f34296c05b27"
      },
      "CONSTRUCTION_INPUTS.npz": {
        "bytes": 63773,
        "sha256": "4387f910ab127e3c7d3faae4a47be8b74dd95349678b24a01da668bf8e0eb9c0"
      },
      "FACTORS.npz": {
        "bytes": 404380,
        "sha256": "2e935068173cd00681c7387c89d098007d92570a31dd7dc76d90fafcd4bfff7a"
      },
      "FINAL_MANIFEST.json": {
        "bytes": 1925,
        "sha256": "b4f962179674fb178195388bd9eddfe879e509a52afc924a08af3aded62a4ac2"
      },
      "LAUNCH_RECEIPT.json": {
        "bytes": 1194,
        "sha256": "865fb96bf5d8f55452ca32078f09136a484a5ad08f2a13a1b1f36ec7980c122f"
      },
      "RESULTS.json": {
        "bytes": 48957,
        "sha256": "8e3340a2d9473a0903a574933d26b6eb90c40b0059d6d2543f4699eb3d02dea4"
      },
      "SOURCE_MANIFEST.json": {
        "bytes": 2704,
        "sha256": "59e80572762b0dcfd87ce42fa7781969d00f59f35d21da0bc78d11b15a93b356"
      }
    },
    "construction_result_commit": "9c6a95edc220021af828db888ba555263b9cc29f",
    "protocol_sha256": "ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50",
    "publisher_verified_commit_contains_actual_AQ_and_results": true,
    "schema": "pft.fixed_endpoint_covariance_head.evaluation_binding.v1",
    "source_commit": "381592a13f9d834dbf6aadf393692fa9af7f5a7d"
  },
  "binding_bytes": 1739,
  "binding_sha256": "60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b",
  "construction_gates": {
    "actual_stored_F32_empirical_risk_strictly_decreased": true,
    "core_and_stored_trace_energy_identities": true,
    "f64_empirical_risk_strictly_decreased": true,
    "f64_regularized_energy_strictly_decreased": true,
    "f64_target_and_protection_equalities": true,
    "fixed_D_unchanged": true,
    "independent_KKT_full_coordinate_checks": true,
    "independent_covariance": true,
    "independent_native_full_vocabulary_scores": true,
    "independent_protection_metrics": true,
    "metric_condition_bound": true,
    "original_Euclidean_F32_reference_reconstructed": true,
    "protected_argmax_unchanged": true,
    "protected_full_forward_probe": true,
    "protected_max_logit_change": true,
    "risk_identities_13_to_15": true,
    "target_exact_eight_token_rollout": true,
    "target_teacher_forced_margin": true
  },
  "parent_backbone": "7052da11c2a4ac4fedb15b18e04762ee47dbafa2f8077bc95299440797c3567b",
  "source_files": {
    "boundary_core.py": {
      "bytes": 5702,
      "sha256": "9c23334a965917d262177e8c088c3c63e63fb5b8940ec2045b282ebd8f68d41d"
    },
    "build_candidate.py": {
      "bytes": 20190,
      "sha256": "805441e358eaba31469e0ea00f2498389399b014ef31d9e3e63f74a96c052fa7"
    },
    "data_model.py": {
      "bytes": 5843,
      "sha256": "523a3b71faf623c9170f729d2321ba9a9321f04e9441d32653b3dd1708b02c91"
    },
    "evaluate_fresh.py": {
      "bytes": 13177,
      "sha256": "3a22d9e9879283c98223f732c183a96a91bd495a1b9282599d40c8be50fd5d14"
    },
    "execution_support.py": {
      "bytes": 11740,
      "sha256": "e4b9c2e61cc0e733a2f800f68da4530edf16b3277c963f87048c689792a89969"
    },
    "independent_checks.py": {
      "bytes": 5173,
      "sha256": "700e6c419dd07e0775666b146ab84cb552ddde364a3d35bd48b8d239615d54ef"
    },
    "launch_stage.py": {
      "bytes": 6184,
      "sha256": "0311e73e29f2b4e890e935c5b95da060f433b71add7fcec22de05cb2c8f37237"
    },
    "metric_core.py": {
      "bytes": 6897,
      "sha256": "cc7cdc39e6d68023603a85d75bd9307c4f42e7b148cea723d8998bcc38021137"
    },
    "prior_run_boundary.py": {
      "bytes": 18577,
      "sha256": "ac0708b8e142d5f1cf1d1a3c77a950873f423b10865612ff0201d1dfa294111d"
    },
    "run_stage.py": {
      "bytes": 5220,
      "sha256": "6b636abfd7435b9db6f34ba87ec78bdda947bc72438db2a8bb3fc9392aea5537"
    }
  }
}
''')

SOURCE_COMMIT = PINS["binding"]["source_commit"]
PROTOCOL_SHA = PINS["binding"]["protocol_sha256"]
AGREEMENT_ABS = 1e-10  # Audit agreement only; never slack on scientific gates.
ALLOWED = (
    "RESULTS.json", "COMPLETION.json", "LAUNCH_RECEIPT.json",
    "FINAL_MANIFEST.json", "FRESH_INPUTS.npz", "NATIVE_SCORES.npz",
    "BINDING.json", "SOURCE_MANIFEST.json", "CALLS.jsonl",
)
UNOPENED = ("dataset_cache/validation-00000-of-00001.parquet",
            "MAIN.stdout", "MAIN.stderr")
PHASES = (
    "published_construction_binding_before_any_validation_access",
    "parent_and_frozen_Euclidean_reference_load",
    "first_validation_file_access_and_fixed_excluded_article_draw",
    "one_shared_fresh_backbone_observation_and_three_native_heads",
    "independent_fresh_full_vocabulary_row_scores_and_logsumexp_metrics",
    "all_fresh_inputs_native_scores_and_final_identity",
)
MANUAL_COUNTS = {
    "backbone_calls": 2, "head_calls": 4, "head_rows": 48,
    "input_tokens": 1024, "full_model_calls": 0, "backbone_backward_calls": 0,
    "optimizer_steps": 0, "functional_head_calls": 1,
    "functional_head_rows": 16, "head_parameter_writes": 1,
}
HOOK_COUNTS = {"backbone_calls": 2, "head_module_calls": 3,
               "head_module_rows": 32, "full_model_calls": 0, "input_tokens": 1024}
LEDGER_COUNTS = {
    "native_full_softmax_metric_evaluations": 2,
    "native_metric_edited_rows": 32,
    "native_metric_full_vocabulary_normalizer_rows": 64,
    "independent_full_vocab_row_matvecs": 48,
    "independent_full_vocab_score_coordinates": 2414592,
    "independent_full_softmax_metric_evaluations": 2,
    "independent_metric_edited_rows": 32,
    "independent_metric_full_vocabulary_normalizer_rows": 64,
}
GATE_NAMES = (
    "construction_and_native_conditions", "fresh_eight_mean_nonincrease",
    "fresh_worst_two_mean_nonincrease", "fresh_parent_to_AQ_kl",
    "independent_full_vocab_scores", "independent_metrics",
)
SUMMARY_METRICS = ("mean_delta_nll", "worst_quarter_delta_nll", "mean_kl")


class AuditError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AuditError(message)


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(
        b, sort_keys=True, allow_nan=False)


def number(value):
    require(type(value) in (int, float) and math.isfinite(value),
            "finite numeric value required")
    return float(value)


def json_bytes(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def invalid_constant(value):
        raise AuditError("nonfinite JSON constant: " + value)
    def finite_float(value):
        parsed = float(value)
        require(math.isfinite(parsed), "nonfinite JSON number")
        return parsed
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant,
                      parse_float=finite_float)


def directory_fd(path):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts, "absolute nontraversing directory required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in p.parts[1:]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_allowed(fd, name):
    require(name in ALLOWED, "artifact not allowlisted")
    child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
    with os.fdopen(child, "rb") as stream:
        before = os.fstat(stream.fileno())
        limit = 32 * 1024 * 1024 if name.endswith(".npz") else 4 * 1024 * 1024
        require(stat.S_ISREG(before.st_mode), "nonregular artifact: " + name)
        require(0 < before.st_size <= limit, "artifact size guard: " + name)
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns,
            "artifact changed during read: " + name)
    return raw


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def npz_vectors(raw, all_keys, wanted):
    """Parse only named NPY members. No extraction, pickle, ndarray, or model."""
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        names = archive.namelist()
        require(len(names) == len(all_keys) and set(names) == {k + ".npy" for k in all_keys},
                "NPZ member set or duplicate mismatch")
        for name, (dtype, shape) in wanted.items():
            info = archive.getinfo(name + ".npy")
            width = 4 if dtype == "<f4" else 8
            expected_bytes = math.prod(shape) * width
            require(expected_bytes <= info.file_size <= expected_bytes + 4096,
                    "NPY member byte bound")
            value = archive.read(info)
            require(value[:6] == b"\x93NUMPY", "NPY magic")
            version = value[6:8]
            if version == b"\x01\x00":
                header_size, start = struct.unpack_from("<H", value, 8)[0], 10
            elif version in (b"\x02\x00", b"\x03\x00"):
                header_size, start = struct.unpack_from("<I", value, 8)[0], 12
            else:
                raise AuditError("NPY version unsupported")
            require(0 < header_size <= 4096, "NPY header bound")
            header = ast.literal_eval(value[start:start + header_size].decode("utf-8").strip())
            require(header == {"descr": dtype, "fortran_order": False, "shape": shape},
                    "frozen NPY dtype/shape/order mismatch: " + name)
            payload = value[start + header_size:]
            require(len(payload) == expected_bytes, "NPY payload length")
            if dtype == "<f4":
                data = array.array("f")
                require(data.itemsize == 4, "host float storage must be IEEE binary32")
                data.frombytes(payload)
                if sys.byteorder != "little":
                    data.byteswap()
            else:
                data = [v[0] for v in struct.iter_unpack("<q", payload)]
            result[name] = data
    return result


def audit(args, report):
    checks = report["checks"]
    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
    def equal(name, actual, expected):
        check(name, same(actual, expected))
    require(re.fullmatch(r"[0-9a-f]{64}", args.final_manifest_sha256) is not None,
            "an externally recorded FINAL_MANIFEST SHA256 is required")
    raw = {}
    fd = directory_fd(args.evaluation_dir)
    try:
        raw["FINAL_MANIFEST.json"] = read_allowed(fd, "FINAL_MANIFEST.json")
        require(identity(raw["FINAL_MANIFEST.json"])["sha256"] == args.final_manifest_sha256,
                "external FINAL_MANIFEST SHA mismatch")
        final = json_bytes(raw["FINAL_MANIFEST.json"])
        require(final["schema"] == "pft.fixed_endpoint_covariance_head.final-manifest.v1"
                and final["stage"] == "evaluate", "final manifest schema/stage mismatch")
        expected_files = set(ALLOWED) - {"FINAL_MANIFEST.json"}
        expected_files.update(UNOPENED)
        require(set(final["files"]) == expected_files, "final manifest file set mismatch")
        for name in ALLOWED:
            if name == "FINAL_MANIFEST.json":
                continue
            raw[name] = read_allowed(fd, name)
            require(same(identity(raw[name]), final["files"][name]),
                    "completed artifact identity mismatch: " + name)
    finally:
        os.close(fd)
    report["verified_artifact_identities"] = {n: identity(raw[n]) for n in ALLOWED}
    report["external_final_manifest_sha256"] = args.final_manifest_sha256
    equal("binding_exact_raw_identity", identity(raw["BINDING.json"]),
          {"bytes": PINS["binding_bytes"], "sha256": PINS["binding_sha256"]})
    binding = json_bytes(raw["BINDING.json"])
    equal("binding_exact_published_content", binding, PINS["binding"])
    r = json_bytes(raw["RESULTS.json"])
    completed = json_bytes(raw["COMPLETION.json"])
    launch = json_bytes(raw["LAUNCH_RECEIPT.json"])
    source = json_bytes(raw["SOURCE_MANIFEST.json"])
    for name, record, schema in (
        ("results", r, "result"), ("completion", completed, "completion"),
        ("launch", launch, "launch"),
    ):
        equal(name + "_schema", record["schema"],
              "pft.fixed_endpoint_covariance_head." + schema + ".v1")
        equal(name + "_source_commit", record["source_commit"], SOURCE_COMMIT)
        equal(name + "_protocol_sha256", record["protocol_sha256"], PROTOCOL_SHA)
        equal(name + "_stage", record["stage"], "evaluate")
        equal(name + "_no_automatic_retry", record["automatic_retry"], False)
    equal("source_manifest_commit", source["frozen_source_commit"], SOURCE_COMMIT)
    equal("source_manifest_protocol", source["protocol_sha256"], PROTOCOL_SHA)
    equal("source_manifest_file_set", sorted(source["source_files"]), sorted(PINS["source_files"]))
    for name, expected in PINS["source_files"].items():
        entry = source["source_files"][name]
        equal("source_manifest_identity_" + name,
              {k: entry[k] for k in ("bytes", "sha256")}, expected)
        check("source_manifest_path_" + name,
              isinstance(entry["path"], str) and Path(entry["path"]).is_absolute()
              and Path(entry["path"]).name == name)
    completion_files = {"RESULTS.json", "SOURCE_MANIFEST.json", "CALLS.jsonl",
                        "BINDING.json", "FRESH_INPUTS.npz", "NATIVE_SCORES.npz", UNOPENED[0]}
    equal("completion_manifest_file_set", sorted(completed["files"]), sorted(completion_files))
    for name in completion_files:
        equal("completion_final_manifest_agreement_" + name,
              completed["files"][name], final["files"][name])
    equal("one_recorded_launch", launch["scientific_launches"], 1)
    equal("one_recorded_stage_attempt", completed["scientific_stage_attempts"], 1)
    equal("no_recorded_scientific_restart", final["scientific_restarts"], 0)
    execution_fields = {
        "child_exit_code": launch["child_exit_code"], "timed_out": launch["timed_out"],
        "compute_succeeded": completed["compute_succeeded"],
        "delivery_complete": completed["delivery_complete"],
        "required_files_present": completed["required_files_present"], "status": r["status"],
    }
    expected_execution = {"child_exit_code": 0, "timed_out": False, "compute_succeeded": True,
                          "delivery_complete": True, "required_files_present": True,
                          "status": "completed"}
    report["execution"] = execution_fields
    report["execution_complete"] = same(execution_fields, expected_execution)
    check("execution_complete_independent_of_primary_success", report["execution_complete"])
    equal("construction_commit", r["construction_result_commit"],
          PINS["binding"]["construction_result_commit"])
    equal("results_binding_sha", r["binding_sha256"], PINS["binding_sha256"])
    equal("AQ_identity", r["AQ_identity"], PINS["AQ_identity"])
    equal("AQ_final_full_state", r["full_state_after"], PINS["AQ_full_state"])
    equal("unchanged_backbone", r["backbone_after"], PINS["parent_backbone"])
    equal("parent_backbone_identity", r["parent"]["backbone_sha256"], PINS["parent_backbone"])
    equal("parent_full_state_identity", r["parent"]["full_state_sha256"],
          "2e6695dc5cc6a952cab29389ecaf714e6faa175af1356976562517c1f05701d6")
    equal("construction_gates_copied_from_committed_result",
          r["construction_and_native_gates"], PINS["construction_gates"])
    equal("binding_before_validation_flag", r["validation_access_before_binding"], False)
    equal("binding_then_validation_events", r["events"], [
        {"event": "published_AQ_binding_verified",
         "construction_result_commit": PINS["binding"]["construction_result_commit"]},
        {"event": "validation_access_after_published_AQ_binding"}])
    equal("fixed_fresh_identity", r["fresh_identity"],
          {"selected_articles": 8, "prior_articles": 32,
           "article_sha256_and_64_token_prefix_disjoint": True, "resampling": False})
    equal("fresh_article_count", len(r["fresh_articles"]), 8)
    equal("excluded_development_count", len(r["excluded_development_articles"]), 16)
    equal("excluded_previous_stage_count", len(r["excluded_stage_b_articles"]), 16)
    equal("new_evaluation_article_count", r["new_validation_articles_read_for_evaluation"], 8)
    equal("fixed_primary_candidate", r["primary_candidate"], "AQ")
    equal("fixed_reference_candidates", r["reference_candidates"], ["parent", "original_stored_AE"])
    equal("validation_did_not_change_candidate_or_thresholds",
          r["validation_outcomes_change_candidate_or_thresholds"], False)
    for name, record in (("results", r), ("completion", completed)):
        equal(name + "_zero_gradients", record["gradient_calls"], 0)
        equal(name + "_zero_optimizers", record["optimizer_calls"], 0)
    equal("completed_counts_known", r["partial_kernel_counts_on_exception_are_unknown"], False)
    equal("fresh_evaluation_after_construction_commit",
          completed["fresh_evaluation_is_separate_after_actual_candidate_git_commit"], True)
    equal("manual_model_counts", r["model_counts"], MANUAL_COUNTS)
    equal("instrumented_model_counts", r["instrumented_model_counts"], HOOK_COUNTS)
    equal("model_accounting_verified", r["model_accounting_verified"],
          {"manual": MANUAL_COUNTS, "instrumented": HOOK_COUNTS, "all_count_equalities_passed": True})
    equal("final_counts", r["partial_model_counts"],
          {"manual": MANUAL_COUNTS, "instrumented": HOOK_COUNTS})
    ledger = r["ledger"]
    equal("ledger_operation_counts", ledger["counters"], LEDGER_COUNTS)
    equal("ledger_nonnested", ledger["phase_times_are_nested"], False)
    equal("ledger_whole_child_receipt", ledger["full_child_lifecycle_in_separate_launch_receipt"], True)
    calls = [json_bytes(line) for line in raw["CALLS.jsonl"].splitlines() if line.strip()]
    require(len(calls) == 12 and len(ledger["phases"]) == 6, "exactly six completed phase pairs required")
    for i, phase in enumerate(PHASES):
        equal("phase_start_" + str(i), calls[2 * i],
              {"id": i, "phase": phase, "status": "started"})
        end = calls[2 * i + 1]
        equal("phase_completion_" + str(i),
              {k: end[k] for k in ("id", "phase", "status")},
              {"id": i, "phase": phase, "status": "completed"})
        check("nonnegative_phase_times_" + str(i),
              number(end["wall_seconds"]) >= 0 and number(end["cpu_seconds"]) >= 0)
        equal("phase_ledger_match_" + str(i), end, ledger["phases"][i])
    report["recorded_counts"] = {"manual": r["model_counts"],
                               "instrumented": r["instrumented_model_counts"],
                               "ledger": ledger["counters"]}
    report["event_order_scope"] = (
        "Source-bound recorded phase/event order; not OS-level proof of all file accesses. "
        "This auditor does not reopen validation or repeat selection."
    )
    report["recorded_evaluation_costs"] = {
        k: launch[k] for k in (
            "child_lifecycle_wall_seconds", "child_and_reaped_descendants_user_seconds",
            "child_and_reaped_descendants_system_seconds", "children_maxrss_kib_nonadditive",
            "wrapper_wall_before_final_receipt_seconds", "wrapper_cpu_before_final_receipt_seconds",
            "measurement_scope", "external_costs", "clock")}
    report["recorded_runtime"] = {
        when: {k: r[when][k] for k in (
            "requested_blas_threads", "actual_openblas_getters_available",
            "affinity", "effective_cgroup_cpu_budget", "process_threads",
            "exclusive_host", "hostname_sha256", "boot_id_sha256")}
        for when in ("runtime_before", "runtime_after")}
    for when in ("runtime_before", "runtime_after"):
        report["recorded_runtime"][when]["openblas_thread_counts"] = [
            x["num_threads"] for x in r[when]["openblas"]]
    fresh = npz_vectors(raw["FRESH_INPUTS.npz"],
                        {"hidden", "labels", "tasks", "selected_tokens"},
                        {"labels": ("<i8", (16,)), "tasks": ("<i8", (16,))})
    labels, tasks = fresh["labels"], fresh["tasks"]
    require(all(0 <= label < 50304 for label in labels), "label outside frozen vocabulary")
    require(Counter(tasks) == Counter({task: 2 for task in range(1000, 1008)}),
            "fixed eight tasks with two rows each required")
    equal("frozen_row_order", tasks, [task for task in range(1000, 1008) for _ in range(2)])
    scores = npz_vectors(raw["NATIVE_SCORES.npz"], {"parent", "euclidean", "weighted"},
                         {n: ("<f4", (16, 50304)) for n in ("parent", "euclidean", "weighted")})
    metrics = scalar_metrics(scores, labels, tasks)
    report["scalar_native_metrics"] = metrics
    report["array_contract"] = {"rows": 16, "tasks": 8, "rows_per_task": 2,
                                "vocabulary": 50304, "score_dtype": "<f4",
                                "score_coordinates": 2414592,
                                "decoded_fresh_members": ["labels", "tasks"]}
    metric_differences = {}
    def close_metric(path, actual, expected):
        difference = abs(number(actual) - number(expected))
        metric_differences[path] = difference
        check("numeric_agreement_" + path, difference <= AGREEMENT_ABS)
    equal("native_head_set", sorted(r["native_metrics"]), ["euclidean", "weighted"])
    for name in ("euclidean", "weighted"):
        stored, fresh_metric = r["native_metrics"][name], metrics[name]
        require(len(stored["task_rows"]) == 8, "native task metric row count")
        for saved_row, scalar_row in zip(stored["task_rows"], fresh_metric["task_rows"]):
            equal(name + "_task_identity_" + str(scalar_row["task"]), saved_row["task"], scalar_row["task"])
            for key in ("parent_nll", "edited_nll", "delta_nll", "kl"):
                close_metric(name + ".task_" + str(scalar_row["task"]) + "." + key,
                             saved_row[key], scalar_row[key])
        for key in SUMMARY_METRICS + ("worst_delta_nll", "max_logit_change"):
            close_metric(name + "." + key, stored[key], fresh_metric[key])
        for key in ("improved_tasks", "worsened_tasks", "argmax_changes"):
            equal(name + "_" + key, stored[key], fresh_metric[key])
    report["max_abs_native_metric_difference"] = max(metric_differences.values())
    score_audit = r["independent_score_audit"]
    equal("original_F64_score_audit_heads", sorted(score_audit),
          ["euclidean", "parent", "weighted"])
    for name in ("parent", "euclidean", "weighted"):
        equal("original_F64_coordinates_" + name, score_audit[name]["coordinates_checked"], 804864)
        check("original_F64_error_nonnegative_" + name,
              number(score_audit[name]["max_abs_difference"]) >= 0)
    equal("original_F64_metric_heads", sorted(r["independent_metrics"]), ["euclidean", "weighted"])
    scalar_f64_differences = {}
    for name in ("euclidean", "weighted"):
        previous = r["independent_metrics"][name]
        equal("original_F64_metric_coordinates_" + name,
              previous["full_vocabulary_coordinates_per_head"], 804864)
        for key in SUMMARY_METRICS:
            recorded_gap = previous["native_" + key + "_difference"]
            saved_gap = abs(number(previous[key]) - number(r["native_metrics"][name][key]))
            close_metric("F64_reported_gap." + name + "." + key, recorded_gap, saved_gap)
            scalar_f64_differences[name + "." + key] = abs(number(previous[key]) - metrics[name][key])
    old_gate = {
        "construction_and_native_conditions": all(r["construction_and_native_gates"].values()),
        "fresh_eight_mean_nonincrease": number(r["native_metrics"]["weighted"]["mean_delta_nll"]) <= 0.0,
        "fresh_worst_two_mean_nonincrease":
            number(r["native_metrics"]["weighted"]["worst_quarter_delta_nll"]) <= 0.0,
        "fresh_parent_to_AQ_kl": number(r["native_metrics"]["weighted"]["mean_kl"]) <= 0.01,
        "independent_full_vocab_scores":
            all(number(score_audit[n]["max_abs_difference"]) <= 2e-4
                for n in ("parent", "euclidean", "weighted")),
        "independent_metrics":
            all(number(r["independent_metrics"][n]["native_" + k + "_difference"]) <= 1e-4
                for n in ("euclidean", "weighted") for k in SUMMARY_METRICS),
    }
    scalar_gate = dict(old_gate)
    q = metrics["weighted"]
    scalar_gate.update({
        "fresh_eight_mean_nonincrease": q["mean_delta_nll"] <= 0.0,
        "fresh_worst_two_mean_nonincrease": q["worst_quarter_delta_nll"] <= 0.0,
        "fresh_parent_to_AQ_kl": q["mean_kl"] <= 0.01,
        "independent_metrics": all(v <= 1e-4 for v in scalar_f64_differences.values()),
    })
    equal("reported_exact_six_gate_set", sorted(r["gates"]), sorted(GATE_NAMES))
    equal("saved_gates_match_original_thresholds", r["gates"], old_gate)
    equal("scalar_gates_match_original_gates", scalar_gate, old_gate)
    equal("reported_primary_success", r["primary_success"], all(old_gate.values()))
    equal("completion_primary_success", completed["primary_success"], r["primary_success"])
    report["gate_evaluation"] = {
        "reported": r["gates"], "from_saved_original_metrics": old_gate,
        "from_scalar_native_and_source_bound_F64_diagnostics": scalar_gate,
        "failed_scalar_gates": [k for k in GATE_NAMES if not scalar_gate[k]],
        "reported_primary_success": r["primary_success"],
        "scalar_primary_success": all(scalar_gate.values()),
        "gate_evidence_scope": {
            "construction_and_native_conditions": "Inherited fixed committed construction gates; no weights reopened.",
            "independent_full_vocab_scores": "Threshold/count check of source-bound original 48 F64 matvec diagnostics.",
            "independent_metrics": "Original F64 metric summaries versus new scalar native summaries; no F64 matvec repeated.",
            "fresh_three_quality_gates": "Independently recomputed from saved F32 native scores and labels/tasks.",
        },
    }
    report["native_agreement_abs_tolerance"] = AGREEMENT_ABS
    report["numeric_comparison_abs_differences"] = metric_differences
    report["saved_F64_versus_scalar_native_abs_differences"] = scalar_f64_differences
    report["original_F64_score_audit_not_reexecuted"] = score_audit
    report["source_commit"] = SOURCE_COMMIT
    report["protocol_sha256"] = PROTOCOL_SHA
    report["binding_sha256"] = PINS["binding_sha256"]


def log_probabilities(values):
    require(all(math.isfinite(v) for v in values), "nonfinite native F32 score")
    maximum = max(values)
    log_sum = math.log(math.fsum(math.exp(v - maximum) for v in values))
    return [(v - maximum) - log_sum for v in values]


def scalar_metrics(scores, labels, tasks):
    """Three F32 score matrices -> independent binary64 scalar summaries."""
    rows = {"parent": [], "euclidean": [], "weighted": []}
    argmax_changes = {"euclidean": 0, "weighted": 0}
    max_logit_change = {"euclidean": 0.0, "weighted": 0.0}
    for i in range(16):
        first, last = i * 50304, (i + 1) * 50304
        parent = scores["parent"][first:last]
        lp = log_probabilities(parent)
        probabilities = [math.exp(v) for v in lp]
        parent_nll = -lp[labels[i]]
        rows["parent"].append({"row": i, "task": tasks[i], "nll": parent_nll})
        parent_argmax = max(range(50304), key=parent.__getitem__)
        for name in ("euclidean", "weighted"):
            candidate = scores[name][first:last]
            lc = log_probabilities(candidate)
            nll = -lc[labels[i]]
            kl = math.fsum(probabilities[j] * (lp[j] - lc[j]) for j in range(50304))
            rows[name].append({"row": i, "task": tasks[i], "parent_nll": parent_nll,
                               "edited_nll": nll, "delta_nll": nll - parent_nll, "kl": kl})
            argmax_changes[name] += max(range(50304), key=candidate.__getitem__) != parent_argmax
            max_logit_change[name] = max(max_logit_change[name],
                                        max(abs(float(a) - float(b))
                                            for a, b in zip(parent, candidate)))
    parent_tasks = []
    for task in range(1000, 1008):
        selected = [r["nll"] for r in rows["parent"] if r["task"] == task]
        parent_tasks.append({"task": task, "nll": math.fsum(selected) / 2})
    result = {"parent": {"mean_nll": math.fsum(r["nll"] for r in parent_tasks) / 8,
                         "task_rows": parent_tasks, "row_metrics": rows["parent"]}}
    for name in ("euclidean", "weighted"):
        task_rows = []
        for task in range(1000, 1008):
            chosen = [r for r in rows[name] if r["task"] == task]
            task_rows.append({"task": task, **{
                key: math.fsum(r[key] for r in chosen) / 2
                for key in ("parent_nll", "edited_nll", "delta_nll", "kl")}})
        changes = sorted((r["delta_nll"] for r in task_rows), reverse=True)
        result[name] = {
            "task_rows": task_rows, "row_metrics": rows[name],
            "mean_parent_nll": math.fsum(r["parent_nll"] for r in task_rows) / 8,
            "mean_edited_nll": math.fsum(r["edited_nll"] for r in task_rows) / 8,
            "mean_delta_nll": math.fsum(changes) / 8,
            "worst_quarter_delta_nll": math.fsum(changes[:2]) / 2,
            "worst_delta_nll": changes[0],
            "mean_kl": math.fsum(r["kl"] for r in task_rows) / 8,
            "improved_tasks": sum(v < 0 for v in changes),
            "worsened_tasks": sum(v > 0 for v in changes),
            "argmax_changes": argmax_changes[name],
            "max_logit_change": max_logit_change[name],
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", required=True)
    parser.add_argument("--final-manifest-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    report = {
        "schema": "pft.aq_fresh.scalar_artifact_audit.v1",
        "checks": [], "audit_attempts_in_this_process": 1, "automatic_retry": False,
        "scope": {
            "artifact_read_allowlist": list(ALLOWED),
            "manifest_entries_never_opened_or_rehashed": list(UNOPENED),
            "source_files_and_weights_not_reopened": True,
            "model_calls": 0, "original_validation_accesses": 0, "new_task_selections": 0,
            "artifact_writes": 0, "output": "JSON on stdout only",
            "scalar_engine": "stdlib NPY binary32 parser; Python binary64 math.fsum and math.exp/log",
            "one_launch_claim": "Only this source-bound receipt/ledger; external global job accounting is separate.",
            "delivery_claim": "Original supervisor flag; independent SHA verification covers only nine allowlisted artifacts.",
            "primary_success_is_distinct_from_delivery_and_audit_consistency": True,
            "not_blinded": True,
            "scientific_gate_thresholds_changed": False,
        },
    }
    try:
        audit(args, report)
    except Exception as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report["failed_audit_checks"] = [x["name"] for x in report["checks"] if not x["passed"]]
    report["audit_consistent"] = "error" not in report and not report["failed_audit_checks"]
    report["audit_wall_seconds"] = time.monotonic() - wall
    report["audit_cpu_seconds"] = time.process_time() - cpu
    report["audit_cost_scope"] = (
        "After CLI parsing through checks; process startup and final stdout serialization are excluded. "
        "External supervisor should record complete process lifecycle separately."
    )
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False), flush=True)
    return 0 if report["audit_consistent"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
