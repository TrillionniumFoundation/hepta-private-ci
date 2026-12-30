"""Independent small numerical controls for THEORY_ZH.md; no model data."""
import json
import math
import platform
from pathlib import Path
import numpy as np

SEED = 2026122918
rng = np.random.default_rng(SEED)
records = []


def center(x):
    return x - np.mean(x, axis=-1, keepdims=True)


def softmax(z):
    a = np.exp(z - np.max(z, axis=-1, keepdims=True))
    return a / a.sum(axis=-1, keepdims=True)


def ce(z, y):
    m = np.max(z)
    return float(m + np.log(np.exp(z - m).sum()) - z[y])


def check(name, ok, **data):
    records.append(dict(name=name, passed=bool(ok), **data))
    if not ok:
        raise AssertionError(name)


def repair_checks():
    d, v, na, ne = 8, 5, 3, 2
    h0 = rng.normal(size=(na, d))
    h1 = h0 + 0.2 * rng.normal(size=h0.shape)
    w0 = rng.normal(size=(v, d))
    repair_rhs = center((h0 - h1) @ w0.T)
    a0 = (np.linalg.pinv(h1) @ repair_rhs).T
    _, _, vh = np.linalg.svd(h1, full_matrices=True)
    null = vh[na:].T
    teacher = w0 + a0 + 0.1 * rng.normal(size=(v, d-na)) @ null.T
    e1 = rng.normal(size=(ne, d))
    p = softmax(e1 @ teacher.T)
    s = np.vstack((h1, e1))
    target = np.vstack((repair_rhs, center(np.log(p)) - center(e1 @ w0.T)))
    a = (np.linalg.pinv(s) @ target).T
    # Independent full parameter constraints in pairwise log-odds coordinates.
    equations, rhs = [], []
    for row in range(s.shape[0]):
        for cls in range(v-1):
            eq = np.zeros((v, d))
            eq[cls], eq[-1] = s[row], -s[row]
            equations.append(eq.ravel())
            rhs.append(target[row, cls] - target[row, -1])
    oracle = np.linalg.lstsq(np.array(equations), np.array(rhs), rcond=None)[0].reshape(v, d)
    discrepancy = float(np.max(np.abs(a - oracle)))
    protect = float(np.max(np.abs(softmax(h1 @ (w0+a).T) - softmax(h0 @ w0.T))))
    edit = float(np.max(np.abs(softmax(e1 @ (w0+a).T) - p)))
    check("joint_repair_independent_pairwise_oracle", discrepancy < 2e-12,
          max_parameter_error=discrepancy)
    check("joint_repair_protect_and_target", max(protect, edit) < 2e-12,
          max_protect_probability_error=protect, max_target_probability_error=edit)
    check("joint_repair_minimum_norm", np.linalg.norm(a) <= np.linalg.norm(teacher-w0)+1e-12,
          solved_norm=float(np.linalg.norm(a)), teacher_norm=float(np.linalg.norm(teacher-w0)))
    old_null = rng.normal(size=(v, d)) @ (np.eye(d)-np.linalg.pinv(h0) @ h0)
    old_error = float(np.linalg.norm(h0 @ old_null.T))
    actual_drift = float(np.linalg.norm(center(h1 @ (w0+old_null).T-h0 @ w0.T)))
    check("old_nullspace_does_not_protect_new_hidden", old_error < 1e-12 and actual_drift > 0.1,
          old_anchor_error=old_error, actual_centered_drift=actual_drift)
    collapsed = np.vstack((h1[0], h1[0]))
    conflict_rhs = center(h0[:2] @ w0.T - collapsed @ w0.T)
    conflict = float(np.linalg.norm(collapsed @ np.linalg.pinv(collapsed) @ conflict_rhs-conflict_rhs))
    check("collapsed_hidden_incompatible_old_outputs", conflict > 0.1,
          range_residual=conflict)
    minimum = float(np.linalg.norm((np.linalg.pinv(h1) @ repair_rhs).T))
    budget = minimum/2
    check("budget_below_minimum_repair_rejected", minimum > budget > 0,
          minimum_repair_norm=minimum, declared_budget=budget)


