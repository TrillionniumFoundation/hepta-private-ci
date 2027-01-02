"""Source-only three fixed TRAIN guard-ablation arms. No CLI/owner is supplied."""
import hashlib
import time
from .rational import Arithmetic, Q, LimitStop, need, digest
from . import shared_problem as P, selection as L, dense_qp as S
from . import independent_kkt as K, fixed_realization as F, evaluate as V

_STARTED=False

class BudgetArithmetic(Arithmetic):
    def __init__(self, deadline, counts):
        super().__init__(deadline,counts)
        self.phase_cpu_deadline=None
        self.phase_op_base=0; self.phase_op_limit=None
    def phase(self, wall_seconds=None, cpu_seconds=None, op_limit=None):
        self.arm_deadline=None if wall_seconds is None else min(self.deadline,time.monotonic()+wall_seconds)
        self.phase_cpu_deadline=None if cpu_seconds is None else time.process_time()+cpu_seconds
        self.phase_op_base=self.counts.get("rational_binary_operations_attempted",0)
        self.phase_op_limit=op_limit
    def due(self):
        super().due()
        if self.phase_cpu_deadline is not None and time.process_time()>=self.phase_cpu_deadline:
            raise LimitStop("FIXED_PHASE_CPU_LIMIT")
    def mark(self,key,amount=1,cap=None):
        if key=="rational_binary_operations_attempted" and self.phase_op_limit is not None:
            if self.counts.get(key,0)+amount-self.phase_op_base>self.phase_op_limit:
                raise LimitStop("FIXED_PHASE_RATIONAL_OPERATION_LIMIT")
        frozen={"qp_calls_attempted":3,"qp_iterations_attempted":192,"linear_system_calls_attempted":192,
                "independent_KKT_attempted":3,"dense_LDL_attempted":3,
                "exact_objective_calls_attempted":7}
        if key in frozen:
            cap=min(cap,frozen[key]) if cap is not None else frozen[key]
        super().mark(key,amount,cap)

def delta(after,before):
    return {k:v-before.get(k,0) for k,v in after.items() if v!=before.get(k,0)}

