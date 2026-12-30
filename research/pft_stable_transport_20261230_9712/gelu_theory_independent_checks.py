"""Synthetic proof checks; no production module or private/model input is loaded."""

import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import ndtr


def main():
    started = time.perf_counter()
    checks, cases = [], {}

    def check(name, condition, **values):
        checks.append(dict(name=name, passed=bool(condition), **values))

    def close(name, first, second, tolerance=3e-10):
        error = float(np.linalg.norm(np.asarray(first) - np.asarray(second)))
        allowed = tolerance * max(1.0, float(np.linalg.norm(first)), float(np.linalg.norm(second)))
        check(name, error <= allowed, error=error, tolerance=allowed)

    def bound(name, actual, upper):
        slack = 3e-11 * max(1.0, abs(float(actual)), abs(float(upper)))
        check(name, actual <= upper + slack, actual=float(actual), upper=float(upper), slack=slack)

    def pdf(x):
        return np.exp(-np.asarray(x) ** 2 / 2) / math.sqrt(2 * math.pi)

    def phi(x):
        return np.asarray(x) * ndtr(x)

    def dp(x):
        return ndtr(x) + np.asarray(x) * pdf(x)

    def d2p(x):
        return (2 - np.asarray(x) ** 2) * pdf(x)

    def center(x):
        return x - x.mean(axis=0, keepdims=True)

    kappa, slope = math.sqrt(2 / math.pi), float(dp(math.sqrt(2)))
    grid, points = np.linspace(-8, 8, 20001), np.array([-2., -.7, 0., .3, 2.])
    epsilon = 1e-5
    close("first_derivative_formula", (phi(points + epsilon) - phi(points - epsilon)) / (2 * epsilon), dp(points), 2e-9)
    close("second_derivative_formula", (dp(points + epsilon) - dp(points - epsilon)) / (2 * epsilon), d2p(points), 2e-9)
    bound("global_prime_grid", np.max(np.abs(dp(grid))), slope)
    bound("global_second_grid", np.max(np.abs(d2p(grid))), kappa)
    close("second_sup_at_zero", d2p(0.), kappa)
    other_root = brentq(lambda x: float(phi(x) - phi(-1.)), -.75, 0.)
    close("negative_GELU_has_two_preimages", phi(other_root), phi(-1.), 1e-11)
    check("preimages_distinct", abs(other_root + 1) > .2)
    check("squared_loss_nonconvex_at_zero", .25 - kappa < -.5, curvature=.25-kappa)
    cross_actual, cross_bound = float(.5 * phi(.5)), slope * .25
    check("zero_head_does_not_remove_joint_remainder", cross_actual > 0., omitted_cross_bound=0., actual=cross_actual)
    bound("cross_remainder_bound", cross_actual, cross_bound)
    cases["scalar_derivatives"] = dict(kappa=kappa, slope=slope, other_preimage=float(other_root),
        scalar_loss_curvature=.25-kappa, cross_actual=cross_actual, cross_bound=cross_bound)

    b = np.array([[2., 0.], [0., .5], [0., 0.]])
    adapter = np.array([[1., 2., 3.], [-1., 4., 2.]])
    q, r = np.eye(3)[:, :2], np.diag([2., .5])
    v = np.eye(3)[:, :2]
    h = v.T
    c = r @ adapter @ v
    projected = np.linalg.solve(r, c @ v.T)
    close("body_projection_same_observations", h @ (b @ adapter).T, h @ (b @ projected).T)
    close("body_projection_coordinate_norm", np.linalg.norm(b @ projected), np.linalg.norm(c))
    close("body_projection_norm_decomposition", np.linalg.norm(b @ adapter) ** 2,
          np.linalg.norm(c) ** 2 + np.linalg.norm(r @ adapter @ (np.eye(3)-v @ v.T)) ** 2)
    transform = np.diag([10., .1])
    b2, a2 = b @ np.linalg.inv(transform), transform @ adapter
    close("factor_gauge_same_physical_matrix", b2 @ a2, b @ adapter)
    check("factor_gauge_changes_A_budget", abs(np.linalg.norm(a2)-np.linalg.norm(adapter)) > 10.)
    redundant_h = np.array([[1., 0., 0.], [1., 0., 0.]])
    redundant_edit = np.array([[0., 1.]]) @ v.T
    check("QR_containment_is_not_minimality", np.linalg.norm(redundant_h @ redundant_edit.T) == 0.
          and np.linalg.norm(redundant_edit) == 1.)
    cases["projection"] = dict(full_physical_norm_squared=float(np.linalg.norm(b @ adapter)**2),
        retained_norm_squared=float(np.linalg.norm(c)**2), raw_A_norm_squared=float(np.linalg.norm(adapter)**2),
        gauged_A_norm_squared=float(np.linalg.norm(a2)**2))

    z = np.array([-.6, .3, .8, -.2, 1.2, -1., .1])
    ah = np.array([.2, .7, -.4, 1.1, -.8, .5, -1.2])
    unaffected = np.array([-.3, .2, .6, -.7, .1, .4, -.2])
    theta = np.array([.2, .1, -.05])

    def evaluate(point):
        current_z = z + ah * point[0]
        logits = (.4 + point[1]) * phi(current_z) + (-.2 + point[2]) * unaffected
        jacobian = np.column_stack(((.4 + point[1]) * dp(current_z) * ah, phi(current_z), unaffected))
        return logits, jacobian

    def remainder(point, step):
        dz = ah * step[0]
        return .5 * kappa * abs(.4 + point[1]) * dz ** 2 + slope * abs(step[1]) * np.abs(dz)

    f0, j0 = evaluate(theta)
    columns = [(evaluate(theta+1e-6*e)[0]-evaluate(theta-1e-6*e)[0])/(2e-6) for e in np.eye(3)]
    close("joint_jacobian_finite_difference", j0, np.column_stack(columns), 2e-9)
    close("group_centered_jacobian", center(j0), center(np.column_stack(columns)), 2e-9)
    remainder_cases = []
    direction = np.array([.3, -.4, .1])
    for scale in (1e-4, .01, .1, 1.):
        step = scale * direction
        actual = evaluate(theta+step)[0] - f0 - j0 @ step
        upper = remainder(theta, step)
        bound("raw_joint_remainder_"+str(scale), np.max(np.abs(actual)-upper), 0.)
        bound("centered_weighted_remainder_"+str(scale), np.linalg.norm(center(actual))/math.sqrt(7),
              np.linalg.norm(upper)/math.sqrt(7))
        remainder_cases.append(dict(scale=scale, actual=float(np.linalg.norm(actual)), upper=float(np.linalg.norm(upper))))
    head_only = np.array([0., .1, -.03])
    close("head_only_is_exactly_affine", evaluate(theta+head_only)[0]-f0, j0 @ head_only)
    cases["joint_remainders"] = remainder_cases
    head_radius = 1.
    aa = kappa * (.4 + head_radius) * ah ** 2
    bb = slope * np.abs(ah)
    li = (aa + np.sqrt(aa ** 2 + 4 * bb ** 2)) / 2
    hessian_ratios = []
    for i in range(7):
        zz = z[i] + ah[i]*theta[0]
        hh = np.array([[(.4+theta[1])*d2p(zz)*ah[i]**2, dp(zz)*ah[i], 0.],
                       [dp(zz)*ah[i], 0., 0.], [0., 0., 0.]])
        hn = float(np.max(np.abs(np.linalg.eigvalsh(hh))))
        bound("joint_hessian_region_bound_"+str(i), hn, li[i])
        hessian_ratios.append(hn/li[i])
    cases["region_hessian"] = dict(head_coordinate_radius=head_radius,
        max_hessian_to_bound_ratio=max(hessian_ratios), weighted_block_lipschitz=float(np.linalg.norm(li)/math.sqrt(7)))

    desired = np.array([-.1, .03, .05, -.04, .08, .01, -.03])
    target = f0 + desired
    residual = center(target-f0)/math.sqrt(7)
    jac = center(j0)/math.sqrt(7)
    ridge, radius = .3, .001
    step = np.linalg.solve(jac.T @ jac + ridge*np.eye(3), jac.T @ residual)
    step *= min(1., radius/np.linalg.norm(step))
    new_residual = center(target-evaluate(theta+step)[0])/math.sqrt(7)
    actual_decrease = float((residual@residual-new_residual@new_residual-ridge*(step@step))/2)
    predicted = float(residual @ (jac@step) - .5*np.linalg.norm(jac@step)**2 - .5*ridge*(step@step))
    output_allowance = np.linalg.norm(remainder(theta,step))/math.sqrt(7)
    direct_lower = predicted - np.linalg.norm(residual-jac@step)*output_allowance - .5*output_allowance**2
    bound("direct_true_loss_decrease_bound", direct_lower, actual_decrease)
    check("nonlinear_joint_direct_gate_positive", direct_lower > 0., lower=float(direct_lower))

    displacement = np.array([.002, -.001, .0015])
    source = theta - displacement
    sf, sj = evaluate(source)
    source_j = center(sj)/math.sqrt(7)
    source_r = center(target-sf)/math.sqrt(7)
    rebased_r = source_r-source_j@displacement
    tau, lipschitz = np.linalg.norm(displacement), np.linalg.norm(li)/math.sqrt(7)
    ej, er = lipschitz*tau, .5*lipschitz*tau*tau
    bound("source_current_jacobian_variation", np.linalg.norm(jac-source_j,2), ej)
    bound("source_current_residual_rebase", np.linalg.norm(residual-rebased_r), er)
    jnorm, rnorm = np.linalg.norm(source_j,2), np.linalg.norm(rebased_r)
    eh = 2*jnorm*ej + ej*ej
    eb = jnorm*er + ej*rnorm + ej*er
    sh, sb = source_j.T@source_j, source_j.T@rebased_r
    bound("stale_hessian_allowance", np.linalg.norm(jac.T@jac-sh,2), eh)
    bound("stale_rhs_allowance", np.linalg.norm(jac.T@residual-sb), eb)
    size = np.linalg.norm(step)
    stale_predicted = float(sb@step-.5*step@(sh+ridge*np.eye(3))@step)
    uncertainty = eb*size + .5*eh*size**2
    nonlinear = .5*(rnorm+er)*lipschitz*size**2 + .5*(jnorm+ej)*lipschitz*size**3 + .125*lipschitz**2*size**4
    stale_lower = stale_predicted-uncertainty-nonlinear
    bound("stale_summary_true_loss_decrease_bound", stale_lower, actual_decrease)
    check("nonlinear_joint_stale_gate_positive", stale_lower > 0., lower=float(stale_lower))
    check("declared_head_region_covers_all_points", all(np.linalg.norm(p[1:]) < head_radius for p in (theta,source,theta+step)))
    cases["finite_loss_gates"] = dict(ridge=ridge, step_radius=radius,
        actual_regularized_decrease=actual_decrease, direct_lower=float(direct_lower),
        stale_lower=float(stale_lower), stale_predicted=stale_predicted,
        stale_quadratic_uncertainty=float(uncertainty), stale_nonlinear_penalty=float(nonlinear))

    old = np.float32(2**25)
    proposed = float(old)+1.
    stored = np.float32(proposed)
    check("body_A_storage_can_swallow_edit", proposed-float(old) == 1. and float(stored)-float(old) == 0.)
    round_up = float(np.float32(.1))
    check("body_A_storage_can_exceed_strict_budget", round_up > .1)
    cases["storage_negative_controls"] = dict(nominal_body_update=1.,stored_body_update=0.,
        nominal_radius=.1,stored_body_norm=round_up)

    result = dict(schema="hepta.gelu_theory.independent_checks.v1",
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
        checks_passed=sum(item["passed"] for item in checks),checks_total=len(checks),
        all_passed=all(item["passed"] for item in checks),checks=checks,cases=cases,
        production_or_private_inputs_loaded=False,native_model_forward_performed=False,
        interval_rounding_verified=False,elapsed_seconds=time.perf_counter()-started)
    output = Path(__file__).with_name("gelu_theory_independent_results.json")
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps(dict(output=str(output),passed=result["checks_passed"],total=result["checks_total"],
                         failures=[c for c in checks if not c["passed"]])))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
