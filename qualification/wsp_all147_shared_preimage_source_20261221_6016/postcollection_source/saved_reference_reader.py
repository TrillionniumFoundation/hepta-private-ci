"""Parent-only saved-result binding and at most four integer interval relations.

No scientific module import, native call, weight readout or preimage replay.
The saved result is never provided to the rank-query worker.
"""
import json


def need(value, message):
    if not value:
        raise ValueError(message)


def same_pin(left, right, message):
    need(left["bytes"] == right["bytes"] and
         left["sha256"] == right["sha256"], message)


def bind_saved_reference(spec, current_protocol, checked):
    """Only full-byte identities, producer completion and saved metadata."""
    need(spec["schema"] == "old33-saved-preimage-comparison-inputs-v1",
         "fixed saved-result comparison schema")
    pins = spec["pins"]
    expected = {"result", "process", "completion", "inner", "outer", "binding",
                "manifest", "protocol", "worker_source", "parent_source", "archive"}
    need(set(pins) == expected, "complete eleven producer-reference roles")
    raw = {name: checked(pin) for name, pin in pins.items()}
    parsed = {name: json.loads(raw[name]) for name in
              ("result", "process", "completion", "inner", "outer", "binding",
               "manifest", "protocol")}
    result, process, completion, old = (parsed[k] for k in
                                      ("result", "process", "completion", "protocol"))
    key = "wsp601614-old33-q56-exact-rounding-preimages-20261221-v1"
    need(all(v["scientific_key"] == key for v in
             (result, process, completion, old)), "one completed inverse identity")
    need(result["worker_passed"] is True and result["failure"] is None and
         result["entry_ending_guards_passed"] is True and
         result["ending_input_bytes_verified"] is True and
         result["ending_source_bytes_verified"] is True and
         result["profile_unchanged"] is True and not result["poisoned_output_streams"]
         and not result["audit"]["denials"], "complete original software result")
    need(process["passed_before_archive"] is True and
         process["child_exit_code"] == 0 and process["launch_error"] is None and
         process["unknown_child_terminal"] is False and
         not process["collection_errors"] and
         process["all_declared_scientific_files_present"] is True and
         process["ending_original_bytes_verified"] is True,
         "independent original process terminal")
    need(completion["passed"] is True and completion["child_exit_code"] == 0 and
         completion["unknown_child_terminal"] is False and
         completion["archive_error"] is None, "original complete archive terminal")
    same_pin(completion["process_receipt"], pins["process"], "completion/process bytes")
    same_pin(completion["archive"], pins["archive"], "completion/archive bytes")
    need(process["protocol_sha256"] == pins["protocol"]["sha256"],
         "actual producer protocol SHA")
    same_pin(old["launcher"], pins["parent_source"], "original launcher source")
    sources = old["sources"]
    if type(sources) is dict:
        sources = list(sources.values())
    producer = [p for p in sources if p["path"].endswith("/source/run_preimages.py")]
    need(len(producer) == 1, "one exact original inverse entry source")
    same_pin(producer[0], pins["worker_source"], "original inverse worker source")
    files = process["scientific_files"]
    mapping = {row["path"]: row for row in files}
    need(len(mapping) == len(files), "unique original process output identities")
    output_names = {"result": "RESULT.json", "inner": "inner403_RESULT.json",
                    "outer": "outer406_RESULT.json", "binding": "INPUT_BINDING.json",
                    "manifest": "OUTPUT_MANIFEST.json"}
    for role, name in output_names.items():
        same_pin(mapping["scientific/" + name], pins[role],
                 "original complete process output " + role)
    need(old["case_id"] == current_protocol["case_id"] == "old33_08_train_07" and
         old["world_states"] == current_protocol["world_states"] == 319 and
         old["coordinate"] == current_protocol["coordinate"] == 56 and
         old["family_rank_domain"] == [current_protocol["rank_lower"],
                                      current_protocol["rank_upper"]],
         "same exact world/state axis/coordinate/domain")
    need(set(old["original49_roles"]) == set(current_protocol["inputs"]) and
         len(old["original49_roles"]) == 49, "same complete49 original roles")
    for role, pin in current_protocol["inputs"].items():
        same_pin(old["inputs"][role], pin, "inverse/native original input " + role)
    words = parsed["binding"]["word_identity"]
    need(words["H48_source_sha256"] == current_protocol["inputs"]["H48"]["sha256"]
         and words["Q147_F64_source_sha256"] == current_protocol["inputs"]["q147_lift"]["sha256"]
         and words["forward50_source_sha256"] == current_protocol["inputs"]["forward50"]["sha256"],
         "actual inverse H/Q/fixed-score source")
    for role, arm, members in (("inner", "inner403", 403), ("outer", "outer406", 406)):
        report = parsed[role]
        need(report == result["arms"][arm] and report["states"] == 319 and
             report["all_state_rows_complete"] is True and
             report["allowed_members"] == members and report["coordinate"] == 56 and
             report["domain"] == old["family_rank_domain"] and
             report["native_calls"] == 0 and report["parameter_queries"] == 0,
             "saved complete distinct action-set arm")
        interval = report["interval"]
        need(interval is None or (type(interval) is list and len(interval) == 2 and
                                  all(type(x) is int for x in interval)),
             "saved integer interval type")
    return {"schema": "old33-saved-inverse-bound-reference-v1",
            "producer_scientific_key": key, "pins": pins,
            "same_original49_whole_identities": True,
            "inner403_interval": parsed["inner"]["interval"],
            "outer406_interval": parsed["outer"]["interval"],
            "new_inverse_or_catalog_evaluation": 0,
            "passed_to_native_worker": False,
            "original_cost_fields_reused_not_recomputed": {
                "process_cpu_ns": result["process_cpu_ns"],
                "child_wait4": process["child_wait4"]}}


