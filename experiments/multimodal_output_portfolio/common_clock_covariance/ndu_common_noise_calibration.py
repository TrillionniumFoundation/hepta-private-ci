#!/usr/bin/env python3
"""Reproducible synthetic diagnosis of resource clocks and common factors.

Run with Python and NumPy; --output selects the result JSON. Gaussian laws and
their optimal constant controls are known here. This is a model diagnostic,
not a calibration of a natural-media generator.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform

import numpy as np


def variance(weight: float | np.ndarray, model: str) -> float | np.ndarray:
    private = 0.04 * weight + 0.09 * (1.0 - weight)
    common = (2.0 * weight - 1.0) ** 2 if model == "simultaneous" else 1.0
    return private + common


def utility(weight: float | np.ndarray, model: str) -> float | np.ndarray:
    net_mean = 0.18 + 0.11 * weight - 0.15 * (weight - 0.5) ** 2
    return net_mean - 0.5 * variance(weight, model)


def exact_utility(weight: Fraction, model: str) -> Fraction:
    private = Fraction(1, 25) * weight + Fraction(9, 100) * (1 - weight)
    common = (2 * weight - 1) ** 2 if model == "simultaneous" else Fraction(1)
    net = Fraction(9, 50) + Fraction(11, 100) * weight
    net -= Fraction(3, 20) * (weight - Fraction(1, 2)) ** 2
    return net - (private + common) / 2


def variance_interval(estimate: float, count: int, tail_x: float) -> list[float]:
    """Invert Laurent--Massart chi-square bounds for Gaussian sample variance."""
    degrees = count - 1
    lower_chi = degrees - 2.0 * np.sqrt(degrees * tail_x)
    upper_chi = degrees + 2.0 * np.sqrt(degrees * tail_x) + 2.0 * tail_x
    if lower_chi <= 0:
        raise ValueError("sample count too small for the declared interval")
    return [degrees * estimate / upper_chi, degrees * estimate / lower_chi]


def simulate_increment(
    rng: np.random.Generator, count: int, duration: float, weight: float, model: str
) -> np.ndarray:
    private_draws = rng.standard_normal((count, 2))
    private = np.sqrt(weight) * 0.2 * private_draws[:, 0]
    private += np.sqrt(1.0 - weight) * 0.3 * private_draws[:, 1]
    if model == "simultaneous":
        common = (2.0 * weight - 1.0) * rng.standard_normal(count)
    else:
        # One physical Brownian factor on disjoint execution intervals has
        # independent increments. This implements deterministic time sharing.
        segments = rng.standard_normal((count, 2))
        common = np.sqrt(weight) * segments[:, 0]
        common -= np.sqrt(1.0 - weight) * segments[:, 1]
    drift = (0.3 * weight + 0.2 * (1.0 - weight)) * duration
    return drift + np.sqrt(duration) * (private + common)


def run() -> dict:
    sample_count = 65_536
    duration = 0.05
    seed = 20_261_218
    family_alpha = 0.01
    variance_count = 6
    tail_x = float(np.log(2.0 * variance_count / family_alpha))
    rng = np.random.default_rng(seed)
    calibration = {}
    for model in ("simultaneous", "switching"):
        rows = []
        for weight in (0.0, 0.5, 1.0):
            draw = simulate_increment(rng, sample_count, duration, weight, model)
            estimate = float(np.var(draw, ddof=1) / duration)
            interval = variance_interval(estimate, sample_count, tail_x)
            rows.append({
                "weight": weight,
                "true_covariance_rate": float(variance(weight, model)),
                "estimated_covariance_rate": estimate,
                "joint_confidence_interval": interval,
            })
        endpoints = (rows[0], rows[2])
        midpoint = rows[1]
        difference = midpoint["estimated_covariance_rate"]
        difference -= 0.5 * sum(r["estimated_covariance_rate"] for r in endpoints)
        bounds = [
            midpoint["joint_confidence_interval"][0]
            - 0.5 * sum(r["joint_confidence_interval"][1] for r in endpoints),
            midpoint["joint_confidence_interval"][1]
            - 0.5 * sum(r["joint_confidence_interval"][0] for r in endpoints),
        ]
        truth = -1.0 if model == "simultaneous" else 0.0
        calibration[model] = {
            "samples": rows,
            "midpoint_affine_covariance_residual": difference,
            "true_midpoint_residual": truth,
            "residual_joint_confidence_interval": bounds,
            "contains_true_residual": bool(bounds[0] <= truth <= bounds[1]),
            "rejects_affine_covariance_at_family_level": not bounds[0] <= 0.0 <= bounds[1],
        }

    exact_weights = {
        "simultaneous": Fraction(1, 2) + Fraction(27, 200) / (2 * Fraction(43, 20)),
        "switching": Fraction(1, 2) + Fraction(27, 200) / (2 * Fraction(3, 20)),
    }
    grid = np.linspace(0.0, 1.0, 20_001)
    optimization = {}
    for model, exact_weight in exact_weights.items():
        weight = float(exact_weight)
        exact_value = exact_utility(exact_weight, model)
        grid_values = utility(grid, model)
        best_index = int(np.argmax(grid_values))
        other_model = "switching" if model == "simultaneous" else "simultaneous"
        wrong_weight = exact_weights[other_model]
        wrong_value = exact_utility(wrong_weight, model)
        curvature_coefficient = 2.15 if model == "simultaneous" else 0.15
        grid_gap = float(exact_value) - float(grid_values[best_index])
        grid_bound = curvature_coefficient * (0.5 / 20_000) ** 2
        optimization[model] = {
            "optimal_weight_fraction": str(exact_weight),
            "optimal_weight": weight,
            "optimal_certainty_equivalent_fraction": str(exact_value),
            "optimal_certainty_equivalent": float(exact_value),
            "grid_best_weight": float(grid[best_index]),
            "grid_value_gap": grid_gap,
            "analytic_grid_gap_upper_bound": grid_bound,
            "other_model_optimal_weight": float(wrong_weight),
            "actual_value_at_other_model_weight": float(wrong_value),
            "loss_from_wrong_clock_model": float(exact_value - wrong_value),
            "fraction_vs_float_error": abs(float(exact_value) - float(utility(weight, model))),
        }

    # A non-scalar factor example checks the covariance identity independently
    # of the scalar simulation and its optimizer.
    factors = np.array([
        [[1.0, 0.2], [0.1, 0.5]],
        [[-0.8, 0.0], [0.2, 0.3]],
        [[0.3, -0.2], [-0.1, 0.9]],
    ])
    weights = np.array([0.2, 0.5, 0.3])
    common_mean = np.einsum("m,mij->ij", weights, factors)
    switch = np.einsum("m,mik,mjk->ij", weights, factors, factors)
    difference = switch - common_mean @ common_mean.T
    centered = factors - common_mean
    factor_variance = np.einsum("m,mik,mjk->ij", weights, centered, centered)
    matrix_error = float(np.max(np.abs(difference - factor_variance)))
    matrix_eigenvalues = np.linalg.eigvalsh(difference).tolist()
    checks = {
        "matrix_covariance_identity": matrix_error < 1e-12,
        "matrix_covariance_difference_psd": min(matrix_eigenvalues) >= -1e-12,
        "fraction_optima_match_float": all(
            r["fraction_vs_float_error"] < 1e-12 for r in optimization.values()
        ),
        "dense_grid_within_analytic_bound": all(
            -1e-12 <= r["grid_value_gap"] <= r["analytic_grid_gap_upper_bound"] + 1e-12
            for r in optimization.values()
        ),
        "realized_joint_intervals_cover_analytic_residuals": all(
            r["contains_true_residual"] for r in calibration.values()
        ),
        "simultaneous_rejects_affine_null": calibration["simultaneous"][
            "rejects_affine_covariance_at_family_level"
        ],
        "switching_does_not_reject_affine_null": not calibration["switching"][
            "rejects_affine_covariance_at_family_level"
        ],
    }
    return {
        "schema": "hepta.ndu-common-clock-diagnostic.v1",
        "research_date": "2026-12-18",
        "scope": "synthetic_gaussian_model_diagnostic",
        "natural_media_calibration": False,
        "model_training_performed": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "sampling": {"seed": seed, "count_per_condition": sample_count, "duration": duration},
        "confidence": {
            "family_alpha": family_alpha,
            "number_of_variances": variance_count,
            "tail_x": tail_x,
            "method": "union_bound_over_two_sided_Laurent_Massart_chi_square_intervals",
            "assumption": "independent_Gaussian_draws_within_each_frozen_condition",
        },
        "calibration": calibration,
        "constant_control_optimization": optimization,
        "matrix_identity": {"max_absolute_error": matrix_error, "eigenvalues": matrix_eigenvalues},
        "checks": checks,
        "all_realized_checks_pass": all(checks.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "all_realized_checks_pass": result["all_realized_checks_pass"],
        "optimization": result["constant_control_optimization"],
        "residual_intervals": {
            k: v["residual_joint_confidence_interval"] for k, v in result["calibration"].items()
        },
    }, indent=2))
