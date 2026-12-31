"""Bind the completed producer record to capture inventory and fixed prefix roles."""
from audit_common import (ROWS, V, D, STAGES, COUNTS, PREFIX, identity, parse, require, same,
                          sha, artifact_pin, prefix_ids)
from audit_contract import LOAD_COUNTS, new_inputs_contract


def json_member(blobs, name):
    require(PREFIX+name in blobs, "required_science_metadata_"+name)
    return parse(blobs[PREFIX+name])


def output_manifest(blobs, result, freeze_sha):
    manifest = json_member(blobs,"OUTPUT_MANIFEST.json")
    require(manifest["schema"] == "pft.pythia-kl-outputs.v1" and manifest["completed"] is True
            and manifest["source_freeze_sha256"] == freeze_sha
            and manifest["scientific_gates_passed"] is result["finite_target_and_fitted_protection_passed"],
            "scientific_output_manifest_header")
    records = manifest["files"]
    names = [r["path"] for r in records]
    expected = {name[len(PREFIX):] for name in blobs if name.startswith(PREFIX)}-{ "OUTPUT_MANIFEST.json" }
    require(len(names) == len(set(names)) and set(names) == expected, "scientific_output_inventory")
    for row in records:
        require(set(row) == {"path","bytes","sha256"} and row == {"path":row["path"],**identity(blobs[PREFIX+row["path"]])},
                "scientific_output_member_identity")


def patch_metadata(blobs, result, protocol, capsule, freeze_sha):
    manifest = json_member(blobs,"KL_PATCH_MANIFEST.json")
    construction = json_member(blobs,"CONSTRUCTION.private.json")
    require(identity(blobs[PREFIX+"KL_PATCH_MANIFEST.json"]) == artifact_pin(result["new_patch_manifest"],"KL_PATCH_MANIFEST.json"),
            "stored_manifest_identity")
    expected = {"schema":"pft.pythia-kl-patch.v1","patch":result["new_patch"],
                "parent_head_sha256":protocol["policy"]["parent_head_sha256"],
                "model_sha256":protocol["policy"]["checkpoint"]["sha256"],
                "capsule_pin":protocol["inputs"]["data/CAPSULE.json"],"source_freeze_sha256":freeze_sha,
                "construction":manifest["construction"],"new32_outputs_seen_at_freeze":0}
    require(same(manifest,expected) and manifest["construction"] ==
            {"path":"CONSTRUCTION.private.json",**identity(blobs[PREFIX+"CONSTRUCTION.private.json"])}
            and same(construction,result["construction"]), "patch_construction_binding")
    require(construction["status"] == "completed" and construction["completed"] == 1
            and construction["candidate_f32_ready"] is True
            and result["new_patch_reloads_attempted"] == result["new_patch_reloads_completed"] == 1
            and result["new_patch_unchanged_after"] is True
            and result["candidate_fixed_before_any_new_prefix_output"] is True, "stored_patch_freeze_and_readback")
    require(result["old_baseline_origin"] == {"patch_sha256":protocol["policy"]["old_patch_sha256"],
            "stored_rows":capsule["arrays"]["v3_rows"],"reconstruction_attempts":0}, "unchanged_v3_origin")
    require(same(result["old_v3_update_squared_source"],capsule["v3_update_norm_from_prior_independent_audit"]),
            "prior_norm_is_reference_only")
    return construction


def state_metadata(result, capsule, protocol):
    parent, states = result["parent_parameter_state"],result["parameter_state_after_installs"]
    head = result["head_parameter_key"]
    require(type(parent) is dict and len(parent) == 76 and head in parent and head == "lm_head.weight"
            and same(parent,capsule["parent_parameter_state"])
            and parent[head]["sha256"] == protocol["policy"]["parent_head_sha256"], "recorded_parent_state_binding")
    require(set(states) == {"stored_v3_rows","stored_kl_rows"}
            and same(states["stored_v3_rows"],capsule["old_v3_parameter_state"]), "recorded_v3_state_binding")
    for state in states.values():
        require(set(state) == set(parent) and all(same(state[k],parent[k]) for k in parent if k != head),
                "recorded_frozen_body_and_untouched_fields")
        require(state[head]["shape"] == [V,D] and state[head]["dtype"] == "float32"
                and state[head]["bytes"] == 4*V*D and sha(state[head]["sha256"]), "recorded_head_format")
    require(result["parent_restore_attempted"] == result["parent_restore_completed"] == 1
            and result["parent_restored_bitwise"] is True and same(result["restored_parent_parameter_state"],parent),
            "recorded_complete_parent_restore")
    expected_labels = ["parent_before_new_forwards","parent_after_new32","stored_v3_rows","v3_after_new32",
                       "stored_kl_rows","kl_after_all_stages"]
    observations = result["parameter_state_observations"]
    require([r["label"] for r in observations] == expected_labels
            and all(r["attempted"] == r["completed"] == 1 and r["fields"] == 76 for r in observations)
            and same(result["head_row_writes"],[{"label":s,"attempted":1,"completed":1}
                                              for s in ("stored_v3_rows","stored_kl_rows")]), "recorded_state_observation_coverage")


