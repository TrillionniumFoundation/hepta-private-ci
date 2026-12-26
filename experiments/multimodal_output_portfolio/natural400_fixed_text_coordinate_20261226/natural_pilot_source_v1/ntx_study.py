"""One input-only j and95-entry proposal; at most two paid static8 cohorts."""
import math
import sys
from fractions import Fraction as Q
import natural400_bank as original_bank
from nobj_support import Meter, Patch
from nhp_owner import preflight
from nhp_evaluate import generate, score, baseline_report
from nhp_contract import point, word, CE_IMPROVEMENT
from ntx_inputs import select_position, bind_rows
from ntx_owner import materialize
from ntx_evaluate import candidate_report
from ntx_counts import PHASE, report as count_report
from text_replace_proposal import propose
from text_capture import Retainer
from image_coordinate_exact_gate import certify_actual_net_rewards

PROFILE="natural400.static8.text-common-input-position.ascii94.v1"

def run_pilot(*,owner,kernel,baseline,historical_net,bank_root,adapter,meter):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh target-disabled original Meter")
    if any(key.startswith(PHASE+":") for key in meter.calls):
        raise ValueError("Single pilot attempt; no retry")
    if type(historical_net) is not tuple or len(historical_net)!=8 or any(type(x) is not Q for x in historical_net):
        raise TypeError("Eight exact original-C retained net rewards")
    meter.phase=PHASE;meter.case="preflight"
    measured_before=dict(meter.measured);bank_event_start=len(meter.bank_events)
    retainer=Retainer(meter.store);bank=None;post=None;outcome=None
    primary=tb=None;cleanup=[]
    with Patch(meter,adapter) as patch:
        try:
            admitted=meter.call("text_preflight",preflight,owner,kernel,baseline)
            meter.keep("original_C_owner_admission",admitted)
            holder={}
            def construct():
                bank=original_bank.Bank(bank_root,retain=meter.bank_retainer())
                holder["bank"]=bank
                return {"manifest":bank.manifest,"root":str(bank.root),"target_reads":bank.target_reads}
            meter.call("bank_construct",construct)
            bank=holder["bank"];patch.bind_bank(bank)
            batch=bank.observations("train")
            geometry=meter.call("text_input_geometry",select_position,batch,baseline)
            meter.keep("position_frozen_before_any_generation_or_targets",geometry)
            meter.case="complete_initial_static8_before_targets"
            initial=generate(meter,"initial",owner,batch,kernel)
            early=tuple(v for v in meter.bank_events[bank_event_start:] if v.get("kind")=="reward-target")
            meter.keep("before_first_training_target",{"target_reads":bank.target_reads,"target_events":early,
              "geometry":geometry,"tree_capture":initial["tree_capture"],
              "emission_capture":initial["emission_capture"],"actual_tree_identity":initial["tree"].identity})
            if bank.target_reads or early:raise AssertionError("Targets preceded complete actual8")
            meter.target_read_enabled=True
            try:targets=bank.reward_targets(batch,generation_tree=initial["tree"],emissions=initial["emissions"])
            finally:meter.target_read_enabled=False
            meter.keep("complete_training_targets_after_generation",targets)
            initial=score(meter,"initial",initial,targets,adapter)
            initial_binding=meter.call("text_baseline_check",baseline_report,initial,baseline)
            if not initial_binding["passed"]:raise ValueError("Actual original C8 baseline differs")
            data=meter.call("text_input_binding",bind_rows,owner,initial,batch,targets,geometry)
            def actual_propose(rows,position):
                return propose(rows,position,exp=math.exp,fsum=math.fsum,
                               retain=lambda tag,value:retainer("nested."+tag,value))
            meter.case="complete95_fixed_position_candidates"
            proposal=meter.call("text_exact_and_f64_proposal",actual_propose,data["rows"],geometry["position"])
            meter.keep("complete95_proposal_before_edit",proposal)
            ordinal=proposal["selected_ordinal"];code=proposal["selected_code"]
            selected=proposal["exact_cohort"]["scores"][ordinal]
            if (selected["code"]!=code or proposal["position"]!=geometry["position"]
                    or proposal["status"]!="unadopted_proposal"):
                raise ValueError("Actual selected original cohort binding")
            if code is None:
                candidate_owner=candidate=owner_change=interval=None
                decision={"kind":"incumbent","accepted":False,"unchanged":True,
                  "reason":"Complete95 fixed F64 menu selected incumbent; no duplicate generation",
                  "initial_ce_word":word(initial["objective"].external_ce),
                  "fixed_baseline_ce_word":baseline.external_ce_f64le,
                  "initial_actual_ce":initial["objective"].external_ce,
                  "second_static_batch_executed":False,"strict_interval_calls":0}
                meter.keep("incumbent_selection_no_new_owner",decision)
            else:
                edited=meter.call("text_materialize",materialize,owner,geometry["position"],code)
                meter.case="complete_candidate_static8"
                candidate=generate(meter,"candidate",edited["candidate"],batch,kernel)
                candidate=score(meter,"candidate",candidate,targets,adapter)
                oldnet=tuple(r["external_net_reward"] for r in initial["scores"]["exact_hard_scores"][()])
                newnet=tuple(r["external_net_reward"] for r in candidate["scores"]["exact_hard_scores"][()])
                def actual_interval(old,new,historical,B,delta):
                    return certify_actual_net_rewards(old,new,historical,B,delta,
                        check=meter.store.gate,retain=lambda row:meter.snapshot("strict_interval_prefix",row))
                interval=meter.call("text_strict_interval_gate",actual_interval,oldnet,newnet,historical_net,
                                    point(baseline.external_ce_f64le),CE_IMPROVEMENT)
                meter.keep("complete_strict_interval_return",interval)
                decision=meter.call("text_candidate_checks",candidate_report,initial,candidate,baseline,
                                     geometry,edited["owner_change"],selected,interval)
                meter.keep("complete_actual8_decision",decision)
                if not decision["invariants_passed"]:raise AssertionError("Actual head/owner/copy invariants failed")
                candidate_owner=edited["candidate"];owner_change=edited["owner_change"]
            outcome={"schema":PROFILE,"accepted":decision["accepted"],
              "status":"accepted" if decision["accepted"] else "unchanged" if code is None else "rejected",
              "branch":"incumbent" if code is None else "candidate",
              "selected_owner":candidate_owner if decision["accepted"] else owner,
              "original_owner":owner,"candidate_owner":candidate_owner,
              "geometry":geometry,"proposal":proposal,"source_binding":data,
              "owner_change":owner_change,"initial":initial,"candidate":candidate,
              "decision":decision,"interval":interval,"historical_net_rewards":historical_net,
              "initial_baseline_comparison":initial_binding,
              "baseline_binding_identity":baseline.identity(),
              "fixed_historical_baseline_f64le":baseline.external_ce_f64le,
              "new_dynamic_or_generalization_claim":False}
        except BaseException as error:primary,tb=error,sys.exc_info()[2]
        finally:
            meter.target_read_enabled=False
            if bank is not None:
                try:
                    post=bank.postcheck();meter.keep("complete_train_bank_postcheck",post)
                except BaseException as error:
                    cleanup.append({"stage":"bank_postcheck","type":type(error).__name__,"message":str(error)})
                    if primary is None:primary,tb=error,sys.exc_info()[2]
            try:meter.keep("actual_text_callback_prefix",retainer.snapshot())
            except BaseException as error:
                cleanup.append({"stage":"callback_prefix","type":type(error).__name__,"message":str(error)})
                if primary is None:primary,tb=error,sys.exc_info()[2]
            if primary is not None:
                try:meter.store.event("pilot_failed_no_adoption",{"error":{"type":type(primary).__name__,
                    "message":str(primary)},"cleanup":cleanup,"original_owner":owner.identity,
                    "retainer":retainer.snapshot(),"only_original_fallback_permitted":True})
                except BaseException as error:
                    cleanup.append({"stage":"failed_prefix","type":type(error).__name__,"message":str(error)})
        if primary is not None:
            for row in cleanup:
                try:print("text pilot cleanup: "+repr(row),file=sys.stderr,flush=True)
                except BaseException:pass
            raise primary.with_traceback(tb)
        counts=count_report(meter,measured_before,post,proposal,retainer,interval)
        meter.keep("complete_actual_pilot_counts",counts)
        if not counts["passed"]:raise AssertionError("Actual paid calls or full proposal counts differ")
        outcome["counts"]=counts;outcome["complete_bank_postcheck"]=post
        outcome["text_callback_names"]=tuple(retainer.names)
        meter.keep("complete_text_pilot_before_adoption",outcome)
        return outcome
