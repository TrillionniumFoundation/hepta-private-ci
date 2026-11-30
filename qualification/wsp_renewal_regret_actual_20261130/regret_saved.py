"""Quantify one original fit53 witness using the unchanged forbidden-decision DP."""
import numpy as np
import ray_saved as prior
import regret_bound


def audit_saved(fit,parent,worlds,members,names,old_parent,necessary_raw,
                necessary_result,expected,method_sha,weights,work,budget=lambda:None):
    if fit!=53 or work.get("quantitative_parent_attempts",0):
        raise ValueError("one frozen fit53 quantitative study")
    prior.count(work,budget,"quantitative_parent_attempts")
    if not 1<=len(worlds)<=32 or len(weights)!=len(worlds):
        raise ValueError("complete original world objective")
    hidden={w["world_index"]:np.asarray(w["hidden"],dtype="<f8") for w in worlds}
    if len(hidden)!=len(worlds):raise ValueError("unique original world identities")
    old=prior.audit_saved(fit,parent,hidden,members,names,old_parent,necessary_raw,
        necessary_result,expected,method_sha,work.setdefault("prior_exact_recheck",{}),budget)
    if old["status"]!="JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_FIXED_RAY":
        raise ValueError("original positive exclusion before constrained Bellman work")
    lam=prior.vectors(members[names["vectors"]],("point","multipliers"),work,budget)["multipliers"]
    quantified=regret_bound.certify(worlds,parent[:3].tolist(),lam,weights,
        expected["binding"],work.setdefault("quantitative",{}),budget)
    if prior.proof(quantified["original_dual"])!=expected["original"]:
        raise ValueError("unchanged full dual after independent complete reconstruction")
    if quantified["original_binding"]!=expected["binding"]:
        raise ValueError("original complete source binding")
    prior.count(work,budget,"quantitative_parent_completions")
    return dict(fit=fit,status=quantified["status"],original_fixed_ray=old,
        quantitative=quantified,original_full_fraction_verified_before_quantification=True,
        mathematical_objective="Exact weighted value on the stored finite DAG.",
        ordered_F64_evaluator_bound=False,rounding_error_enclosure_added=False,
        new_direction=False,multipliers_rescaled=False,numerical_solver_calls=0,
        model_forwards=0,neural_gradients=0,parameter_writes=0,new_worlds=0,
        global_value_bound_attained=False,production_promotions=0)
