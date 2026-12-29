"""One new robustness proposal; all old successes and failures stay immutable."""
import sys
import natural400_bank as bank_module
from nobj_support import Meter,Patch
from npe_evaluate import preflight,observations,generate,score
from nst_owner import materialize
from nlm_evaluate import geometry,features,current_report,actual_certificate_report,candidate_report
from nlm_problem import build,LABELS
from nlm_exact import certificate,owner_words,dual_upper
from nlm_solver import OneSolver
from nlm_counts import PHASE,report

PROFILE="natural400.shared-text.real8.margin-robustness.v1"

def run(*,owner,restored_C,selected_loader,bank_root,adapter,meter,linprog):
    if type(meter) is not Meter or meter.target_read_enabled:
        raise TypeError("Fresh original target-disabled Meter")
    if any(k.startswith(PHASE+":") for k in meter.calls):
        raise ValueError("Exactly one robustness attempt")
    baseline=restored_C["baseline"];kernel=restored_C["kernel"];binding=selected_loader.binding
    before=dict(meter.measured);event_start=len(meter.bank_events)
    solver=OneSolver(linprog,meter);bank=post=outcome=None;primary=tb=None;cleanup=[]
    certificates=[];dual_called=False
    def keep_math(row):meter.keep("margin_exact_completed_prefix",row)
    meter.phase=PHASE;meter.case="current_shared_owner_and_fixed_geometry"
    with Patch(meter,adapter) as patch:
        try:
            admitted=meter.call("margin_preflight",preflight,owner,kernel,baseline,binding)
            meter.keep("margin_complete_preflight",admitted)
            if not admitted["passed"]:raise ValueError("Current owner/independent C binding")
            holder={}
            def make_bank():
                value=bank_module.Bank(bank_root,retain=meter.bank_retainer())
                holder["bank"]=value
                return {"manifest":value.manifest,"root":str(value.root),"target_reads":value.target_reads}
            meter.call("bank_construct",make_bank);bank=holder["bank"];patch.bind_bank(bank)
            batch=bank.observations("train")
            obs=meter.call("margin_observations",observations,batch,restored_C["restored_observations"],baseline)
            if not obs["passed"]:raise ValueError("Exact original observations differ")
            fixed=meter.call("margin_geometry",geometry,batch,baseline)
            if not fixed["passed"]:raise ValueError("Fixed original missing j1")
            meter.keep("margin_fixed_geometry_before_targets",fixed)
            current=generate(meter,"margin_current",owner,batch,kernel,static=True)
            early=tuple(e for e in meter.bank_events[event_start:] if e.get("kind")=="reward-target")
            target_order={"target_reads":bank.target_reads,"early_target_events":early,
                "tree_capture":current["tree_capture"],"emission_capture":current["emission_capture"],
                "generated_before_new_targets":bank.target_reads==0 and not early}
            meter.keep("margin_current_generation_before_targets",target_order)
            if not target_order["generated_before_new_targets"]:raise ValueError("Early new target read")
            def reference_call(stage,observed,request):
                if request!=binding:raise ValueError("Complete fixed current-source request")
                return selected_loader.after_current_generated(stage,observed)
            reference=meter.call("margin_current_reference",reference_call,current,batch,binding)
            meter.target_read_enabled=True
            try:targets=bank.reward_targets(batch,generation_tree=current["tree"],emissions=current["emissions"])
            finally:meter.target_read_enabled=False
            meter.keep("margin_complete_train_targets_after_generation",targets)
            current=score(meter,"margin_current",current,targets,adapter)
            replay=meter.call("margin_current_check",current_report,current,reference,baseline,binding)
            if not replay["passed"]:raise ValueError("Original current static8 replay differs")
            data=meter.call("margin_features",features,owner,current,baseline,binding,restored_C["owner"])
            meter.keep("margin_bound_feature_words",data)
            oldwords=meter.call("margin_current_words",owner_words,owner)
            def exact_call(x,w,labels,role):
                return certificate(x,w,labels,check=meter.store.gate,retain=keep_math,role=role)
            oldcert=meter.call("margin_current_certificate",exact_call,data["feature_words"],oldwords,LABELS,"current")
            certificates.append(oldcert);meter.keep("margin_current_exact_certificate",oldcert)
            actual_old=meter.call("margin_current_certificate_actual",actual_certificate_report,current,oldcert)
            if not oldcert["all_pairs_positive"] or not actual_old["passed"]:
                raise ValueError("Original current certificate/actual RN point check differs")
            problem=meter.call("margin_LP_problem",build,data["feature_words"],LABELS)
            meter.keep("margin_complete_original_coordinate_LP",problem)
            returned=meter.call("margin_LP_once",solver.run,problem)
            inspected=meter.call("margin_LP_inspection",solver.inspect,data["feature_words"],LABELS)
            meter.keep("margin_LP_retained_inspection",inspected)
            dual={"available":False,"reason":"no_finite_complete_dual_suggestion"}
            if inspected["dual_suggestion_available"]:
                def dual_call(x,labels,words):
                    return dual_upper(x,labels,words,check=meter.store.gate,retain=keep_math)
                dual=meter.call("margin_dual_upper",dual_call,data["feature_words"],LABELS,inspected["marginal_words"])
                dual_called=True;meter.keep("margin_complete_dual_upper",dual)
            candidate=edited=None;newcert=None
            if inspected["usable"]:
                edited=meter.call("margin_materialize",materialize,owner,inspected["proposal"],
                                  data["feature_words"],LABELS)
                newwords=meter.call("margin_candidate_words",owner_words,edited["candidate"])
                newcert=meter.call("margin_candidate_certificate",exact_call,
                                  data["feature_words"],newwords,LABELS,"candidate")
                certificates.append(newcert);meter.keep("margin_candidate_exact_certificate",newcert)
                candidate=generate(meter,"margin_candidate",edited["candidate"],batch,kernel,static=True)
                candidate=score(meter,"margin_candidate",candidate,targets,adapter)
                decision=meter.call("margin_candidate_checks",candidate_report,current,candidate,baseline,
                                   edited["owner_change"],oldcert,newcert,dual)
                meter.keep("margin_complete_hard_robustness_decision",decision)
                if not decision["invariants_passed"]:raise ValueError("Physical/owner invariant failed")
                branch="candidate"
            else:
                branch="solver_no_usable_word_proposal"
                decision={"accepted":False,"fallback_reason":inspected["reason"],
                    "original_owner_retained":True,"second_static_batch_executed":False,
                    "real_LP_infeasibility_or_optimality_proven":False,
                    "quality_gain_claim":False}
                meter.keep("margin_single_solver_nonadoption",decision)
            selected=edited["candidate"] if decision["accepted"] else owner
            outcome={"schema":PROFILE,"branch":branch,"accepted":decision["accepted"],
                "original_owner":owner,"selected_owner":selected,
                "candidate_owner":None if edited is None else edited["candidate"],
                "current":current,"candidate":candidate,"current_check":replay,
                "original_actual_certificate_check":actual_old,
                "feature_binding":data,"current_certificate":oldcert,"candidate_certificate":newcert,
                "dual_upper":dual,"decision":decision,"solver_return":returned,
                "solver_inspection":inspected,"solver_counts":solver.counts(),
                "owner_change":None if edited is None else edited["owner_change"],
                "target_order":target_order,"historical_B_word":baseline.external_ce_f64le,
                "historical_C_net_rewards":restored_C["C_original_net_rewards"],
                "original_C_provenance":restored_C["original_C_provenance"],
                "current_input_gate":selected_loader.gate,
                "prior_exact_real_CE_gate":reference["prior_exact_real_CE_gate"]}
        except BaseException as error:primary,tb=error,sys.exc_info()[2]
        finally:
            meter.target_read_enabled=False
            if bank is not None:
                try:post=bank.postcheck();meter.keep("margin_complete_bank_postcheck",post)
                except BaseException as error:
                    cleanup.append({"stage":"bank_postcheck","error":repr(error)})
                    if primary is None:primary,tb=error,sys.exc_info()[2]
            try:meter.keep("margin_solver_and_certificate_prefix",{
                "solver_counts":solver.counts(),"solver_failure":solver.failure,
                "complete_solver_capture":solver.capture,"complete_certificates":tuple(certificates),
                "dual_consumer_called":dual_called})
            except BaseException as error:
                cleanup.append({"stage":"math_prefix","error":repr(error)})
                if primary is None:primary,tb=error,sys.exc_info()[2]
            if primary is not None:
                try:meter.store.event("margin_failed_no_adoption",{"type":type(primary).__name__,
                    "message":str(primary),"cleanup":cleanup,"original_owner":owner.identity,
                    "solver_counts":solver.counts()})
                except BaseException as error:cleanup.append({"stage":"failure_prefix","error":repr(error)})
        if primary is not None:
            for row in cleanup:
                try:print("margin cleanup: "+repr(row),file=sys.stderr,flush=True)
                except BaseException:pass
            raise primary.with_traceback(tb)
        counts=report(meter,before,post,candidate=candidate is not None,
                      dual=dual_called,solver=solver,certificates=certificates)
        meter.keep("margin_actual_counts_before_assert",counts)
        if not counts["passed"]:raise ValueError("Actual paid call matrix differs")
        outcome["counts"]=counts;outcome["bank_postcheck"]=post
        meter.keep("margin_complete_outcome_before_finalization",outcome)
        return outcome
