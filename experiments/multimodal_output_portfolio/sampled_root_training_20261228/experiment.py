"""Predetermined bounded toy qualification; no natural generation claims."""
from pathlib import Path
import hashlib
import json
import math
import platform
import time
import numpy as np
from sampled_root import (BernoulliSequence, default_survival, estimate_root,
                          observations, reciprocal_moments, rr_root_gradient)


def describe(values, truth=None):
    values = np.asarray(values, dtype=float)
    result = {"mean": float(values.mean()), "sd": float(values.std(ddof=1)),
              "standard_error": float(values.std(ddof=1)/math.sqrt(len(values))),
              "minimum": float(values.min()), "maximum": float(values.max())}
    if truth is not None:
        result.update(truth=float(truth), mean_minus_truth=float(values.mean()-truth),
                      rmse=float(np.sqrt(np.mean((values-truth)**2))))
    return result


def ratio_experiment(horizon, seed, repeats=512):
    model = BernoulliSequence(.4, horizon, 1.5)
    q, fields = model.count_law()
    q = q/q.sum()  # Normalize only the floating-point analytic binomial oracle.
    weights, h, radius = observations(*fields, model.eta, 0., 1., .125, float(horizon))
    h = h[:, 0]
    truth = model.exact()
    numerator = weights*h
    pair_estimates = (numerator[:, None]+numerator[None, :])/(weights[:, None]+weights[None, :])
    n1, n2 = float(q @ h), float(q @ pair_estimates @ q)
    out = {"horizon": horizon, "theta": .4, "eta": 1.5,
           "underlying_action_sequences_per_context": str(2**horizon), "oracle": truth,
           "exact_n1_gradient_expectation": n1, "exact_n1_bias": n1-truth['root_gradient'],
           "exact_n2_gradient_expectation": n2, "exact_n2_bias": n2-truth['root_gradient'],
           "omit_score_population_gradient": float((q*weights) @ fields[1][:, 0]/truth['partition']),
           "omit_pathwise_population_gradient": float((q*weights) @ fields[2][:, 0]/(model.eta*truth['partition'])),
           "sample_size_conditions": []}
    rng = np.random.default_rng(seed)
    for batch in (1, 8, 64, 512, 4096):
        z, dz, gradient, loss, bound, ess = [], [], [], [], [], []
        for _ in range(repeats):
            result = estimate_root(*model.draw(rng, batch), model.eta, 0., 1., .125, float(horizon))
            z.append(result['shifted_partition']); dz.append(result['shifted_partition_gradient'][0])
            gradient.append(result['root_gradient'][0]); loss.append(result['sample_root_loss'])
            bound.append(result['error_bound']); ess.append(result['weight_ess_diagnostic'])
        gradient = np.asarray(gradient)
        out['sample_size_conditions'].append({
            "batch": batch, "repeats": repeats,
            "partition": describe(z, truth['partition']),
            "partition_gradient": describe(dz, truth['partition_gradient']),
            "root_gradient": describe(gradient, truth['root_gradient']),
            "sample_root_loss": describe(loss, truth['root_loss']),
            "finite_bound": describe(bound), "weight_ess_diagnostic": describe(ess),
            "fixed_batch_bound_violations": int(np.sum(np.abs(gradient-truth['root_gradient']) > np.asarray(bound))),
            "probability_budget": .05,
            "note": ".05 is per fresh batch, not simultaneous over repetitions/conditions"})
    return out


