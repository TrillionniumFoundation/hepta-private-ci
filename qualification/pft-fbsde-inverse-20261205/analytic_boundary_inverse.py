#!/usr/bin/env python3
"""Inverse first-passage parameters, including falsification cases.

This is a synthetic identification experiment for a declared Brownian cell,
not language-model training and not a reset/refractory implementation.
No network, private data, or checkpoint download is used. The analytic inverse
requires no gradients; the explicitly separate NLS baseline uses finite differences.
"""

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import solve_banded
from scipy.optimize import least_squares, linprog


def passage_q(phi, beta, variance, distance, discount):
    """E[exp(-discount*tau)] for dX=(phi@beta)dt+sqrt(variance)dW.

    tau first reaches a fixed upper level at positive distance. Drift and
    diffusion remain constant during each passage. A non-hit contributes zero.
    """
    mu = phi @ beta
    root = np.sqrt(mu * mu + 2.0 * discount * variance)
    rate = np.empty_like(mu)
    positive = mu > 0
    rate[positive] = 2.0 * discount[positive] / (root[positive] + mu[positive])
    rate[~positive] = (root[~positive] - mu[~positive]) / variance
    return np.exp(-rate * distance)


def inverse_rows(phi, q, distance, discount):
    """Return rows only for valid observations; never silently clip q."""
    valid = np.isfinite(q) & (q > 0.0) & (q < 1.0)
    valid &= np.isfinite(distance) & (distance > 0.0)
    valid &= np.isfinite(discount) & (discount > 0.0)
    rate = -np.log(q[valid]) / distance[valid]
    a = np.column_stack((phi[valid], 0.5 * rate))
    b = discount[valid] / rate
    return a, b, valid


def constrained_linear(a, b, variance_floor=1e-6):
    """Exact least-squares solution with one lower bound by active-set logic."""
    theta, _, _, _ = np.linalg.lstsq(a, b, rcond=None)
    active = bool(theta[-1] < variance_floor)
    if active:
        beta = np.linalg.lstsq(a[:, :-1], b - a[:, -1] * variance_floor, rcond=None)[0]
        theta = np.r_[beta, variance_floor]
    return theta, active


def make_design(rng, n, near_boundary=False):
    phi = np.column_stack((np.ones(n), rng.uniform(-1.0, 1.0, (n, 3))))
    distance = rng.uniform(0.2, 1.4, n)
    if near_boundary:
        distance *= 0.001
    discount = np.exp(rng.uniform(np.log(0.1), np.log(2.0), n))
    return phi, distance, discount


def exact_decentralized(seed):
    rng = np.random.default_rng(seed)
    truth = np.array([0.25, 0.30, -0.20, 0.15, 0.45])
    clients = []
    for owner in range(3):
        n = 32
        phi = np.column_stack((np.ones(n), np.zeros((n, 3))))
        phi[:, owner + 1] = rng.uniform(-1, 1, n)
        distance = rng.uniform(0.3, 1.2, n)
        discount = rng.uniform(0.15, 1.8, n)
        q = passage_q(phi, truth[:-1], truth[-1], distance, discount)
        a, b, valid = inverse_rows(phi, q, distance, discount)
        assert valid.all()
        clients.append((a, b))
    a = np.vstack([x[0] for x in clients])
    b = np.concatenate([x[1] for x in clients])
    central = np.linalg.lstsq(a, b, rcond=None)[0]
    gram = sum(x.T @ x for x, _ in clients)
    rhs = sum(x.T @ y for x, y in clients)
    shared = np.linalg.solve(gram, rhs)
    locals_ = [np.linalg.lstsq(x, y, rcond=None)[0] for x, y in clients]
    averaged = np.mean(locals_, axis=0)
    test_phi, test_d, test_lam = make_design(rng, 2048)
    test_q = passage_q(test_phi, truth[:-1], truth[-1], test_d, test_lam)
    pred = lambda theta: passage_q(test_phi, theta[:-1], theta[-1], test_d, test_lam)
    local_errors = [float(np.mean((pred(z) - test_q) ** 2)) for z in locals_]
    return {
        "local_ranks": [int(np.linalg.matrix_rank(x)) for x, _ in clients],
        "global_rank": int(np.linalg.matrix_rank(a)),
        "unknown_count": len(truth),
        "condition_design": float(np.linalg.cond(a)),
        "condition_gram": float(np.linalg.cond(gram)),
        "central_parameter_relative_error": float(np.linalg.norm(central-truth)/np.linalg.norm(truth)),
        "distributed_parameter_relative_error": float(np.linalg.norm(shared-truth)/np.linalg.norm(truth)),
        "distributed_vs_central_max_difference": float(np.max(np.abs(shared-central))),
        "central_heldout_q_mse": float(np.mean((pred(central)-test_q)**2)),
        "distributed_heldout_q_mse": float(np.mean((pred(shared)-test_q)**2)),
        "local_heldout_q_mses": local_errors,
        "local_weight_average_heldout_q_mse": float(np.mean((pred(averaged)-test_q)**2)),
        "data_rows": int(len(a)),
        "claim_scope": "Exact recovery of five drift/diffusion parameters in a correctly specified cell; logical clients only.",
    }


