"""Fixed original-price drift; learn only a regenerative reset distribution.

All observations are synthetic finite-grid event bins or administrative censor
atoms. The prior price implementations are used unchanged. Grid and truncation
errors are reported separately from analytic price evaluation.
"""
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import expm_multiply, spsolve


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "native_source" / "contract-edit"))
from contract_edit import smooth_contract, prices

SUPPORT = np.array([.15, .40, .65])
TRUTH = np.array([.25, .50, .25])
INPUT = .48
DIFFUSION = .004
REFRACTORY = .05
BIN_WIDTH = .1
ACTIVE_HORIZON = 8.
SEEDS = [65161, 65167, 65171]
TRAIN_COUNT = 8192
HELD_COUNT = 32768


def bernoulli_function(z):
    z = np.asarray(z)
    small = abs(z) < 1e-5
    out = np.empty_like(z)
    q = z[small]
    out[small] = 1 - q / 2 + q*q/12 - q**4/720
    out[~small] = z[~small] / np.expm1(z[~small])
    return out


def make_grid(count, top, cell):
    started = time.perf_counter()
    dx = top / count
    x = dx * np.arange(1, count+1)
    channels = np.array([prices(cell, float(v)) for v in x])
    equity, loss = channels[:, 0], channels[:, 1]
    force = x + .1 * equity + .6 * loss**2 / (loss**2 + .03**2)
    drift = INPUT - force
    peclet = drift * dx / DIFFUSION
    up = DIFFUSION / dx**2 * bernoulli_function(-peclet)
    down = DIFFUSION / dx**2 * bernoulli_function(peclet)
    up[-1] = 0.  # Explicit numerical reflection at the finite upper boundary.
    q = diags((down[1:], -up-down, up[:-1]), (-1, 0, 1), format="csc")
    support_indices = np.rint(SUPPORT / dx).astype(int) - 1
    if np.max(abs(x[support_indices] - SUPPORT)) > 1e-12:
        raise ArithmeticError("reset support is not represented exactly")
    initial = np.zeros((count, len(SUPPORT)))
    initial[support_indices, np.arange(len(SUPPORT))] = 1.
    states = expm_multiply(q.T, initial, start=0, stop=ACTIVE_HORIZON,
                          num=int(round(ACTIVE_HORIZON / BIN_WIDTH))+1,
                          endpoint=True, traceA=float(q.diagonal().sum()))
    survival = states.sum(axis=1)
    categories = np.vstack((survival[:-1] - survival[1:], survival[-1]))
    negative_before_clip = float(min(states.min(), categories.min()))
    if negative_before_clip < -1e-12:
        raise ArithmeticError("negative transition probability")
    categories = np.maximum(categories, 0)
    categories /= categories.sum(axis=0, keepdims=True)
    mean = spsolve(-q, np.ones(count))
    second = spsolve(-q, 2 * mean)
    equity_reward = spsolve(-q, equity)
    loss_reward = spsolve(-q, loss)
    row_residual = q @ np.ones(count)
    expected = np.zeros(count)
    expected[0] = -down[0]
    offdiag_min = float(min(np.min(down), np.min(up[:-1])))
    record = {"count": count, "top": top, "dx": dx,
              "minimum_offdiagonal_rate": offdiag_min,
              "row_sum_killing_error": float(np.max(abs(row_residual-expected))),
              "minimum_transition_probability_before_clip": negative_before_clip,
              "category_column_mass_error": float(np.max(abs(categories.sum(axis=0)-1))),
              "active_mean_by_reset": mean[support_indices].tolist(),
              "active_second_moment_by_reset": second[support_indices].tolist(),
              "equity_reward_by_reset": equity_reward[support_indices].tolist(),
              "loss_reward_by_reset": loss_reward[support_indices].tolist(),
              "mean_equation_max_residual": float(np.max(abs(q @ mean+1))),
              "elapsed_seconds": time.perf_counter()-started}
    return {"q": q, "x": x, "channels": channels, "states": states,
            "categories": categories, "indices": support_indices,
            "means": mean, "seconds": second,
            "equity_reward": equity_reward, "loss_reward": loss_reward,
            "record": record}


def objective_components(category_matrix, counts):
    keep = counts > 0
    f = category_matrix[keep]
    a = counts[keep] / counts.sum()
    offsets = np.log(f.max(axis=1))
    scaled = f / f.max(axis=1, keepdims=True)
    def evaluate(w):
        p = scaled @ w
        if np.any(p <= 0):
            raise FloatingPointError("observed category has zero model mass")
        ratios = scaled / p[:, None]
        loss = float(-a @ (np.log(p) + offsets))
        gradient = -a @ ratios
        hessian = ratios.T @ (a[:, None] * ratios)
        gap = float(gradient @ w - gradient.min())
        return loss, gradient, hessian, gap
    return evaluate, scaled, a


