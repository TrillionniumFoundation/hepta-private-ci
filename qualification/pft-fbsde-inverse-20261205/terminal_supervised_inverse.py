#!/usr/bin/env python3
"""External terminal labels -> restricted first-hit parameter learning.

Main task: a fixed external logistic teacher, not the fitted passage formula,
generates independent Bernoulli labels. A separate correctly specified task
samples hitting times and exponential deadlines without evaluating oracle q.
All clients share six fixed drift features and known variance/distance/discount.
No LLM, real WAN, production Hepta, or cloud reproduction is claimed.
"""

import argparse
import hashlib
import json
import os
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import least_squares, linprog, minimize
from scipy.special import expit
from scipy.stats import beta as beta_distribution


VARIANCE, DISTANCE, DISCOUNT = 0.45, 0.8, 0.7
RIDGE, ALPHA = 1e-8, 0.05
COUNTS = (8, 12, 20, 24)
TRUTH = np.array([0.8, 0.15, -0.12, 0.06, 0.08, -0.04])


def features(x):
    u, v = x[:, 0], x[:, 1]
    return np.column_stack([np.ones(len(x)), u, v, u*u, u*v, v*v])


def external_probability(x):
    """External target; neither calls q nor contains its drift parameters."""
    u, v = x[:, 0], x[:, 1]
    return expit(0.3 + u - 0.7*v + 1.2*np.sin(3*u)*np.sin(2*v))


def log_q_and_derivative(phi, parameters):
    mu = phi @ parameters
    root = np.hypot(mu, np.sqrt(2*DISCOUNT*VARIANCE))
    rate = np.empty_like(mu)
    positive = mu > 0
    rate[positive] = 2*DISCOUNT/(root[positive]+mu[positive])
    rate[~positive] = (root[~positive]-mu[~positive])/VARIANCE
    return -DISTANCE*rate, DISTANCE*rate/root


def log_one_minus_exp(z):
    out = np.empty_like(z)
    far = z < -np.log(2.0)
    out[far] = np.log1p(-np.exp(z[far]))
    out[~far] = np.log(-np.expm1(z[~far]))
    return out


def inverse_mu(p):
    a = -np.log(p)/DISTANCE
    return DISCOUNT/a - 0.5*VARIANCE*a


def inverse_derivative(p):
    a = -np.log(p)/DISTANCE
    return (DISCOUNT/a**2 + 0.5*VARIANCE)/(DISTANCE*p)


def contexts(seed, axes=False):
    rng = np.random.default_rng(1000+seed)
    xx, owners = [], []
    for owner, count in enumerate(COUNTS):
        if axes:
            x = np.zeros((count, 2))
            coordinate = 0 if owner < 2 else 1
            x[:, coordinate] = rng.uniform(-1, 1, count)
        else:
            u = rng.uniform(-1, 0, count) if owner < 2 else rng.uniform(0, 1, count)
            v = rng.uniform(-1, 0, count) if owner % 2 == 0 else rng.uniform(0, 1, count)
            x = np.column_stack([u, v])
        xx.append(x)
        owners.extend([owner]*count)
    return np.vstack(xx), np.array(owners)


def observed_counts(phi, true_p, repeats, rng, kind, parameters=TRUTH):
    if kind == "external":
        return rng.binomial(repeats, true_p)
    # Exact first-passage-time sampling; no analytic q enters label generation.
    mu = phi @ parameters
    assert np.all(mu > 0)
    tau = rng.wald(DISTANCE/mu[:, None], DISTANCE**2/VARIANCE,
                   size=(len(phi), repeats))
    deadline = rng.exponential(1/DISCOUNT, size=tau.shape)
    return np.sum(tau <= deadline, axis=1)


