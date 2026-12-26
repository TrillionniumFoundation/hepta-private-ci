"""Pure provenance consistency for the reviewed controller-to-B handoff.

Receipts are evidence from the trusted normal controller, not cryptographic
attestation of an editor or proof of isolation. No target, editor or DAG calls.
"""
import hashlib
import json
import re


DAG_SOURCES = {
    "bounded_dag.py": "431982edcddbb37995bb6e4218c5f8b24509ad49a020d36d5786c76eb4bca8d0",
    "candidate_words.py": "066f4deb47f62e3e9abeafdc99ac8e09bdc2329079ae2536db29acb619de8644",
    "run_graph_once.py": "b7c894a8e438a66c671b5f501d963f44cf8e90b20a9970ebeb3e7d5686817d44",
}
ORIGINAL = "28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28"
FULL_MODEL = "391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1"
VISIBLE_WEIGHTS = "9cb20cc0d958d8ae73ca2cb0166d8f528ab3ad4752f9b5fb65b5c3a423e67fd1"
SELECTION = {'best_of': 1, 'candidate_producing_proposals_max': 1, 'candidate_word_sets_max': 1, 'current_attempt_launches_max': 1, 'heldout_labels_in_editor_capsule': False, 'known_support_prior': True, 'prior_evidence_only_followup_turns': 4, 'prior_failed_transport_launches': 2, 'program_intermediate_dtype': 'float64', 'program_output_conversion': 'explicit f32_round', 'programs_admitted_for_execution_max': 1, 'repairs': 0, 'target_feedback_to_editor': False, 'total_proposal_agent_launches_max': 3}


def need(condition, why):
    if not condition:
        raise ValueError("candidate_binding:" + why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def strict_json(raw, maximum):
    need(type(raw) is bytes and 1 <= len(raw) <= maximum, "JSON_bytes_bound")
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate_JSON_key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=reject)


