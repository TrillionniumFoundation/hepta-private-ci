"""One fixed bytes-only head composition, two paid static8 batches, then hard gates."""
import sys
import natural400_bank as bank_module
from nobj_support import Meter, Patch
from nhp_contract import point, CE_IMPROVEMENT
from nhp_evaluate import generate, score
from nmx_owner import preflight, materialize
from nmx_evaluate import observations, current_check, candidate_check
from nmx_restore import after_generated
from image_coordinate_exact_gate import certify_actual_net_rewards
from nmx_counts import PHASE, report

PROFILE="natural400.accepted-text-plus-image.static8.strict-CE.v1"

def run(*, text_owner, image_owner, restored_C, text_loader, image_loader, bank_root, adapter, meter):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh target-disabled actual Meter")
    if any(k.startswith(PHASE+":") for k in meter.calls):
        raise ValueError("One fixed combination only, no retry")
    baseline=restored_C["baseline"]; kernel=restored_C["kernel"]
    bank=post=result=None; primary=tb=None;cleanup=[];prefixes=[]
    callback_start=len(meter.c0_records);bank_start=len(meter.bank_events)
    meter.phase=PHASE;meter.case="fixed_restored_owners_and_observations"
    def retained_interval(value):
        meter.snapshot("combined_interval_prefix",value)
        prefixes.append(value)
    with Patch(meter,adapter) as patch:
        try:
            admitted=meter.call("combined_preflight",preflight,restored_C["owner"],
                text_owner,image_owner,kernel,baseline)
            meter.keep("complete_three_original_owner_admission",admitted)
            if not admitted["passed"]:raise ValueError("Both accepted edits must share original C")
            holder={}
            def construct():
                value=bank_module.Bank(bank_root,retain=meter.bank_retainer());holder["bank"]=value
                return {"manifest":value.manifest,"root":str(value.root),"target_reads":value.target_reads}
            meter.call("bank_construct",construct);bank=holder["bank"];patch.bind_bank(bank)
            batch=bank.observations("train")
            obs=meter.call("combined_observations",observations,batch,restored_C["restored_observations"],baseline)
            meter.keep("complete_original_train_observation_binding",obs)
            if not obs["passed"]:raise ValueError("Fixed observations or missing slots differ")
            materialized=meter.call("combined_materialize",materialize,restored_C["owner"],
                text_owner,image_owner,kernel,baseline)
            meter.keep("complete_fixed_combined_owner_materialization",materialized)
            if not materialized["passed"]:raise ValueError("The fixed combined word copy differs")
            combined=materialized["candidate"]
            meter.case="actual_text_incumbent_static8"
            initial=generate(meter,"text_incumbent",text_owner,batch,kernel)
            meter.case="actual_combined_static8"
            candidate=generate(meter,"combined_candidate",combined,batch,kernel)
            early=tuple(v for v in meter.bank_events[bank_start:] if v.get("kind")=="reward-target")
            target_order={"target_reads":bank.target_reads,"target_events":early,
                "text_tree_capture":initial["tree_capture"],"text_emission_capture":initial["emission_capture"],
                "combined_tree_capture":candidate["tree_capture"],"combined_emission_capture":candidate["emission_capture"],
                "all_new_generations_before_target_read":bank.target_reads==0 and not early}
            meter.keep("both_actual_static8_generations_before_targets",target_order)
            if not target_order["all_new_generations_before_target_read"]:
                raise ValueError("Targets preceded either complete fixed generation")
            def reference_request():
                # Loaders own file readers and caches, not model inputs.
                # Bind their complete admitted evidence as ordinary values.
                return {"schema":"combined.reference-evidence-request.v1",
                    "text":{"root":str(text_loader.root),"binding":text_loader.binding,
                        "gate":text_loader.gate,"owner_identity":text_loader.owner.identity},
                    "image":{"root":str(image_loader.root),"binding":image_loader.binding,
                        "gate":image_loader.gate,"owner_identity":image_loader.owner.identity},
                    "loader_internals_are_not_scientific_inputs":True}
            def checked_references(request,initial_value,candidate_value,batch_value,c_value,combined_value):
                if request != reference_request():
                    raise ValueError("Recorded original-reference evidence differs from live loaders")
                return after_generated(text_loader,image_loader,initial_value,candidate_value,
                    batch_value,c_value,combined_value)
            references=meter.call("combined_references",checked_references,reference_request(),
                initial,candidate,batch,restored_C,combined)
            meter.keep("complete_both_original_accepted_static_references",references)
            meter.case="post_generation_train_targets_and_hard_scores"
            meter.target_read_enabled=True
            try:targets=bank.reward_targets(batch,generation_tree=candidate["tree"],emissions=candidate["emissions"])
            finally:meter.target_read_enabled=False
            meter.keep("complete_train_targets_after_both_static8",targets)
            initial=score(meter,"text_incumbent",initial,targets,adapter)
            candidate=score(meter,"combined_candidate",candidate,targets,adapter)
            initial_check=meter.call("text_current_check",current_check,initial,references,restored_C,text_owner)
            meter.keep("complete_text_reproduction_before_assert",initial_check)
            if not initial_check["passed"]:raise ValueError("Actual text incumbent differs from original")
            hard=meter.call("combined_candidate_check",candidate_check,initial,candidate,references,restored_C,materialized)
            meter.keep("complete_combined_hard_report_before_assert",hard)
            if not hard["invariants_passed"]:raise ValueError("The combined ownership or hard modality invariant differs")
            old_net=tuple(row["external_net_reward"] for row in initial["scores"]["exact_hard_scores"][()])
            new_net=tuple(row["external_net_reward"] for row in candidate["scores"]["exact_hard_scores"][()])
            certificate=meter.call("combined_real_gate",certify_actual_net_rewards,
                old_net,new_net,restored_C["C_original_net_rewards"],point(baseline.external_ce_f64le),
                CE_IMPROVEMENT,check=meter.store.gate,retain=retained_interval)
            meter.keep("complete_combined_real_CE_certificate",certificate)
            accepted=hard["F64_passed"] and certificate["certified"]
            selected=combined if accepted else text_owner
            decision={"accepted":accepted,"hard_report":hard,"real_certificate":certificate,
                "selected_owner_identity":selected.identity,"text_fallback_identity":text_owner.identity,
                "candidate_owner_identity":combined.identity,
                "ordinary_rejection_keeps_text":not accepted,"fatal_fallback_always_text":True,
                "outer_success_required_before_adoption":True}
            meter.keep("combined_decision_before_selection_return",decision)
            result={"schema":PROFILE,"passed":True,"accepted":accepted,"selected_owner":selected,
                "text_owner":text_owner,"image_owner":image_owner,"combined_owner":combined,
                "materialization":materialized,"initial":initial,"candidate":candidate,
                "initial_check":initial_check,"decision":decision,"references":references,
                "target_order":target_order,"text_input_gate":text_loader.gate,"image_input_gate":image_loader.gate,
                "historical_baseline_identity":baseline.identity(),"historical_B_word":baseline.external_ce_f64le,
                "original_C_owner_identity":baseline.owner_identity}
        except BaseException as error:
            primary,tb=error,sys.exc_info()[2]
        finally:
            meter.target_read_enabled=False
            if bank is not None:
                try:
                    post=bank.postcheck();meter.keep("complete_combination_bank_postcheck",post)
                except BaseException as error:
                    cleanup.append({"stage":"bank_postcheck","error":repr(error)})
                    if primary is None:primary,tb=error,sys.exc_info()[2]
            if primary is not None:
                try:meter.store.event("combination_failed_keep_text",{
                    "type":type(primary).__name__,"message":str(primary),"cleanup":cleanup,
                    "text_fallback_identity":text_owner.identity,"candidate_not_adopted":True,
                    "returned_interval_prefixes":len(prefixes),"failed_prefix_not_complete_pilot":True})
                except BaseException as error:cleanup.append({"stage":"failure_prefix","error":repr(error)})
        if primary is not None:
            for row in cleanup:
                try:print("combination cleanup: "+repr(row),file=sys.stderr,flush=True)
                except BaseException:pass
            raise primary.with_traceback(tb)
        counts=report(meter,post,callback_start,certificate,prefixes)
        meter.keep("complete_combined_actual_counts_before_assert",counts)
        if not counts["passed"]:raise ValueError("The complete fixed combination call matrix differs")
        result["counts"]=counts;result["bank_postcheck"]=post
        meter.keep("complete_combination_return_before_outer_gate",result)
        return result