def distributed_linear(phi, target_mu, weights, owners):
    grams, crosses, totals = [], [], []
    for owner in range(4):
        mask = owners == owner
        a = phi[mask]*np.sqrt(weights[mask, None])
        b = target_mu[mask]*np.sqrt(weights[mask])
        grams.append(a.T@a)
        crosses.append(a.T@b)
        totals.append(float(weights[mask].sum()))
    total = sum(totals)
    gram, cross = sum(grams), sum(crosses)
    parameters = np.linalg.solve(gram + total*RIDGE*np.eye(phi.shape[1]), cross)
    # Independent stacked augmented-SVD check, not the same normal equation.
    a = phi*np.sqrt(weights[:, None]/total)
    b = target_mu*np.sqrt(weights/total)
    reference = np.linalg.lstsq(np.vstack([a, np.sqrt(RIDGE)*np.eye(phi.shape[1])]),
                               np.r_[b, np.zeros(phi.shape[1])], rcond=None)[0]
    difference = float(np.max(np.abs(parameters-reference)))
    assert difference < 1e-8
    return parameters, difference


def supervised_fits(phi, successes, repeats, owners, true_p):
    frequency = successes/repeats
    smoothed = (successes+0.5)/(repeats+1.0)
    target_mu = inverse_mu(smoothed)
    methods, records = {}, {}
    for name, weights in [
        ("frequency_inverse", np.full(len(phi), float(repeats))),
        ("precision_weighted_inverse", repeats/(inverse_derivative(smoothed)**2*smoothed*(1-smoothed))),
    ]:
        begin = time.perf_counter()
        parameters, difference = distributed_linear(phi, target_mu, weights, owners)
        methods[name] = parameters
        records[name] = {"seconds":time.perf_counter()-begin,
                         "aggregate_vs_augmented_svd_max_difference":difference,
                         "uses_privileged_teacher_probability":False}
    # Privileged diagnostic only. This branch's true_p is unavailable to the
    # supervised algorithms; its loss is not a guaranteed lower bound.
    begin = time.perf_counter()
    methods["oracle_probability_inverse"], difference = distributed_linear(
        phi, inverse_mu(true_p), np.ones(len(phi)), owners)
    records["oracle_probability_inverse"] = {
        "seconds":time.perf_counter()-begin,
        "aggregate_vs_augmented_svd_max_difference":difference,
        "uses_privileged_teacher_probability":True}
    # Both numerical baselines independently start at zero, with the same weak
    # coefficient penalty; they do not warm-start from an inverse fit.
    n = len(phi)
    def nls_residual(z):
        logq, _ = log_q_and_derivative(phi, z)
        return np.r_[(np.exp(logq)-frequency)/np.sqrt(n), np.sqrt(RIDGE)*z]
    def nls_jacobian(z):
        logq, derivative = log_q_and_derivative(phi, z)
        return np.vstack([phi*(np.exp(logq)*derivative)[:, None]/np.sqrt(n),
                          np.sqrt(RIDGE)*np.eye(phi.shape[1])])
    begin = time.perf_counter()
    nls = least_squares(nls_residual, np.zeros(phi.shape[1]), jac=nls_jacobian,
                        max_nfev=300, ftol=1e-11, xtol=1e-11, gtol=1e-9)
    methods["forward_nls"] = nls.x
    records["forward_nls"] = {"seconds":time.perf_counter()-begin,
                              "success":bool(nls.success), "nfev":int(nls.nfev),
                              "uses_privileged_teacher_probability":False}
    def bce_objective(z):
        logq, derivative = log_q_and_derivative(phi, z)
        logfail = log_one_minus_exp(logq)
        q = np.exp(logq)
        loss = np.mean(-frequency*logq-(1-frequency)*logfail)+RIDGE*(z@z)
        gradient = phi.T@((q-frequency)/(-np.expm1(logq))*derivative)/n+2*RIDGE*z
        return float(loss), gradient
    begin = time.perf_counter()
    bce = minimize(bce_objective, np.zeros(phi.shape[1]), jac=True,
                   method="L-BFGS-B", options={"maxiter":500,"ftol":1e-12,"gtol":1e-8})
    methods["forward_bce"] = bce.x
    records["forward_bce"] = {"seconds":time.perf_counter()-begin,
                              "success":bool(bce.success), "nfev":int(bce.nfev),
                              "uses_privileged_teacher_probability":False}
    return methods, records


