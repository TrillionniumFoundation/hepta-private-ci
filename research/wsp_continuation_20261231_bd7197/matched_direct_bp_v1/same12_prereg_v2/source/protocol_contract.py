"""Source-only strict plan and physical-call ledger; not an optimizer/owner."""
from dataclasses import dataclass,field
KEY="wsp-bd719729-same12-matched-training-v2"
CAPS={
 "direct_qp_attempted":1,"direct_qp_returned":1,"direct_kkt_attempted":1,"direct_kkt_passed":1,
 "bp_forward_entered":128,"bp_forward_returned":128,"bp_backward_entered":128,"bp_backward_returned":128,
 "bp_gradient_f64_words_returned":1536,"bp_view_f64_coordinate_conversions":1536,
 "bp_constant_view_coordinate_conversions":5401,
 "bp_projection_attempted":128,"bp_projection_returned":128,
 "bp_projection_kkt_attempted":128,"bp_projection_kkt_passed":128,
 "solver_active_set_iterations":8256,"shared_anchor_row_checks":379,
 "final_path_trials_attempted":128,"final_path_trials_completed":128,"positive_tau_trials_attempted":126,
 "halfword_RNE_entered":1512,"halfword_RNE_returned":1512,
 "trial_row_checks":48512,"final_independent_row_checks":758,
 "exact_objective_readouts_attempted":8,"exact_objective_readouts_returned":8,
 "final_original_C_score_entered":1408,"final_original_C_score_returned":1408,
 "baseline_C_score_entered":0,"original_C_summarize_entered":0,
 "model_encoder_filter_entered":0,"new_samples_generated":0,"task_RNG_entered":0,
 "candidate_quality_selection_entered":0,
 "direct_final_target_returned":1,"bp_final_target_returned":1,
}
RETURN_TO_ATTEMPT={
 "direct_qp_returned":"direct_qp_attempted","direct_kkt_passed":"direct_kkt_attempted",
 "bp_forward_returned":"bp_forward_entered","bp_backward_returned":"bp_backward_entered",
 "bp_projection_returned":"bp_projection_attempted","bp_projection_kkt_passed":"bp_projection_kkt_attempted",
 "final_path_trials_completed":"final_path_trials_attempted","halfword_RNE_returned":"halfword_RNE_entered",
 "exact_objective_readouts_returned":"exact_objective_readouts_attempted",
 "final_original_C_score_returned":"final_original_C_score_entered",
}
class ContractFailure(ValueError):pass
def need(ok,label):
    if not ok:raise ContractFailure(label)

def validate_plan(plan):
    need(type(plan) is dict and plan.get("execution_id")==KEY,"typed exact task identity")
    exact={"schema":"hepta.same12-matched-prereg.v2",
        "status":"SOURCE_PROTOCOL_ONLY_DENSE_SOLVER_AND_OWNER_PENDING",
        "representation":"hcsn","domain":"ORIGINAL_PAIRED12_379",
        "training_rows":384,"protected_rows":354,"loss":"RAW_SCORE_SQUARED_CURRENT_CENTERED",
        "lambda_numerator":1,"lambda_denominator":256,"bp_steps":128,
        "direct_proposals":1,"max_solver_iterations_per_call":64,"path_total_trials_per_arm":64,
        "path_positive_trials_per_arm":63,"new_holdout_rows":0,
        "same_start":"original current","budget_anchor":"original zero-q parent"}
    for k,v in exact.items():
        need(type(plan.get(k)) is type(v) and plan[k]==v,"fixed policy: "+k)
    need(plan.get("symmetry_is_required_for_primary12") is False,"symmetry does not block same12")
    need(plan.get("scientific_execution_admitted") is False,"this draft issues no execution permission")
    return {"plan_validated":True,"optimizer_or_owner_implemented":False,"scientific_execution_admitted":False}

@dataclass
class Ledger:
    counts:dict=field(default_factory=dict)
    unknown_internal_completions:list=field(default_factory=list)
    def mark(self,name,n=1):
        need(name in CAPS and type(n) is int and n>=0,"typed known counter")
        value=self.counts.get(name,0)+n
        need(value<=CAPS[name],"predeclared work limit")
        if name in RETURN_TO_ATTEMPT:need(value<=self.counts.get(RETURN_TO_ATTEMPT[name],0),"return before entry")
        self.counts[name]=value
        return value
    def unknown(self,label):
        need(type(label) is str and 0<len(label)<=256,"bounded unknown label")
        need(len(self.unknown_internal_completions)<64,"unknown-label record limit")
        self.unknown_internal_completions.append(label)
    def snapshot(self):
        return {"completed_or_entered_counts":dict(self.counts),
                "unknown_internal_completions":list(self.unknown_internal_completions),
                "cap_not_actual_count":dict(CAPS),"exhaustive_machine_FLOPs_claimed":False,
                "projection_is_not_free":True}
