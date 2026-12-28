"""Frozen value, physical-gradient and right-contact qualification checks."""

import math
from dataclasses import fields, is_dataclass

import mpmath as mp
import numpy as np
import torch
from moving_boundary import first_passage
from scipy.special import ndtr

from .common import phi_and_minus_one
from .numpy_channel import MomentRiskChannel
from .reference import affine_reference, phi_reference
from .torch_channel import TorchMomentRiskChannel

OUTPUT_NAMES = ("P", "F_flux", "S_terminal", "L", "A", "C")
GRADIENT_INDICES = (0, 1, 3, 4, 5)


def clean(value):
    if isinstance(value, torch.Tensor):
        return clean(value.detach().cpu().numpy())
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: clean(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, dict):
        return {str(name): clean(item) for name, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    return value


def compare(actual, reference, atol, rtol):
    actual, reference = np.broadcast_arrays(
        np.asarray(actual, dtype=float), np.asarray(reference, dtype=float)
    )
    error = np.abs(actual - reference)
    tolerance = atol + rtol * np.abs(reference)
    return {
        "passed": bool(
            np.isfinite(actual).all()
            and np.isfinite(reference).all()
            and np.all(error <= tolerance)
        ),
        "absolute_error": error,
        "allowed_error": tolerance,
        "maximum_absolute_error": float(np.max(error)) if error.size else 0.0,
        "maximum_tolerance_ratio": float(
            np.max(
                np.divide(
                    error, tolerance, out=np.zeros_like(error), where=tolerance > 0
                )
            )
        )
        if error.size
        else 0.0,
    }


def verdict(checks, **evidence):
    return {
        "passed": all(
            bool(item["passed"] if isinstance(item, dict) else item)
            for item in checks.values()
        ),
        "checks": checks,
        **evidence,
    }


def options(protocol, profile):
    names = (
        "cutoff",
        "mass_tolerance",
        "minimum_C_over_TA",
        "maximum_local_decay_r",
        "maximum_absolute_tilt",
        "maximum_actual_correction_fraction",
    )
    return {
        **{name: protocol["defaults"][name] for name in names},
        "nodes": profile["nodes"],
        "time_nodes": profile["time_nodes"],
    }


def vector_for(protocol, case):
    return np.array(
        [
            *case["boundary"],
            protocol["defaults"]["absolute_initial"],
            case["drift"],
            protocol["defaults"]["sigma"],
        ],
        dtype=float,
    )


def observable_tensors(result):
    return (
        result.value,
        result.first_hit_probability,
        result.survival_probability,
        result.stopping_moment,
        result.normalization.survival_slope,
        result.normalization.moment_slope,
    )


def observables(result):
    return np.array(
        [
            float(value.detach()) if isinstance(value, torch.Tensor) else float(value)
            for value in observable_tensors(result)
        ]
    )


def numpy_result(protocol, case, q, profile, vector=None):
    vector = vector_for(protocol, case) if vector is None else vector
    channel = MomentRiskChannel(
        case["times"],
        vector[:-3],
        vector[-2],
        vector[-1],
        discount=q,
        **options(protocol, profile),
    )
    return channel, channel.evaluate(vector[-3] - vector[0])


def torch_components(protocol, case, q, profile, *, gradients=False):
    module = TorchMomentRiskChannel(
        case["times"], discount=q, **options(protocol, profile)
    )
    vector = torch.tensor(vector_for(protocol, case), requires_grad=gradients)
    result = module.evaluate(vector[:-3], *vector[-3:])
    record, values = clean(result), observables(result)
    if not gradients:
        return values, record, None
    derivatives = []
    tensors = observable_tensors(result)
    for position, index in enumerate(GRADIENT_INDICES):
        derivative = torch.autograd.grad(
            tensors[index], vector, retain_graph=position + 1 < len(GRADIENT_INDICES)
        )[0]
        derivatives.append(derivative.detach().numpy())
    return values, record, np.stack(derivatives)


def phi_check(protocol):
    spec = protocol["affine_reference"]
    rows, checks = [], {}
    for index, point in enumerate(spec["phi_points"]):
        reference = phi_reference(point, dps=140)
        phi, difference = phi_and_minus_one(point)
        comparison = compare(phi, float(reference["phi"]), spec["phi_atol"], 0)
        difference_comparison = compare(
            difference, float(reference["phi_minus_one"]), 0, spec["phi_minus_one_rtol"]
        )
        rows.append(
            {
                "z": point,
                "reference": reference,
                "phi": float(phi),
                "phi_minus_one": float(difference),
                "phi_comparison": comparison,
                "difference_comparison": difference_comparison,
            }
        )
        checks[f"phi_{index}"], checks[f"difference_{index}"] = (
            comparison,
            difference_comparison,
        )
    return verdict(checks, rows=rows)


def affine_check(protocol, x, a, q):
    spec = protocol["affine_reference"]
    low, high = [
        affine_reference(x, a, spec["sigma"], spec["duration"], q, dps=precision)
        for precision in spec["decimal_precisions"]
    ]
    precision = {}
    with mp.workdps(160):
        for key in ("F", "G", "A", "B", "M", "C", "P"):
            error = abs(mp.mpf(low[key]) - mp.mpf(high[key]))
            allowed = mp.mpf(str(spec["precision_atol"])) + mp.mpf(
                str(spec["precision_rtol"])
            ) * abs(mp.mpf(high[key]))
            precision[key] = {
                "passed": bool(error <= allowed),
                "absolute_error": mp.nstr(error, 150),
                "allowed_error": mp.nstr(allowed, 150),
            }
    profile = next(item for item in protocol["profiles"] if item["name"] == "fine")
    channel = MomentRiskChannel(
        [0, spec["duration"]],
        [0, 0],
        a,
        spec["sigma"],
        discount=q,
        **options(protocol, profile),
    )
    result = channel.evaluate(x)
    actual = np.array(
        [
            result.stopping_moment,
            result.normalization.survival_slope,
            result.normalization.moment_slope,
            result.value,
        ]
    )
    reference = np.array([float(high[key]) for key in ("M", "A", "C", "P")])
    fp64 = compare(actual, reference, spec["fine_atol"], spec["fine_rtol"])
    return verdict(
        {
            "precision": all(item["passed"] for item in precision.values()),
            "fine_reference": fp64,
        },
        x=x,
        a=a,
        q=q,
        decimal_reference={
            str(spec["decimal_precisions"][0]): low,
            str(spec["decimal_precisions"][1]): high,
        },
        precision_comparisons=precision,
        actual=actual,
        reference=reference,
        output_names=["M", "A", "C", "P"],
        local_diagnostics=result.local_diagnostics,
    )


def forward_check(protocol, case, q, profile):
    spec = protocol["forward"]
    channel, result = numpy_result(protocol, case, q, profile)
    torch_values, torch_record, _ = torch_components(protocol, case, q, profile)
    actual = observables(result)
    original = first_passage(
        case["times"],
        case["boundary"],
        protocol["defaults"]["absolute_initial"],
        case["drift"],
        protocol["defaults"]["sigma"],
        discount=0,
        nodes=profile["nodes"],
        cutoff=protocol["defaults"]["cutoff"],
    )
    sweep = [channel.evaluate(x).value for x in spec["margin_sweep"]]
    tolerance = spec["range_monotonicity_tolerance"]
    checks = {
        "numpy_torch": compare(
            torch_values, actual, spec["numpy_torch_atol"], spec["numpy_torch_rtol"]
        ),
        "original_flux_semantics": compare(
            actual[[1, 2]],
            [original.hit_probability, original.survival_probability],
            spec["original_flux_atol"],
            spec["original_flux_rtol"],
        ),
        "finite_sweep_range": bool(
            np.isfinite(sweep).all()
            and np.min(sweep) >= -tolerance
            and np.max(sweep) <= 1 + tolerance
        ),
        "finite_sweep_monotonicity": bool(np.all(np.diff(sweep) <= tolerance)),
    }
    norm = result.normalization
    identity_residual = (
        norm.contact_residual
        + np.sum(norm.entry_signed_mass_jumps)
        - norm.ratio * norm.c_matching_defect
    )
    return verdict(
        checks,
        case=case["name"],
        q=q,
        profile=profile,
        output_names=OUTPUT_NAMES,
        values=actual,
        numpy_result=result,
        torch_result=torch_record,
        original_flux=original,
        margins=spec["margin_sweep"],
        sweep=sweep,
        entry_identity_residual=identity_residual,
    )


def refinement_check(protocol, case, q, forward_records):
    spec = protocol["forward"]
    pairs = [
        ("coarse", "fine"),
        ("coarse", "space_only"),
        ("coarse", "time_only"),
        ("space_only", "fine"),
        ("time_only", "fine"),
    ]
    checks = {}
    for left, right in pairs:
        checks[f"{left}_to_{right}"] = compare(
            forward_records[(case["name"], q, left)]["values"],
            forward_records[(case["name"], q, right)]["values"],
            spec["refinement_atol"],
            spec["refinement_rtol"],
        )
    return verdict(
        checks,
        case=case["name"],
        q=q,
        output_names=OUTPUT_NAMES,
        values={
            name: forward_records[(case["name"], q, name)]["values"]
            for name in ("coarse", "space_only", "time_only", "fine")
        },
    )


def discount_check(protocol, case, forward_records):
    values = {
        q: forward_records[(case["name"], q, "fine")]["values"]
        for q in protocol["discounts"]
    }
    checks, continuity = {}, []
    for q in protocol["discounts"]:
        checks[f"F_A_independent_{q}"] = compare(
            np.asarray(values[q])[[1, 4]], np.asarray(values[0])[[1, 4]], 2e-12, 2e-12
        )
        if 0 < q <= 1e-6:
            epsilon = q * case["times"][-1] / 2
            allowed = epsilon / (1 - epsilon) + 2e-11
            error = abs(values[q][0] - values[0][0])
            checks[f"continuity_{q}"] = error <= allowed
            continuity.append(
                {"q": q, "epsilon": epsilon, "error": error, "allowed_error": allowed}
            )
    return verdict(checks, case=case["name"], values=values, continuity=continuity)


def gradient_check(protocol, case, q):
    spec = protocol["physical_fd"]
    coarse, fine = [
        next(item for item in protocol["profiles"] if item["name"] == name)
        for name in ("coarse", "fine")
    ]
    coarse_values, _, derivatives = torch_components(
        protocol, case, q, coarse, gradients=True
    )
    fine_values, _, fine_derivatives = torch_components(
        protocol, case, q, fine, gradients=True
    )
    vector = vector_for(protocol, case)
    rows, checks = [], {}
    for step in spec["steps"]:
        for coordinate in range(len(vector)):
            increment = np.zeros_like(vector)
            increment[coordinate] = step
            plus = observables(
                numpy_result(protocol, case, q, coarse, vector + increment)[1]
            )[list(GRADIENT_INDICES)]
            minus = observables(
                numpy_result(protocol, case, q, coarse, vector - increment)[1]
            )[list(GRADIENT_INDICES)]
            finite_difference = (plus - minus) / (2 * step)
            comparison = compare(
                derivatives[:, coordinate],
                finite_difference,
                spec["atol"],
                spec["rtol"],
            )
            rows.append(
                {
                    "coordinate": coordinate,
                    "step": step,
                    "plus": plus,
                    "minus": minus,
                    "finite_difference": finite_difference,
                    "autograd": derivatives[:, coordinate],
                    "comparison": comparison,
                }
            )
            checks[f"FD_{step}_{coordinate}"] = comparison
    checks["gradient_refinement"] = compare(
        derivatives,
        fine_derivatives,
        spec["gradient_refinement_atol"],
        spec["gradient_refinement_rtol"],
    )
    return verdict(
        checks,
        case=case["name"],
        q=q,
        vector=vector,
        coordinate_names=[
            *[f"boundary_{i}" for i in range(len(case["boundary"]))],
            "absolute_initial",
            "drift",
            "sigma",
        ],
        output_names=[OUTPUT_NAMES[i] for i in GRADIENT_INDICES],
        coarse_values=coarse_values,
        fine_values=fine_values,
        coarse_gradients=derivatives,
        fine_gradients=fine_derivatives,
        rows=rows,
        coordinate_comparisons=len(rows),
        component_comparisons=len(rows) * len(GRADIENT_INDICES),
    )


def detach_control(protocol, gradient_record):
    case = next(item for item in protocol["cases"] if item["name"] == "flat")
    profile = next(item for item in protocol["profiles"] if item["name"] == "coarse")
    module = TorchMomentRiskChannel(
        case["times"], discount=0, **options(protocol, profile)
    )
    vector = torch.tensor(vector_for(protocol, case), requires_grad=True)
    result = module.evaluate(vector[:-3], *vector[-3:])
    deliberately_wrong = (
        result.first_hit_probability
        + result.normalization.ratio.detach() * result.stopping_moment
    )
    wrong_gradient = torch.autograd.grad(deliberately_wrong, vector)[0].numpy()
    rows = []
    for row in gradient_record["rows"]:
        if row["coordinate"] == len(vector) - 3:
            continue
        error = abs(wrong_gradient[row["coordinate"]] - row["finite_difference"][0])
        tolerance = protocol["physical_fd"]["atol"] + protocol["physical_fd"][
            "rtol"
        ] * abs(row["finite_difference"][0])
        rows.append(
            {
                "coordinate": row["coordinate"],
                "step": row["step"],
                "error": error,
                "FD_tolerance": tolerance,
                "tolerance_multiple": error / tolerance,
            }
        )
    return verdict(
        {
            "deliberate_detach_is_detected": max(
                row["tolerance_multiple"] for row in rows
            )
            > 100
        },
        label="negative control only; production retains A/C chain",
        wrong_gradient=wrong_gradient,
        rows=rows,
    )


def contact_check(protocol, case, q, profile):
    spec = protocol["contact"]
    module = TorchMomentRiskChannel(
        case["times"], discount=q, **options(protocol, profile)
    )
    sigma = protocol["defaults"]["sigma"]
    boundary = torch.tensor(case["boundary"], dtype=torch.float64)
    rows, checks = [], {}
    for index, margin in enumerate(spec["margins"]):
        initial = torch.tensor(
            case["boundary"][0] + margin, dtype=torch.float64, requires_grad=True
        )
        result = module.evaluate(boundary, initial, case["drift"], sigma)
        derivative = float(torch.autograd.grad(result.value, initial)[0])
        value = float(result.value.detach())
        norm = clean(result.normalization)
        A, C, r0 = (
            norm["survival_slope"],
            norm["moment_slope"],
            norm["contact_residual"],
        )
        a0 = case["drift"] - (case["boundary"][1] - case["boundary"][0]) / (
            case["times"][1] - case["times"][0]
        )
        chi, chi_h = A / (sigma**2 * C), A / (sigma**2 * C) + a0 * r0 / sigma**2
        raw = np.array([(1 - value) / margin**2, -derivative / (2 * margin)])
        predicted = np.array([chi_h - r0 / margin, chi_h - r0 / (2 * margin)])
        corrected = np.array(
            [(1 - value + r0 * margin) / margin**2, -(derivative - r0) / (2 * margin)]
        )
        comparison = compare(
            corrected, chi_h, 0, spec["fine_last_three_relative_tolerance"]
        )
        row = {
            "margin": margin,
            "P": value,
            "P_prime": derivative,
            "mass_defect": float(result.unallocated_mass.detach()),
            "normalization": norm,
            "chi": chi,
            "chi_h": chi_h,
            "raw_quotients": raw,
            "raw_predictions": predicted,
            "raw_prediction_error": raw - predicted,
            "corrected_quotients": corrected,
            "curvature_comparison": comparison,
            "linear_contamination_fraction": abs(r0) / (chi * margin),
            "entry_identity_residual": r0
            + sum(norm["entry_signed_mass_jumps"])
            - norm["ratio"] * norm["c_matching_defect"],
        }
        checks[f"finite_derivative_{index}"] = math.isfinite(derivative)
        if profile["name"] == "fine":
            checks[f"r0_{index}"] = abs(r0) <= 2e-8 * max(1, A)
            checks[f"C_match_{index}"] = abs(norm["c_matching_defect"]) <= spec[
                "C_entry_match_rtol"
            ] * abs(C)
            if index >= len(spec["margins"]) - 3:
                checks[f"curvature_{index}"] = comparison
        if case["name"] == "flat" and q == 0:
            z = margin / (sigma * math.sqrt(case["times"][-1]))
            expected = 2 * (
                (1 - z * z) * ndtr(-z)
                + z * math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
            )
            expected_derivative = (
                -4 * z * ndtr(-z) / (sigma * math.sqrt(case["times"][-1]))
            )
            row["flat_q0_reference"] = {"P": expected, "P_prime": expected_derivative}
            checks[f"flat_value_{index}"] = compare(
                value, expected, spec["flat_q0_exact_P_atol"], 0
            )
            checks[f"flat_derivative_{index}"] = compare(
                derivative, expected_derivative, spec["flat_q0_exact_Pprime_atol"], 0
            )
        rows.append(row)
        del result, initial
    return verdict(
        checks,
        case=case["name"],
        q=q,
        profile=profile,
        rows=rows,
        scope="Raw values retained; corrected quotients diagnose curvature without changing the operator.",
    )