def fit_weights(f, counts):
    evaluate, scaled, a = objective_components(f, counts)
    w = np.full(3, 1/3)
    tangent = np.array([[1., 0.], [0., 1.], [-1., -1.]])
    trace = []
    for iteration in range(201):
        loss, grad, hessian, gap = evaluate(w)
        trace.append([iteration, loss, gap])
        if gap <= 1e-10 or iteration == 200:
            break
        direction = -tangent @ np.linalg.solve(tangent.T @ hessian @ tangent,
                                                tangent.T @ grad)
        if grad @ direction >= 0:
            direction = -w
            direction[np.argmin(grad)] += 1
        negative = direction < 0
        step = min(1., .99 * np.min(-w[negative] / direction[negative]))
        for _ in range(60):
            proposal = w + step * direction
            proposal /= proposal.sum()
            if np.min(proposal) > 0 and evaluate(proposal)[0] <= loss + 1e-4*step*(grad@direction) + 1e-15:
                w = proposal
                break
            step *= .5
        else:
            raise ArithmeticError("Newton descent not resolved")
    em = np.full(3, 1/3)
    for em_iteration in range(10001):
        eloss, eg, _, egap = evaluate(em)
        if egap <= 1e-10 or em_iteration == 10000:
            break
        em *= -eg
        em /= em.sum()
    final = evaluate(w)
    return w, {"weights": w.tolist(), "iterations": iteration,
               "training_nll": final[0], "global_objective_gap": final[3],
               "trace": trace, "em_weights": em.tolist(),
               "em_iterations": em_iteration, "em_global_gap": evaluate(em)[3],
               "em_objective_difference": evaluate(em)[0] - final[0],
               "max_em_weight_difference": float(np.max(abs(w-em)))}


def common_transition(grid, active_time, weights, common_top=1.6):
    index = int(round(active_time/BIN_WIDTH))
    active = grid["states"][index] @ weights
    count = int(round(common_top / .1))
    bins = np.ceil(grid["x"] / .1 - 1e-10).astype(int)-1
    projected = np.bincount(bins, weights=active, minlength=count)
    return np.r_[max(0., 1-active.sum()), projected]


def renewal_values(grid, weights, refractory_channels):
    indices = grid["indices"]
    active_mean = float(weights @ grid["means"][indices])
    active_second = float(weights @ grid["seconds"][indices])
    cycle_mean = REFRACTORY + active_mean
    variance = active_second-active_mean**2
    backward_equity = float((weights @ grid["equity_reward"][indices] +
                             REFRACTORY*refractory_channels[0]) / cycle_mean)
    backward_loss = float((weights @ grid["loss_reward"][indices] +
                           REFRACTORY*refractory_channels[1]) / cycle_mean)
    reset = np.zeros(len(grid["x"]))
    reset[indices] = weights
    occupation = spsolve(-grid["q"].T, reset) / cycle_mean
    ref_mass = REFRACTORY/cycle_mean
    forward_channels = occupation @ grid["channels"] + ref_mass * refractory_channels
    return {"cycle_mean": cycle_mean, "cycle_variance": variance,
            "limiting_rate": 1/cycle_mean,
            "limiting_count_fano": variance/cycle_mean**2,
            "stationary_equity": backward_equity,
            "stationary_loss": backward_loss,
            "stationary_mass_error": abs(float(occupation.sum()+ref_mass)-1),
            "forward_backward_channel_error": float(np.max(abs(forward_channels-[backward_equity,backward_loss]))),
            "minimum_stationary_active_mass": float(occupation.min())}


def tv(p, q):
    return float(.5 * np.abs(p-q).sum())


def compare_grids(a, b):
    p, q = a["categories"] @ TRUTH, b["categories"] @ TRUTH
    mean_a, mean_b = TRUTH @ a["means"][a["indices"]], TRUTH @ b["means"][b["indices"]]
    second_a, second_b = TRUTH @ a["seconds"][a["indices"]], TRUTH @ b["seconds"][b["indices"]]
    return {"from_count": a["record"]["count"], "from_top": a["record"]["top"],
            "to_count": b["record"]["count"], "to_top": b["record"]["top"],
            "event_category_tv": tv(p, q),
            "relative_active_mean_difference": float(abs(mean_a-mean_b)/mean_b),
            "relative_active_second_moment_difference": float(abs(second_a-second_b)/second_b),
            "projected_transition_tv": {str(t): tv(common_transition(a,t,TRUTH),common_transition(b,t,TRUTH))
                                        for t in [1.,3.,6.]}}