def simultaneous_intervals(successes, repeats):
    # Conditional on the fixed contexts: each two-sided interval has error
    # alpha/N, so Bonferroni gives >=1-alpha simultaneous coverage per dataset.
    tail = ALPHA/(2*len(successes))
    lower, upper = np.zeros(len(successes)), np.ones(len(successes))
    mask = successes > 0
    lower[mask] = beta_distribution.ppf(tail, successes[mask], repeats-successes[mask]+1)
    mask = successes < repeats
    upper[mask] = beta_distribution.ppf(1-tail, successes[mask]+1, repeats-successes[mask])
    return lower, upper


def interval_check(phi, successes, repeats, true_p, true_parameters=None):
    lower, upper = simultaneous_intervals(successes, repeats)
    rows, rhs = [], []
    for f, lo, hi in zip(phi, lower, upper):
        if hi < 1:
            rows.append(f)
            rhs.append(float(inverse_mu(np.array([hi]))[0]))
        if lo > 0:
            rows.append(-f)
            rhs.append(float(-inverse_mu(np.array([lo]))[0]))
    a, b = np.array(rows).reshape((-1, phi.shape[1])), np.array(rhs)
    fit = linprog(np.zeros(phi.shape[1]), A_ub=a, b_ub=b,
                  bounds=[(None,None)]*phi.shape[1], method="highs")
    feasible = True if fit.success else False if fit.status == 2 else None
    covered = bool(np.all((true_p >= lower-1e-12)&(true_p <= upper+1e-12)))
    result = {"method":"Clopper-Pearson with Bonferroni", "alpha":ALPHA,
              "per_tail_probability":ALPHA/(2*len(phi)),
              "probability_intervals_simultaneously_cover_teacher":covered,
              "linear_drift_family_feasible":feasible, "solver_status":int(fit.status),
              "mean_probability_interval_width":float(np.mean(upper-lower)),
              "inequality_count":len(b)}
    if true_parameters is not None:
        violation = float(np.maximum(a@true_parameters-b,0).max(initial=0.0))
        result["true_parameters_satisfy_original_inequalities"] = violation <= 1e-10
        result["true_parameter_max_inequality_violation"] = violation
        if covered:
            assert violation <= 1e-9
    return result


def evaluate(phi, true_p, labels, parameters, true_parameters=None):
    logq, _ = log_q_and_derivative(phi, parameters)
    logfail = log_one_minus_exp(logq)
    entropy = np.mean(-true_p*np.log(true_p)-(1-true_p)*np.log1p(-true_p))
    expected = np.mean(-true_p*logq-(1-true_p)*logfail)
    result = {"probability_mse":float(np.mean((np.exp(logq)-true_p)**2)),
              "expected_logloss":float(expected),
              "excess_expected_logloss_over_teacher_entropy":float(expected-entropy),
              "independent_binary_holdout_logloss":float(np.mean(-labels*logq-(1-labels)*logfail))}
    if true_parameters is not None:
        result["parameter_relative_error"] = float(np.linalg.norm(parameters-true_parameters)/np.linalg.norm(true_parameters))
        result["heldout_drift_rmse"] = float(np.sqrt(np.mean((phi@(parameters-true_parameters))**2)))
    return result


def run_case(seed, repeats, kind):
    x, owners = contexts(seed)
    phi = features(x)
    true_p = external_probability(x) if kind == "external" else np.exp(log_q_and_derivative(phi,TRUTH)[0])
    rng = np.random.default_rng((100000 if kind=="external" else 200000)+seed*10000+repeats)
    begin = time.perf_counter()
    successes = observed_counts(phi,true_p,repeats,rng,kind)
    acquisition_seconds = time.perf_counter()-begin
    test_rng = np.random.default_rng(900000+seed)
    test_x = test_rng.uniform(-1,1,(4096,2))
    test_phi = features(test_x)
    test_p = external_probability(test_x) if kind=="external" else np.exp(log_q_and_derivative(test_phi,TRUTH)[0])
    test_labels = test_rng.binomial(1,test_p)
    methods, records = supervised_fits(phi,successes,repeats,owners,true_p)
    for name, parameters in methods.items():
        records[name].update(evaluate(test_phi,test_p,test_labels,parameters,TRUTH if kind=="specified_process" else None))
    return {"seed":seed,"task":kind,"repeats_per_context":repeats,
            "distinct_contexts":len(phi),"total_binary_training_labels":len(phi)*repeats,
            "common_feature_dimension":phi.shape[1],"observed_feature_rank":int(np.linalg.matrix_rank(phi)),
            "zero_or_one_raw_frequencies":int(np.sum((successes==0)|(successes==repeats))),
            "label_acquisition_seconds":acquisition_seconds,"methods":records,
            "intervals":interval_check(phi,successes,repeats,true_p,TRUTH if kind=="specified_process" else None)}


