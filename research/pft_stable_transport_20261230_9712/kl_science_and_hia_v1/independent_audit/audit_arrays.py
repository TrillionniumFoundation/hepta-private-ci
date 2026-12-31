"""One pass over the seven new captures, followed by exact record comparisons."""
from audit_common import ROWS, STAGES, PREFIX, identity, outside, require, same
from audit_wire import read_arrays, capsule_views
from audit_sparse import (selected_bytes, retention, exact_three_row_bounds, cached_gate,
                          compare_fields, approximate_scope)
from f32_exact import scan, difference, norm_squared, finite_vector


def load_and_scan(blobs, expected, grouped, trace, output):
    captures, metrics = {},{}
    for stage in STAGES:
        captures[stage] = read_arrays(blobs[PREFIX+stage.upper()+".npz"],expected[stage],trace)
        arrays, records = captures[stage],grouped[stage]
        require(arrays["call_ids"].int64() == [r["call_id"] for r in records], "capture_call_id_payload")
        metrics[stage] = []
        for i,row in enumerate(records):
            hidden,logits = arrays["hidden"].row(i),arrays["logits"].row(i)
            require(identity(hidden)["sha256"] == row["hidden_sha256"]
                    and identity(logits)["sha256"] == row["logits_sha256"], "captured_native_record_hashes")
            finite_vector(hidden,trace)
            target = row["metrics"]["target"] if "metrics" in row else None
            value = scan(logits,target,ROWS,trace)
            metrics[stage].append(value)
            if target is not None:
                require(same(value,row["metrics"]), "independent_native_margin_and_argmax")
        output.setdefault("completed_stage_scans",[]).append({"stage":stage,"rows":len(records)})
    captures["patch"] = read_arrays(blobs[PREFIX+"KL_PATCH.npz"],expected["patch"],trace)
    return captures,metrics


def patch_audit(captures, views, result, trace):
    patch = captures["patch"]
    require(patch["row_ids"].int64() == list(ROWS)
            and bytes(patch["original_rows"].payload) == bytes(views["parent_rows"].payload),
            "actual_patch_parent_rows_and_indices")
    norm = norm_squared(patch["original_rows"].payload,patch["rows"].payload,trace)
    require(norm["coordinates"] == 384 and same(norm["squared_norm_exact"],
            result["construction"]["stored_update_squared_exact"]), "actual_384_coordinate_norm")
    norm["scope"] = "exact stored F32 rows minus fixed parent rows; no reconstruction of the old V3 candidate"
    return norm


def new_pairs(captures, metrics, grouped, result, inputs, trace, output):
    parent = captures["parent_new32"]
    for stage in ("v3_new32","kl_new32"):
        records = result[stage]
        require(type(records) is list and len(records) == 32, "new_comparison_record_count")
        out = output.setdefault(stage,[])
        for i,meta in enumerate(inputs["prefixes"]):
            before,after = parent["logits"].row(i),captures[stage]["logits"].row(i)
            require(bytes(parent["hidden"].row(i)) == bytes(captures[stage]["hidden"].row(i)),
                    "new32_complete_hidden_byte_equality")
            trace["new_outside_byte_comparisons"] += 1
            require(outside(before) == outside(after), "new32_complete_outside_byte_equality")
            changes = difference(before,after,ROWS,trace)
            require(changes["unedited_logit_bit_patterns_changed"] == 0, "new32_qualified_pair_scan_outside")
            measured = retention(selected_bytes(before),after,metrics["parent_new32"][i]["argmax"],metrics[stage][i]["argmax"])
            measured.update(id=meta["id"],parent_call_id=grouped["parent_new32"][i]["call_id"],
                            call_id=grouped[stage][i]["call_id"],
                            non_edited_bit_identity="full raw outside bytes compared directly")
            compare_fields(records[i],measured,"new32_independent_retention_values")
            require(same(changes["max_abs_difference_exact"],measured["max_abs_difference_exact"])
                    and same(changes["parent_to_candidate_kl_upper_bound_exact"],measured["parent_to_candidate_kl_upper_exact"]),
                    "sparse_and_full_pair_scan_agree")
            bounds = exact_three_row_bounds(selected_bytes(before),after,trace)
            out.append({**measured,"pointwise_bounds":bounds,
                        "approximate_KL":approximate_scope(records[i]["approximate_KL"])})


def old_cached(captures, metrics, grouped, result, capsule, views, trace, output):
    for stage,meta_key,hidden_key,edited_key in (
        ("kl_teacher","target_prefixes","target_hidden","target_native_edited"),
        ("kl_protect","protected_prefixes","protect_hidden","protect_native_edited")):
        metadata = capsule[meta_key]
        require(type(result[stage]) is list and len(result[stage]) == len(metadata), "old_comparison_record_count")
        out = output.setdefault(stage,[])
        for i,meta in enumerate(metadata):
            hidden,logits = captures[stage]["hidden"].row(i),captures[stage]["logits"].row(i)
            digest = cached_gate(meta,hidden,logits,views[hidden_key].row(i),trace)
            changes = retention(views[edited_key].row(i),logits,meta["argmax"],metrics[stage][i]["argmax"])
            changes.update(non_edited_bit_identity="fixed full raw outside SHA matched",
                           before_logits_sha256=meta["logits_sha256"],outside_sha256=digest)
            if stage == "kl_teacher":
                changes["protection_gate_applies"] = False
                changes.pop("passed")
                exact = {"id":meta["id"],"call_id":grouped[stage][i]["call_id"],
                         "native_margin":metrics[stage][i],"target_logits_change":changes}
                compare_fields(result[stage][i],exact,"teacher_independent_native_metrics")
                out.append({**exact,"approximate_KL":approximate_scope(result[stage][i]["approximate_KL"])})
            else:
                exact = {"id":meta["id"],"call_id":grouped[stage][i]["call_id"],**changes}
                compare_fields(result[stage][i],exact,"fitted_protection_independent_native_metrics")
                out.append(exact)