def confounding_cases():
    d = np.linspace(0.1, 2.0, 50)
    lam = np.full_like(d, 0.8)
    phi = np.ones((len(d), 1))
    mu, variance = 0.25, 0.45
    q = passage_q(phi, np.array([mu]), variance, d, lam)
    a, b, _ = inverse_rows(phi, q, d, lam)
    rate = -np.log(q[0]) / d[0]
    alternatives = []
    for v in [0.1, 0.45, 1.0, 3.0]:
        m = lam[0]/rate - 0.5*v*rate
        qp = passage_q(phi, np.array([m]), v, d, lam)
        alternatives.append({"drift": float(m), "variance": v,
                             "q_max_difference": float(np.max(np.abs(qp-q)))})
    two_lam = np.array([0.2, 1.6])
    two_d = np.ones(2)
    two_phi = np.ones((2, 1))
    q2 = passage_q(two_phi, np.array([mu]), variance, two_d, two_lam)
    a2, b2, _ = inverse_rows(two_phi, q2, two_d, two_lam)
    pair = np.linalg.solve(a2, b2)
    c = 7.0
    scaled = passage_q(phi, np.array([c*mu]), c*c*variance, c*d, lam)
    return {"same_discount_many_distances_rank": int(np.linalg.matrix_rank(a)),
            "same_discount_alternative_solutions": alternatives,
            "two_discounts_rank": int(np.linalg.matrix_rank(a2)),
            "two_discounts_parameter_error": float(np.max(np.abs(pair-[mu, variance]))),
            "unknown_distance_scale_factor": c,
            "unknown_distance_gauge_q_error": float(np.max(np.abs(scaled-q)))}


def noise_case(seed, noise_sd, near_boundary):
    rng = np.random.default_rng(10000+seed)
    truth = np.array([0.25, 0.30, -0.20, 0.15, 0.45])
    phi, distance, discount = make_design(rng, 256, near_boundary)
    exact = passage_q(phi, truth[:-1], truth[-1], distance, discount)
    observed = exact + rng.normal(0.0, noise_sd, len(exact))
    a, b, valid = inverse_rows(phi, observed, distance, discount)
    start = time.perf_counter()
    direct, active = constrained_linear(a, b)
    direct_seconds = time.perf_counter()-start
    # Distinct baseline: bounded nonlinear least squares in the original q-space.
    # Its finite-difference iterations are fully charged, not described as a
    # one-shot inverse or gradient-free training of an arbitrary network.
    # Additive measurement noise may take a recorded q outside [0,1]. The
    # original-space Gaussian likelihood remains valid for those observations.
    # NLS therefore uses all rows; only the logarithmic inverse needs filtering.
    p, dd, ll, target = phi, distance, discount, observed
    forward_calls=0
    def forward_residual(z):
        nonlocal forward_calls
        forward_calls+=1
        return passage_q(p,z[:-1],z[-1],dd,ll)-target
    start = time.perf_counter()
    nls = least_squares(forward_residual,
                        direct, bounds=(np.r_[np.full(4, -np.inf), 1e-6], np.inf),
                        max_nfev=150, ftol=1e-11, xtol=1e-11, gtol=1e-11)
    nls_seconds = time.perf_counter()-start
    tp, td, tl = make_design(rng, 2048, False)
    tq = passage_q(tp, truth[:-1], truth[-1], td, tl)
    mse = lambda z: float(np.mean((passage_q(tp,z[:-1],z[-1],td,tl)-tq)**2))
    return {"noise_sd": noise_sd, "near_boundary": near_boundary,
            "q_min": float(exact.min()), "q_max": float(exact.max()),
            "valid_rows": int(valid.sum()), "rejected_rows": int((~valid).sum()),
            "design_rank": int(np.linalg.matrix_rank(a)),
            "design_condition": float(np.linalg.cond(a)),
            "direct_variance_bound_active": active,
            "direct_parameter_relative_error": float(np.linalg.norm(direct-truth)/np.linalg.norm(truth)),
            "nls_parameter_relative_error": float(np.linalg.norm(nls.x-truth)/np.linalg.norm(truth)),
            "direct_heldout_q_mse": mse(direct), "nls_heldout_q_mse": mse(nls.x),
            "direct_solve_seconds": direct_seconds, "nls_solve_seconds": nls_seconds,
            "nls_success": bool(nls.success), "nls_function_evaluations_reported": int(nls.nfev),
            "nls_jacobian_evaluations_reported": int(nls.njev or 0),
            "nls_uses_all_observations":True,
            "nls_total_forward_evaluations":forward_calls,
            "nls_evaluation_caveat": "Total counter and wall time include finite-difference calls; SciPy nfev alone excludes them."}


