"""One fixed real-data attempt, at most two static8 cohorts; no solver retry."""
import sys
import natural400_bank as bank_module
from nobj_support import Meter,Patch
from npe_evaluate import preflight,observations,generate,score
from nhp_contract import point,word,CE_IMPROVEMENT
from nst_inputs import geometry,bind_features
from nst_labels import label_rows
from nst_construct import Construction
from nst_owner import materialize
from nst_evaluate import current_report,candidate_report
from nst_counts import PHASE,report
from image_coordinate_exact_gate import certify_actual_net_rewards

PROFILE="natural400.shared-text.real8.interpolation.static.v1"

def run(*,owner,restored_C,selected_loader,bank_root,adapter,meter):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh target-disabled original Meter")
    if any(k.startswith(PHASE+":") for k in meter.calls):
        raise ValueError("One shared-text attempt; no retry")
    baseline=restored_C["baseline"];kernel=restored_C["kernel"]
    binding=selected_loader.binding
    before=dict(meter.measured);event_start=len(meter.bank_events)
    construction=Construction(meter)
    bank=post=outcome=None;primary=tb=None;cleanup=[]
    meter.phase=PHASE;meter.case="fixed_selected_owner_and_geometry"
    with Patch(meter,adapter) as patch:
        try:
            admitted=meter.call("shared_preflight",preflight,owner,kernel,baseline,binding)
            meter.keep("shared_complete_preflight",admitted)
            if not admitted["passed"]:raise ValueError("Selected owner or original C binding")
            holder={}
            def make_bank():
                value=bank_module.Bank(bank_root,retain=meter.bank_retainer())
                holder["bank"]=value
                return {"manifest":value.manifest,"root":str(value.root),"target_reads":value.target_reads}
            meter.call("bank_construct",make_bank)
            bank=holder["bank"];patch.bind_bank(bank)
            batch=bank.observations("train")
            obs=meter.call("shared_observations",observations,batch,restored_C["restored_observations"],baseline)
            if not obs["passed"]:raise ValueError("Exact original observations differ")
            fixed=meter.call("shared_geometry",geometry,batch,baseline)
            meter.keep("shared_fixed_j_before_targets",fixed)
            meter.case="current_selected_static8_before_new_targets"
            current=generate(meter,"shared_current",owner,batch,kernel,static=True)
            early=tuple(e for e in meter.bank_events[event_start:] if e.get("kind")=="reward-target")
            target_order={"target_reads":bank.target_reads,"early_target_events":early,
                "tree_capture":current["tree_capture"],"emission_capture":current["emission_capture"],
                "generated_before_new_targets":bank.target_reads==0 and not early}
            meter.keep("shared_current_generation_before_targets",target_order)
            if not target_order["generated_before_new_targets"]:raise ValueError("Early new target read")
            # Keep loader/Path objects OUT of the typed request. All binding
            # bytes and current complete returns are explicit request data.
            def reference_call(stage,observed,request):
                if request!=binding:raise ValueError("Complete fixed selected-source request")
                return selected_loader.after_current_generated(stage,observed)
            reference=meter.call("shared_current_reference",reference_call,current,batch,binding)
            meter.target_read_enabled=True
            try:
                targets=bank.reward_targets(batch,generation_tree=current["tree"],emissions=current["emissions"])
            finally:meter.target_read_enabled=False
            meter.keep("shared_complete_train_targets_after_generation",targets)
            current=score(meter,"shared_current",current,targets,adapter)
            current_check=meter.call("shared_current_check",current_report,current,reference,baseline,binding)
            meter.keep("shared_current_replay_check",current_check)
            if not current_check["passed"]:raise ValueError("Current accepted static reference changed")
            data=meter.call("shared_features",bind_features,owner,current,batch,targets,
                            fixed,baseline,restored_C["owner"])
            meter.keep("shared_authenticated_feature_words",data)
            def actual_labels(rows,position):
                return label_rows(rows,position,call=meter.call)
            labels=meter.call("shared_labels",actual_labels,data["rows"],1)
            meter.keep("shared_all8_exact_label_tables",labels)
            exact=construction.exact(data["feature_words"],labels["labels"])
            rounded=None;branch=None;candidate=None;edited=None;interval=None
            if not exact["completed"]:branch="exact_bounded_refusal"
            elif exact["value"]["status"]=="NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION":
                branch="rank_deficient"
            else:
                if exact["value"]["status"]!="EXACT_REAL_PROPOSAL":raise ValueError("Unknown exact status")
                rounded=construction.rounded(exact["value"])
                if not rounded["completed"]:branch="rounded_bounded_refusal"
                elif rounded["value"]["status"]=="ROUNDING_MARGIN_NOT_PRESERVED":
                    branch="rounded_margin_failure"
                elif rounded["value"]["status"]!="F64_WORD_PROPOSAL":
                    raise ValueError("Unknown rounded status")
                elif not labels["any_strict_label_improvement"]:
                    branch="no_strict_label_improvement"
                else:branch="candidate"
            if branch=="candidate":
                # Transport exact fractions before the Meter request as well.
                from nst_exact_records import encode,decode
                def actual_edit(original,encoded,words,newlabels):
                    return materialize(original,decode(encoded),words,newlabels)
                edited=meter.call("shared_materialize",actual_edit,owner,encode(rounded["value"]),
                                  data["feature_words"],labels["labels"])
                meter.case="one_candidate_complete_static8"
                candidate=generate(meter,"shared_candidate",edited["candidate"],batch,kernel,static=True)
                candidate=score(meter,"shared_candidate",candidate,targets,adapter)
                oldnet=tuple(x["external_net_reward"] for x in current["scores"]["exact_hard_scores"][()])
                newnet=tuple(x["external_net_reward"] for x in candidate["scores"]["exact_hard_scores"][()])
                def actual_gate(old,new,historical,B,delta):
                    return certify_actual_net_rewards(old,new,historical,B,delta,
                        check=meter.store.gate,
                        retain=lambda row:meter.snapshot("shared_interval_prefix",row))
                interval=meter.call("shared_strict_interval",actual_gate,oldnet,newnet,
                    restored_C["C_original_net_rewards"],point(baseline.external_ce_f64le),CE_IMPROVEMENT)
                decision=meter.call("shared_candidate_checks",candidate_report,current,candidate,
                    baseline,edited["owner_change"],labels,interval)
                meter.keep("shared_actual_hard_decision",decision)
                if not decision["invariants_passed"]:raise ValueError("Physical copy/owner invariant failed")
            else:
                decision={"accepted":False,"fallback_reason":branch,
                    "shared_label_infeasibility_proven":False,"old_owner_retained":True,
                    "second_static_batch_executed":False,"strict_interval_calls":0}
                meter.keep("shared_constructor_nonadoption",decision)
            selected=edited["candidate"] if decision["accepted"] else owner
            outcome={"schema":PROFILE,"accepted":decision["accepted"],"branch":branch,
                "original_owner":owner,"candidate_owner":None if edited is None else edited["candidate"],
                "selected_owner":selected,"current":current,"candidate":candidate,
                "current_check":current_check,"decision":decision,"labels":labels,
                "feature_binding":data,"construction":construction.prefix(),
                "owner_change":None if edited is None else edited["owner_change"],
                "rounded_called":rounded is not None,"interval":interval,"target_order":target_order,
                "historical_B_word":baseline.external_ce_f64le,
                "historical_C_net_rewards":restored_C["C_original_net_rewards"],
                "original_C_provenance":restored_C["original_C_provenance"],
                "selected_input_gate":selected_loader.gate}
        except BaseException as error:primary,tb=error,sys.exc_info()[2]
        finally:
            meter.target_read_enabled=False
            if bank is not None:
                try:post=bank.postcheck();meter.keep("shared_complete_bank_postcheck",post)
                except BaseException as error:
                    cleanup.append({"stage":"bank_postcheck","error":repr(error)})
                    if primary is None:primary,tb=error,sys.exc_info()[2]
            try:meter.keep("shared_complete_math_prefix",construction.prefix())
            except BaseException as error:
                cleanup.append({"stage":"math_prefix","error":repr(error)})
                if primary is None:primary,tb=error,sys.exc_info()[2]
            if primary is not None:
                try:meter.store.event("shared_failed_no_adoption",{"type":type(primary).__name__,
                    "message":str(primary),"cleanup":cleanup,"original_owner":owner.identity})
                except BaseException as error:cleanup.append({"stage":"failure_prefix","error":repr(error)})
        if primary is not None:
            for row in cleanup:
                try:print("shared-text cleanup: "+repr(row),file=sys.stderr,flush=True)
                except BaseException:pass
            raise primary.with_traceback(tb)
        counts=report(meter,before,post,rounded=outcome["rounded_called"],
            candidate=outcome["branch"]=="candidate",labels=outcome["labels"],
            interval=outcome["interval"],construction=construction)
        meter.keep("shared_actual_counts_before_assert",counts)
        if not counts["passed"]:raise ValueError("Actual paid call matrix differs")
        outcome["counts"]=counts;outcome["bank_postcheck"]=post
        meter.keep("shared_complete_outcome_before_finalization",outcome)
        return outcome
