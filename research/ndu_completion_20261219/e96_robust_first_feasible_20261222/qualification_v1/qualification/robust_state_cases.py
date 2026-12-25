"""Thirty-two fixed finite cases for the new source/selection branch only."""
import copy
from fractions import Fraction as F
from backtrack_math import need, SEEDS
from baseline_saved import encoded, pin
from robust_decision import combine
from closed_history import History, OLD, DIAG, h_closed, member_tables
from robust_case_support import (OLD_SLOTS, rejection, certificate, decision, fixture_search,
    schedule, exact_certificate, state_fixture, source_fixture, parent_robust_case)
from robust_origin_fixtures import audit_case, not_ready, io_case

CASES=("old_mean_accept_new_pixel_reject","old_cheap_root_remains_none",
    "overlapping_root_interval_not_accept","fixed_k_major_first_nine_accept",
    "fourteen_new_rejects_zero_current_origins","no_new_slot_zero_physical_work",
    "retained_slot_never_launched","failure_no_resume_and_primary","wrong_epsilon_rejected",
    "same_weight_vertex_ratio","pixel_mean_nonpositive_support_positive","zero_MAC_support_nonincrease",
    "full_RNG_records_differ_allowed","missing_RNG_record_rejected","changed_non_RNG_state_rejected",
    "extra_state_dict_role_rejected","changed_current_RNG_rejected",
    "source_byte_mismatch_rejected","source_alias_mismatch_rejected","source_catalog_extra_rejected",
    "origin_partial_not_ready","original_origin_key_preserved","full_original_26_array_admission",
    "origin_array_tamper_rejected","original_trace_EOF_required","primary_survives_trace_close_failure",
    "parent_independent_IO_rejects_fee_tamper","additional_robust_parent_refold",
    "forged_history_H_rejected","boolean_history_exit_rejected",
    "diagnostic_manifest_wrapper","forged_manifest_schema")


def number(value):
    return F(int(value["numerator_hex"],16),int(value["denominator_hex"],16))