def missing_interaction(seed):
    """All client axes hide a cross-cell interaction, even with perfect q."""
    rng = np.random.default_rng(20000+seed)
    base = np.array([0.25, 0.3, -0.2, 0.15])
    interaction, variance = 0.8, 0.45
    phi = np.column_stack((np.ones(192), np.zeros((192, 3))))
    for j in range(3):
        phi[j*64:(j+1)*64,j+1] = rng.uniform(-1,1,64)
    d, lam = rng.uniform(.2,1.4,192), rng.uniform(.1,2,192)
    expanded = np.column_stack((phi,phi[:,1]*phi[:,2]))
    q = passage_q(expanded,np.r_[base,interaction],variance,d,lam)
    a,b,_ = inverse_rows(phi,q,d,lam)
    theta,_ = constrained_linear(a,b)
    tp,td,tl = make_design(rng,2048)
    te = np.column_stack((tp,tp[:,1]*tp[:,2]))
    target = passage_q(te,np.r_[base,interaction],variance,td,tl)
    predicted = passage_q(tp,theta[:-1],theta[-1],td,tl)
    expanded_a,_,_ = inverse_rows(expanded,q,d,lam)
    # Add actual joint observations; only these reveal the missing interaction.
    jp,jd,jl = make_design(rng,64)
    je = np.column_stack((jp,jp[:,1]*jp[:,2]))
    jq = passage_q(je,np.r_[base,interaction],variance,jd,jl)
    ja,jb,_ = inverse_rows(je,jq,jd,jl)
    combined_a = np.vstack((expanded_a,ja))
    combined_b = np.r_[b,jb]
    corrected,_ = constrained_linear(combined_a,combined_b)
    corrected_q = passage_q(te,corrected[:-1],corrected[-1],td,tl)
    return {"axis_training_q_mse": float(np.mean((passage_q(phi,theta[:-1],theta[-1],d,lam)-q)**2)),
            "unseen_joint_task_q_mse": float(np.mean((predicted-target)**2)),
            "expanded_axis_design_rank": int(np.linalg.matrix_rank(expanded_a)),
            "expanded_unknown_count": int(expanded_a.shape[1]),
            "joint_data_design_rank": int(np.linalg.matrix_rank(combined_a)),
            "after_joint_data_q_mse": float(np.mean((corrected_q-target)**2))}


