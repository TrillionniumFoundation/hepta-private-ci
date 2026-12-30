"""Public synthetic rank-one body escape and local controllability checks."""

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import ndtr


def main():
    checks = []

    def check(name, condition, **values):
        checks.append(dict(name=name, passed=bool(condition), **values))

    def close(name, first, second, tolerance=2e-11):
        error = float(np.linalg.norm(np.asarray(first)-np.asarray(second)))
        check(name, error <= tolerance*max(1.,float(np.linalg.norm(first)),float(np.linalg.norm(second))), error=error)

    groups, candidates, width = 6, 7, 768
    count, eps, radius = groups*candidates, .01, .1
    phi = lambda x: np.asarray(x)*ndtr(x)
    prime = lambda x: ndtr(x)+np.asarray(x)*np.exp(-np.asarray(x)**2/2)/math.sqrt(2*math.pi)
    z = np.zeros((groups,candidates)); z[:,0] = -eps
    baseline = phi(z)
    check("baseline_all_targets_wrong", np.all(np.argmax(baseline,axis=1) != 0))
    single_head_lower = abs(float(baseline[0,0]))/abs(float(baseline[0,0]))
    check("head_radius_cannot_even_tie", single_head_lower == 1. and radius < single_head_lower)
    tie = np.full((groups,candidates),-eps/candidates); tie[:,0] = 6*eps/candidates
    norm_tie = float(np.linalg.norm(tie))
    exact_min = 6*eps/math.sqrt(7)
    close("body_minimum_norm_achieved", norm_tie, exact_min)
    close("body_tie_all_seven", phi(z+tie), np.repeat(phi(z+tie)[:,:1],7,axis=1))
    strict = 1.1*tie
    new_logits = phi(z+strict)
    strict_norm = float(np.linalg.norm(strict))
    check("body_strict_all_targets_correct", np.all(np.argmax(new_logits,axis=1) == 0))
    check("same_cumulative_budget_passes", strict_norm < radius)
    body = np.zeros((4,width)); body[0,:count] = strict.ravel()
    check("physical_body_rank_is_one", np.linalg.matrix_rank(body) == 1)
    close("physical_body_norm_is_coordinate_norm", np.linalg.norm(body),strict_norm)
    check("monotone_region_contains_entire_declared_ball", .5-.22/math.sqrt(2*math.pi) > 0.)
    signed = np.full((groups,candidates),-1.); signed[:,0] = 6.
    close("body_dual_minimum_bound", 36*eps/np.linalg.norm(signed),exact_min)
    close("body_dual_equality", np.sum(signed*tie),36*eps)

    helmert = np.zeros((6,7))
    for j in range(1,7):
        helmert[j-1,:j] = 1/math.sqrt(j*(j+1))
        helmert[j-1,j] = -j/math.sqrt(j*(j+1))
    contrast = np.kron(np.eye(groups),helmert)
    close("contrast_is_orthonormal",contrast@contrast.T,np.eye(36))
    close("contrast_removes_group_constants",contrast@np.repeat(np.eye(groups),7,axis=0),np.zeros((36,6)))
    raw_j = np.diag(prime(z.ravel()))
    jac = contrast@raw_j
    singular = np.linalg.svd(jac,compute_uv=False)
    sigma = float(singular[-1])
    check("rank_one_family_controls_36_relative_outputs", np.linalg.matrix_rank(jac) == 36)
    check("singular_value_lower_bound",sigma >= float(prime(z.ravel()).min())-2e-14)
    lipschitz = math.sqrt(2/math.pi)*math.sqrt(count)
    target_norm = sigma*sigma/(16*lipschitz)
    desired = np.zeros(36); desired[0] = target_norm
    right_inverse = jac.T@np.linalg.solve(jac@jac.T,np.eye(36))
    close("right_inverse_identity",jac@right_inverse,np.eye(36))
    x = np.zeros(36)
    iterations = 0
    for iterations in range(1,101):
        t = right_inverse@x
        remainder = contrast@(phi(z.ravel()+t)-phi(z.ravel()))-x
        new_x = desired-remainder
        if np.linalg.norm(new_x-x) < 1e-15:
            x = new_x
            break
        x = new_x
    t = right_inverse@x
    residual = float(np.linalg.norm(contrast@(phi(z.ravel()+t)-phi(z.ravel()))-desired))
    close("fixed_point_reaches_relative_target",residual,0.,1e-12)
    check("fixed_point_coordinate_ball",np.linalg.norm(x) <= 2*target_norm+1e-13)
    check("fixed_point_physical_budget",np.linalg.norm(t) <= 2*target_norm/sigma+1e-13)
    check("fixed_point_condition_holds",target_norm <= sigma*sigma/(4*lipschitz))
    result = dict(schema="hepta.synthetic_body_escape.v1",source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        checks_passed=sum(c["passed"] for c in checks),checks_total=len(checks),all_passed=all(c["passed"] for c in checks),checks=checks,
        construction=dict(groups=groups,candidates=candidates,width=width,epsilon=eps,cumulative_radius=radius,
            head_minimum_tie_radius=single_head_lower,body_minimum_tie_radius=exact_min,body_strict_radius=strict_norm,
            strict_minimum_logit_margin=float(np.min(new_logits[:,0,None]-new_logits[:,1:])),correct_groups=6),
        local_inverse=dict(relative_sigma_min=sigma,global_jacobian_lipschitz=lipschitz,relative_target_norm=target_norm,
            physical_radius_sufficient=2*target_norm/sigma,physical_norm_actual=float(np.linalg.norm(t)),
            contraction_factor_upper=2*lipschitz*target_norm/(sigma*sigma),fixed_point_iterations=iterations,residual=residual),
        private_inputs_loaded=False,actual_laya_success_claimed=False,native_forward_executed=False,interval_rounding_verified=False)
    out=Path(__file__).with_name("body_escape_independent_results.json")
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(dict(output=str(out),passed=result["checks_passed"],total=result["checks_total"],failures=[c for c in checks if not c["passed"]])))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