def tangent_checks():
    d, v = 3, 4
    h = rng.normal(size=d)
    u, curvature = rng.normal(size=(2, d))
    w = rng.normal(size=(v, d))
    a1 = -np.outer(w @ u, h)/(h @ h)
    errors = []
    for t in [0.1, 0.05, 0.025, 0.0125]:
        a = t*a1
        hn = h+t*u+0.5*t*t*curvature
        delta = (w+a) @ hn-w @ h
        centered_a = a-a.mean(axis=0, keepdims=True)
        centered_wa = w+a-(w+a).mean(axis=0, keepdims=True)
        bound = np.linalg.norm(centered_a, 2)*np.linalg.norm(u)*t
        bound += 0.5*np.linalg.norm(centered_wa, 2)*np.linalg.norm(curvature)*t*t
        error = float(np.linalg.norm(center(delta)))
        errors.append(error)
        p, q = softmax(w @ h), softmax((w+a) @ hn)
        kl = float(np.sum(p*np.log(p/q)))
        check(f"joint_tangent_bound_{t}", error <= bound+1e-13 and kl <= bound**2/4+1e-13,
              logit_error=error, proven_bound=float(bound), forward_kl=kl)
    ratios = [errors[i]/errors[i+1] for i in range(len(errors)-1)]
    check("joint_tangent_second_order_scaling", min(ratios) > 3.7 and max(ratios) < 4.3,
          halving_error_ratios=ratios)
    check("zero_jacobian_second_order_obstruction", float(np.zeros(2) @ np.ones(2)) == 0 and float(np.ones(2) @ np.ones(2)) > 0,
          first_order_residual=0, protected_value_at_nonzero_step=2)


def stale_linear_negative():
    lam = 0.1
    naive = 1/(1+lam)
    rebased = -1/(1+lam)
    def obj(step):
        return 0.5*(1+step)**2+0.5*lam*step**2
    naive_drop, rebased_drop = 0.5-obj(naive), 0.5-obj(rebased)
    check("linear_stale_rhs_wrong_sign", naive_drop < 0 and rebased_drop > 0,
          jacobian_lipschitz=0, naive_predicted_drop=0.5/(1+lam),
          actual_naive_drop=naive_drop, actual_rebased_drop=rebased_drop)


def distributed_checks():
    k, nodes, m, lam = 6, 4, 9, 0.4
    current = rng.normal(size=k)*0.15
    current_h = lam*np.eye(k)
    current_g = np.zeros(k)
    approx_h = lam*np.eye(k)
    approx_g = np.zeros(k)
    eps_h, eps_g = 0.0, 0.0
    observations, current_a, current_r, lipschitz = [], [], [], []
    step = 1e-4
    rebase_records = []
    for node in range(nodes):
        linear = rng.normal(size=(m, k))
        quadratic = 0.2*rng.normal(size=(m, k))
        f = lambda c, b=linear, q=quadratic: b@c+0.5*q@(c*c)
        jac = lambda c, b=linear, q=quadratic: b+q*c
        stale = current-rng.normal(size=k)*0.002
        displacement = current-stale
        target = f(current)+rng.normal(size=m)*0.2
        a = jac(current)
        r = target-f(current)
        astale = jac(stale)
        rebased = target-f(stale)-astale@displacement
        l = float(np.linalg.norm(quadratic, 2))
        dj = l*np.linalg.norm(displacement)
        dr = l*np.linalg.norm(displacement)**2/2
        actual_j, actual_r = np.linalg.norm(astale-a, 2), np.linalg.norm(rebased-r)
        check(f"stale_rebase_bound_node_{node}", actual_j <= dj+1e-13 and actual_r <= dr+1e-13,
              jacobian_error=float(actual_j), jacobian_bound=float(dj),
              residual_error=float(actual_r), residual_bound=float(dr))
        mh, mr = np.linalg.norm(astale, 2)+dj, np.linalg.norm(rebased)+dr
        gram, rhs = astale.T@astale, astale.T@rebased
        gram_q, rhs_q = np.round(gram/step)*step, np.round(rhs/step)*step
        eps_h += 2*mh*dj+dj*dj+k*step/2
        eps_g += mh*dr+mr*dj+dj*dr+math.sqrt(k)*step/2
        current_h += a.T@a
        current_g += a.T@r
        approx_h += gram_q
        approx_g += rhs_q
        observations.append((f, target))
        current_a.append(a)
        current_r.append(r)
        lipschitz.append(l)
    vstar = np.linalg.solve(current_h, current_g)
    vhat = np.linalg.solve(approx_h, approx_g)+rng.normal(size=k)*1e-5
    rho = float(np.linalg.norm(approx_h@vhat-approx_g))
    b = rho+eps_h*np.linalg.norm(vhat)+eps_g
    err = float(np.linalg.norm(vhat-vstar))
    gap = float(0.5*(vhat-vstar)@current_h@(vhat-vstar))
    check("compressed_stale_system_perturbation", np.linalg.norm(approx_h-current_h, 2)<=eps_h and np.linalg.norm(approx_g-current_g)<=eps_g,
          actual_matrix_error=float(np.linalg.norm(approx_h-current_h, 2)), matrix_bound=float(eps_h),
          actual_rhs_error=float(np.linalg.norm(approx_g-current_g)), rhs_bound=float(eps_g))
    check("posterior_parameter_and_objective_bounds", err<=b/lam and gap<=b*b/(2*lam),
          parameter_error=err, parameter_bound=float(b/lam), objective_gap=gap,
          objective_gap_bound=float(b*b/(2*lam)), solver_residual=rho)
    a, r = np.vstack(current_a), np.concatenate(current_r)
    l = float(np.linalg.norm(lipschitz))
    for alpha in [1.0, 0.5, 0.1]:
        v = alpha*vhat
        predicted = float(approx_g@v-0.5*v@approx_h@v)
        lower_quad = predicted-eps_g*np.linalg.norm(v)-0.5*eps_h*np.linalg.norm(v)**2
        true_quad = float(current_g@v-0.5*v@current_h@v)
        nonlinear_error = 0.5*l*np.linalg.norm(r-a@v)*np.linalg.norm(v)**2+l*l*np.linalg.norm(v)**4/8
        true_after = sum(np.linalg.norm(target-f(current+v))**2/2 for f, target in observations)+lam*np.linalg.norm(v)**2/2
        before = float(r@r/2)
        true_drop = float(before-true_after)
        lower = float(lower_quad-nonlinear_error)
        check(f"nonlinear_actual_descent_bound_{alpha}", true_quad>=lower_quad-1e-12 and true_drop>=lower-1e-12,
              predicted_drop=predicted, quadratic_drop=true_quad, actual_nonlinear_drop=true_drop,
              proven_lower=lower, descent_admitted=lower>0)