def compare_completed(native_result, reference):
    """No parameter-dependent operation beyond these four bounded relations."""
    need(native_result["scientific_completed"] is True and
         native_result["finalization_complete"] is True and
         not native_result["errors"] and not native_result["denied_events"] and
         not native_result["partial_streams"], "only completed native result is compared")
    interval = native_result["interval"]
    inner, outer = reference["inner403_interval"], reference["outer406_interval"]
    relations, count = {}, 0
    if interval is None:
        relations["inner_empty_status_equal"] = inner is None
        relations["native_subset_of_outer"] = True
    else:
        need(type(interval) is dict and type(interval["lower"]) is int and
             type(interval["upper"]) is int, "original native integer interval")
        if inner is not None and outer is not None:
            relations = {
                "native_lower_equals_software_inner_lower": interval["lower"] == inner[0],
                "native_upper_equals_software_inner_upper": interval["upper"] == inner[1],
                "native_lower_at_least_software_outer_lower": interval["lower"] >= outer[0],
                "native_upper_at_most_software_outer_upper": interval["upper"] <= outer[1]}
            count = 4
        else:
            relations["nonempty_native_but_empty_software_arm"] = False
    return {"schema": "old33-native-versus-saved-inverse-v1",
            "native_scientific_key": native_result["scientific_key"],
            "native_protocol_sha256": native_result["protocol_sha256"],
            "native_interval": interval, "software_inner403_interval": inner,
            "software_outer406_interval": outer, "relations": relations,
            "all_relations_true": all(relations.values()),
            "integer_rank_relations": count, "integer_rank_relations_limit": 4,
            "interval_presence_branch_checks_separate_from_rank_relations": True,
            "producer_metadata_identity_checks_not_rank_queries": True,
            "new_inverse_DP_BFS_Actor_native_or_parameter_queries": 0,
            "software_result_changed_native_search": False,
            "outer406_was_queried": False,
            "empty_inner_is_global_value_infeasibility": False,
            "NumPy_Actor_or_all177_NDU_or_deployment_qualified": False}
