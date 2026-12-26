from collections import defaultdict
from fractions import Fraction
import math

import numpy as np


def scalar(value):
    return {"display": float(value), "exact": str(value)}


def pooled_metrics(records, labels, summary, eta):
    result = {}
    for law in ("learned", "independent"):
        result[law] = {}
        for label in labels:
            pool = defaultdict(Fraction)
            calls = Fraction()
            for record in records:
                saved = record["laws"][law][label]
                local = {Fraction(value): Fraction(mass) for value, mass in saved["payoff"]}
                assert len(local) == len(saved["payoff"]) and sum(local.values(), Fraction()) == 1
                assert all(-3 <= value <= 1 and mass > 0 for value, mass in local.items())
                mean = sum((value * mass for value, mass in local.items()), Fraction())
                assert mean == Fraction(saved["mean"]) and 1 <= Fraction(saved["calls"]) <= 7
                calls += Fraction(saved["calls"]) / len(records)
                for value, mass in local.items():
                    pool[value] += mass / len(records)
            result[law][label] = summary.metrics(pool, calls, eta)
    return result


def budget(metrics, baseline):
    return {"mean": metrics["mean"] >= baseline["mean"], "risk": metrics["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
            "calls": metrics["calls"] <= baseline["calls"], "NDU_strict": metrics["J"] > baseline["J"]}


def upward_root(value, bits=80):
    scaled = (value.numerator << (2 * bits)) // value.denominator
    root = math.isqrt(scaled)
    upper = Fraction(root + 1, 1 << bits)
    assert upper * upper >= value
    return upper


def inference(records, edited, protocol, summary):
    assert len(records) == protocol["worlds"] and len(edited) == 12
    specifications, columns = [], []
    for law in ("learned", "independent"):
        for baseline in ("e6", "zero159"):
            for label in edited:
                for metric, orientation in (("mean", 1), ("calls", -1)):
                    values = [orientation * (Fraction(record["laws"][law][label][metric]) - Fraction(record["laws"][law][baseline][metric])) for record in records]
                    columns.append(values)
                    specifications.append({"law": law, "baseline": baseline, "label": label, "metric": metric,
                                           "positive_means": "higher expected payoff" if metric == "mean" else "fewer expected calls"})
    assert len(specifications) == 96
    alpha = Fraction(str(protocol["inference"]["family_alpha"]))
    exponential_lower = sum((Fraction(8 ** degree, math.factorial(degree)) for degree in range(21)), Fraction())
    assert exponential_lower > len(specifications) / alpha
    root_upper = upward_root(Fraction(8, 2 * len(records)))
    values = np.array([[float(value) for value in column] for column in columns], dtype=np.float64).T
    generator = np.random.default_rng(protocol["inference"]["bootstrap_seed"])
    repetitions = protocol["inference"]["bootstrap_replicates"]
    draws = np.zeros((repetitions, len(specifications)), dtype=np.float64)
    for domain in protocol["domains"]:
        positions = [position for position, record in enumerate(records) if record["split"] == domain]
        assert len(positions) == protocol["per_domain"]
        weights = generator.multinomial(len(positions), np.full(len(positions), 1 / len(positions)), size=repetitions)
        draws += (weights @ values[positions]) / len(records)
    bounds = np.quantile(draws, [0.025, 0.975], axis=0)
    results = []
    for index, (specification, values_exact) in enumerate(zip(specifications, columns, strict=True)):
        observed = sum(values_exact, Fraction()) / len(records)
        width = 8 if specification["metric"] == "mean" else 12
        radius = width * root_upper
        results.append(dict(specification, empirical=summary.scalar(observed),
            hoeffding_lower=summary.scalar(observed - radius), hoeffding_radius=summary.scalar(radius),
            simultaneous_positive=observed > radius,
            bootstrap_95_percentile=[float(bounds[0, index]), float(bounds[1, index])]))
    return {"comparisons": results, "family_size": len(specifications), "family_alpha": str(alpha),
            "hoeffding_log_upper": 8, "exponential_lower_verified_by_exact_positive_series": True,
            "range_widths": {"mean_difference": 8, "call_reduction": 12},
            "sampling_target": protocol["domain_mixture"], "bootstrap_replicates": repetitions,
            "bootstrap_seed": protocol["inference"]["bootstrap_seed"], "bootstrap_coverage": "approximate, marginal descriptive 95% intervals",
            "bootstrap_preserves_pairing_and_strata": True,
            "population_CVaR_claim": "not established", "candidate_reselection": False}, draws


def summarize(records, protocol, summary, eta):
    assert len(records) == protocol["worlds"]
    labels = sorted(records[0]["laws"]["learned"])
    assert len(labels) == protocol["parameter_family"]["maximum_labels"]
    assert all(set(record["laws"][law]) == set(labels) for record in records for law in ("learned", "independent"))
    metrics = pooled_metrics(records, labels, summary, eta)
    domains = {domain: pooled_metrics([record for record in records if record["split"] == domain], labels, summary, eta)
               for domain in protocol["domains"]}
    edited = [label for label in labels if label not in protocol["parameter_family"]["controls"]]
    inference_result, draws = inference(records, edited, protocol, summary)
    result = {"completed": True, "worlds": len(records), "labels": labels,
              "metrics": {law: {label: summary.display(values) for label, values in candidates.items()} for law, candidates in metrics.items()},
              "domain_metrics": {domain: {law: {label: summary.display(values) for label, values in candidates.items()}
                                          for law, candidates in group.items()} for domain, group in domains.items()},
              "budgets": {law: {baseline: {label: budget(values, candidates[baseline]) for label, values in candidates.items()}
                                 for baseline in protocol["baselines"]} for law, candidates in metrics.items()},
              "inference": inference_result, "candidate_reselection": False, "production_adoption": False,
              "new_training_steps": 0, "external_validity": protocol["external_validity"]}
    return result, draws