def roulette_experiment(seed=281303, repeats=8192):
    model = BernoulliSequence(.4, 64, 1.5)
    q, fields = model.count_law(); q = q/q.sum()
    weights, h, c = observations(*fields, model.eta, 0., 1., .125, 64.)
    rho = default_survival(c)
    a = float(q @ (1-weights/c))
    b = float(q @ (1-weights/c)**2)
    numerator = weights*h[:, 0]
    mean_a = float(q @ numerator)
    var_a = float(q @ (numerator-mean_a)**2)
    truth = model.exact()
    result = {"repeats": repeats, "c": c, "rho": rho, "mean_u": a, "second_moment_u": b,
              "root_gradient": truth['root_gradient'], "conditions": []}
    rng = np.random.default_rng(seed)
    for numerator_samples, cap in ((1, None), (8, None), (8, 2)):
        moments = reciprocal_moments(a, b, c, rho, cap)
        expected_g = mean_a*moments['mean']
        expected_second_g = (mean_a**2+var_a/numerator_samples)*moments['second_moment']
        gradients, reciprocals, work, raw_depth = [], [], [], []
        for _ in range(repeats):
            value = rr_root_gradient(model.draw, rng, model.eta, 0., 1., .125, 64.,
                                     c=c, rho=rho, cap=cap, numerator_samples=numerator_samples)
            gradients.append(value['root_gradient'][0]); reciprocals.append(value['reciprocal'])
            work.append(value['trajectory_draws']); raw_depth.append(value['raw_depth'])
        result['conditions'].append({
            "numerator_samples": numerator_samples, "hard_cap": cap,
            "real_arithmetic_unbiased_profile": cap is None,
            "expected_gradient": expected_g, "exact_cap_bias": expected_g-truth['root_gradient'],
            "exact_second_moment_gradient": expected_second_g,
            "exact_standard_deviation_gradient": math.sqrt(max(0., expected_second_g-expected_g**2)),
            "expected_trajectory_draws": numerator_samples+moments['expected_series_draws'],
            "gradient": describe(gradients, expected_g),
            "reciprocal": describe(reciprocals, moments['mean']),
            "trajectory_draws": describe(work), "maximum_raw_depth": max(raw_depth),
            "hard_cap_activated": None if cap is None else sum(n>cap for n in raw_depth),
            "note": "All repetitions kept. Finite arithmetic evidence does not prove machine-unbiasedness."})
    return result


def training_experiment():
    runs = []
    for mode in ('full_score_and_pathwise', 'omit_score_ablation'):
        for seed in (281311, 281312, 281313, 281314):
            rng = np.random.default_rng(seed)
            theta, losses, gradients = .4, [], []
            for step in range(61):
                model = BernoulliSequence(theta, 64, 1.5)
                losses.append(model.exact()['root_loss'])
                if step == 60:
                    break
                fields = model.draw(rng, 2048)
                if mode == 'omit_score_ablation':
                    fields = (fields[0], fields[1], np.zeros_like(fields[2]))
                result = estimate_root(*fields, 1.5, 0., 1., .125, 64.)
                gradient = float(result['root_gradient'][0])
                gradients.append(gradient)
                theta = float(np.clip(theta-.5*gradient, -3., 3.))
            runs.append({"mode": mode, "seed": seed, "updates": 60, "batch": 2048,
                         "learning_rate": .5, "projection": [-3., 3.],
                         "initial_theta": .4, "final_theta": theta,
                         "exact_initial_root_loss": losses[0], "exact_final_root_loss": losses[-1],
                         "exact_loss_improvement": losses[0]-losses[-1],
                         "updates_increasing_exact_loss": int(np.sum(np.diff(losses)>0)),
                         "exact_loss_trace": losses, "gradient_trace": gradients})
    return {"scope": "Synthetic sufficient-statistic toy only; no large-model convergence claim", "runs": runs}


def main():
    started = time.perf_counter()
    result = {"protocol": "sampled-root-training-v1", "source_base_sha": "dcf21de7635ae7f295f87748bee040bc49f62bd5",
              "input_law": {"contexts": [-.8, .6], "probabilities": [.3, .7], "fixed": True},
              "cost_bounds": [0., 1.], "pathwise_bound": .125,
              "sampling": "Fresh on-policy binomial sufficient statistics, not natural decoder calls",
              "sources_sha256": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                                 for name in ('sampled_root.py', 'test_sampled_root.py', 'experiment.py')},
              "runtime": {"python": platform.python_version(), "numpy": np.__version__},
              "ratio_conditions": [ratio_experiment(h, 281300+i) for i, h in enumerate((4, 64, 256))],
              "roulette": roulette_experiment(), "training": training_experiment()}
    result['elapsed_seconds'] = time.perf_counter()-started
    Path('results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({"elapsed_seconds": result['elapsed_seconds'], "ratio_conditions": 15,
                      "roulette_conditions": 3, "training_runs": 8, "result": "results.json"}))


if __name__ == '__main__':
    main()
