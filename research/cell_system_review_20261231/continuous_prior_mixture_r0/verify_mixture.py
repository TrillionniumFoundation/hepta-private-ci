"""One bounded exact continuous-mixture calculation with an independent oracle."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import time

import bernstein_prior as prior
from path_integral_oracle import enumerate_component_statistics


def encode(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


def rejected(call):
    try:
        call()
    except ValueError as error:
        return str(error)
    raise AssertionError("expected rejection")


def run():
    started = time.monotonic()
    protocol = json.loads(Path("PROTOCOL_R0.json").read_text())
    prior.initialize(protocol["dependency"]["sha256"])
    weights = {
        "uniform": (F(1, 4),) * 4,
        "forward": (F(1, 10), F(2, 10), F(3, 10), F(4, 10)),
        "diagonal": (F(4, 10), F(1, 10), F(1, 10), F(4, 10)),
    }
    states, components, oracle, full_rows = {}, {}, {}, []
    evidence_sums = {(name, length): F() for name in weights for length in range(7)}
    component_evidence_sums = {(i, length): F() for i in range(4) for length in range(7)}
    path_visits, component_scalar_comparisons = 0, 0
    for length in range(7):
        for history in product((-1, 1), repeat=length):
            state = prior.count.replay(history, horizon=6)
            calculated = prior.component_statistics(state)
            expected, visited = enumerate_component_statistics(history)
            assert calculated == expected
            path_visits += visited
            component_scalar_comparisons += sum(len(row) for row in calculated)
            states[history], components[history], oracle[history] = state, calculated, expected
            for i, row in enumerate(calculated):
                assert row["evidence"] > 0
                component_evidence_sums[i, length] += row["evidence"]
            models = {}
            for name, w in weights.items():
                value = prior.evaluate_components(calculated, w, length)
                assert sum(value["component_posterior"]) == 1
                evidence_sums[name, length] += value["evidence"]
                models[name] = value
            old = prior.count.summary(state)
            assert all(models["uniform"][key] == value for key, value in old.items())
            full_rows.append({"history": history, "component_statistics": calculated,
                              "mixture_summaries": models})
    assert all(value == 1 for value in evidence_sums.values())
    assert all(value == 1 for value in component_evidence_sums.values())

    score_rows, mean_rows, derivative_comparisons = [], [], 0
    for length in range(6):
        for history in product((-1, 1), repeat=length):
            for name, w in weights.items():
                before = prior.evaluate_components(components[history], w, length)
                mean = [F()] * 4
                for observation in (-1, 1):
                    following = history + (observation,)
                    after = prior.evaluate_components(components[following], w, length + 1)
                    score = prior.score(before, after)
                    q = after["evidence"] / before["evidence"]
                    assert q == (before["forecast_plus"] if observation == 1 else 1 - before["forecast_plus"])
                    assert sum(score) == 0 and max(abs(g) for g in score) <= 1
                    assert sum(abs(g) for g in score) <= 2
                    independent = []
                    for k in range(4):
                        dw = tuple(wi * ((1 if i == k else 0) - w[k]) for i, wi in enumerate(w))
                        old_z = sum(wi * ci["evidence"] for wi, ci in zip(w, oracle[history]))
                        new_z = sum(wi * ci["evidence"] for wi, ci in zip(w, oracle[following]))
                        old_dz = sum(di * ci["evidence"] for di, ci in zip(dw, oracle[history]))
                        new_dz = sum(di * ci["evidence"] for di, ci in zip(dw, oracle[following]))
                        derivative = old_dz / old_z - new_dz / new_z
                        assert derivative == score[k]
                        derivative_comparisons += 1
                        independent.append(derivative)
                        mean[k] += q * score[k]
                    score_rows.append({"model": name, "history": history, "observation": observation,
                                       "probability": q, "score": score, "independent_path_integral_score": independent})
                assert mean == [F()] * 4
                mean_rows.append({"model": name, "history": history, "conditional_mean": mean})

    density_rows, ratio_checks = [], 0
    for u, v in product((F(), F(1, 4), F(1, 2), F(3, 4), F(1)), repeat=2):
        p, h = (1 + u) / 2, v / 2
        values = {name: prior.density(w, p, h) for name, w in weights.items()}
        assert values["uniform"] == 1
        for name, value in values.items():
            assert 4 * min(weights[name]) <= value <= 4 * max(weights[name])
        for old_name, old in weights.items():
            for new_name, new in weights.items():
                ratios = tuple(n / o for n, o in zip(new, old))
                actual = values[new_name] / values[old_name]
                assert min(ratios) <= actual <= max(ratios)
                ratio_checks += 1
        density_rows.append({"u": u, "v": v, "densities_relative_to_uniform": values})
    covariance = {}
    for name, w in weights.items():
        s = prior.evaluate_components(components[()], w, 0)
        actual = s["ph"] - s["p"] * s["h"]
        expected = (w[0] * w[3] - w[1] * w[2]) / 36
        assert actual == expected
        covariance[name] = {"p": s["p"], "h": s["h"], "ph": s["ph"], "covariance": actual}
    assert covariance["uniform"]["covariance"] == 0
    assert covariance["forward"]["covariance"] == F(-1, 1800)
    assert covariance["diagonal"]["covariance"] == F(1, 240)
    rejections = {
        "zero_weight_finite_logit": rejected(lambda: prior.validate_weights((F(), F(1, 3), F(1, 3), F(1, 3)))),
        "unnormalized_weights": rejected(lambda: prior.validate_weights((F(1, 3),) * 4)),
        "outside_domain": rejected(lambda: prior.density(weights["uniform"], F(1, 4), F(1, 4))),
        "reference_horizon": rejected(lambda: prior.component_statistics(prior.count.replay((1,) * 7))),
    }
    checks = ["all_component_statistics_equal_independent_hidden_paths_and_power_integrals",
              "four_component_priors_normalized", "all_observation_laws_normalized",
              "uniform_mixture_recovers_original_uniform_prior_summaries",
              "mixture_logit_scores_equal_independent_likelihood_derivatives",
              "predictive_moments_equal_successor_evidence_ratios",
              "score_zero_sum_bounds_and_model_conditional_mean",
              "positive_density_bounds_on_frozen_grid", "density_ratio_bounds_on_frozen_grid",
              "positive_zero_negative_prior_covariance_formula", "invalid_inputs_rejected"]
    result = {
        "schema": "hepta.continuous-prior-mixture.exact-reference.r0", "status": "passed",
        "scope": "Finite exact continuous-prior and score reference; no native quadrature or learned performance qualification.",
        "checks": checks, "summary_check_count": len(checks), "weights": weights,
        "history_count_through_six": len(full_rows), "component_scalar_comparisons": component_scalar_comparisons,
        "independent_hidden_path_visits_including_initial_signs": path_visits,
        "component_observation_normalizations": len(component_evidence_sums),
        "mixture_observation_normalizations": len(evidence_sums),
        "next_observation_score_cases": len(score_rows), "independent_score_coordinates": derivative_comparisons,
        "conditional_mean_cases": len(mean_rows), "density_grid_points": len(density_rows),
        "density_ratio_checks": ratio_checks, "history_rows": full_rows,
        "score_rows": score_rows, "conditional_mean_rows": mean_rows,
        "density_grid": density_rows, "initial_covariances": covariance, "rejections": rejections,
        "quadrature_degree_analysis_only": {"T": 64, "prior_degrees": [1, 1],
            "sufficient_target_integrand_degrees": [66, 65], "proposed_orders": [34, 33],
            "gauss_degree_capacity": [67, 65], "nodes": 1122, "previous_nodes": 1089,
            "Gauss_F64_HIA_executions": 0},
        "source_sha256": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                          for name in ("bernstein_prior.py", "path_integral_oracle.py", "verify_mixture.py")},
        "dependency_sha256": protocol["dependency"]["sha256"],
        "random_draws": 0, "scientific_samples": 0, "HIA_native_calls": 0,
        "owner_adoptions": 0, "trained_weight_updates": 0,
        "wall_seconds_before_result": time.monotonic() - started,
    }
    Path("RESULT_R0.json").write_text(json.dumps(result,default=encode,sort_keys=True,indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("status", "summary_check_count", "history_count_through_six",
                     "component_scalar_comparisons", "next_observation_score_cases", "independent_score_coordinates",
                     "independent_hidden_path_visits_including_initial_signs")}))


if __name__ == "__main__":
    run()
