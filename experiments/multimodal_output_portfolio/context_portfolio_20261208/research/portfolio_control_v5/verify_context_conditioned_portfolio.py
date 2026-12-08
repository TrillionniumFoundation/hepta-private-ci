"""Exact finite witnesses for the contextual certificate, never a neural run."""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F())


def mv(matrix, vector):
    return tuple(dot(row, vector) for row in matrix)


def cell(mu, probabilities, target, inverse_utilities, costs):
    assert mu > 0 and sum(target) == 1 and min(target) >= 0
    assert all(sum(p) == 1 and min(p) >= 0 for p in probabilities)
    return {"mu": mu, "A": tuple(tuple(dot(a, b) for b in probabilities) for a in probabilities),
            "b": tuple(dot(p, target) for p in probabilities), "c": dot(target, target),
            "m": tuple(inverse_utilities), "C": tuple(tuple(row) for row in costs)}


def certificate(cells, weights, lam, gamma, epsilon, caps):
    assert sum(row["mu"] for row in cells) == 1 and lam >= 0 and min(gamma, default=F()) >= 0
    assert len(cells) == len(weights) and len(gamma) == len(caps)
    m, h, rho = F(), F(), F()
    cost = [F() for _ in caps]
    cell_residuals = []
    for row, w in zip(cells, weights, strict=True):
        assert sum(w) == 1 and min(w) >= 0 and len(w) == len(row["m"])
        aw = mv(row["A"], w)
        h_s = dot(w, aw) - 2 * dot(row["b"], w) + row["c"]
        gradient = tuple(row["m"][j] + 2 * lam * (aw[j] - row["b"][j])
                         + sum((gamma[l] * row["C"][l][j] for l in range(len(gamma))), F())
                         for j in range(len(w)))
        residual = dot(gradient, w) - min(gradient)
        assert residual >= 0
        m += row["mu"] * dot(row["m"], w)
        h += row["mu"] * h_s
        rho += row["mu"] * residual
        for index, c in enumerate(row["C"]):
            cost[index] += row["mu"] * dot(c, w)
        cell_residuals.append({"unweighted_gradient": gradient, "residual": residual, "mu": row["mu"]})
    lagrangian = m + lam * (h - epsilon) + dot(gamma, tuple(a - b for a, b in zip(cost, caps, strict=True)))
    lower = lagrangian - rho
    gap = rho + lam * (epsilon - h) + dot(gamma, tuple(b - a for a, b in zip(cost, caps, strict=True)))
    assert gap == m - lower
    return {"m": m, "h": h, "cost": tuple(cost), "rho": rho, "lower": lower,
            "gap_bound": gap, "feasible": h <= epsilon and all(a <= b for a, b in zip(cost, caps, strict=True)),
            "cells": cell_residuals}


def routing_witness():
    basis = ((F(1), F()), (F(), F(1)))
    cells = (cell(F(1, 2), basis, basis[0], (F(1, 2), F(1)), ()),
             cell(F(1, 2), basis, basis[1], (F(1), F(1, 2)), ()))
    examples = []
    for t in (F(), F(1, 7), F(1, 3), F(1, 2), F(4, 5), F(1)):
        record = certificate(cells, ((t, 1 - t),) * 2, F(), (), F(1, 4), ())
        assert record["h"] == (1 - t)**2 + t**2 >= F(1, 2)
        assert record["m"] == F(3, 4) and not record["feasible"]
        examples.append({"shared_probability_zero": t, "h": record["h"], "m": record["m"]})
    routed = certificate(cells, basis, F(), (), F(1, 4), ())
    assert routed["h"] == 0 and routed["m"] == F(1, 2) and routed["feasible"]
    return {"shared_examples": examples, "routed": routed, "shared_utility": F(4, 3), "routed_utility": F(2)}