def record_plan(result, capsule, inputs, trace):
    records = result["forward_records"]
    require(type(records) is list and 144 <= len(records) <= 152, "total_native_records")
    grouped = {s:[] for s in STAGES}
    previous_stage, positions = -1,0
    for i,row in enumerate(records,1):
        trace["native_records_inspected"] += 1
        require(type(row) is dict and row["call_id"] == i and type(row["call_id"]) is int
                and row["stage"] in grouped, "ordered_global_call_id")
        index = STAGES.index(row["stage"])
        require(index >= previous_stage, "native_stage_order")
        previous_stage = index
        ids = prefix_ids(row["input_ids"])
        positions += len(ids)
        require(row["input_length"] == len(ids) and row["returned"] is True
                and row["invocation_attempted"] is True and row["validated"] is True and row["finite"] is True
                and same(row["nonnull_cache_fields"],{"past_key_values":False,"cache":False})
                and sha(row["hidden_sha256"]) and sha(row["logits_sha256"]), "native_returned_validated_record")
        require("failure" not in row and "failure_event_write_error" not in row, "native_no_hidden_failure")
        grouped[row["stage"]].append(row)
    lengths = {s:len(v) for s,v in grouped.items()}
    require(4 <= lengths["kl_free"] <= 12 and all(lengths[s] == n for s,n in COUNTS.items() if n is not None),
            "six_stage_exact_or_bounded_counts")
    plan = {"parent_new32":inputs["prefixes"],"v3_new32":inputs["prefixes"],"kl_new32":inputs["prefixes"],
            "kl_teacher":capsule["target_prefixes"],"kl_protect":capsule["protected_prefixes"]}
    for stage,expected in plan.items():
        for row,wanted in zip(grouped[stage],expected):
            require(row["label"] == wanted["id"] and same(row["input_ids"],wanted["input_ids"]), "fixed_stage_prefix_binding")
            compare = stage != "parent_new32"
            require(row["expected_hidden_compared"] is compare and
                    ((row.get("hidden_bitwise_equal") is True) if compare else "hidden_bitwise_equal" not in row),
                    "fixed_hidden_comparison_role")
            require(("metrics" in row) is (stage == "kl_teacher"), "fixed_target_metric_role")
            if stage == "kl_teacher":
                require(row["metrics"]["target"] == wanted["target_id"], "teacher_target_binding")
    counts = {"attempted":len(records),"model_invocations":len(records),"returned_before_validation":len(records),
              "validated":len(records),"processed_token_positions":positions,
              "position_cap":inputs["exact_forward_position_upper_bound"],
              "by_stage":{s:{k:lengths[s] for k in ("attempted","returned","invocations","validated")} for s in STAGES}}
    require(positions <= counts["position_cap"] <= 6594 and same(result["forward_counts"],counts), "native_call_and_position_ledger")
    return grouped,counts


def event_records(blobs, records, trace):
    raw = blobs[PREFIX+"FORWARD_EVENTS.jsonl"]
    require(raw.endswith(b"\n"), "native_event_terminal_newline")
    lines = raw.splitlines()
    require(len(lines) == 2*len(records), "native_started_returned_event_count")
    started_keys = ("call_id","stage","label","input_ids","input_length","expected_hidden_compared")
    for i,row in enumerate(records):
        require(len(lines[2*i])+1 <= 16384 and len(lines[2*i+1])+1 <= 16384, "native_event_line_cap")
        start = {k:row[k] for k in started_keys}
        start.update(returned=False,invocation_attempted=False,validated=False,event="started")
        require(same(parse(lines[2*i]),start) and same(parse(lines[2*i+1]),{**row,"event":"returned"}),
                "native_append_only_event_binding")
        trace["native_events_verified"] = trace.get("native_events_verified",0)+2


