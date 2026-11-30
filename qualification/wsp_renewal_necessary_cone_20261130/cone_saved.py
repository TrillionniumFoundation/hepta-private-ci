"""New necessary-cone directions; original fixed-ray result remains unchanged."""
import json
import numpy as np
import cone_direction
import ray_saved as prior


def count(work,budget,key,n=1):
    prior.count(work,budget,key,n)


def audit_saved(fit,parent,hidden,members,names,old_parent,necessary_raw,
                necessary_receipt_result,expected,method_sha,work,budget=lambda:None,seal=None):
    old=prior.audit_saved(fit,parent,hidden,members,names,old_parent,necessary_raw,
        necessary_receipt_result,expected,method_sha,work.setdefault("unchanged_prior_recheck",{}),budget)
    if fit==53:
        if old["status"]!="JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_FIXED_RAY":
            raise ValueError("original no-solve positive control")
        return dict(fit=fit,status=old["status"],positive_control_passed=True,
            original_fixed_ray=old,numerical_solver_calls=0,new_multiplier_direction=False,
            new_Bellman_DPs=0,new_minimum_hit_DPs=0,new_model_forwards=0,
            new_candidates=0,production_promotions=0)
    if fit not in (37,71):
        raise ValueError("only the two unresolved necessary directions")
    system=json.loads(members[names["system"]])
    matrix=prior.rebuild(system["identities"],hidden,work,budget)
    rhs=prior.vectors(members[names["rhs"]],("inner","outer"),work,budget)["outer"]
    if (prior.array_hash(matrix)!=expected["binding"]["matrix_sha256"]
            or prior.array_hash(rhs)!=expected["binding"]["outer_rhs_sha256"]):
        raise ValueError("same original necessary-row words before optimization")
    kept=old["retained_rows"]
    if len(kept)!={37:55,71:49}[fit]:
        raise ValueError("fixed previously certified necessary support extent")
    a=np.ascontiguousarray(matrix[kept],dtype="<f8")
    b=np.ascontiguousarray(rhs[kept],dtype="<f8")
    captured=[]
    def retain(point,lam):
        captured.append(lam.copy())
        return seal(point,lam) if seal is not None else None
    result=cone_direction.optimize(a,b,parent[:3].reshape(-1),work.setdefault("new_direction",{}),budget,retain)
    relation=None
    if captured:
        from fractions import Fraction
        original=prior.vectors(members[names["vectors"]],("point","multipliers"),work,budget)["multipliers"][kept]
        proposed=captured[0]
        if not np.any(proposed):
            relation="ZERO"
        else:
            ratio=Fraction(float(proposed[0]))/Fraction(float(original[0]))
            same=all(Fraction(float(v))==ratio*Fraction(float(o)) for v,o in zip(proposed,original))
            relation="EXACTLY_COLLINEAR" if same else "DISTINCT"
        count(work,budget,"exact_direction_collinearity_pairs",len(kept))
    exact=result.get("exact_best_scale_on_new_direction")
    old_max=old["ray"]["maximum_ray_dual"]
    def rational(row):
        from fractions import Fraction
        return Fraction(int(row["numerator"]),int(row["denominator"]))
    improved=None
    if exact is not None:
        new_max=exact["maximum_ray_dual"]
        improved=(exact["alpha_strictly_positive"] and exact["image_is_zero"]) or (
            new_max is not None and rational(new_max)>rational(old_max))
    excluded=result["exclusion_proved"]
    return dict(fit=fit,status="JOINT_ALL_GRAPH_UPPER_EXCLUDED_BY_NEW_DIRECTION" if excluded
        else result["status"],original_fixed_ray=old,new_direction=result,
        retained_rows=kept,new_best_ray_strictly_exceeds_old_best_ray=improved,
        retained_rows_already_necessary_under_all_optimal_policies=True,
        original_row_identity_sha256=expected["binding"]["row_identity_sha256"],
        source_authenticated=False,necessity_certificate_owner_authenticated=False,
        numerical_premises_authenticated=False,new_Bellman_DPs=0,new_minimum_hit_DPs=0,
        new_model_forwards=0,numerical_solver_calls=1,returned_direction_relative_to_saved_ray=relation,
        original_radius_only=True,new_candidates=0,production_promotions=0,
        no_exclusion_does_not_prove_policy_feasibility=True)