def pooled_counterexample():
    event_count, actual_mean_error, nonzero_routing = 0, F(), 0
    specified = ((F(1), F(1, 2)), (F(1, 2), F(1)))
    for draws in itertools.product((F(1, 2), F(1)), repeat=8):
        estimated = tuple(tuple((draws[4 * s + 2 * j] + draws[4 * s + 2 * j + 1]) / 2 for j in range(2)) for s in range(2))
        if estimated != specified:
            continue
        event_count += 1
        assert all((estimated[0][j] + estimated[1][j]) / 2 == F(3, 4) for j in range(2))
        estimate_selected = (min(estimated[0]) + min(estimated[1])) / 2
        actual_mean_error = estimate_selected - F(3, 4)
        assert estimate_selected == F(1, 2) and actual_mean_error == -F(1, 4)
        nonzero_routing += int(actual_mean_error != 0)
    assert event_count == nonzero_routing == 1
    return {"complete_equiprobable_path_outcomes": 2**8, "specified_event_count": event_count,
            "specified_event_probability": F(event_count, 2**8), "pooled_column_errors": (F(), F()),
            "context_selected_estimation_error": actual_mean_error}


def binding_problem(mu=F(1, 2)):
    basis = ((F(1), F()), (F(), F(1)))
    cells = (cell(mu, basis, (F(3, 4), F(1, 4)), (F(1), F(3, 5)), ((F(), F(1)),)),
             cell(1 - mu, basis, (F(1, 4), F(3, 4)), (F(1), F(4, 5)), ((F(), F(1)),)))
    w = ((F(3, 5), F(2, 5)), (F(1, 5), F(4, 5)))
    epsilon = mu * 2 * F(3, 20)**2 + (1 - mu) * 2 * F(1, 20)**2
    caps = (mu * F(2, 5) + (1 - mu) * F(4, 5),)
    return cells, w, epsilon, caps


def residual_witnesses():
    optima, residual_checks, feasible_checks = [], 0, 0
    for mu in (F(1, 4), F(1, 2), F(3, 4)):
        cells, optimal_weights, epsilon, caps = binding_problem(mu)
        optimum = certificate(cells, optimal_weights, F(1, 2), (F(1, 10),), epsilon, caps)
        assert optimum["feasible"] and optimum["rho"] == 0
        assert optimum["h"] == epsilon and optimum["cost"] == caps
        assert optimum["lower"] == optimum["m"] == F(21, 25)
        assert all(len(set(row["unweighted_gradient"])) == 1 for row in optimum["cells"])
        optima.append({"mu_first": mu, "epsilon": epsilon, "caps": caps, "certificate": optimum})
        for i, j, lam, gamma in itertools.product(range(6), range(6), (F(), F(1, 2), F(1)), (F(), F(1, 10), F(1, 3))):
            w = ((1 - F(i, 5), F(i, 5)), (1 - F(j, 5), F(j, 5)))
            check = certificate(cells, w, lam, (gamma,), epsilon, caps)
            assert check["lower"] <= F(21, 25)
            residual_checks += 1
            if check["feasible"]:
                assert 0 <= check["m"] - F(21, 25) <= check["gap_bound"]
                inverse_bound = 1 / max(F(1, 2), check["lower"]) - 1 / check["m"]
                assert 0 <= F(25, 21) - 1 / check["m"] <= inverse_bound
                feasible_checks += 1
    return {"exact_KKT_optima": optima, "arbitrary_candidate_multiplier_certificates": residual_checks,
            "feasible_objective_and_inverse_utility_certificates": feasible_checks,
            "global_optimality_basis": "PSD and exact KKT weak duality; grid is only a finite residual witness"}


