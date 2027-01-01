"""Independent counterexamples for posterior fusion after cell division.

This is a finite-model contract check, not an organ implementation or a task
benchmark. It reads the already frozen F32 artifact without changing weights.
All cases, priors, observations and elapsed values are fixed below. No search,
gradient, fit, task labels or candidate code are used. The phase transition is
an independently assembled column generator evaluated with SciPy expm.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import scipy
from scipy.linalg import expm


def normalized(values):
    values = np.asarray(values, dtype=np.float64)
    if values.shape != (4,) or not np.all(np.isfinite(values)):
        raise ValueError("a finite four-state vector is required")
    mass = float(values.sum())
    if np.any(values < 0) or not 0 < mass < float("inf"):
        raise ValueError("positive finite mass is required")
    return values / mass


def max_error(left, right):
    return float(np.max(np.abs(np.asarray(left) - np.asarray(right))))


def run(weights_path):
    raw = weights_path.read_bytes()
    document = json.loads(raw)
    if document["schema"] != "hepta.phase-type-stem.weights.v1":
        raise ValueError("unexpected weight schema")
    if document["sensors"] != ["coarse", "medium", "precise"]:
        raise ValueError("this fixed case requires the three authored sensors")
    rates = np.frombuffer(bytes.fromhex(document["rate_f32_le"]), dtype="<f4")
    if rates.shape != (1,) or not np.isfinite(rates[0]) or rates[0] <= 0:
        raise ValueError("positive finite stored F32 rate required")
    rate = float(rates[0])
    emission = np.frombuffer(bytes.fromhex(document["emission_f32_le"]),
                             dtype="<f4").astype(np.float64).reshape(3, 2, 4)
    if not np.all(np.isfinite(emission)) or np.any(emission <= 0):
        raise ValueError("strictly positive emissions required for this case")
    if not np.array_equal(emission.sum(axis=1), np.ones((3, 4))):
        raise ValueError("the stored emission pairs must be complementary")
    likelihood_a, likelihood_b = emission[0, 1], emission[1, 1]

    # Both factors refer to the same current latent variable. Their common
    # prior is divided out once; multiplying posteriors alone repeats it.
    prior = np.array([0.4, 0.1, 0.3, 0.2], dtype=np.float64)
    child_a = normalized(prior * likelihood_a)
    child_b = normalized(prior * likelihood_b)
    joint = normalized(prior * likelihood_a * likelihood_b)
    corrected = normalized(child_a * child_b / prior)
    naive = normalized(child_a * child_b)
    clone_multiplied = normalized(child_a * child_a)
    clone_corrected_prior = normalized(child_a * child_a / prior)

    # Both children observe X_0 and only then propagate to X_t. Conditional
    # independence given X_0 does not imply independence given X_t.
    generator = np.zeros((4, 4), dtype=np.float64)
    for source in range(4):
        generator[source, source] = -rate
        generator[(source + 1) % 4, source] = rate
    elapsed = 0.7
    transition = expm(generator * elapsed)
    initial = np.full(4, 0.25)
    joint_initial = normalized(initial * likelihood_a * likelihood_b)
    true_endpoint = transition @ joint_initial
    endpoint_prior = transition @ initial
    endpoint_a = transition @ normalized(initial * likelihood_a)
    endpoint_b = transition @ normalized(initial * likelihood_b)
    naive_endpoint = normalized(endpoint_a * endpoint_b / endpoint_prior)
    # Direct finite joint enumeration provides a second, differently ordered
    # computation of the correct endpoint posterior.
    enumerated = normalized(np.array([
        sum(initial[source] * transition[target, source] *
            likelihood_a[source] * likelihood_b[source]
            for source in range(4)) for target in range(4)
    ]))

    # Rational two-state example: two independent 0.9 sensors observe X_0,
    # both reporting +; transition stays in the initial sign with probability 0.8.
    sensor, stay = Fraction(9, 10), Fraction(4, 5)
    combined_initial = sensor**2 / (sensor**2 + (1 - sensor)**2)
    each_endpoint = stay * sensor + (1 - stay) * (1 - sensor)
    exact_endpoint = stay * combined_initial + (1 - stay) * (1 - combined_initial)
    multiplied_endpoint = each_endpoint**2 / (
        each_endpoint**2 + (1 - each_endpoint)**2)

    checks = {
        "same_time_common_prior_correction": max_error(corrected, joint) < 2e-14,
        "same_time_naive_product_is_wrong": max_error(naive, joint) > 1e-8,
        "duplicating_same_child_is_not_new_evidence":
            max_error(clone_multiplied, child_a) > 1e-8,
        "removing_duplicate_prior_does_not_remove_duplicate_evidence":
            max_error(clone_corrected_prior, child_a) > 1e-8,
        "endpoint_enumeration_matches_joint_then_propagate":
            max_error(enumerated, true_endpoint) < 2e-14,
        "endpoint_prior_correction_still_wrong":
            max_error(naive_endpoint, true_endpoint) > 1e-8,
        "rational_counterexample": exact_endpoint != multiplied_endpoint,
        "transition_column_mass": max_error(transition.sum(axis=0), np.ones(4)) < 2e-14,
        "transition_nonnegative": bool(np.all(transition >= 0)),
    }
    result = {
        "schema": "hepta.phase-type-stem.fusion-contract.v1",
        "purpose": "fixed finite-model evidence fusion counterexamples",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "weight_file_sha256": hashlib.sha256(raw).hexdigest(),
        "declared_weight_identity": document["identity"],
        "actual_rate_f32": rate,
        "actual_plus_likelihoods_f32": [likelihood_a.tolist(), likelihood_b.tolist()],
        "environment": {"python": platform.python_version(),
                        "numpy": np.__version__, "scipy": scipy.__version__},
        "checks": checks,
        "passed": all(checks.values()),
        "same_time": {
            "prior": prior.tolist(), "child_a": child_a.tolist(),
            "child_b": child_b.tolist(), "joint": joint.tolist(),
            "corrected": corrected.tolist(), "naive": naive.tolist(),
            "corrected_max_error": max_error(corrected, joint),
            "naive_max_error": max_error(naive, joint),
            "clone_multiplied": clone_multiplied.tolist(),
            "clone_max_change": max_error(clone_multiplied, child_a),
            "clone_corrected_prior": clone_corrected_prior.tolist(),
            "clone_corrected_prior_max_change": max_error(clone_corrected_prior, child_a),
        },
        "propagated": {
            "elapsed_seconds": elapsed, "initial": initial.tolist(),
            "transition": transition.tolist(), "true_endpoint": true_endpoint.tolist(),
            "enumerated_endpoint": enumerated.tolist(),
            "naive_endpoint": naive_endpoint.tolist(),
            "enumeration_max_error": max_error(enumerated, true_endpoint),
            "naive_max_error": max_error(naive_endpoint, true_endpoint),
        },
        "rational_two_state": {
            "sensor_accuracy": str(sensor), "stay_probability": str(stay),
            "combined_initial_plus": str(combined_initial),
            "each_endpoint_plus": str(each_endpoint),
            "true_endpoint_plus": str(exact_endpoint),
            "naive_endpoint_plus": str(multiplied_endpoint),
            "true_endpoint_float": float(exact_endpoint),
            "naive_endpoint_float": float(multiplied_endpoint),
        },
        "limitations": [
            "No production fusion owner, provenance enforcement or actual organ was added.",
            "Unique observation identifiers do not establish conditional independence.",
            "The correction is valid only for a common latent variable and common prior.",
            "No task performance, runtime speedup or learned ability is measured.",
        ],
    }
    if not result["passed"]:
        raise AssertionError(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    result = run(arguments.weights)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "same_time_naive_error": result["same_time"]["naive_max_error"],
                      "endpoint_naive_error": result["propagated"]["naive_max_error"],
                      "source_sha256": result["source_sha256"]}))
