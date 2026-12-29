"""Fixed two-proposal,46-bundle hard-text endpoint study. No optimization loop."""
from fractions import Fraction as F
from actor72_support import digest
from mth_contract import PROFILE, MODELS, NDU_MARGIN, FEE_CONTRACT, COUNTS
from mth_reference import load_reference
from mth_proposals import proposals
from mth_endpoint import generate, seal_all, score_endpoint
from mth_objective import evaluate_hard
from mth_meter import Patch, counts
from mth_pure import qualify


def _shared_static_dominance(reference, endpoints, scores, objectives):
    """Saved exact qualities verify premises, not the F64 transcendental graph.

    The conclusion uses a separately declared normalized real policy/event law
    and nominal rational tariff. It does not turn rounded log weights into
    exactly normalized probabilities or certify actual machine CE intervals.
    """
    dynamic, static = scores["shared_dynamic"], scores["shared_static"]
    rows=[]
    for i in range(2):
        old_static=reference["static_scores"]["exact_hard_scores"][()][i]
        new_static=static["exact_hard_scores"][()][i]
        text_payload=endpoints["shared_static"].emitted[()][i]["payloads"][0]
        evidence=[]
        for path in dynamic["exact_hard_scores"]:
            old=reference["dynamic_scores"]["exact_hard_scores"][path][i]
            new=dynamic["exact_hard_scores"][path][i]
            old_modal=old["quality"]["per_modality"]
            new_modal=new["quality"]["per_modality"]
            sq=old_static["quality"]["per_modality"]
            nsq=new_static["quality"]["per_modality"]
            evidence.append({"path":path,
                "original_nontext_no_better_than_static":all(old_modal[k]<=sq[k] for k in (1,2,3)),
                "new_nontext_exactly_original":new_modal[1:]==old_modal[1:],
                "static_nontext_exactly_original":nsq[1:]==sq[1:],
                "new_text_payload_identical_to_same_owner_static":
                    endpoints["shared_dynamic"].emitted[path][i]["payloads"][0]==text_payload,
                "new_text_quality_identical_to_same_owner_static":new_modal[0]==nsq[0],
                "new_joint_no_better_than_same_owner_static":new["gross_quality"]<=new_static["gross_quality"],
                "same_target_law":new["target_identity"]==new_static["target_identity"],
                "nominal_exact_path_fee_difference":new["fees"]["external_total_fee"]-new_static["fees"]["external_total_fee"],
                "expected_fee_difference":F(1+18*len(path),2000)})
        checks=all(all(r[k] for k in (
            "original_nontext_no_better_than_static","new_nontext_exactly_original",
            "static_nontext_exactly_original","new_text_payload_identical_to_same_owner_static",
            "new_text_quality_identical_to_same_owner_static","new_joint_no_better_than_same_owner_static",
            "same_target_law")) and r["nominal_exact_path_fee_difference"]==r["expected_fee_difference"]
            for r in evidence)
        rows.append({"row":i,"path_checks":tuple(evidence),"all_modal_and_fee_premises":bool(checks),
            "static_gross_minus_nominal_emit_positive":new_static["gross_quality"]-F(9,2000)>0})
    coefficients=tuple(s["coefficients"] for step in objectives["shared_dynamic"]["fresh_native_steps"].values()
                       for s in step["scalar_steps"])
    coefficient_check=bool(coefficients) and all(all(F.from_float(float(x))>=0 for x in c) for c in coefficients)
    extra_equal=tuple(float(x).hex() for x in objectives["shared_dynamic"]["extra_root_fee"])==tuple(
        float(x).hex() for x in objectives["shared_static"]["extra_root_fee"])
    premises=all(r["all_modal_and_fee_premises"] and r["static_gross_minus_nominal_emit_positive"] for r in rows)
    premises=bool(premises and coefficient_check and extra_equal)
    return {"comparison_reference":"same_owner_shared_static","row_evidence":tuple(rows),
        "nonnegative_saved_rho_kappa_A":coefficient_check,"same_extra_root_fee":bool(extra_equal),
        "saved_premises_verified":premises,
        "conditional_real_recursive_NDU_gap_upper":-F(1,2000) if premises else None,
        "conditional_real_full_policy_external_CE_gap_upper":-F(1,2000) if premises else None,
        "conditional_real_floor_external_CE_gap_upper":-F(113,64000) if premises else None,
        "law_scope":"normalized real laws; closed actor floor 1/16 only for the floor bound",
        "fee_scope":"nominal rational tariff and identical extra root fee; original machine fees retained separately",
        "machine_logword_or_global_IEEE_bound_claimed":False,
        "useful_continuation_breakthrough_possible_under_these_premises":False}