def high_information_misspecification(seed):
    x, _ = contexts(seed)
    phi, true_p = features(x), external_probability(x)
    repeats = 4096
    k = np.random.default_rng(600000+seed).binomial(repeats,true_p)
    return {"seed":seed,"repeats_per_context":repeats,
            "total_binary_training_labels":len(phi)*repeats,
            **interval_check(phi,k,repeats,true_p)}


def low_rank_case(seed):
    x, _ = contexts(seed,axes=True)
    phi = features(x)
    first, second = TRUTH.copy(), TRUTH.copy()
    first[4], second[4] = 0.35, -0.35
    q1, q2 = np.exp(log_q_and_derivative(phi,first)[0]), np.exp(log_q_and_derivative(phi,second)[0])
    # Independent observations cannot distinguish two processes having the same
    # conditional terminal-label law on every observed context.
    k = observed_counts(phi,q1,256,np.random.default_rng(710000+seed),"specified_process",first)
    test_x = np.random.default_rng(720000+seed).uniform(-1,1,(4096,2))
    test_phi = features(test_x)
    test_q1, test_q2 = np.exp(log_q_and_derivative(test_phi,first)[0]), np.exp(log_q_and_derivative(test_phi,second)[0])
    return {"seed":seed,"rank":int(np.linalg.matrix_rank(phi)),"unknown_coefficients":phi.shape[1],
            "unobserved_interaction_column_all_zero":bool(np.all(phi[:,4]==0)),
            "maximum_observed_probability_difference":float(np.max(np.abs(q1-q2))),
            "unobserved_joint_context_probability_mse_between_models":float(np.mean((test_q1-test_q2)**2)),
            "binary_labels_sampled":int(len(phi)*256),"sampled_success_count":int(k.sum()),
            "interpretation":"Rank-5 observation law cannot identify the sixth interaction coefficient even with infinitely many repetitions."}


