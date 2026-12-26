"""Frozen correctness qualification; retain raw attempts, not performance claims."""

import argparse
from dataclasses import fields
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import time

import mpmath as mp
import numpy as np
import scipy
import torch

from smooth_risk import SmoothRiskChannel
from torch_smooth_risk import TorchSmoothRiskChannel, _affine_survival_slope

ROOT = Path(__file__).resolve().parent
SOURCES = [
    "torch_smooth_risk.py",
    "test_torch_smooth_risk.py",
    "qualify_torch_smooth_risk.py",
    "torch_smooth_risk_protocol.json",
    "torch_boundary.py",
    "moving_boundary.py",
    "smooth_risk.py",
]


def source_identity():
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES
    }


def json_ready(value):
    if isinstance(value, torch.Tensor):
        return json_ready(value.detach().cpu().tolist())
    if isinstance(value, np.ndarray):
        return json_ready(value.tolist())
    if isinstance(value, np.generic):
        return json_ready(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    if isinstance(value, dict):
        return {k: json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    return value


def write(output, name, value):
    path = output / name
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(json_ready(value), indent=2, allow_nan=False) + "\n")


def comparison(actual, reference, atol, rtol):
    actual, reference = np.asarray(actual), np.asarray(reference)
    difference = np.abs(actual - reference)
    return {
        "passed": bool(
            np.isfinite(actual).all()
            and np.isfinite(reference).all()
            and np.all(difference <= atol + rtol * np.abs(reference))
        ),
        "maximum_absolute_error": float(np.max(difference)),
        "maximum_scaled_error": float(
            np.max(difference / np.maximum(1.0, np.abs(reference)))
        ),
    }


def torch_observables(case, times, profile, cfg):
    model = TorchSmoothRiskChannel(
        times,
        discount=case["discount"],
        cutoff=cfg["cutoff"],
        mass_tolerance=cfg["mass_tolerance"],
        minimum_gap=cfg["minimum_gap"],
        **profile,
    )
    gradients = []
    values, diagnostics = None, None
    for index in range(4):
        variables = tuple(
            torch.tensor(v, dtype=torch.float64, requires_grad=True)
            for v in [case["boundary"], case["initial"], case["drift"], case["sigma"]]
        )
        result = model.evaluate(*variables)
        outputs = [
            result.value,
            result.normalization.k,
            result.normalization.survival_slope,
            result.normalization.c_integral,
        ]
        if index == 0:
            values = np.array([v.item() for v in outputs])
            diagnostics = json_ready(
                {
                    "normalization": {
                        field.name: getattr(result.normalization, field.name)
                        for field in fields(result.normalization)
                    },
                    "unallocated_mass": result.unallocated_mass,
                }
            )
        # Recompute each scalar VJP; no retained graph or diagnostic tensor is
        # carried into the next output, profile, or case.
        parts = torch.autograd.grad(outputs[index], variables, retain_graph=False)
        gradients.append(
            torch.cat([part.reshape(-1) for part in parts]).detach().numpy()
        )
        del result, outputs, variables, parts
    return values, np.array(gradients), diagnostics


def numpy_observables(case, times, profile, cfg, vector=None):
    if vector is None:
        vector = np.array(
            [*case["boundary"], case["initial"], case["drift"], case["sigma"]]
        )
    b, x, a, sigma = vector[:-3], *vector[-3:]
    model = SmoothRiskChannel(
        times,
        b,
        a,
        sigma,
        discount=case["discount"],
        cutoff=cfg["cutoff"],
        mass_tolerance=cfg["mass_tolerance"],
        minimum_gap=cfg["minimum_gap"],
        **profile,
    )
    norm = model.normalization
    return np.array(
        [model.evaluate(x - b[0]).value, norm.k, norm.survival_slope, norm.c_integral]
    )


def case_record(case, cfg):
    record = {"case": case, "attempts": []}
    for profile in cfg["profiles"]:
        attempt = {"profile": profile}
        try:
            value, gradient, result = torch_observables(
                case, cfg["times"], profile, cfg
            )
            reference = numpy_observables(case, cfg["times"], profile, cfg)
            translation = gradient[:, : len(case["boundary"]) + 1].sum(axis=-1)
            attempt.update(
                observables=value,
                gradients=gradient,
                numpy_reference=reference,
                normalization=result["normalization"],
                translation_residual=translation,
                unallocated_mass=result["unallocated_mass"],
                numpy_check=comparison(
                    value,
                    reference,
                    cfg["numpy_absolute_tolerance"],
                    cfg["numpy_relative_tolerance"],
                ),
                accepted=True,
            )
            attempt["passed"] = bool(
                attempt["numpy_check"]["passed"]
                and np.isfinite(gradient).all()
                and np.max(np.abs(translation)) <= cfg["translation_tolerance"]
            )
        except Exception as error:
            attempt.update(
                accepted=False,
                passed=False,
                error_type=type(error).__name__,
                error=str(error),
            )
        record["attempts"].append(attempt)
    checks = {"both_grids": all(r["passed"] for r in record["attempts"])}
    if all(r["accepted"] for r in record["attempts"]):
        coarse, fine = record["attempts"]
        record["value_refinement"] = comparison(
            coarse["observables"],
            fine["observables"],
            cfg["grid_absolute_tolerance"],
            cfg["grid_relative_tolerance"],
        )
        record["gradient_refinement"] = comparison(
            coarse["gradients"],
            fine["gradients"],
            cfg["gradient_grid_absolute_tolerance"],
            cfg["gradient_grid_relative_tolerance"],
        )
        checks.update(
            values_refined=record["value_refinement"]["passed"],
            gradients_refined=record["gradient_refinement"]["passed"],
        )
        if case["name"] in cfg["finite_difference_cases"]:
            stencil = []
            try:
                vector = np.array(
                    [*case["boundary"], case["initial"], case["drift"], case["sigma"]]
                )
                step = cfg["finite_difference_step"]
                for coordinate in range(len(vector)):
                    increment = np.zeros_like(vector)
                    increment[coordinate] = step
                    plus = numpy_observables(
                        case, cfg["times"], cfg["profiles"][0], cfg, vector + increment
                    )
                    minus = numpy_observables(
                        case, cfg["times"], cfg["profiles"][0], cfg, vector - increment
                    )
                    stencil.append(
                        {
                            "coordinate": coordinate,
                            "plus": plus,
                            "minus": minus,
                            "derivative": (plus - minus) / (2 * step),
                        }
                    )
                finite_difference = np.array([r["derivative"] for r in stencil]).T
                record["finite_difference_check"] = comparison(
                    coarse["gradients"],
                    finite_difference,
                    cfg["finite_difference_absolute_tolerance"],
                    cfg["finite_difference_relative_tolerance"],
                )
                checks["finite_difference"] = record["finite_difference_check"][
                    "passed"
                ]
            except Exception as error:
                checks["finite_difference"] = False
                record["finite_difference_error"] = {
                    "type": type(error).__name__,
                    "message": str(error),
                }
            record["finite_difference_stencil"] = stencil
    record.update(checks=checks, passed=bool(all(checks.values())))
    return json_ready(record)


def batch_and_stopped(cfg, records):
    cases = cfg["cases"][:5]
    model = TorchSmoothRiskChannel(
        cfg["times"], discount=0.7, cutoff=cfg["cutoff"], **cfg["profiles"][0]
    )
    variables = tuple(
        torch.tensor([r[key] for r in cases], dtype=torch.float64, requires_grad=True)
        for key in ["boundary", "initial", "drift", "sigma"]
    )
    result = model.evaluate(*variables)
    values = torch.stack(
        [
            result.value,
            result.normalization.k,
            result.normalization.survival_slope,
            result.normalization.c_integral,
        ],
        dim=-1,
    )
    expected = np.array([r["attempts"][0]["observables"] for r in records[:5]])
    weights = torch.arange(1, 6, dtype=torch.float64) / 5
    parts = torch.autograd.grad((result.value * weights).sum(), variables)
    gradients = torch.cat([parts[0], *[p[:, None] for p in parts[1:]]], dim=-1).numpy()
    expected_gradient = (
        np.array([r["attempts"][0]["gradients"][0] for r in records[:5]])
        * weights.numpy()[:, None]
    )
    with torch.no_grad():
        shifted = model(
            variables[0] + 3.5, variables[1] + 3.5, variables[2], variables[3]
        )
    record = {
        "values": values,
        "gradients": gradients,
        "weights": weights,
        "value_check": comparison(
            values.detach().numpy(),
            expected,
            cfg["batch_absolute_tolerance"],
            cfg["batch_relative_tolerance"],
        ),
        "gradient_check": comparison(
            gradients,
            expected_gradient,
            cfg["batch_absolute_tolerance"],
            cfg["batch_relative_tolerance"],
        ),
        "shift_check": comparison(
            shifted.detach().numpy(), expected[:, 0], cfg["translation_tolerance"], 0
        ),
    }
    stopped_variables = tuple(
        torch.tensor(v, dtype=torch.float64, requires_grad=True)
        for v in [
            [r["boundary"] for r in cases[:3]],
            [
                cases[0]["boundary"][0] - 0.1,
                cases[1]["boundary"][0],
                cases[2]["initial"],
            ],
            [1e300, -1e300, 0.03],
            [1e-100, 1e-200, 0.28],
        ]
    )
    stopped = model.evaluate(*stopped_variables)
    stopped_gradients = torch.autograd.grad(stopped.value.sum(), stopped_variables)
    stopped_check = bool(
        stopped.value[:2].tolist() == [1.0, 1.0]
        and stopped.normalization.evaluated.tolist() == [False, False, True]
        and all(
            torch.isfinite(g).all() and g[:2].abs().sum() == 0
            for g in stopped_gradients
        )
    )
    record.update(
        stopped_values=stopped.value,
        stopped_gradients=stopped_gradients,
        normalization_evaluated=stopped.normalization.evaluated,
        stopped_check=stopped_check,
    )
    record["passed"] = bool(
        stopped_check
        and all(
            record[k]["passed"]
            for k in ["value_check", "gradient_check", "shift_check"]
        )
    )
    return json_ready(record)


def contact_record(case, cfg):
    record = {"name": case["name"], "attempts": []}
    margins = np.array(cfg["contact_margins"])
    for profile in cfg["profiles"]:
        attempt = {"profile": profile, "margins": margins}
        try:
            model = TorchSmoothRiskChannel(
                cfg["times"], discount=case["discount"], cutoff=cfg["cutoff"], **profile
            )
            initial = torch.tensor(case["boundary"][0] + margins, requires_grad=True)
            result = model.evaluate(
                torch.tensor(case["boundary"], dtype=torch.float64),
                initial,
                case["drift"],
                case["sigma"],
            )
            derivative = torch.autograd.grad(result.value.sum(), initial)[0]
            coefficient = result.normalization.survival_slope / (
                case["sigma"] ** 2 * result.normalization.c_integral
            )
            value_error = (
                (1 - result.value) / (coefficient * torch.tensor(margins).square()) - 1
            ).abs()
            derivative_error = (
                derivative / (-2 * coefficient * torch.tensor(margins)) - 1
            ).abs()
            attempt.update(
                values=result.value,
                derivatives=derivative,
                coefficient=coefficient,
                relative_value_error=value_error,
                relative_derivative_error=derivative_error,
                passed=bool(
                    value_error[-1] <= cfg["contact_coefficient_relative_tolerance"]
                    and derivative_error[-1]
                    <= cfg["contact_derivative_relative_tolerance"]
                    and torch.all(derivative < 0)
                ),
            )
        except Exception as error:
            attempt.update(
                passed=False, error_type=type(error).__name__, error=str(error)
            )
        record["attempts"].append(json_ready(attempt))
    record["passed"] = all(a["passed"] for a in record["attempts"])
    return json_ready(record)


def affine_reference(vector, horizon, discount):
    b0, b1, initial, mu, sigma = vector
    x, a = initial - b0, mu - (b1 - b0) / horizon
    scale = sigma * mp.sqrt(horizon)
    root = mp.sqrt(a * a + 2 * discount * sigma * sigma)
    z, d = a * horizon / scale, root * horizon / scale
    phi = lambda u: mp.exp(-u * u / 2) / mp.sqrt(2 * mp.pi)
    f = mp.ncdf((-x - a * horizon) / scale) + mp.exp(
        -2 * a * x / (sigma * sigma)
    ) * mp.ncdf((-x + a * horizon) / scale)
    g = mp.exp(-(a + root) * x / (sigma * sigma)) * mp.ncdf(
        (-x + root * horizon) / scale
    )
    g += mp.exp(-(a - root) * x / (sigma * sigma)) * mp.ncdf(
        (-x - root * horizon) / scale
    )
    entry = 2 * (phi(z) + z * mp.ncdf(z)) / scale
    deficit = (a + root * (2 * mp.ncdf(d) - 1)) / (sigma * sigma) + 2 * phi(d) / scale
    k = entry / deficit
    return [(f - k * g) / (1 - k), k, entry, (deficit - entry) / discount]


def affine_record(case, cfg):
    row = {"case": case}
    try:
        inputs = {
            "boundary": [0.0, 0.0],
            "initial": case["margin"],
            "drift": case["drift"],
            "sigma": case["sigma"],
            "discount": case["discount"],
        }
        actual, gradients, _ = torch_observables(
            inputs, [0, case["horizon"]], cfg["profiles"][0], cfg
        )
        vector = list(map(mp.mpf, [0, 0, case["margin"], case["drift"], case["sigma"]]))
        horizon, discount = map(mp.mpf, [case["horizon"], case["discount"]])
        reference = affine_reference(vector, horizon, discount)
        derivatives = [
            [
                mp.diff(
                    lambda value, i=i, j=j: affine_reference(
                        vector[:i] + [value] + vector[i + 1 :], horizon, discount
                    )[j],
                    vector[i],
                )
                for i in range(5)
            ]
            for j in range(4)
        ]
        value_check = comparison(
            actual,
            list(map(float, reference)),
            cfg["affine_absolute_tolerance"],
            cfg["affine_relative_tolerance"],
        )
        gradient_check = comparison(
            gradients,
            [[float(v) for v in r] for r in derivatives],
            cfg["affine_absolute_tolerance"],
            cfg["affine_relative_tolerance"],
        )
        row.update(
            observables=actual,
            gradients=gradients,
            reference=[mp.nstr(v, 80) for v in reference],
            reference_gradients=[[mp.nstr(v, 80) for v in r] for r in derivatives],
            value_check=value_check,
            gradient_check=gradient_check,
            passed=bool(value_check["passed"] and gradient_check["passed"]),
        )
    except Exception as error:
        row.update(passed=False, error_type=type(error).__name__, error=str(error))
    return row


def entrance_record(a, cfg):
    variables = [
        torch.tensor(v, dtype=torch.float64, requires_grad=True) for v in [a, 1.0, 1.0]
    ]
    value = _affine_survival_slope(*variables)
    derivatives = torch.autograd.grad(value, variables)
    z = mp.mpf(a)
    phi, cdf = mp.exp(-z * z / 2) / mp.sqrt(2 * mp.pi), mp.ncdf(z)
    reference = [2 * (phi + z * cdf), 2 * cdf, -2 * (phi + 2 * z * cdf), -phi]
    actual = [value.item()] + [v.item() for v in derivatives]
    check = comparison(
        actual,
        list(map(float, reference)),
        cfg["entrance_absolute_tolerance"],
        cfg["entrance_relative_tolerance"],
    )
    return {
        "drift": a,
        "sigma": 1.0,
        "duration": 1.0,
        "order": ["value", "drift", "sigma", "duration"],
        "actual": actual,
        "reference": [mp.nstr(v, 80) for v in reference],
        "check": check,
        "passed": check["passed"],
    }


def rejection_records():
    boundary = torch.zeros(2, dtype=torch.float64)
    calls = {
        "nonpositive_discount": lambda: TorchSmoothRiskChannel([0, 1], discount=0),
        "normalization_gap": lambda: TorchSmoothRiskChannel([0, 1], discount=1e-10)(
            boundary, 0.2, 0.0, 0.3
        ),
        "unresolved_entry_flux": lambda: TorchSmoothRiskChannel(
            [0, 0.5, 1], discount=0.7, nodes=16, cutoff=3
        )(torch.zeros(3, dtype=torch.float64), 0.2, 0.0, 0.01),
        "unsupported_live_diffusion": lambda: TorchSmoothRiskChannel(
            [0, 1], discount=0.7
        )(boundary, 0.2, 0.0, 1e-100),
        "differentiable_discount": lambda: TorchSmoothRiskChannel(
            [0, 1], discount=torch.tensor(0.7, requires_grad=True)
        ),
    }
    records = []
    for name, call in calls.items():
        try:
            call()
            records.append(
                {"name": name, "passed": False, "unexpected_acceptance": True}
            )
        except (ValueError, ArithmeticError) as error:
            records.append(
                {
                    "name": name,
                    "passed": True,
                    "error_type": type(error).__name__,
                    "message": str(error),
                }
            )
        except Exception as error:
            records.append(
                {
                    "name": name,
                    "passed": False,
                    "error_type": type(error).__name__,
                    "message": str(error),
                }
            )
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        raise ValueError("source-commit must be a published full commit identity")
    args.output.mkdir(parents=True, exist_ok=False)
    cfg = json.loads((ROOT / "torch_smooth_risk_protocol.json").read_text())
    sources, started = source_identity(), time.perf_counter()
    torch.set_num_threads(1)
    mp.mp.dps = cfg["reference_decimal_digits"]
    write(
        args.output,
        "started.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "runner_execution_revision": 2,
            "source_commit_declared": args.source_commit,
            "source_sha256": sources,
            "protocol": cfg,
        },
    )
    records = []
    for case in cfg["cases"]:
        record = case_record(case, cfg)
        write(args.output, f"case_{case['name']}.json", record)
        records.append(record)
        print(
            json.dumps({"case": case["name"], "passed": record["passed"]}), flush=True
        )
    try:
        batch = batch_and_stopped(cfg, records)
    except Exception as error:
        batch = {
            "passed": False,
            "error_type": type(error).__name__,
            "error": str(error),
        }
    write(args.output, "batch_stopped.json", batch)
    contact = [
        contact_record(c, cfg)
        for c in cfg["cases"]
        if c["name"] in cfg["contact_cases"]
    ]
    write(args.output, "contact.json", contact)
    affine = [affine_record(c, cfg) for c in cfg["affine_cases"]]
    write(args.output, "affine_reference.json", affine)
    entrance = []
    for a in cfg["entrance_drifts"]:
        try:
            entrance.append(entrance_record(a, cfg))
        except Exception as error:
            entrance.append(
                {
                    "drift": a,
                    "passed": False,
                    "error_type": type(error).__name__,
                    "message": str(error),
                }
            )
    write(args.output, "entrance_reference.json", entrance)
    rejections = rejection_records()
    write(args.output, "rejections.json", rejections)
    unchanged = sources == source_identity()
    passed = (
        unchanged
        and batch["passed"]
        and all(r["passed"] for r in records + contact + affine + entrance + rejections)
    )
    summary = {
        "schema": "hepta.hcsn.torch-smooth-risk.results.v2",
        "runner_execution_revision": 2,
        "graph_lifetime": "Recompute each scalar VJP with retain_graph=False; immediately materialize diagnostic values. All cases, grids and tolerances unchanged.",
        "passed": bool(passed),
        "source_commit_declared": args.source_commit,
        "source_sha256": sources,
        "source_unchanged": unchanged,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - started,
        "timer_scope": "Qualification body after imports; diagnostic duration, not a performance comparison.",
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "mpmath_dps": mp.mp.dps,
            "torch_threads": torch.get_num_threads(),
        },
        "protocol": cfg,
        "records": records,
        "batch_stopped": batch,
        "contact": contact,
        "affine_reference": affine,
        "entrance_reference": entrance,
        "rejections": rejections,
        "interpretation": cfg["interpretation"],
    }
    write(args.output, "summary.json", summary)
    print(
        json.dumps({"passed": bool(passed), "source_unchanged": unchanged}), flush=True
    )
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