def _comparisons(reference, endpoints, scores, objectives, generation_seal):
    margin=float(NDU_MARGIN); b=objectives["base_static"]
    records=[]
    for key in ("shared_dynamic","shared_static","strong_static"):
        ep=endpoints[key]; original="static" if ep.control_tree.static else "dynamic"
        delta={}; all_nonnegative=True; any_strict=False
        for path, rows in scores[key]["exact_hard_scores"].items():
            d=[]
            for i,row in enumerate(rows):
                old=reference[original+"_scores"]["exact_hard_scores"][path][i]
                if row["fees"]!=old["fees"] or row["target_identity"]!=old["target_identity"]:
                    raise ValueError("Original target law and declared path cost stay fixed")
                text=row["quality"]["per_modality"][0]-old["quality"]["per_modality"][0]
                gross=row["gross_quality"]-old["gross_quality"]
                d.append({"row":i,"exact_text_gain":text,"exact_joint_gain":gross})
                all_nonnegative &= gross>=0; any_strict |= gross>0
            delta[path]=tuple(d)
        o=objectives[key]
        machine_feasible=o["external_ce"]>=b["external_ce"]
        strict_gain=o["recursive_ndu"]>b["recursive_ndu"]+margin
        realized=generation_seal["realization"][key]["construction_usable"]
        valid=bool(realized and all_nonnegative and machine_feasible and strict_gain)
        records.append({"mode":key,"owner_identity":ep.owner.identity,
            "exact_pointwise_quality_comparison_reference":"base_"+original,
            "machine_feasibility_and_gain_comparison_reference":"base_static",
            "exact_quality_changes":delta,"all_terminal_gross_nonnegative":bool(all_nonnegative),
            "some_terminal_gross_strict":bool(any_strict),
            "realized_proposed_texts":realized,"machine_CE_baseline_feasible":machine_feasible,
            "machine_NDU_gain_over_original_static":o["recursive_ndu"]-b["recursive_ndu"],
            "machine_threshold":NDU_MARGIN,"research_machine_gate_passed":valid,
            "strict_real_CE_over_matching_original_mode_from_pointwise_quality":bool(all_nonnegative and any_strict),
            "real_CE_statement_requires_same_fixed_positive_normalized_path_and_context_law":True,
            "real_CE_margin_of_2pow24_certified":False,
            "real_recursive_NDU_gain_certified":False,
            "hardware_or_heldout_gain_claimed":False})
    candidates=[{"name":"base_static","owner_identity":reference["static_tree"].owner.identity,
                 "external_ce":b["external_ce"],"recursive_ndu":b["recursive_ndu"]}]
    for r in records:
        if r["research_machine_gate_passed"]:
            o=objectives[r["mode"]]
            candidates.append({"name":r["mode"],"owner_identity":r["owner_identity"],
                "external_ce":o["external_ce"],"recursive_ndu":o["recursive_ndu"]})
    selected=max(range(len(candidates)),key=lambda i:(candidates[i]["recursive_ndu"],-i))
    dynamic=objectives["shared_dynamic"]
    strongest_static=max(objectives[k]["recursive_ndu"] for k in
                         ("base_static","shared_static","strong_static"))
    return {"profile":PROFILE+":comparisons","records":tuple(records),
        "conditional_same_owner_static_dominance":_shared_static_dominance(reference,endpoints,scores,objectives),
        "fixed_menu":tuple(candidates),"selected_research_report":candidates[selected],
        "same_owner_dynamic_minus_static":dynamic["recursive_ndu"]-objectives["shared_static"]["recursive_ndu"],
        "shared_dynamic_minus_strongest_static":dynamic["recursive_ndu"]-strongest_static,
        "useful_continuation_machine_evidence":bool(records[0]["research_machine_gate_passed"]
            and dynamic["recursive_ndu"]>strongest_static+margin),
        "automatic_adoption":False,"training_rows_only":(8,9),
        "exact_quality_is_not_exact_transcendental_NDU":True}