def case(name,root,checkpoint):
    if name=="old_mean_accept_new_pixel_reject":
        old=decision(True);before=copy.deepcopy(old)
        answer=combine(old,certificate("pixel"))
        need(old==before and answer["accepted"] is False and answer["disposition"]=="rejected"
             and answer["original_five_decision"]["accepted"] is True,"mean_accept_preserved_but_not_nine_accept")
        return answer
    if name=="old_cheap_root_remains_none":
        old=decision(False);answer=combine(old,certificate("skip"))
        need(answer["robust_checks"]["robust_root_strict_increase"] is None
             and old["actual_root_gain"] is None and not answer["accepted"],"never_invent_skipped_CE")
        return answer
    if name=="overlapping_root_interval_not_accept":
        cert,work=exact_certificate(checkpoint,moments="unknown")
        answer=combine(decision(True),cert)
        need(number(cert["root"]["maximum_ratio_lower"])==F(1,2)
             and number(cert["root"]["maximum_ratio_upper"])==F(3,2)
             and answer["accepted"] is False and answer["disposition"]=="robust_unresolved",
             "overlapping_enclosure_is_unknown")
        return dict(decision=answer,arithmetic=work)
    if name in ("fixed_k_major_first_nine_accept","fourteen_new_rejects_zero_current_origins",
                "no_new_slot_zero_physical_work"):
        accepts=((7103,3),(8207,5),(9301,4)) if name=="fixed_k_major_first_nine_accept" else ()
        result,work,visited=schedule(root,checkpoint,accepts,
            [] if name=="no_new_slot_zero_physical_work" else None)
        expected=([(7103,3),(9301,3),(8207,4),(9301,4),(8207,5)]
                  if accepts else [] if name=="no_new_slot_zero_physical_work" else
                  [(s,k) for k in range(8) for s in SEEDS if (s,k) not in OLD_SLOTS])
        need(visited==expected and result["retained_order"]==[dict(seed=s,k=k) for s,k in OLD_SLOTS]
             and work["baseline_reuse"]["origin_seeds"]==[]
             and work["baseline_reuse"]["cached_baseline_rows"]==512*len(expected),
             "independent_expected_schedule_and_external_fees")
        need(work["totals"]["attempts"]==522*len(expected)
             and work["totals"]["macs_returned"]==331085056*len(expected),
             "actual_new_synthetic_counter_units")
        return dict(visited=visited,selected={s:v["selected_k"] for s,v in result["seeds"].items()},
                    retained=result["retained_order"],work=work,
                    fixture_counts_are_not_model_work=True)
    if name=="retained_slot_never_launched":
        unused,retained,search=fixture_search();search.next();search.active=(7103,0)
        return rejection(search.launched,"never_replay_a_closed_old_slot")
    if name=="failure_no_resume_and_primary":
        unused,retained,search=fixture_search();search.next();search.launched()
        first=dict(type="SyntheticFailure",message="fixed primary",traceback="finite fixture")
        search.fail(first)
        a=rejection(search.next,"one_successor_trial_no_failed_resume")
        b=rejection(lambda:search.fail(first),"first_structured_search_failure_retained")
        need(search.report()["failed"]==first and not search.report()["complete"],"new_failure_preserved")
        return dict(rejections=[a,b])
    if name=="wrong_epsilon_rejected":
        cert=certificate();cert["epsilon"]=[1,256]
        return rejection(lambda:combine(decision(True),cert),"same_fixed_context_polytope_not_a_TV_ball")
    if name in ("same_weight_vertex_ratio","pixel_mean_nonpositive_support_positive","zero_MAC_support_nonincrease"):
        values=[F(1)]+[F(-1,511)]*511 if name=="pixel_mean_nonpositive_support_positive" else None
        cert,work=exact_certificate(checkpoint,pixel=values,moments="paired")
        need(number(cert["root"]["maximum_ratio_lower"])==number(cert["root"]["maximum_ratio_upper"])==F(1,2)
             and number(cert["root"]["gain_lower_without_new_log"])==F(1,10),
             "all_same_weight_vertex_ratios_exact_half")
        if values is not None:
            need(sum(values)==0 and number(cert["hard"]["pixel_delta"]["support"])==F(1,512)
                 and cert["all_four_conditions"] is False,"zero_mean_positive_robust_pixel")
        else:
            need(number(cert["hard"]["MAC_delta"]["support"])==0
                 and cert["all_four_conditions"] is True,"zero_robust_MAC_is_allowed")
        return dict(ratio=[1,2],gain_lower=[1,10],pixel_support=cert["hard"]["pixel_delta"]["support"],
                    wrong_cross_extrema_ratio=50,arithmetic=work)
    if name in CASES[12:20]:
        ns,models,originals,old,now,torch=state_fixture(root,checkpoint)
        cls=ns["CrossRunState"]
        if name=="missing_RNG_record_rejected":
            del old["7103"]["python_rng"]
            return rejection(lambda:ns["semantic_projection"](old["7103"]),
                             "complete_fixed_state_before_projecting_only_three_RNG_records")
        if name=="changed_non_RNG_state_rejected":
            old["7103"]["threads"]=2
            return rejection(lambda:cls(models,originals,old,{}),"same_non_RNG_semantic_inputs_across_runs")
        if name=="extra_state_dict_role_rejected":
            models[7103].extra=True
            return rejection(lambda:cls(models,originals,old,{}),"all_state_dict_parameters_buffers_covered_CPU_F64")
        if name in ("full_RNG_records_differ_allowed","changed_current_RNG_rejected"):
            state=cls(models,originals,old,{})
            if name=="changed_current_RNG_rejected":
                now[7103]["torch_cpu_rng"]="mutated"
                return rejection(lambda:state.check(7103,models[7103]),"current_complete_state_still_exact")
            report=state.report()
            need(report["historical"]==old and report["current"]=={str(s):v for s,v in now.items()}
                 and state.origin_pin(7103)!=state.check(7103,models[7103])
                 and report["old_RNG_reconstructed"] is report["current_RNG_reseeded"] is False,
                 "two_complete_states_preserved_without_rng_restore")
            return dict(complete_state_records=6,permitted=report["differing_fields_permitted"],
                        fixed_state_and_tensor_services_are_explicit_synthetic_doubles=True)
        files,modules,reads=source_fixture(root,ns,torch)
        action=lambda:ns["source_closure"](root,root,files,reads)
        need(action()==files and reads.calls==44,"same_frozen_source_closure_positive")
        reads.calls=0
        if name=="source_byte_mismatch_rejected":
            reads.change=True;rule="same_reviewed_physical_endpoint_dependency_bytes"
        elif name=="source_alias_mismatch_rejected":
            modules["endpoint_row"].draft_row=object();rule="actual_aliases_follow_the_reviewed_call_graph"
        else:
            files=dict(files,extra={});rule="finite_reviewed_endpoint_dependency_closure"
        return rejection(action,rule)
    if name=="origin_partial_not_ready": return not_ready(root)
    if name in CASES[21:26]: return audit_case(name,root,checkpoint)
    if name=="parent_independent_IO_rejects_fee_tamper": return io_case()
    if name=="additional_robust_parent_refold": return parent_robust_case(root,checkpoint)
    if name in ("forged_history_H_rejected","boolean_history_exit_rejected"):
        h=dict(job_id="fixture-job",request_digest="a"*64,exit_code=0,complete=True,durable=True,
            terminal_confirmed=True,stdout_eof=True,stderr_eof=True,timed_out=False,cancelled=False)
        h_closed(h,"fixture-job","a"*64)
        h["exit_code"]=1 if name=="forged_history_H_rejected" else False
        return rejection(lambda:h_closed(h,"fixture-job","a"*64),"actual_closed_prior_H_not_a_candidate_claim")
    if name in ("diagnostic_manifest_wrapper","forged_manifest_schema"):
        plan=dict(old_files={"RESULT.json":pin(b"old")},
            diagnostic_files=dict(schema="hepta.e96.saved-error.outputs.v1",files={"RESULT.json":pin(b"new")}))
        before=copy.deepcopy(plan)
        result=member_tables(plan)
        need(result==dict(old=plan["old_files"],diagnostic=plan["diagnostic_files"]["files"])
             and plan==before,"whole_manifest_wrapper_preserved_and_member_table_explicit")
        instance=History.__new__(History);instance.plan=plan;instance.members=result;seen=[]
        def whole(path,expected):
            seen.append((path,expected))
            return b'{"synthetic_member":true}',expected
        instance.whole=whole
        need(instance.saved("old","RESULT.json")==instance.saved("diagnostic","RESULT.json")
             ==dict(synthetic_member=True)
             and seen==[(OLD/"RESULT.json",plan["old_files"]["RESULT.json"]),
                        (DIAG/"RESULT.json",plan["diagnostic_files"]["files"]["RESULT.json"])],
             "actual_saved_method_uses_explicit_member_tables")
        if name=="forged_manifest_schema":
            plan["diagnostic_files"]["schema"]="wrong"
            return rejection(lambda:member_tables(plan),"diagnostic_complete_manifest_schema")
        return dict(old_flat_members=1,diagnostic_wrapped_members=1,full_manifest_not_rewritten=True)
    raise ValueError("unknown_frozen_robust_case")


def execute(root,checkpoint,outcomes):
    need(type(outcomes) is list and not outcomes,"fresh_robust_finite_outcomes")
    for name in CASES:
        checkpoint()
        try:
            evidence=case(name,root,checkpoint)
            checkpoint()
        except BaseException as error:
            outcomes.append(dict(name=name,passed=False,failure=dict(type=type(error).__name__,message=str(error))))
            raise
        outcomes.append(dict(name=name,passed=True,evidence=evidence))
    need(len(outcomes)==32 and [v["name"] for v in outcomes]==list(CASES),"all_thirty_two_new_cases")
    return outcomes