def run(archive_raw,deadline,evidence,counts):
    """Requires a separately reviewed fresh owner; declaration is not admission.
    Evidence.emit/save/save_bytes must be create-only and fsync before returning.
    """
    global _STARTED
    need(not _STARTED and not counts,"FRESH_ONCE_SCOPE")
    _STARTED=True
    begin=time.monotonic()
    need(begin<deadline<=begin+515,"NO_EXPANDED_WORK_DEADLINE")
    a=BudgetArithmetic(deadline,counts)
    a.phase(30,30,20000000)
    problem=P.construct(archive_raw,a,evidence.emit,evidence.save)
    anchor=P.objective_value(problem,problem["a0"],a,evidence.emit,"SHARED_ANCHOR")
    evidence.save("ANCHOR_OBJECTIVE.private.json",anchor)
    arms,seal=L.build(problem,a,evidence.save,evidence.emit)
    evidence.save_bytes("ORIGINAL_CURRENT.f32le",problem["data"]["current_raw"])
    evidence.save_bytes("ORIGINAL_PARENT.f32le",problem["data"]["parent_raw"])
    shared_counts=dict(counts)
    selected={}; summaries={}; certificates={}
    for arm in arms:
        label=arm["label"]
        start,cpu=time.monotonic(),time.process_time()
        before=dict(counts); a.phase(150,140,90000000)
        complete=False; reason=None; endpoint=None; endpoint_value=None; checked=None
        raw=problem["data"]["current_raw"]; point=problem["a0"]
        final_value=anchor
        evidence.emit("ARM_INTENT",{"label":label,"rows":len(arm["rows"]),
            "same_original_a0":True,"wall_acceptance_seconds":150,
            "CPU_acceptance_seconds":140,"max_QP_iterations":64})
        try:
            a.due()
            need(digest(problem["rows"])==seal["original_rows_sha256"],"ORIGINAL_DOMAIN_IMMUTABLE")
            need(digest(arm["rows"])==arm["retained_rows_sha256"],"FROZEN_RETAINED_ROWS")
            result=S.solve(problem["Q"],problem["f"],arm["rows"],problem["a0"],
                           a,evidence.emit,label)
            checked=K.verify(problem["Q"],problem["f"],arm["rows"],result["point"],
                             result["dual"],a,evidence.emit,label,full_slacks=True)
            evidence.save(label+"_KKT.private.json",checked)
            certificates[label]=checked
            endpoint=result["point"]
            endpoint_value=P.objective_value(problem,endpoint,a,evidence.emit,label+"_ENDPOINT")
            evidence.save(label+"_ENDPOINT_OBJECTIVE.private.json",endpoint_value)
            evidence.save(label+"_ENDPOINT_ORIGINAL379.private.json",
                          V.full_original_slacks(problem,endpoint,a))
            need(endpoint_value["objective_value"]<=anchor["objective_value"],"QP_OPTIMUM_NOT_WORSE_THAN_FEASIBLE_ANCHOR")
            arm_problem=dict(problem); arm_problem["rows"]=arm["rows"]
            context=F.prepare(arm_problem,a)
            realized=F.realize(context,endpoint,a,evidence.emit,label)
            raw,point=realized["raw"],realized["point"]
            evidence.save(label+"_PHYSICAL.private.json",realized["physical"])
            evidence.save(label+"_REALIZATION.private.json",
                {k:v for k,v in realized.items() if k not in ("raw","physical")})
            final_value=anchor if realized["identity_bytes"] else P.objective_value(
                problem,point,a,evidence.emit,label+"_F32")
            evidence.save(label+"_F32_OBJECTIVE.private.json",final_value)
            need(final_value["objective_value"]>=endpoint_value["objective_value"],
                 "F32_FEASIBLE_VALUE_CANNOT_BEAT_CONTINUOUS_OPTIMUM")
            evidence.save(label+"_F32_ORIGINAL379.private.json",V.full_original_slacks(problem,point,a))
            a.due(); complete=True
        except LimitStop as error:
            reason=str(error); raw=problem["data"]["current_raw"];point=problem["a0"]
            final_value=anchor
            evidence.emit("ARM_INCOMPLETE_IDENTITY",{"label":label,"reason":reason,
                "not_an_infeasibility_proof":True,"no_intermediate_winner":True})
        finally:
            a.phase()
        evidence.save_bytes(label+"_FINAL.f32le",raw)
        record={"label":label,"status":"COMPLETED" if complete else "INCOMPLETE_IDENTITY",
            "incomplete_reason":reason,"point":point,"payload_sha256":hashlib.sha256(raw).hexdigest(),
            "payload_bytes":len(raw),"identity_bytes":raw==problem["data"]["current_raw"],
            "selected_objective_value":final_value["objective_value"],
            "removed_row_ids":arm["removed_row_ids"],
            "retained_count":len(arm["rows"]),"original379_contract_preserved":not arm["removed_row_ids"],
            "continuous_supplied_QP_unique_minimum_proved":checked is not None,
            "continuous_endpoint":endpoint,
            "continuous_objective_value":None if endpoint_value is None else endpoint_value["objective_value"],
            "continuous_certificate_retained_on_later_failure":checked is not None and not complete,
            "F32_global_optimum_proved":False,"actual_consumer_called":False,
            "counts":delta(counts,before),"wall_prefix_seconds":time.monotonic()-start,
            "CPU_prefix_seconds":time.process_time()-cpu,
            "identity_on_limit_is_not_a_quality_comparison":not complete}
        evidence.save(label+"_ARM_RESULT.private.json",record)
        evidence.emit("ARM_RESOLVED",record)
        selected[label]={"point":point,"raw":raw}
        summaries[label]=record
    a.phase(30,20,10000000)
    if all(r["continuous_objective_value"] is not None for r in summaries.values()):
        original_value=summaries["ORIGINAL379"]["continuous_objective_value"]
        need(all(summaries[k]["continuous_objective_value"]<=original_value for k in L.ARM_ORDER[1:]),
             "EXACT_OPTIMA_RESPECT_DOMAIN_INCLUSION")
    if "ORIGINAL379" in certificates:
        full_dual=dict(certificates["ORIGINAL379"]["sparse_dual"])
        deletion=[]
        for arm in arms[1:]:
            multipliers=tuple(full_dual.get(i,Q()) for i in arm["removed_original_indices"])
            zero=all(v==0 for v in multipliers)
            deletion.append({"label":arm["label"],"removed_original_indices":arm["removed_original_indices"],
                "original_certificate_multipliers":multipliers,"all_zero":zero,
                "zero_is_sufficient_for_same_unique_continuous_optimum":zero,
                "nonzero_is_not_sufficient_for_strict_improvement":True})
            if zero and arm["label"] in certificates:
                need(certificates[arm["label"]]["point"]==certificates["ORIGINAL379"]["point"],
                     "ZERO_REMOVED_DUALS_PRESERVE_UNIQUE_OPTIMUM")
        evidence.save("DELETION_KKT_DIAGNOSTIC.private.json",deletion)
    selected_seal={"schema":"hepta.guard-relax22.selected-field-seal.v1",
        "selection_seal_sha256":digest(seal),
        "fields":{k:{"sha256":hashlib.sha256(v["raw"]).hexdigest(),"bytes":len(v["raw"]),
                     "point_sha256":digest(v["point"])} for k,v in selected.items()},
        "fitting_and_mask_selection_used_TRAIN_labels":True,
        "no_quality_selection_or_heldout":True}
    evidence.save("SELECTED_FIELDS_SEAL.private.json",selected_seal)
    evidence.emit("FIELDS_FROZEN_BEFORE_READOUT",{"sha256":digest(selected_seal)})
    evaluation=V.fixed_fields(problem,arms,selected,a,evidence.save,evidence.emit)
    complete=all(r["status"]=="COMPLETED" for r in summaries.values())
    if complete:
        need(counts.get("qp_calls_returned")==counts.get("independent_KKT_completed")==3,
             "EXACTLY_THREE_QP_AND_KKT")
    need(counts.get("conditional_exact_TRAIN_readouts_completed")==1536,"ALL4_BY384")
    a.due()
    return {"schema":"hepta.guard-relax22.science-result.v1",
        "comparison_status":"COMPLETED_TRAIN_ONLY" if complete else "INCOMPLETE_NOT_COMPARABLE",
        "all_three_optimizer_paths_completed":complete,"arms":summaries,
        "shared_counts":shared_counts,"counts":dict(counts),"evaluation":evaluation,
        "same12_v5_source_and_task_identity_not_modified":True,
        "new_independent_original379_control_solve":True,"BP_calls":0,"C_score_calls":0,
        "heldout_or_exposed_semantic_rows":0,"new_samples":0,"RNG_calls":0,
        "NDU_or_financial_reward_claimed":False,"production_adoption":False,
        "can_deploy_under_original379":False,
        "actual_finite_float_consumer_verified":False,
        "new_research_contract_required_for_relaxed_fields":True}