def run(binding, legacy_root, admission_output, meter, native_binding):
    pure=qualify(meter)
    private={}
    def admitted(b,l,o):
        ref,view=load_reference(b,l,o,retain=meter.callback("reference_original"))
        private["target_view"]=view
        return ref
    reference=meter.call("reference_admission",admitted,binding,legacy_root,admission_output)
    gate=private["target_view"]
    training=meter.call("training_text_release",lambda req:gate.training_text_once(),
        {"original_target_capture":reference["capture_pins"]["target_release"],
         "scope":"already_released_train_text_only; no bank file read"})
    proposed=proposals(reference,training,meter)
    with Patch(meter):
        shared=proposed["candidates"][MODELS[0]]["owner"]
        strong=proposed["candidates"][MODELS[1]]["owner"]
        endpoints={}
        for name,control,owner in (("shared_dynamic",reference["dynamic_tree"],shared),
            ("shared_static",reference["static_tree"],shared),
            ("strong_static",reference["static_tree"],strong)):
            endpoints[name]=meter.call("head_endpoint_generate",lambda t,o:generate(t,o,meter),control,owner)
        seal=meter.call("generation_seal",lambda a,b,c:seal_all(a,b,c,meter),endpoints,reference,proposed)
        gate.seal(seal)
        targets=meter.call("scoring_target_release",lambda s:gate.scoring_targets_once(s),seal)
        scores={k:meter.call("score_endpoint",score_endpoint,e,targets) for k,e in endpoints.items()}
        # A fresh session is opened only after actual complete scoring. All
        # native handles are new; a changed child value never reuses a factor.
        import qvi_batch as q
        import ndu_weighted_driver as driver
        from native_c0_client import NativeClient
        from native_weighted_adapter import NativeWeightedAdapter
        client=NativeClient(native_binding,retain=meter.callback("native_original"),before_compute=meter.store.gate)
        objectives={}
        try:
            adapter=NativeWeightedAdapter(q,driver,client)
            for mode in ("dynamic","static"):
                tree=reference[mode+"_tree"]
                def evaluate_original(t,o,e,s,g):
                    return evaluate_hard(t,o,e,s,g,adapter,meter)
                objectives["base_"+mode]=meter.call("actual_objective",evaluate_original,
                    tree,tree.owner,reference[mode+"_emissions"],reference[mode+"_scores"],None)
            for name,endpoint in endpoints.items():
                def evaluate_new(t,o,e,s,g):
                    return evaluate_hard(t,o,e,s,g,adapter,meter)
                objectives[name]=meter.call("actual_objective",evaluate_new,endpoint.control_tree,
                    endpoint.owner,endpoint.emitted,scores[name],endpoint.generation_identity)
            client.close()
        except BaseException:
            client.abort(); raise
    compared=meter.call("acceptance_summary",_comparisons,reference,endpoints,scores,objectives,seal)
    actual_counts=counts(meter)
    result={"schema":PROFILE+":result","status":"PASSED","pure4":pure,
        "original_G_status":"FAILED","original_G_job":reference["original_G_job"],
        "successful_readonly_job":reference["readonly_job"],"source_capture_pins":reference["capture_pins"],
        "proposals":{k:{q:v for q,v in row.items() if q not in ("owner","construction")}
                     for k,row in proposed["candidates"].items()},
        "owner_identities":{k:row["owner"].identity for k,row in proposed["candidates"].items()},
        "changed_words":{k:row["construction"]["changed_F64_words"] for k,row in proposed["candidates"].items()},
        "generation_seal":seal,"hard_scores":scores,"actual_objectives":objectives,
        "comparison":compared,"fee_contract":FEE_CONTRACT,"planned_semantic_counts":COUNTS,
        "actual_named_counts":actual_counts,"new_target_source_reads":0,
        "new_encoder_rollout_VJP_FD":0,"fixed_2_proposals_no_adaptive_retry":True,
        "new_hard_reward_evaluated":True,"automatic_adoption":False,
        "frozen_eval_or_holdout_used":False,"full_model_global_optimum_claimed":False}
    result_name=meter.keep("complete_study_result",result)
    meter.store.flush("complete_study_return")
    return result,proposed["candidates"],result_name