def evidence_contract(blobs, receipt, freeze, freeze_raw, protocol, capsule, texts, trace):
    result = json_member(blobs,"RESULTS.json")
    inputs = json_member(blobs,"RETENTION_INPUTS.json")
    freeze_sha = identity(freeze_raw)["sha256"]
    for phase in ("fetch","science"):
        raw = blobs[phase+"/BOOTSTRAP_RESULT.json"]
        b = parse(raw)
        recorded = receipt["phases"][phase]
        require(identity(raw) == recorded["bootstrap_result_identity"]
                and same(b,recorded["bootstrap_result"])
                and b["source_before"] == b["source_after"] == freeze["files"]["phase_bootstrap.py"],
                "archived_bootstrap_and_receipt_binding")
    require(identity(blobs[PREFIX+"RESULTS.json"]) == receipt["science_result_identity"], "science_result_outer_pin")
    require(result["schema"] == "pft.pythia-kl-comparison-result.v1"
            and result["completed"] is True and result["all_new_model_stages_completed"] is True
            and result["status"] in ("completed_passed","completed_with_failed_scientific_gates")
            and result["cleanup_errors"] == [] and result["native_cleanup_details"] == [], "completed_science_record")
    require(result["source_freeze_sha256"] == freeze_sha and same(result["source_before"],freeze["files"])
            and same(result["source_after"],freeze["files"]), "science_source_prepost")
    expected_modules = {k[len("science/"):]:v["sha256"] for k,v in freeze["files"].items()
                        if k.startswith("science/") and k != "science/run_kl_comparison.py"}
    require(same(result["module_before"],expected_modules) and same(result["module_after"],expected_modules)
            and same(result["software"],capsule["old_software_lock"]), "science_module_and_software_binding")
    for key in ("original_npz_decodes","old_npz_decodes_in_this_science","model_optimizer_or_backprop_calls",
                "old_parent_or_v3_teacher_protect_free_calls_repeated"):
        require(type(result[key]) is int and result[key] == 0, "recorded_no_repeated_old_science_"+key)
    require(result["capsule_arrays_decoded"] == 8 and result["new32_results_used_for_refit"] is False
            and result["automatic_retry"] is False and same(result["load_counts"],LOAD_COUNTS), "fixed_science_scope_counts")
    require(result["checkpoint_file_identity_before"] == result["checkpoint_file_identity_after"] == protocol["policy"]["checkpoint"],
            "checkpoint_source_prepost")
    new_inputs_contract(inputs,result,texts,capsule,blobs[PREFIX+"RETENTION_INPUTS.json"])
    output_manifest(blobs,result,freeze_sha)
    construction = patch_metadata(blobs,result,protocol,capsule,freeze_sha)
    state_metadata(result,capsule,protocol)
    grouped,counts = record_plan(result,capsule,inputs,trace)
    require(same(receipt["science_forward_counts"],counts) and same(receipt["science_load_counts"],result["load_counts"])
            and same(receipt["science_tokenizer_counts"],result["tokenizer_counts"]), "producer_outer_inner_call_ledgers")
    event_records(blobs,result["forward_records"],trace)
    require(set(result["native_stage_artifacts"]) == set(STAGES), "six_native_capture_roster")
    expected_arrays = {}
    for stage in STAGES:
        n = len(grouped[stage])
        record = result["native_stage_artifacts"][stage]
        name = stage.upper()+".npz"
        require(identity(blobs[PREFIX+name]) == artifact_pin(record,name), "native_capture_identity")
        arrays = record["arrays"]
        shapes = {"call_ids":([n],"int64",8*n),"hidden":([n,D],"float32",4*n*D),
                  "logits":([n,V],"float32",4*n*V)}
        check_array_records(record,shapes)
        expected_arrays[stage] = arrays
    patch = result["new_patch"]
    require(identity(blobs[PREFIX+"KL_PATCH.npz"]) == artifact_pin(patch,"KL_PATCH.npz"), "patch_npz_identity")
    check_array_records(patch,{"row_ids":([3],"int64",24),"rows":([3,D],"float32",1536),
                               "original_rows":([3,D],"float32",1536)})
    require(same(construction["stored_arrays"],patch["arrays"]), "construction_patch_arrays")
    expected_arrays["patch"] = patch["arrays"]
    return result,inputs,grouped,counts,expected_arrays


def check_array_records(record, shapes):
    arrays = record["arrays"]
    require(type(arrays) is dict and set(arrays) == set(shapes), "capture_array_roster")
    for key,(shape,dtype,size) in shapes.items():
        a = arrays[key]
        require(type(a) is dict and set(a) == {"shape","dtype","bytes","sha256"}
                and same(a["shape"],shape) and a["dtype"] == dtype and type(a["bytes"]) is int
                and a["bytes"] == size and sha(a["sha256"]), "capture_array_shape_type_size")
    payload = sum(a["bytes"] for a in arrays.values())
    require(record["compression"] == "ZIP_STORED" and record["raw_payload_bytes"] == payload
            and record["header_and_zip_bytes"] == record["bytes"]-payload and 0 <= record["header_and_zip_bytes"] <= 706,
            "capture_storage_budget_record")