def sha_string(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def verify_binding(raw, program, candidate, budget):
    binding = strict_json(raw, 65536)
    graph = strict_json(program, 16384)
    need(type(graph) is dict, "program_is_one_JSON_object")
    need(type(binding) is dict and set(binding) == {"schema", "inspection", "editor", "interpreter",
        "candidate_sha256", "program_sha256", "candidate_budget", "support", "selection", "trust_scope"}, "top_level_schema")
    need(binding["schema"] == "wsp-gpt-discovery-v4-candidate-binding-e3", "schema_version")
    need(binding["candidate_sha256"] == digest(candidate) and binding["program_sha256"] == digest(program) and
         binding["candidate_budget"] == budget and budget["admitted"] is True, "actual_candidate_words_and_budget")
    need(binding["selection"] == SELECTION, "single_proposal_policy")
    need(binding["support"] == {"model": "Qwen/Qwen2.5-0.5B", "revision": "060db6499f32faf8b98477b0a26969ef7d8b9987",
        "layer": 14, "unit": 4234, "coordinates": 2688, "dtype": "f32le", "layout": "gate-row/up-row/down-column",
        "original_support_sha256": ORIGINAL, "original_full_manifest_sha256": FULL_MODEL}, "support_contract")
    a, e, d = (binding[name] for name in ("inspection", "editor", "interpreter"))
    need(all(type(value) is dict for value in (a, e, d)), "provenance_sections")
    for field in ("result_sha256", "capsule_manifest_sha256", "capsule_storage_sha256", "train16_sha256", "phase_a_protocol_sha256"):
        need(sha_string(a.get(field)), "inspection_pin:" + field)
    need(a.get("original_full_parameter_manifest_sha256") == FULL_MODEL and a.get("original_support_sha256") == ORIGINAL and
         a.get("completed_forwards") == 2 and a.get("capture_arrays") == 58 and a.get("unchanged") is True and
         type(a.get("scientific_key")) is str and bool(a["scientific_key"]), "successful_unedited_inspection")
    for field in ("request_sha256", "response_sha256", "observable_trace_manifest_sha256", "activation_view_sha256",
                  "initial_message_sha256", "supplied_functions_code_manifest_sha256", "segment_manifest_sha256",
                  "reader_source_sha256", "writer_source_sha256", "read_receipt_sha256", "delivery_binding_sha256",
                  "prior_transport_history_sha256"):
        need(sha_string(e.get(field)), "editor_pin:" + field)
    need(type(e.get("supplied_functions_code_sha256")) is list and len(e["supplied_functions_code_sha256"]) == 3 and
         all(sha_string(value) for value in e["supplied_functions_code_sha256"]), "three_supplied_functions_code_pins")
    need(e.get("response_sha256") == digest(program) and e.get("response_bytes") == len(program) and
         e.get("capsule_manifest_sha256") == a["capsule_manifest_sha256"] and
         e.get("visible_weight_sha256") == VISIBLE_WEIGHTS, "actual_payload_binding_and_exact_program")
    need(e.get("route") == "collaboration.spawn_agent" and e.get("fork_turns") == "none" and
         e.get("actual_editor_invocations") == 3 and
         e.get("editor_invocation_count_scope") == "cumulative_proposal_agent_launches_including_failed_transport" and
         e.get("current_attempt_agent_launches") == 1 and e.get("prior_failed_transport_launches") == 2 and
         e.get("prior_candidate_count") == 0 and e.get("prior_evidence_only_followup_turns") == 4 and
         e.get("current_final_programs") == 1 and e.get("prior_actual_initial_message_adherence_by_attempt") == [False, True] and
         e.get("backend_completion_count") is None and e.get("delivery_revision") == "segmented-three-read-one-receipt-e3" and
         e.get("instruction_only_fixed_segmented_reads_and_receipt_write") is True and
         e.get("retained_read_responses") == 3 and e.get("retained_receipt_writes") == 1 and
         e.get("permitted_functions_calls") == 3 and e.get("permitted_exec_commands") == 4 and
         e.get("other_tools_permitted") is False and
         e.get("evidence_scope") == "supplied_three_functions_codes_and_retained_controller_receipts_not_full_platform_trace" and
         e.get("hard_isolation_proven") is False and e.get("tools_disabled_by_platform") is False,
         "cumulative_two_transport_failures_and_current_segmented_proposal")
    need(e.get("request_utf8_bytes") == 58617 and type(e.get("initial_message_utf8_bytes")) is int and
         1 <= e["initial_message_utf8_bytes"] <= 65536 and e.get("segment_raw_utf8_bytes") == [19539, 19539, 19539] and
         e.get("read_stdout_utf8_bytes") == 58617 and e.get("functions_result_UTF8_bytes_max") == 20000 and
         e.get("writer_stdout_bytes_max") == 384 and e.get("writer_stdout_displayed") is False and
         e.get("logical_supplied_utf8_bytes_bound") == e["initial_message_utf8_bytes"] + 58617 + 384 and
         e["logical_supplied_utf8_bytes_bound"] <= 65536 and e.get("logical_bound_is_entire_hidden_context") is False and
         e.get("raw_API_payload_complete") is True and e.get("model_visible_display_completeness_proven") is False and
         e.get("complete_internal_trace_available") is False and e.get("tokens") is None and e.get("cost_usd") is None and
         e.get("metering") == "API_NOT_EXPOSED", "bounded_displays_do_not_prove_hidden_context_or_UI_completeness")
    need(d.get("source_sha256") == DAG_SOURCES and d.get("request_purpose") == "single-editor-candidate",
         "qualified_interpreter_and_nonfixture_purpose")
    for field in ("request_sha256", "intent_sha256", "status_sha256", "child_result_sha256",
                  "admission_sha256", "execution_sha256", "trace_sha256", "candidate_budget_sha256"):
        need(sha_string(d.get(field)), "interpreter_pin:" + field)
    intent, status, child = (d.get(name) for name in ("intent", "status", "child_result"))
    need(all(type(value) is dict for value in (intent, status, child)), "interpreter_receipt_objects")
    need(intent.get("schema") == "wsp-local-dag-once-intent-v1" and
         intent.get("source_sha256") == DAG_SOURCES and intent.get("request_sha256") == d["request_sha256"] and
         intent.get("program_sha256") == digest(program) and intent.get("capsule_manifest_sha256") == a["capsule_manifest_sha256"] and
         intent.get("original_support_sha256") == ORIGINAL, "DAG_input_and_source_chain")
    need(intent.get("one_child_max") == 1 and intent.get("target_calls") == intent.get("editor_calls") == 0 and
         intent.get("retry_allowed") is False and intent.get("wall_seconds_max") == 60 and
         intent.get("rlimit_cpu_seconds") == 30 and intent.get("rlimit_as_bytes") == 1073741824 and
         intent.get("rlimit_fsize_bytes") == 4194304, "once_interpreter_resource_contract")
    need(status.get("schema") == "wsp-local-dag-once-status-v1" and status.get("exit_code") == 0 and
         status.get("completed") is True and status.get("candidate_admitted") is True and
         status.get("wall_timeout") is False and status.get("retry_allowed") is False and
         status.get("execution_key") == intent.get("execution_key") and
         status.get("target_calls") == status.get("editor_calls") == 0, "completed_once_interpreter")
    need(child.get("completed") is True and child.get("candidate_admitted") is True and
         child.get("candidate_sha256") == digest(candidate) and child.get("program_sha256") == digest(program) and
         child.get("target_calls") == child.get("editor_calls") == child.get("backwards") == child.get("optimizer_steps") == 0,
         "single_actual_candidate_receipt")
    execution = d.get("execution_report")
    need(type(execution) is dict and execution.get("schema") == "wsp-dag-execution-v1" and
         execution.get("completed") is True and execution.get("output_sha256") == digest(candidate) and
         execution.get("output_bytes") == 10752 and execution.get("output_dtype") == "f32le" and
         execution.get("output_order") == ["gate", "up", "down"] and execution.get("numpy_version") == "2.3.5",
         "actual_DAG_output_and_qualified_local_numpy")
    admission, costs = execution.get("admission"), execution.get("costs")
    need(type(admission) is dict and admission.get("program_sha256") == digest(program) and
         admission.get("capsule_manifest_sha256") == a["capsule_manifest_sha256"] and
         1 <= admission.get("nodes", 0) <= 128 and admission.get("scalar_literals", 65) <= 64 and
         admission.get("matmul_scalar_product_terms", 64000001) <= 64000000 and
         admission.get("logical_array_bytes_bound", 33554433) <= 33554432, "actual_shape_and_work_admission")
    need(type(costs) is dict and costs.get("target_forwards") == costs.get("backwards") ==
         costs.get("optimizer_steps") == costs.get("network_calls") == 0, "no_hidden_target_work_in_DAG_report")
    need(binding["trust_scope"] == "Trusted reviewed controller evidence; no cryptographic editor attestation, hard context isolation or complete billing claim.",
         "trust_scope_must_be_explicit")
    return binding
