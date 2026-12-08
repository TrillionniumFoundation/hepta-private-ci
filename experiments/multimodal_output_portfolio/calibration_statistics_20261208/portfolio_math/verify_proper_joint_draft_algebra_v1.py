"""Small exact algebra witnesses for a draft, not a neural qualification.

No repository module imports, render calls, codec calls, Torch, neural paths,
or model/optimizer updates. A and B below index two complete hypothetical
observations; the draft separately identifies the actual-media witness that
must be instantiated and checked by a future qualification.
"""

import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path


def add(left, right):
    return tuple(a + b for a, b in zip(left, right))


def scale(coefficient, polynomial):
    return tuple(coefficient * x for x in polynomial)


def kernel(left, right):
    """Affine polynomial in the off-diagonal full-observation kernel kappa."""
    return (F(1), F(0)) if left == right else (F(0), F(1))


def bernoulli(value, probability):
    return probability if value else 1 - probability


def u_statistic(z, y):
    value = add(kernel(z[0], z[1]), kernel(y[0], y[1]))
    cross = (F(0), F(0))
    for zi, yi in product(z, y):
        cross = add(cross, kernel(zi, yi))
    return add(value, scale(F(-1, 2), cross))


def coefficient(index, z, y):
    target = add(kernel(z[index], y[0]), kernel(z[index], y[1]))
    return add(kernel(z[index], z[1 - index]), scale(F(-1, 2), target))


def fraction_text(value):
    return f"{value.numerator}/{value.denominator}"


def affine_text(value):
    return [fraction_text(x) for x in value]


def check():
    states = list(product((0, 1), repeat=2))
    joint = {state: F(1, 2) if state[0] == state[1] else F(0) for state in states}
    independent = {state: F(1, 4) for state in states}
    difference = {state: joint[state] - independent[state] for state in states}
    polynomial = {}
    additive = {"image": F(0), "video": F(0), "constant_audio_text": F(0)}
    for left, right in product(states, repeat=2):
        weight = difference[left] * difference[right]
        powers = (int(left[0] != right[0]), int(left[1] != right[1]))
        polynomial[powers] = polynomial.get(powers, F(0)) + weight
        for name, coordinate in (("image", 0), ("video", 1)):
            # Each coefficient for equal and unequal values must vanish.
            key = name + "_" + str(int(left[coordinate] != right[coordinate]))
            additive[key] = additive.get(key, F(0)) + weight
        additive["constant_audio_text"] += weight
    assert polynomial == {(0, 0): F(1, 4), (0, 1): F(-1, 4),
                          (1, 0): F(-1, 4), (1, 1): F(1, 4)}
    assert not any(additive.values())
    assert sum(joint[s] for s in states if s[0] == s[1]) == 1
    assert sum(independent[s] for s in states if s[0] == s[1]) == F(1, 2)

    p, q = F(1, 4), F(1, 2)
    expected_loss = (F(0), F(0))
    expected_gradient = (F(0), F(0))
    total_mass, independent_events = F(0), 0
    for z0, z1, y0, y1 in product((0, 1), repeat=4):
        z, y = (z0, z1), (y0, y1)
        mass = (bernoulli(z0, p) * bernoulli(z1, p)
                * bernoulli(y0, q) * bernoulli(y1, q))
        total_mass += mass
        expected_loss = add(expected_loss, scale(mass, u_statistic(z, y)))
        gradient = (F(0), F(0))
        for index in range(2):
            score = F(1, 1) / p if z[index] else -F(1, 1) / (1 - p)
            gradient = add(gradient, scale(score, coefficient(index, z, y)))
        expected_gradient = add(expected_gradient, scale(mass, gradient))
        independent_events += 1
    assert total_mass == 1
    assert expected_loss == (2 * (p - q) ** 2, -2 * (p - q) ** 2)
    assert expected_gradient == (4 * (p - q), -4 * (p - q))

    duplicate_loss = (F(0), F(0))
    duplicate_events = 0
    for z0, y0, y1 in product((0, 1), repeat=3):
        mass = bernoulli(z0, p) * bernoulli(y0, q) * bernoulli(y1, q)
        duplicate_loss = add(duplicate_loss, scale(mass, u_statistic((z0, z0), (y0, y1))))
        duplicate_events += 1
    assert duplicate_loss == (F(1, 2), F(-1, 2))
    bias = add(duplicate_loss, scale(F(-1), expected_loss))
    assert bias == (2 * p * (1 - p), -2 * p * (1 - p))
    assert bias != (F(0), F(0))

    runs, updates, masks, particles, steps, targets = 16, 24, 15, 4, 3, 2
    return {
        "joint_vs_product_symbolic_kernel_coefficients": {
            str(key): fraction_text(value) for key, value in sorted(polynomial.items())
        },
        "all_additive_marginal_kernel_coefficients_exactly_zero": True,
        "complete_joint_dependency_probability": "1/1",
        "product_marginal_dependency_probability": "1/2",
        "independent_complete_outcome_tuples": independent_events,
        "probabilities": {"p": fraction_text(p), "q": fraction_text(q)},
        "affine_basis": ["1", "kappa"],
        "mean_u_statistic_coefficients": affine_text(expected_loss),
        "mean_full_score_gradient_coefficients": affine_text(expected_gradient),
        "analytic_risk_and_gradient_identical_for_all_kappa": True,
        "duplicate_particle_outcome_tuples": duplicate_events,
        "duplicate_particle_mean_loss_coefficients": affine_text(duplicate_loss),
        "duplicate_particle_bias_coefficients": affine_text(bias),
        "duplicate_negative_control_is_biased_when_kappa_less_than_one": True,
        "draft_candidate_counts_only": {
            "runs": runs, "updates": runs * updates, "tasks": runs * updates * masks,
            "student_paths": runs * updates * masks * particles,
            "core_steps": runs * updates * masks * particles * steps,
            "generated_media_files": runs * updates * masks * particles * 4,
            "target_references": runs * updates * masks * targets,
            "paired_unique_target_draw_requests": 2 * updates * masks * targets,
            "template_media_files": 64 * 4,
            "logical_service_credits_per_student_path": 10 + 3 * 40 + 5 + 50,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--document", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = {
        "schema": "hepta.proper-joint-draft.pure-algebra.v1",
        "status": "passed_pure_algebra_only",
        "document_sha256": hashlib.sha256(args.document.read_bytes()).hexdigest(),
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "checks": check(),
        "actual_torch_imports": 0,
        "actual_neural_forward_paths": 0,
        "actual_media_render_or_codec_calls": 0,
        "actual_optimizer_steps": 0,
        "actual_target_table_built": False,
        "actual_scientific_qualification_completed": False,
        "scope": "Exact symbolic scalar algebra; no assertion of actual-media kernel values or neural gradients.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"output": str(args.output.resolve()),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "independent_tuples": result["checks"]["independent_complete_outcome_tuples"],
                      "duplicate_tuples": result["checks"]["duplicate_particle_outcome_tuples"]}))


if __name__ == "__main__":
    main()