def greedy_actual(captures, metrics, grouped, result, capsule, views, trace, output):
    observed, cursor = grouped["kl_free"],0
    target_map = {tuple(r["input_ids"]):i for i,r in enumerate(capsule["target_prefixes"])}
    require(type(result["kl_free"]) is list and len(result["kl_free"]) == 4, "four_greedy_result_records")
    out = output.setdefault("kl_free",[])
    for sequence,reported in zip(capsule["targets"],result["kl_free"]):
        generated,steps,prefix = [],[],list(sequence["prompt_ids"])
        for step,wanted in enumerate(sequence["target_ids"]):
            require(cursor < len(observed), "missing_actual_greedy_call")
            row,m = observed[cursor],metrics["kl_free"][cursor]
            require(row["label"] == sequence["id"]+"_step_"+str(step)
                    and same(row["input_ids"],prefix) and m["target"] == wanted, "actual_greedy_prefix_target_chain")
            cached = target_map.get(tuple(prefix))
            require(row["expected_hidden_compared"] is (cached is not None), "greedy_conditional_cached_hidden_role")
            if cached is not None:
                require(row.get("hidden_bitwise_equal") is True, "greedy_recorded_cached_hidden")
                hidden,logits = captures["kl_free"]["hidden"].row(cursor),captures["kl_free"]["logits"].row(cursor)
                cached_gate(capsule["target_prefixes"][cached],hidden,logits,views["target_hidden"].row(cached),trace)
                require(bytes(hidden) == bytes(captures["kl_teacher"]["hidden"].row(cached))
                        and bytes(logits) == bytes(captures["kl_teacher"]["logits"].row(cached)),
                        "same_actual_prefix_teacher_free_complete_bytes")
            else:
                require("hidden_bitwise_equal" not in row, "no_fictitious_cached_hidden_for_diverged_prefix")
            steps.append({"step":step,"call_id":row["call_id"],"input_length":len(prefix),
                          "matched_target_prefix_before_step":generated == sequence["target_ids"][:step],**m})
            token = m["argmax"]
            generated.append(token)
            prefix.append(token)
            cursor += 1
            if token == 0:
                break
        exact = {"id":sequence["id"],"generated_ids":generated,"target_ids":sequence["target_ids"],
                 "steps":steps,"forward_calls":len(steps),"stopped_on_eos":bool(generated and generated[-1] == 0),
                 "exact_sequence_including_eos":generated == sequence["target_ids"],"generation_cap":3,
                 "other_early_stop_conditions_used":False}
        require(same(exact,reported), "independent_greedy_eos_summary")
        out.append(exact)
        trace["new_greedy_sequences"] += 1
    require(cursor == len(observed), "no_unconsumed_greedy_calls")


def final_gates(result, receipt, output):
    gates = {"teacher_native_margin":all(r["native_margin"]["margin_at_least_one"] for r in output["kl_teacher"]),
             "original_32_protection":all(r["passed"] for r in output["kl_protect"]),
             "free_exact_four_sequences_including_eos":all(r["exact_sequence_including_eos"] and r["stopped_on_eos"]
                 and all(s["margin_at_least_one"] for s in r["steps"]) for r in output["kl_free"]),
             "new32_used_for_fit":False}
    accepted = all(gates[k] for k in ("teacher_native_margin","original_32_protection","free_exact_four_sequences_including_eos"))
    status = "completed_passed" if accepted else "completed_with_failed_scientific_gates"
    require(same(result["scientific_gates"],gates) and result["finite_target_and_fitted_protection_passed"] is accepted
            and receipt["scientific_gates_passed"] is accepted and result["status"] == receipt["status"] == status,
            "independent_scientific_gate_agreement")
    comparison = {"v3_threshold_count":sum(r["passed"] for r in output["v3_new32"]),
                  "kl_threshold_count":sum(r["passed"] for r in output["kl_new32"]),"count":32,
                  "is_candidate_acceptance_gate":False,"adaptive_selection":False,"general_knowledge_or_iid_claim":False}
    require(same(result["new32_comparison"],comparison), "descriptive_new32_counts")
    output.update(scientific_gates=gates,candidate_scientific_gates_passed=accepted,new32_comparison=comparison)


def audit_numeric(blobs, expected, grouped, result, receipt, inputs, capsule, binary, trace, output):
    views = capsule_views(capsule,binary,trace)
    captures,metrics = load_and_scan(blobs,expected,grouped,trace,output)
    output["new_stored_patch_norm"] = patch_audit(captures,views,result,trace)
    new_pairs(captures,metrics,grouped,result,inputs,trace,output)
    old_cached(captures,metrics,grouped,result,capsule,views,trace,output)
    greedy_actual(captures,metrics,grouped,result,capsule,views,trace,output)
    final_gates(result,receipt,output)
    require(trace["npz_archives_attempted"] == trace["npz_archives_completed"] == 7
            and trace["npy_members_attempted"] == trace["npy_members_completed"] == 21
            and trace["stored_write_coordinates_inspected"] == 384
            and trace["exact_three_row_bound_calls"] == trace["exact_three_row_bound_returns"] == 64
            and trace["new_outside_byte_comparisons"] == 64,
            "independent_array_work_final_coverage")