def generator_bvp_check():
    """Independent finite-difference solve of the backward-generator ODE.

    We do not call passage_q to generate inverse observations here. The far
    boundary truncation is checked by doubling the interval at fixed mesh.
    """
    mu, variance = 0.35, 0.45
    discounts = [0.2, 0.5, 1.0, 1.6]
    distances = np.array([0.3, 0.7, 1.2])
    refinements = []
    all_predictions = {}
    for length, h in [(30.0,0.02),(30.0,0.01),(30.0,0.005),(60.0,0.005)]:
        n = int(round(length/h))
        observations, d_rows, l_rows = [], [], []
        for discount in discounts:
            lower = variance/(2*h*h)-mu/(2*h)
            diagonal = -variance/(h*h)-discount
            upper = variance/(2*h*h)+mu/(2*h)
            ab = np.zeros((3,n-1))
            ab[0,1:] = upper
            ab[1,:] = diagonal
            ab[2,:-1] = lower
            rhs = np.zeros(n-1)
            rhs[-1] = -upper
            interior = solve_banded((1,1),ab,rhs)
            full = np.r_[0.0,interior,1.0]
            for d in distances:
                observations.append(full[n-int(round(d/h))])
                d_rows.append(d)
                l_rows.append(discount)
        q = np.array(observations)
        ds, ls = np.array(d_rows), np.array(l_rows)
        phi = np.ones((len(q),1))
        a,b,valid = inverse_rows(phi,q,ds,ls)
        assert valid.all()
        theta,active = constrained_linear(a,b)
        analytic = passage_q(phi,np.array([mu]),variance,ds,ls)
        all_predictions[(length,h)] = q
        refinements.append({"domain_length":length,"mesh":h,
                            "max_q_error":float(np.max(np.abs(q-analytic))),
                            "parameter_max_error":float(np.max(np.abs(theta-[mu,variance]))),
                            "variance_bound_active":active})
    truncation = float(np.max(np.abs(all_predictions[(30.0,.005)]-all_predictions[(60.0,.005)])))
    return {"equation":"0.5*variance*q_xx + drift*q_x - discount*q = 0",
            "boundary":"q(-L)=0, q(0)=1; evaluate at x=-distance",
            "refinements":refinements,"domain_doubling_max_q_difference":truncation}


def empirical_first_passage(seed, count):
    """q estimated from sampled positive-drift hitting times, not oracle q."""
    rng = np.random.default_rng(30000+seed)
    mu, variance, distance = 0.35, 0.45, 0.8
    # Brownian upper first-passage time at positive drift is inverse Gaussian.
    tau = rng.wald(distance/mu,distance*distance/variance,count)
    discounts = np.array([0.2,1.6])
    q = np.array([np.mean(np.exp(-lam*tau)) for lam in discounts])
    a,b,valid = inverse_rows(np.ones((2,1)),q,np.full(2,distance),discounts)
    assert valid.all()
    theta,active = constrained_linear(a,b)
    return {"path_count":count,"parameter_relative_error":float(np.linalg.norm(theta-[mu,variance])/np.linalg.norm([mu,variance])),
            "variance_bound_active":active,"estimated_drift":float(theta[0]),
            "estimated_variance":float(theta[1]),
            "shared_paths_between_discounts":True}


def dual_direction_and_renewal():
    """Two opposite ONE-SIDED transforms; these are not competing exits."""
    rows=[]
    for mu in [-0.8,-0.35,0.0,0.35,0.8]:
        variance, discount, upper_d, lower_d = 0.45, 0.8, 0.4, 0.8
        phi=np.ones((1,1))
        qp=passage_q(phi,np.array([mu]),variance,np.array([upper_d]),np.array([discount]))[0]
        qm=passage_q(phi,np.array([-mu]),variance,np.array([lower_d]),np.array([discount]))[0]
        ap,am=-np.log(qp)/upper_d,-np.log(qm)/lower_d
        v_hat=2*discount/(ap*am)
        mu_hat=discount*(1/ap-1/am)
        rows.append({"drift":mu,"variance":variance,"q_upper":float(qp),"q_lower":float(qm),
                     "parameter_max_error":float(max(abs(v_hat-variance),abs(mu_hat-mu))),
                     "design_rank":int(np.linalg.matrix_rank([[1,ap/2],[-1,am/2]]))})
    reward, refractory, reset_distance = 1.2, 0.3, 0.9
    mu,variance=0.35,0.45
    discounts=np.array([0.2,0.8,1.6])
    qr=passage_q(np.ones((3,1)),np.array([mu]),variance,np.full(3,reset_distance),discounts)
    qx=passage_q(np.ones((3,1)),np.array([mu]),variance,np.full(3,0.4),discounts)
    delayed=np.exp(-discounts*refractory)
    vr=reward*qr/(1-delayed*qr)
    vx=qx*(reward+delayed*vr)
    recovered_qr=vr/(reward+delayed*vr)
    recovered_qx=vx/(reward+delayed*vr)
    wrong_delay=np.exp(-discounts*0.0)
    wrong_q=vr/(reward+wrong_delay*vr)
    a,b,_=inverse_rows(np.ones((3,1)),recovered_qr,np.full(3,reset_distance),discounts)
    theta,_=constrained_linear(a,b)
    return {"opposite_one_sided_channels":rows,
            "dual_direction_caveat":"Not a two-sided stopped process or two payoff transforms of one hazard.",
            "renewal":{"reward":reward,"refractory":refractory,"reset_distance":reset_distance,
                       "q_recovery_max_error":float(max(np.max(abs(recovered_qr-qr)),np.max(abs(recovered_qx-qx)))),
                       "parameter_max_error":float(np.max(np.abs(theta-[mu,variance]))),
                       "wrong_refractory_max_q_error":float(np.max(abs(wrong_q-qr))),
                       "value_convention":"Active reset state after refractory; immediate hit reward, no running reward.",
                       "identification_caveat":"Known renewal parameters merely reencode q and add no independent rank."}}