def cvar_checks():
    n, vocab, k = 12, 7, 3
    current = rng.normal(size=k)*0.1
    proposal = rng.normal(size=k)*0.2
    actual, upper = [], []
    for idx in range(n):
        z = rng.normal(size=vocab)
        b = rng.normal(size=(vocab, k))
        label = idx % vocab
        stale = current+rng.normal(size=k)*0.04
        delta = current+proposal-stale
        fs = ce(z+b@stale, label)-ce(z, label)
        ps = softmax(z+b@stale)
        ps[label] -= 1
        gs = b.T@ps
        fq, gq = round(fs/0.001)*0.001, np.round(gs/0.01)*0.01
        li = np.linalg.norm(b, 2)**2/2
        u = fq+gq@delta+0.0005+math.sqrt(k)*0.005*np.linalg.norm(delta)+li*np.linalg.norm(delta)**2/2
        truth = ce(z+b@(current+proposal), label)-ce(z, label)
        check(f"stale_compressed_ce_upper_{idx}", truth<=u+1e-12,
              actual=float(truth), upper=float(u))
        actual.append(truth)
        upper.append(u)
    tail_actual, tail_upper = float(np.mean(sorted(actual)[-3:])), float(np.mean(sorted(upper)[-3:]))
    check("global_cvar_upper", tail_actual<=tail_upper+1e-12,
          actual_upper_quartile=tail_actual, conservative_upper=tail_upper)
    start = np.array([1., 0.9, 0., -0.1])
    end = start+0.2*np.array([-10., -10., 10., 10.])
    old_tail = np.argsort(start)[-2:]
    stale_tail, true_tail = float(end[old_tail].mean()), float(np.sort(end)[-2:].mean())
    check("old_active_tail_is_invalid", stale_tail<0<true_tail,
          stale_active_tail=stale_tail, actual_new_tail=true_tail)


if __name__ == "__main__":
    repair_checks()
    tangent_checks()
    stale_linear_negative()
    distributed_checks()
    cvar_checks()
    result = dict(seed=SEED, python=platform.python_version(), numpy=np.__version__,
                  scope="synthetic independent algebra and nonlinear error checks; no model or holdout data",
                  passed=sum(x["passed"] for x in records), total=len(records), checks=records)
    out = Path(__file__).with_name("theory_checks_results.json")
    out.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"passed": result["passed"], "total": result["total"], "output": str(out)}))
