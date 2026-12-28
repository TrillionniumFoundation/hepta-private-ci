# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Read-only client checks. These checks do not construct native owner authority."""
import hashlib
import json
import re

# Actual worker canonical bytes; the historical export has one LF.
CORE_SHA256 = "31afe1d55126f2d73348332b9592449cc01e994e70e9b83ea413c0fe23ee9f9d"
HISTORICAL_EXPORT_SHA256 = "54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d"  # Never accepted as execution identity.
FUNCTION = "wsp_f32_word_payload_v1"


def need(condition, code):
    if not condition:
        raise ValueError(code)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return sha(canonical(value))


def valid_sha(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def exact_ref(value):
    need(type(value) is dict and set(value) == {"id", "sha256", "uri"}, "EXACT_ISSUED_REFERENCE_FIELDS")
    need(type(value["id"]) is str and 0 < len(value["id"]) <= 192, "BOUNDED_ISSUED_ID")
    need(valid_sha(value["sha256"]), "EXACT_ISSUED_SHA")
    need(type(value["uri"]) is str and value["uri"].startswith("hia://artifacts/")
         and len(value["uri"]) <= 256, "EXACT_ISSUED_URI")
    return value


def array(parent, name, count):
    value = parent[name]
    need(type(value) is list and len(value) == count, "EXACT_COMPLETE_ARRAY_" + name)
    return value


def returned(observation, expected, native):
    need(observation["status"] == "returned", "ACTUAL_RETURNED")
    if native:
        need(observation["mismatch"] is False, "ACTUAL_NATIVE_MATCH")
    values = array(observation, "values", 1)
    need(type(values[0]) is int and values[0] == expected and 0 <= values[0] < 2**32,
         "EXACT_UNSIGNED_RETURN_WORD")


def complete_run(run, artifact_sha, native):
    need(run["started"] is True and run["status"] == "returned"
         and type(run["returncode"]) is int and run["returncode"] == 0
         and run["termination_confirmed"] is True, "COMPLETE_TERMINATED_CHILD")
    report = run["report"]
    expected = "hepta.hia.agent.native-observation.v1" if native else "hepta.hia.agent.reference-observation.v1"
    need(report["schema"] == expected and report["complete"] is True
         and report["artifact_sha256"] == artifact_sha, "COMPLETE_ORIGINAL_REPORT")
    for field, value in [("planned_cases", 1), ("completed_cases", 1), ("repetitions", 1), ("warmup", 0)]:
        need(type(report[field]) is int and report[field] == value, "ORIGINAL_CHILD_SCOPE_" + field)
    if native:
        need(type(report["measured_calls"]) is int and report["measured_calls"] == 1,
             "ONE_NATIVE_CALL_PER_SIDE")
    else:
        need(report["native_code_executed"] is False, "REFERENCE_IS_VM")
    return array(report, "observations", 1)[0]


def verify_evaluation(result, arguments, receipt, measurements, cost, workload, mapping, installation):
    need(result["adopted"] is False and result["outcome"] in {"improved", "unchanged", "regressed"},
         "EVALUATION_COMPLETE_OUTCOME")
    for field in ["report_complete", "planned_workload_complete", "termination_confirmed"]:
        need(result[field] is True and receipt[field] is True, "EVALUATION_COMPLETENESS_" + field)
    need(receipt["schema"] == "hepta.hia.agent.evaluation.v1"
         and receipt["adopted"] is False
         and receipt["outcome"] == result["outcome"]
         and receipt["installation"] == installation
         and receipt["context"] == arguments["context"]
         and receipt["build_receipt"] == arguments["build_receipt"]
         and receipt["verification_receipts"] == arguments["verification_receipts"]
         and receipt["baseline_core_sha256"] == receipt["candidate_core_sha256"] == CORE_SHA256,
         "ORIGINAL_RECEIPT_BOUND")
    for field in ["baseline_artifact", "candidate_artifact", "measurements", "full_cost_ledger"]:
        exact_ref(receipt[field])
        need(receipt[field] == result[field], "RECEIPT_RESULT_REFERENCE_" + field)
    for field in ["baseline_artifact", "candidate_artifact"]:
        need(result[field] == arguments[field] == measurements[field], "ACTUAL_IMAGES_BOUND")
    exact_ref(receipt["build_receipt"])
    need(len(receipt["verification_receipts"]) == 2, "TWO_EXPLICIT_PROOF_RECEIPTS")
    for proof in receipt["verification_receipts"]:
        exact_ref(proof)
    need(measurements["schema"] == "hepta.hia.agent.measurements.v1"
         and type(measurements["planned_cases"]) is int and measurements["planned_cases"] == 1
         and measurements["planned_workload_complete"] is True
         and measurements["outcome"] == receipt["outcome"]
         and measurements["context"] == receipt["context"], "MEASUREMENT_SCOPE")
    need(cost["schema"] == "hepta.hia.agent.cost-ledger.v1"
         and cost["context"] == receipt["context"]
         and cost["entries_truncated"] is False and cost["failed_attempts_retained"] is True,
         "COMPLETE_RETAINED_COST_SCOPE")
    need(workload["schema"] == "hepta.hia.agent.workload.v1"
         and type(workload["repetitions"]) is int and workload["repetitions"] == 1
         and type(workload["warmup_iterations"]) is int and workload["warmup_iterations"] == 0,
         "ONE_FROZEN_WORKLOAD")
    case = array(workload, "cases", 1)[0]
    observation = array(measurements, "observations", 1)[0]
    word = array(mapping, "words", 1)[0]
    before = int.from_bytes(bytes.fromhex(word["expected_hex"]), "little")
    after = int.from_bytes(bytes.fromhex(word["replacement_hex"]), "little")
    args = [before, before, after]
    need(case["function"] == observation["function"] == FUNCTION
         and case["arguments"] == observation["arguments"] == args
         and all(type(v) is int for v in observation["arguments"])
         and type(observation["index"]) is int and observation["index"] == 0,
         "EXACT_CASE_ORDER_AND_ARGUMENT_WORDS")
    returned(case["expected"], after, False)
    for side in ["baseline", "candidate"]:
        run = measurements["native_runs"][side]
        need(run["traps"] == [], "NO_TRAP_OR_OMITTED_LEDGER")
        actual_native = complete_run(run["normal"], result[side + "_artifact"]["sha256"], True)
        actual_vm = complete_run(measurements["reference_runs"][side], CORE_SHA256, False)
        need(observation[side + "_native"] == actual_native
             and observation[side + "_vm"] == actual_vm, "COMBINED_ROWS_EQUAL_ORIGINAL_CHILDREN")
        returned(actual_native, after, True)
        returned(actual_vm, after, False)
        ledger = actual_vm["ledger"]
        need(ledger["schema"] == "hepta.hia.program-execution.v1"
             and ledger["function"] == FUNCTION
             and ledger["program_sha256"] == ledger["input_sha256"] == CORE_SHA256
             and ledger["source_used"] is False and ledger["values"] == [after]
             and ledger["status"] == "returned", "ACTUAL_VM_LEDGER_BOUND")
    return {"schema": "hepta.owned-hia-one-word.client-observation.v86",
            "actual_return_words_checked": 4, "planned_cases": 1, "returned_word_u32": after,
            "client_check_is_native_authentication": False,
            "model_quality_evaluated": False, "quality_qualified": False, "production_eligible": False}


def verify_descriptor(descriptor, expected_path, source_sha):
    need(descriptor["record_format"] == "hepta.rea-model-artifact.v1"
         and descriptor["operation"] == "inspect_model_artifact"
         and descriptor["format"] == "safetensors" and descriptor["byte_order"] == "little"
         and descriptor["tensor_count"] == 6 and descriptor["unknown_storage_count"] == 0
         and descriptor["coverage"]["behavior"] == "not_evaluated", "EXACT_MODEL_DIRECTORY_SCOPE")
    src = descriptor["source"]
    need(src["local_path"] == expected_path and src["full_sha256"] == source_sha
         and src["size_bytes"] == 16364 and src["identity_scope"] == "full_file",
         "FULL_BASELINE_DIRECTORY_IDENTITY")
    rows = descriptor["result"]
    need(rows["collection"] == "tensors" and rows["offset"] == 0
         and rows["total"] == 6 and rows["next_offset"] is None, "COMPLETE_TENSOR_DIRECTORY")
    found = [row for row in rows["rows"] if row["name"] == "model.scorer.1.A"]
    need(len(rows["rows"]) == 6 and len(found) == 1, "EXACT_EXISTING_TENSOR")
    row = found[0]
    need(row["dtype"] == "F32" and row["shape"] == ["4", "768"] and row["elements"] == "3072"
         and row["file_offset"] == 936 and row["byte_length"] == 12288
         and row["storage_length_verified"] is True, "ACTUAL_CANONICAL_STRING_SHAPE")


def verify_storage_budget(budget, mapping):
    expected = {"arithmetic": "exact_576_bit_integer_F32_differences_and_exact_F64_radius_square",
                "elements_checked": 1, "maximum_update_l2_norm": 0.125,
                "radius_f64_bits": "3fc0000000000000",
                "squared_update_unit_exponent": -298,
                "squared_update_units_hex": mapping["squared_update_units_hex"],
                "within_budget": True}
    need(budget == expected, "EXACT_SINGLE_WORD_STORAGE_BUDGET")


def verify_forward_origin(origin, arguments, result, mapping, installation, owner_records):
    need(origin["schema"] == "hepta.weight.hia-word-admission.v1"
         and origin["kind"] == "authenticated_retained_hia_forward"
         and origin["profile"] == "fixed_f32_word_payload_v1"
         and origin["function"] == FUNCTION and origin["core_sha256"] == CORE_SHA256
         and type(origin["mapped_words"]) is int and origin["mapped_words"] == 1
         and origin["source_sha256"] == mapping["source"]["sha256"], "NATIVE_FORWARD_ORIGIN_SCOPE")
    for field in ["all_actual_return_words_match", "observed_at_admission"]:
        need(origin[field] is True, "NATIVE_ORIGIN_TRUE_" + field)
    for field in ["new_hia_execution", "effective_parent_budget_verified", "behavior_quality_qualified",
                  "net_optimization_benefit_proved", "production_eligible"]:
        need(origin[field] is False, "NATIVE_ORIGIN_FALSE_" + field)
    for field in ["evaluation_receipt", "measurements", "full_cost_ledger"]:
        need(origin[field] == result[field], "NATIVE_ORIGIN_ISSUED_REFERENCE")
    targets = [{"tensor_name": w["tensor_name"], "shape": w["shape"], "index": w["index"],
                "expected_hex": w["expected_hex"], "replacement_hex": w["replacement_hex"]}
               for w in mapping["words"]]
    native_map = {"schema": "hepta.weight.hia-word-map.v1", "source_sha256": mapping["source"]["sha256"],
                  "order": "tensor_name_then_flat_index", "words": targets}
    need(origin["mapping_sha256"] == digest(native_map), "NATIVE_EXACT_WORD_MAP")
    owner = origin["owner"]
    key = "hia-agent-" + digest({"tool": "hia_evaluate", "key": arguments["request_key"]})
    need(owner["schema"] == "hepta.weight.retained-hia-legacy-owner.v1"
         and owner["owner_kind"] == "legacy_evaluation_entry_v1"
         and owner["selected_release_lease"] is False
         and owner["owner_key"] == key and owner["host"] == "x230"
         and owner["installation"] == installation
         and owner["transport_arguments_sha256"] == digest(arguments),
         "REAL_LEGACY_OWNER_BINDING")
    for field in ["owner_sha256", "intent_sha256", "entry_sha256", "native_request_digest",
                  "worker_request_sha256", "profile_sha256", "transport_arguments_sha256", "response_sha256"]:
        need(valid_sha(owner[field]), "COMPLETE_OWNER_IDENTITY")
    need(owner["observation_only"] is True and owner["new_dispatch_authorized"] is False
         and owner["terminal_lease_consumed"] is False, "NATIVE_JOIN_IS_READ_ONLY")
    for kind, field in [("intent", "intent_sha256"), ("entry", "entry_sha256"), ("binding", "owner_sha256")]:
        need(owner_records[kind]["sha256"] == owner[field], "OWNER_COMPLETE_READBACK_" + kind)
    binding = owner_records["binding"]["value"]
    need(owner["job_id"] == binding["job_id"]
         and owner["native_request_digest"] == binding["native_request_digest"], "SAME_ORIGINAL_NATIVE_JOB")
    return owner


def verify_cohort(receipt, manifest, manifest_bytes, intent, outcome, request, mapping,
                  expected_model, actual_model, implementation_sha, controller_root,
                  expected_origin, parent=None, restored_sha=None):
    need(receipt["schema"] == "hepta.weight.native-hia-cohort-receipt.v1"
         and re.fullmatch("whiav1_[0-9a-f]{64}", receipt["artifact_id"]) is not None,
         "NATIVE_COHORT_ID")
    aid = receipt["artifact_id"]
    state = controller_root + "/controller-state"
    model_path = state + "/weight-artifacts-v1/" + aid + "/model.safetensors"
    manifest_path = state + "/weight-artifacts-v1/" + aid + "/manifest.json"
    journal = state + "/weight-cohort-journal-v1/f32-hia-v1-" + request["request_id"]
    need(receipt["artifact_path"] == model_path and receipt["manifest_path"] == manifest_path
         and receipt["journal_path"] == journal, "FIXED_NATIVE_STORE_PATHS")
    need(actual_model == expected_model and len(actual_model) == 16364
         and sha(actual_model) == receipt["sha256"], "COMPLETE_ACTUAL_WEIGHT_BYTES")
    need(receipt["source_sha256"] == request["expected_sha256"]
         and receipt["changed_bytes"] == 3 and receipt["members"] == 1
         and receipt["training_policy"] == "inference_only", "EXACT_COHORT_SCOPE")
    for flag in ["all_members_verified"]:
        need(receipt[flag] is True, "NATIVE_COHORT_TRUE_" + flag)
    for flag in ["source_modified", "incumbent_pointer_modified", "production_eligible", "behavior_evaluated",
                 "optimizer_state_migrated", "effective_weight_budget_verified", "reused", "recovered_publication"]:
        need(receipt[flag] is False, "NATIVE_COHORT_FALSE_" + flag)
    need(receipt["effective_parent_delta_squared"] == {"status": "not_evaluated"}
         and receipt["behavior_quality"] == {"status": "not_evaluated", "qualified": False},
         "QUALITY_AND_EFFECTIVE_GATES_REMAIN_UNQUALIFIED")
    verify_storage_budget(receipt["stored_parameter_global_budget"], mapping)
    need(receipt["storage_factor_delta_squared"] ==
         {"status": "verified_exact_stored_F32_difference", "units_hex": mapping["squared_update_units_hex"],
          "unit_exponent": -298}, "STORAGE_IS_SEPARATE_FROM_EFFECTIVE_WEIGHT")
    need(manifest["schema"] == "hepta.weight.native-hia-cohort.v1"
         and manifest["artifact_id"] == aid and manifest["request"] == request
         and manifest["source_size_bytes"] == 16364
         and manifest["target_sha256"] == receipt["sha256"]
         and manifest["changed_bytes"] == 3
         and manifest["parent_artifact_id"] == parent
         and manifest["restored_source_sha256"] == restored_sha, "COMPLETE_NATIVE_MANIFEST")
    digest_fields = dict(manifest)
    del digest_fields["artifact_id"]
    need(aid == "whiav1_" + digest(digest_fields), "FULL_NATIVE_ARTIFACT_ID")
    verify_storage_budget(manifest["stored_parameter_global_budget"], mapping)
    budgets = array(manifest, "member_stored_budgets", 1)
    verify_storage_budget(budgets[0], mapping)
    member = request["members"][0]
    patch = array(manifest, "patches", 1)[0]
    expected_change = {**member["edits"][0], "file_offset": 936}
    need(patch == {"tensor_name": "model.scorer.1.A", "dtype": "F32", "tensor_file_offset": 936,
                   "tensor_byte_length": 12288, "source_size_bytes": 16364, "changes": [expected_change]},
         "ONE_EXACT_NATIVE_BYTE_CHANGE")
    plan = manifest["proposal_plan_admission"]
    need(plan == receipt["proposal_plan_admission"]
         and plan["schema"] == "hepta.weight-edit-plan-admission.v1"
         and plan["profile"] == "f32-storage-cohort-3072-v1"
         and plan["tensor_map_sha256"] == request["plan"]["identity"]["tensor_map_sha256"]
         and plan["provenance"] == "caller_proposal"
         and plan["scientific_evidence_disposition"] == "external_rejection_unverified_reference"
         and plan["admission_scope"] == "isolated_immutable_artifact_only", "NEGATIVE_TYPED_PLAN_ADMISSION")
    for flag in ["hia_owner_verified", "effective_weight_budget_verified", "scientific_quality_qualified",
                 "production_eligible", "behavior_evaluated", "optimizer_state_migrated"]:
        need(plan[flag] is False, "PLAN_DOES_NOT_SUPPLANT_ORIGIN_OR_QUALITY_GATE")
    need(receipt["hia_origin_status"] == "authenticated_at_admission_retained_record"
         and receipt["hia_origin_admission"] == manifest["hia_origin_admission"] == expected_origin,
         "ORIGINAL_AUTHENTICATED_ORIGIN_RETAINED")
    expected_intent_digest = digest({"request": request,
                                    "roots": [state + "/weight-artifacts-v1"] if parent else [controller_root],
                                    "state": state, "implementation": implementation_sha,
                                    "parent": parent, "restored_sha": restored_sha})
    need(intent == {"schema": "hepta.weight.hia-cohort-intent.v1", "request_digest": expected_intent_digest,
                    "artifact_id": aid, "manifest_sha256": sha(manifest_bytes)}, "NATIVE_INTENT_BINDS_FULL_REQUEST")
    need(outcome == {"schema": "hepta.weight.hia-cohort-outcome.v1", "intent": intent,
                     "target_sha256": receipt["sha256"], "all_members_verified": True},
         "SEPARATE_COMPLETE_NATIVE_OUTCOME")
    return {"artifact_id": aid, "sha256": receipt["sha256"], "manifest_sha256": sha(manifest_bytes),
            "full_bytes_match": True, "native_intent_and_outcome_match": True,
            "source_modified": False, "production_eligible": False, "quality_qualified": False}


def verify_status(status, receipt, manifest_sha, request_id):
    need(status["schema"] == "hepta.weight.hia-cohort-status.v1"
         and status["request_id"] == request_id
         and status["observation"] == "completed_and_full_artifact_verified"
         and status["completed"] is True
         and status["artifact_id"] == receipt["artifact_id"]
         and status["sha256"] == receipt["sha256"]
         and status["manifest_sha256"] == manifest_sha
         and status["all_artifact_bytes_verified"] is True
         and status["new_dispatch_authorized"] is False
         and status["recovery_performed"] is False
         and status["production_eligible"] is False
         and status["hia_origin_admission"] == receipt["hia_origin_admission"],
         "ORIGINAL_REQUEST_STATUS_COMPLETE_AND_READ_ONLY")