def interval_identification(phi, q_lower, q_upper, distance, discount):
    """Exact convex identification set for bounded q intervals.

    For s>0, .5*s*a*a + mu*a - lambda has exactly one positive root;
    its signs at interval endpoints give linear inequalities in (beta,s).
    Infinite/uninformative bounds are explicitly retained as unbounded.
    """
    rows,rhs=[],[]
    p=phi.shape[1]
    for f,ql,qu,d,lam in zip(phi,q_lower,q_upper,distance,discount):
        lo,hi=max(0.0,float(ql)),min(1.0,float(qu))
        if lo > hi or hi <= 0.0 or lo >= 1.0:
            return {"feasible":False,"reason":"empty_physical_interval"}
        if hi < 1.0:
            al=-np.log(hi)/d
            rows.append(np.r_[al*f,.5*al*al])
            rhs.append(lam)
        if lo > 0.0:
            au=-np.log(lo)/d
            rows.append(-np.r_[au*f,.5*au*au])
            rhs.append(-lam)
    constraints=np.array(rows).reshape((-1,p+1))
    rhs=np.array(rhs)
    bounds=[(None,None)]*p+[(1e-6,None)]
    fit=linprog(np.zeros(p+1),A_ub=constraints,b_ub=rhs,bounds=bounds,method='highs')
    if not fit.success:
        return {"feasible":False if fit.status==2 else None,
                "reason":"infeasible" if fit.status==2 else "feasibility_solver_failed",
                "solver_status":int(fit.status),"message":fit.message}
    parameter_bounds=[]
    for j in range(p+1):
        direction=np.eye(p+1)[j]
        lower=linprog(direction,A_ub=constraints,b_ub=rhs,bounds=bounds,method='highs')
        upper=linprog(-direction,A_ub=constraints,b_ub=rhs,bounds=bounds,method='highs')
        if lower.status not in (0,3) or upper.status not in (0,3):
            return {"feasible":None,"reason":"parameter_bound_solver_failed",
                    "lower_status":int(lower.status),"upper_status":int(upper.status)}
        parameter_bounds.append({"lower":float(lower.fun) if lower.success else None,
                                 "upper":float(-upper.fun) if upper.success else None,
                                 "lower_status":int(lower.status),"upper_status":int(upper.status)})
    return {"feasible":True,"parameter_bounds":parameter_bounds,
            "inequality_count":len(rhs),"declared_variance_floor":1e-6,
            "inequality_rows":constraints.tolist(),"inequality_rhs":rhs.tolist(),
            "bound_convention":"null with status=3 means unbounded"}


