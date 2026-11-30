"""Optimize only certificate multipliers on already authenticated necessary rows.

The neural parameters, original radius, row enclosures and classifications do
not change. A numerical optimizer return is never itself an exclusion proof.
"""
from fractions import Fraction
import hashlib
import numpy as np
import active_projection
import dual_ray
import safe_q


def digest(array):
    return hashlib.sha256(np.asarray(array,dtype="<f8").tobytes(order="C")).hexdigest()


def pair(value):
    return dict(numerator=str(value.numerator),denominator=str(value.denominator))


def optimize(matrix,rhs,parent_q,work,budget=lambda:None,seal=None):
    """One cold solve, one exact original-ball check, then exact ray scaling."""
    a,b,q=np.asarray(matrix),np.asarray(rhs),np.asarray(parent_q)
    if (a.dtype!=np.dtype("<f8") or a.ndim!=2 or not 1<=len(a)<=64 or a.shape[1]!=147
            or b.dtype!=np.dtype("<f8") or b.shape!=(len(a),)
            or q.dtype!=np.dtype("<f8") or q.shape!=(147,)
            or not all(np.isfinite(v).all() for v in (a,b,q))):
        raise ValueError("bounded original necessary-row Q147 problem")
    if work.get("numerical_solve_attempts",0):
        raise ValueError("one frozen cold solve only")
    inputs=dict(matrix_sha256=digest(a),rhs_sha256=digest(b),parent_q_sha256=digest(q))
    budget();work["numerical_solve_attempts"]=1
    try:
        point,lam,report=active_projection.solve_dual(a,b,work.setdefault("solver",{}),budget)
    except active_projection.SolverAbstained as error:
        return dict(status="ABSTAINED_NO_NEW_CERTIFICATE",reason=str(error),inputs=inputs,
            numerical_solver_calls=1,partial_vectors_available=False,exclusion_proved=False,
            actual_neural_candidate=False,neural_gradients=0,new_model_calls=0)
    if (point.shape!=(147,) or lam.shape!=(len(a),) or np.any(lam<0)
            or not np.isfinite(point).all() or not np.isfinite(lam).all()):
        raise ValueError("complete finite nonnegative returned dual vector")
    work["numerical_solve_returns"]=1
    returned=seal(point,lam) if seal is not None else None
    budget()
    fixed=safe_q.exact_dual(a,b,lam,q,work.setdefault("fixed_exact_dual",{}),budget)
    expected=dict(inputs,multiplier_sha256=digest(lam),
        fixed_lower_bound=pair(fixed["lower_bound"]),
        ball_objective_bound=pair(fixed["original_ball_objective_bound"]))
    ray=dual_ray.audit_direction(a.tolist(),b.tolist(),lam.tolist(),q.tolist(),expected,
        work.setdefault("new_direction_exact_ray",{}),budget)
    if any(digest(v)!=inputs[k] for v,k in ((a,"matrix_sha256"),(b,"rhs_sha256"),(q,"parent_q_sha256"))):
        raise ValueError("original matrix/RHS/radius words changed")
    excluded=ray["recorded_constraint_ball_excluded"]
    return dict(schema="hepta-necessary-cone-new-direction-v1",
        status="RECORDED_NECESSARY_ROWS_BALL_EXCLUDED" if excluded else "NO_NEW_EXCLUSION",
        inputs=inputs,rows=len(a),nonzero_multipliers=int(np.count_nonzero(lam)),numerical_report=report,returned_vectors=returned,
        multiplier_sha256=digest(lam),exact_fixed_scale={k:pair(v) if isinstance(v,Fraction) else v
            for k,v in fixed.items()},exact_best_scale_on_new_direction=ray,
        exclusion_proved=excluded,actual_neural_candidate=False,neural_gradients=0,
        neural_parameter_writes=0,new_model_calls=0,new_Bellman_DPs=0,
        original_radius_unchanged=True,necessary_row_authentication_required=True,
        global_optimum_of_all_necessary_directions_proven=False,
        untested_rows_or_policy_cells_eliminated=False,numerical_solver_calls=1)
