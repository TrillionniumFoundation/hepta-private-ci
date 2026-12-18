"""One fixed fit per profile, checked against an independently differentiated objective."""

from fractions import Fraction
import math
import mpmath as mp
from fit_model import evaluate, solve
from problem import dataset, serialize_rows
from records import append, number, pair, write_json
from reference import derivatives, minimizer, objective, packed, validate_inputs


def verify_fit(kind, ridge, key, root, recorder):
    rows, degree = dataset(kind)
    validate_inputs(rows, kind)
    recorder.check(
        "data",
        key,
        flags={
            "independent_complete_law": True,
            "registered_row_count": len(rows) == (3 if kind == "neutral" else 96),
            "exact_quadrature_mass": sum((row.weight for row in rows), Fraction(0))
            == 1,
        },
        details={
            "rows": len(rows),
            "feature_dimension": len(rows[0].phi),
            "degree": degree,
            "ridge": ridge,
        },
    )
    write_json(root / (key + "_DATA.json"), serialize_rows(rows))
    emitted = []

    def trace(item):
        emitted.append(item)
        append(root / "TRACE.jsonl", {"fit": key, **item})

    coefficients, summary = solve(rows, ridge, trace)
    write_json(
        root / (key + "_PRODUCTION.json"),
        {
            "coefficients": coefficients.tolist(),
            "coefficient_hex": [float(c).hex() for c in coefficients],
            "summary": summary,
        },
    )
    reference_coefficients, reference_summary = minimizer(rows, ridge, kind)
    data, penalty = packed(rows), number(ridge)
    value, gradient, hessian = evaluate(rows, coefficients, ridge)
    truth_value, truth_gradient, truth_hessian = derivatives(
        coefficients, data, penalty
    )
    reference_gradient = []
    for j in range(len(coefficients)):

        def objective_at(value):
            trial = list(reference_coefficients)
            trial[j] = value
            return objective(trial, data, penalty)

        reference_gradient.append(mp.diff(objective_at, reference_coefficients[j]))
    gnorm = mp.sqrt(mp.fsum(x * x for x in truth_gradient))
    reference_gnorm = mp.sqrt(mp.fsum(x * x for x in reference_gradient))
    distance = mp.sqrt(
        mp.fsum(
            (number(float(a)) - b) ** 2
            for a, b in zip(coefficients, reference_coefficients)
        )
    )
    parameter_bound = (gnorm + reference_gnorm) / penalty + mp.mpf("1e-35")
    objective_gap = truth_value - objective(reference_coefficients, data, penalty)
    gap_bound = (gnorm**2 + reference_gnorm**2) / (2 * penalty) + mp.mpf("1e-35")
    comparisons = [pair("objective", value, truth_value)]
    comparisons += [
        pair("gradient_" + str(j), float(gradient[j]), truth_gradient[j])
        for j in range(len(coefficients))
    ]
    comparisons += [
        pair(
            "hessian_" + str(j) + "_" + str(k),
            float(hessian[j, k]),
            truth_hessian[j][k],
        )
        for j in range(len(coefficients))
        for k in range(j, len(coefficients))
    ]
    comparisons += [
        pair("parameter_distance", distance, 0, parameter_bound, 0),
        pair("objective_gap", objective_gap, 0, gap_bound, 0),
    ]
    is_neutral = kind == "neutral"
    expected_solver = "one_augmented_lstsq" if is_neutral else "damped_analytic_newton"
    solve_count_ok = (
        summary["linear_solves"] == 1 and summary["updates"] == 0
        if is_neutral
        else summary["linear_solves"] == summary["updates"] <= 40
    )
    recorder.check(
        "fit",
        key,
        comparisons,
        {
            "registered_solver_and_stop": summary["solver"] == expected_solver
            and summary["gradient_norm"] <= 2e-12,
            "independent_gradient_gate": gnorm <= mp.mpf("2.1e-12"),
            "independent_optimizer_residual": reference_gnorm <= mp.mpf("2e-40"),
            "coefficient_domain": all(
                math.isfinite(float(c)) and abs(float(c)) <= 1e6 for c in coefficients
            ),
            "bounded_solve_count": solve_count_ok,
        },
        {
            "gradient_norm": mp.nstr(gnorm, 75),
            "reference_gradient_norm": mp.nstr(reference_gnorm, 75),
            "parameter_distance": mp.nstr(distance, 75),
            "parameter_bound": mp.nstr(parameter_bound, 75),
            "objective_gap": mp.nstr(objective_gap, 75),
            "objective_gap_bound": mp.nstr(gap_bound, 75),
        },
    )
    result = {
        "fit": key,
        "kind": kind,
        "ridge": ridge,
        "degree": degree,
        "coefficients": coefficients.tolist(),
        "production": summary,
        "reference_coefficients": [mp.nstr(c, 75) for c in reference_coefficients],
        "reference_solver": reference_summary,
        "reference_gradient_norm": mp.nstr(reference_gnorm, 75),
        "independent_gradient_norm": mp.nstr(gnorm, 75),
        "empirical_optimizer_parameter_error_bound": mp.nstr(parameter_bound, 75),
        "trace_records": len(emitted),
        "sample_or_content_training": False,
    }
    write_json(root / (key + "_REFERENCE.json"), result)
    return result