def interval_experiments():
    rng=np.random.default_rng(40123)
    mu,variance=.35,.45
    discounts=np.array([.2,.8,1.6])
    phi=np.ones((3,1))
    results=[]
    for distance,eps in [(.8,1e-5),(.8,.001),(.8,.02),(.0008,.001)]:
        ds=np.full(3,distance)
        true_q=passage_q(phi,np.array([mu]),variance,ds,discounts)
        observed=true_q+rng.uniform(-eps,eps,3)
        identification=interval_identification(phi,observed-eps,observed+eps,ds,discounts)
        violation=None
        if identification['feasible'] is True:
            aa=np.asarray(identification['inequality_rows']).reshape((-1,2))
            bb=np.asarray(identification['inequality_rhs'])
            truth=np.array([mu,variance])
            violation=float(np.maximum(aa@truth-bb,0.0).max(initial=0.0))
            contains=violation<=1e-10 and variance>=identification['declared_variance_floor']
        else:
            contains=False
        results.append({"distance":distance,"absolute_noise_bound":eps,
                        "true_parameter_in_identified_set":contains,
                        "truth_membership_checked_in_original_inequalities":True,
                        "truth_max_inequality_violation":violation,**identification})
    conflict=interval_identification(np.ones((2,1)),np.array([.299,.799]),np.array([.301,.801]),
                                     np.ones(2),np.ones(2))
    exact_q=passage_q(phi,np.array([mu]),variance,np.full(3,.8),discounts)
    exact=interval_identification(phi,exact_q,exact_q,np.full(3,.8),discounts)
    uninformative=interval_identification(phi,np.zeros(3),np.ones(3),np.full(3,.8),discounts)
    return {"cases":results,"contradictory_repeated_observation":conflict,
            "exact_point_intervals":exact,"uninformative_zero_one_intervals":uninformative,
            "scope":"Deterministically bounded intervals; statistical confidence requires simultaneous calibrated q intervals."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds',type=int,default=20)
    parser.add_argument('--output',default='analytic_boundary_results.json')
    args = parser.parse_args()
    if args.seeds < 1:
        raise ValueError('seeds must be positive')
    start = time.perf_counter()
    exact = [exact_decentralized(s) for s in range(args.seeds)]
    conditions = [(0.0,False),(1e-4,False),(1e-3,False),(.01,False),(1e-4,True),(1e-3,True)]
    noise = [{"noise_sd":sd,"near_boundary":near,
              "runs":[noise_case(s,sd,near) for s in range(args.seeds)]} for sd,near in conditions]
    out = {"schema":"hepta-analytic-boundary-inverse-experiment-v1",
           "seed_count":args.seeds,"python":platform.python_version(),
           "numpy":np.__version__,"scipy":scipy.__version__,
           "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "exact_recovery":exact,"confounding":confounding_cases(),
           "noise":noise,"missing_interaction":[missing_interaction(s) for s in range(args.seeds)],
           "independent_generator_bvp":generator_bvp_check(),
           "empirical_first_passage_sampling":"Direct inverse-Gaussian first-passage draws, not discretized SDE paths.",
           "empirical_first_passage":[{"path_count":n,"runs":[empirical_first_passage(s,n) for s in range(args.seeds)]}
                                      for n in [2000,20000,200000]],
           "dual_direction_and_known_renewal":dual_direction_and_renewal(),
           "interval_identification":interval_experiments(),
           "elapsed_seconds":time.perf_counter()-start,
           "limitations":["synthetic noiseless q is an unusually rich observable",
                          "q noise makes both design and response noisy; OLS has errors-in-variables bias",
                          "only known fixed-reset/refractory renewal transform; no unknown-reset, moving-boundary or finite-horizon identification",
                          "no LLM checkpoint, text-task gain, network protocol or production adoption",
                          "no uncertainty claim from data generated by the fitted family"]}
    Path(args.output).write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    summary={"elapsed_seconds":out['elapsed_seconds'],
             "exact_max_relative_error":max(x['distributed_parameter_relative_error'] for x in exact),
             "local_ranks":exact[0]['local_ranks'],"global_rank":exact[0]['global_rank'],
             "confounding":out['confounding'],
             "independent_generator_bvp":out['independent_generator_bvp'],
             "dual_direction_and_known_renewal":out['dual_direction_and_known_renewal'],
             "interval_identification":out['interval_identification'],
             "empirical_first_passage":[{"paths":z['path_count'],"mean_parameter_relative_error":float(np.mean([x['parameter_relative_error'] for x in z['runs']]))}
                                        for z in out['empirical_first_passage']],
             "noise":[{"sd":z['noise_sd'],"near":z['near_boundary'],
                       "direct_param_error":float(np.mean([x['direct_parameter_relative_error'] for x in z['runs']])),
                       "nls_param_error":float(np.mean([x['nls_parameter_relative_error'] for x in z['runs']])),
                       "direct_q_mse":float(np.mean([x['direct_heldout_q_mse'] for x in z['runs']])),
                       "nls_q_mse":float(np.mean([x['nls_heldout_q_mse'] for x in z['runs']])),
                       "rejected_rows_mean":float(np.mean([x['rejected_rows'] for x in z['runs']]))}
                      for z in noise],
             "missing_interaction_first_seed":out['missing_interaction'][0]}
    print(json.dumps(summary,indent=2,allow_nan=False))


if __name__ == '__main__':
    main()