def descriptive(values):
    a = np.array(values,dtype=float)
    return {"mean":float(a.mean()),"std_across_seeds":float(a.std(ddof=1)) if len(a)>1 else 0.0,
            "min":float(a.min()),"max":float(a.max())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds",type=int,default=20)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("terminal_supervised_results.json"))
    args = parser.parse_args()
    if args.seeds < 2:
        raise ValueError("at least two seeds required")
    start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    runs = []
    for kind, repetitions in [("external",[1,16,256]),("specified_process",[16,256,2048])]:
        for repeats in repetitions:
            runs.extend(run_case(seed,repeats,kind) for seed in range(args.seeds))
    large = [high_information_misspecification(s) for s in range(args.seeds)]
    low_rank = [low_rank_case(s) for s in range(args.seeds)]
    summary = []
    for kind, repetitions in [("external",[1,16,256]),("specified_process",[16,256,2048])]:
        for repeats in repetitions:
            rows = [r for r in runs if r["task"]==kind and r["repeats_per_context"]==repeats]
            methods = {}
            for name in rows[0]["methods"]:
                keys = ["probability_mse","expected_logloss","excess_expected_logloss_over_teacher_entropy",
                        "independent_binary_holdout_logloss","seconds"]
                if kind == "specified_process":
                    keys += ["parameter_relative_error","heldout_drift_rmse"]
                methods[name] = {k:descriptive([r["methods"][name][k] for r in rows]) for k in keys}
                if "success" in rows[0]["methods"][name]:
                    methods[name]["optimizer_successes"] = sum(r["methods"][name]["success"] for r in rows)
            summary.append({"task":kind,"repeats_per_context":repeats,
                            "total_binary_labels_per_run":64*repeats,"methods":methods,
                            "simultaneous_interval_coverage_count":sum(r["intervals"]["probability_intervals_simultaneously_cover_teacher"] for r in rows),
                            "family_infeasible_count":sum(r["intervals"]["linear_drift_family_feasible"] is False for r in rows),
                            "mean_invalid_raw_frequency_contexts":float(np.mean([r["zero_or_one_raw_frequencies"] for r in rows]))})
    result = {
        "scope":"Synthetic supervised bridge with logical clients and shared six-dimensional drift prior; local execution only, not cloud/WAN/LLM validation.",
        "metadata":{"started_utc":started,"ended_utc":datetime.now(timezone.utc).isoformat(),
                    "wall_seconds":time.perf_counter()-start,"python":platform.python_version(),
                    "numpy":np.__version__,"scipy":scipy.__version__,"seeds":args.seeds,
                    "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "thread_env":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}},
        "shared_prior":{"features":["1","u","v","u^2","u*v","v^2"],"known_variance":VARIANCE,
                        "known_distance":DISTANCE,"known_discount":DISCOUNT,"coefficient_ridge":RIDGE,
                        "client_distinct_context_counts":list(COUNTS),"same_feature_basis_required":True},
        "supervision":{"single_binary_labels_not_exact_probabilities":True,
                       "raw_label_zero_inverse":"negative infinity","raw_label_one_inverse":"positive infinity",
                       "frequency_smoothing":"(successes+0.5)/(repetitions+1), explicit Jeffreys pseudocount",
                       "oracle_probability_branch":"privileged diagnostic, unavailable from input-only or one target label; not a guaranteed lower bound",
                       "correct_process_generator":"inverse-Gaussian hitting time versus independent exponential deadline; no q in label generation"},
        "confidence_contract":{"method":"exact binomial Clopper-Pearson with Bonferroni",
                               "familywise_alpha_per_fixed_context_dataset":ALPHA,"contexts":64,
                               "per_tail_error":ALPHA/128,"applies_across_all_seeds_simultaneously":False},
        "summary":summary,"runs":runs,"high_information_misspecification":large,"low_rank_cases":low_rank,
        "high_information_summary":{"simultaneous_coverage_count":sum(r["probability_intervals_simultaneously_cover_teacher"] for r in large),
                                    "infeasible_count":sum(r["linear_drift_family_feasible"] is False for r in large)},
        "limitations":["Known common feature basis, variance, boundary distance, and discount are strong prior information.",
                       "Repeated contexts provide statistical estimates; one output does not reveal a conditional expectation.",
                       "External logistic task has no true six-dimensional passage-parameter vector to recover.",
                       "Precision weighting uses a plug-in delta approximation; smoothing and transformation can cause bias.",
                       "NLS and BCE optimize different losses and are numerical local solutions, not certified global optima.",
                       "The tiny common ridge coefficient has different relative scales under different losses.",
                       "Oracle probability inverse uses privileged probabilities only as a separately marked diagnostic.",
                       "Model/data acquisition and label costs cannot be replaced by solver timing.",
                       "No cloud reproduction, external user dataset, natural language task, actual Hepta checkpoint, privacy, consensus, or WAN protocol is included."]}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    compact = [{"task":r["task"],"repeats":r["repeats_per_context"],
                "probability_mse":{k:v["probability_mse"]["mean"] for k,v in r["methods"].items()},
                "excess_expected_logloss":{k:v["excess_expected_logloss_over_teacher_entropy"]["mean"] for k,v in r["methods"].items()},
                "coverage_count":r["simultaneous_interval_coverage_count"],"infeasible_count":r["family_infeasible_count"]} for r in summary]
    print(json.dumps({"output":str(args.output),"metadata":result["metadata"],"summary":compact,
                      "high_information_summary":result["high_information_summary"]},indent=2))


if __name__ == "__main__":
    main()