def main():
    started = time.perf_counter()
    manifest = json.loads((HERE / "SOURCE_MANIFEST.json").read_text())
    for rel in ['contract-edit/contract_edit.py', 'theory/he_xiong_reference.py']:
        digest = hashlib.sha256((HERE / 'native_source' / rel).read_bytes()).hexdigest()
        if digest != manifest[rel]['sha256']:
            raise ArithmeticError("original price-source identity changed")
    if hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest() != manifest['protocol_sha256']:
        raise ArithmeticError("frozen protocol changed")
    cell, smooth_error = smooth_contract(.6, premium=.08)
    refractory_channels = prices(cell, 0.)
    result = {"kind": "synthetic finite-grid original-price reset-law study",
              "source_manifest": manifest,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "financial_contract": dict(vars(cell.params), boundary=cell.boundary,
                                          smooth_condition_error=smooth_error),
              "neural_extension": {"input": INPUT,"diffusion_coefficient":DIFFUSION,
                    "refractory":REFRACTORY,"support":SUPPORT.tolist(),"truth":TRUTH.tolist()},
              "grid_records": []}
    grids = []
    for count, top in [(130,1.3),(260,1.3),(520,1.3),(640,1.6)]:
        grid = make_grid(count, top, cell)
        grids.append(grid)
        result["grid_records"].append(grid["record"])
        print(json.dumps({"grid_completed": count, "top":top,
                          "elapsed_seconds":grid["record"]["elapsed_seconds"]}), flush=True)
    coarse, fit_grid, reference, extended = grids
    result["discretization"] = {"coarse_to_fit":compare_grids(coarse,fit_grid),
                                 "fit_to_reference":compare_grids(fit_grid,reference),
                                 "upper_boundary":compare_grids(reference,extended)}
    m = reference["means"][reference["indices"]]
    true_m = float(TRUTH@m)
    outer_left = (m[-1]-true_m)/(m[-1]-m[0])
    oracle = np.array([outer_left,0.,1-outer_left])
    if np.any(oracle < 0):
        raise ArithmeticError("oracle rate-matched control not feasible")
    truth_values = renewal_values(reference,TRUTH,refractory_channels)
    oracle_values = renewal_values(reference,oracle,refractory_channels)
    true_categories = reference["categories"] @ TRUTH
    oracle_categories = reference["categories"] @ oracle
    result["truth_renewal"] = truth_values
    result["oracle_rate_matched_control"] = {"weights":oracle.tolist(),
        "renewal":oracle_values,"event_category_tv":tv(true_categories,oracle_categories),
        "projected_transition_tv":{str(t):tv(common_transition(reference,t,TRUTH),
                                               common_transition(reference,t,oracle)) for t in [1.,3.,6.]}}
    observations = {}
    fits = []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        training = rng.choice(len(true_categories),size=TRAIN_COUNT,p=true_categories)
        held = np.random.default_rng(seed+1000).choice(len(true_categories),size=HELD_COUNT,p=true_categories)
        counts = np.bincount(training,minlength=len(true_categories))
        weights, fit = fit_weights(fit_grid["categories"],counts)
        held_counts = np.bincount(held,minlength=len(true_categories))
        fit_pred = fit_grid["categories"] @ weights
        oracle_pred = fit_grid["categories"] @ oracle
        fit_eval = reference["categories"] @ weights
        learned_values = renewal_values(fit_grid,weights,refractory_channels)
        refined_values = renewal_values(reference,weights,refractory_channels)
        held_nll = float(-held_counts @ np.log(fit_pred) / HELD_COUNT)
        oracle_held = float(-held_counts @ np.log(oracle_pred) / HELD_COUNT)
        fit.update(seed=seed,held_nll=held_nll,oracle_held_nll=oracle_held,
                   held_nll_improvement=oracle_held-held_nll,
                   max_weight_error=float(np.max(abs(weights-TRUTH))),
                   event_category_tv=tv(true_categories,fit_pred),renewal=learned_values,
                   refined_renewal=refined_values,
                   reset_only_event_category_tv=tv(true_categories,fit_eval),
                   projected_transition_tv={str(t):tv(common_transition(reference,t,TRUTH),
                                                       common_transition(fit_grid,t,weights)) for t in [1.,3.,6.]},
                   reset_only_projected_transition_tv={str(t):tv(common_transition(reference,t,TRUTH),
                                                       common_transition(reference,t,weights)) for t in [1.,3.,6.]})
        fits.append(fit)
        observations[f"train_{seed}"] = training
        observations[f"held_{seed}"] = held
    result["fits"] = fits
    np.savez_compressed(HERE/'observations.npz',**observations)
    np.savez_compressed(HERE/'kernels.npz',fit_categories=fit_grid['categories'],
                        reference_categories=reference['categories'],
                        reset_means=m,reset_second_moments=reference['seconds'][reference['indices']],
                        price_rewards=np.column_stack((reference['equity_reward'][reference['indices']],
                                                       reference['loss_reward'][reference['indices']])))
    result['observations_sha256'] = hashlib.sha256((HERE/'observations.npz').read_bytes()).hexdigest()
    result['kernels_sha256'] = hashlib.sha256((HERE/'kernels.npz').read_bytes()).hexdigest()
    moment_errors = lambda a,b: abs(a['limiting_count_fano']-b['limiting_count_fano'])
    channels_error = lambda a,b: float(np.linalg.norm([a['stationary_equity']-b['stationary_equity'],
                                                      a['stationary_loss']-b['stationary_loss']]))
    for fit in fits:
        fit['absolute_fano_error'] = moment_errors(fit['renewal'],truth_values)
        fit['stationary_price_l2_error'] = channels_error(fit['renewal'],truth_values)
    result['oracle_rate_matched_control']['absolute_fano_error'] = moment_errors(oracle_values,truth_values)
    result['oracle_rate_matched_control']['stationary_price_l2_error'] = channels_error(oracle_values,truth_values)
    numerical = {
        'kernel_positive_and_mass':all(g['record']['minimum_transition_probability_before_clip']>=-1e-12 and
             g['record']['category_column_mass_error']<=1e-10 for g in grids),
        'optimization_global_gap':all(-1e-11 <= f['global_objective_gap']<=1e-8 for f in fits),
        'em_same_objective':all(abs(f['em_objective_difference'])<=1e-7 for f in fits),
        'forward_backward_rewards':all(d['forward_backward_channel_error']<=1e-10 and d['stationary_mass_error']<=1e-10
                  for d in [truth_values,oracle_values]+[f['renewal'] for f in fits]),
        'oracle_preserves_rate':abs(oracle_values['limiting_rate']/truth_values['limiting_rate']-1)<=1e-12,
        'grid_category_tv':result['discretization']['fit_to_reference']['event_category_tv']<=.005,
        'grid_moments':max(result['discretization']['fit_to_reference']['relative_active_mean_difference'],
                           result['discretization']['fit_to_reference']['relative_active_second_moment_difference'])<=.01,
        'upper_boundary_category_tv':result['discretization']['upper_boundary']['event_category_tv']<=1e-5,
        'upper_boundary_moments':max(result['discretization']['upper_boundary']['relative_active_mean_difference'],
                                     result['discretization']['upper_boundary']['relative_active_second_moment_difference'])<=1e-5}
    result['numerical_checks'] = {k:bool(v) for k,v in numerical.items()}
    result['all_numerical_checks_pass'] = all(numerical.values())
    result['research_endpoints'] = {
        'each_seed_improves_held_nll':all(f['held_nll_improvement']>0 for f in fits),
        'each_seed_reduces_event_category_tv':all(f['event_category_tv']<result['oracle_rate_matched_control']['event_category_tv'] for f in fits),
        'each_seed_reduces_transition_tv_all_times':all(f['projected_transition_tv'][str(t)]<result['oracle_rate_matched_control']['projected_transition_tv'][str(t)] for f in fits for t in [1.,3.,6.]),
        'each_seed_reduces_fano_error':all(f['absolute_fano_error']<result['oracle_rate_matched_control']['absolute_fano_error'] for f in fits),
        'each_seed_reduces_original_price_reward_error':all(f['stationary_price_l2_error']<result['oracle_rate_matched_control']['stationary_price_l2_error'] for f in fits)}
    result['implementation_note'] = ('An initial run evaluated learned weights in the fine reference '
       'generator. This was found inconsistent with the predeclared N=260 primary predictor and '
       'corrected. Both total N=260 prediction error and common-generator reset-only error are now '
       'reported; the initial output is retained in diagnostics. Protocol, observations, force, seeds '
       'and all acceptance thresholds remained fixed.')
    result['elapsed_seconds'] = time.perf_counter()-started
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'all_numerical_checks_pass':result['all_numerical_checks_pass'],
                      'research_endpoints':result['research_endpoints'],
                      'elapsed_seconds':result['elapsed_seconds'],
                      'fits':[{k:f[k] for k in ['seed','weights','global_objective_gap','held_nll_improvement','event_category_tv','absolute_fano_error','stationary_price_l2_error']} for f in fits]},indent=2),flush=True)


if __name__ == '__main__':
    main()