def numeric_error_witnesses():
    true, _, epsilon, caps = binding_problem()
    w = ((F(7, 10), F(3, 10)), (F(3, 10), F(7, 10)))
    lam, gamma = F(1, 2), (F(1, 10),)
    exact = certificate(true, w, lam, gamma, epsilon, caps)
    delta = F(1, 10000)
    rows = []
    for signs in itertools.product((-1, 1), repeat=4):
        numeric = []
        for s, original in enumerate(true):
            a = tuple(tuple(value + (signs[0] * delta if i == j else 0) for j, value in enumerate(row)) for i, row in enumerate(original["A"]))
            assert a[0][1] == a[1][0] == 0 and min(a[0][0], a[1][1]) > 0
            b = tuple(value + signs[1] * (-1)**(s + j) * delta for j, value in enumerate(original["b"]))
            m = tuple(value + signs[2] * (-1)**(s + j) * delta for j, value in enumerate(original["m"]))
            c = original["c"] + signs[3] * delta
            cost = (tuple(value + signs[3] * (-1)**(s + j) * delta for j, value in enumerate(original["C"][0])),)
            numeric.append({**original, "A": a, "b": b, "c": c, "m": m, "C": cost})
        check = certificate(numeric, w, lam, gamma, epsilon, caps)
        em, eh, ec = delta, 4 * delta, delta
        assert abs(check["m"] - exact["m"]) <= em
        assert abs(check["h"] - exact["h"]) <= eh
        assert abs(check["cost"][0] - exact["cost"][0]) <= ec
        assert check["h"] + eh <= epsilon and check["cost"][0] + ec <= caps[0]
        lower = check["lower"] - em - lam * eh - gamma[0] * ec
        upper = check["m"] + em
        assert lower <= F(21, 25) <= exact["m"] <= upper
        gap = check["gap_bound"] + 2 * em + lam * eh + gamma[0] * ec
        assert exact["m"] - F(21, 25) <= gap
        inverse_bound = 1 / max(F(1, 2), lower) - 1 / upper
        assert F(25, 21) - 1 / exact["m"] <= inverse_bound
        rows.append({"signs": signs, "true_m": exact["m"], "lower": lower, "upper": upper,
                     "gap_bound": gap, "inverse_utility_bound": inverse_bound})
    return {"exact_perturbed_PSD_coefficient_worlds": len(rows), "worlds": rows,
            "finite_sample_coverage_experiment": False}


def routing_and_mass_errors():
    cells, optimal, epsilon, caps = binding_problem()
    base = certificate(cells, optimal, F(), (F(),), epsilon, caps)
    routing_checks, mass_checks = 0, 0
    for i, j in itertools.product(range(6), repeat=2):
        w = ((1 - F(i, 5), F(i, 5)), (1 - F(j, 5), F(j, 5)))
        record = certificate(cells, w, F(), (F(),), epsilon, caps)
        r = sum(row["mu"] * sum(abs(x - y) for x, y in zip(a, b, strict=True)) for row, a, b in zip(cells, w, optimal, strict=True))
        assert abs(record["m"] - base["m"]) <= F(1, 4) * r
        assert abs(record["cost"][0] - base["cost"][0]) <= r / 2
        assert abs(record["h"] - base["h"]) <= 2 * r
        routing_checks += 1
        for mu in (F(1, 4), F(3, 4)):
            altered = ({**cells[0], "mu": mu}, {**cells[1], "mu": 1 - mu})
            changed = certificate(altered, w, F(), (F(),), epsilon, caps)
            tv = abs(mu - F(1, 2))
            assert abs(changed["h"] - record["h"]) <= 2 * tv
            assert abs(changed["m"] - record["m"]) <= F(1, 2) * tv
            assert abs(changed["cost"][0] - record["cost"][0]) <= tv
            mass_checks += 1
    return {"simplex_routing_L1_witnesses": routing_checks, "context_mass_TV_witnesses": mass_checks}


def encode(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--document", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = {"schema": "hepta.contextual-complete-policy-certificate.exact-witness.v1",
              "status": "all_declared_exact_finite_witnesses_passed",
              "document_sha256": hashlib.sha256(Path(args.document).read_bytes()).hexdigest(),
              "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "routing_benefit": routing_witness(), "pooled_error_counterexample": pooled_counterexample(),
              "product_simplex_residuals": residual_witnesses(), "numeric_error_worlds": numeric_error_witnesses(),
              "deployment_errors": routing_and_mass_errors(),
              "scope": {"arithmetic": "exact Fraction", "Torch_imports": 0, "neural_calls": 0,
                        "renderer_or_codec_calls": 0, "optimizer_updates": 0,
                        "author_or_independent_peer_modules_imported": False,
                        "general_concentration_theorem_proven_by_enumeration": False,
                        "actual_model_global_optimum_certified": False}}
    out = Path(args.output)
    with out.open("x", encoding="utf-8") as handle:
        json.dump(encode(result), handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps({"path": str(out), "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "status": result["status"]}))


if __name__ == "__main__":
    main()
