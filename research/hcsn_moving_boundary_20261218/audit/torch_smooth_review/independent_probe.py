"""Small independent VJP audit; no timings or training claims are produced."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import torch
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent.parent
sys.path.insert(0, str(RESEARCH))

from smooth_risk import SmoothRiskChannel
from torch_smooth_risk import TorchSmoothRiskChannel

TIMES = np.array([0.0, 0.25, 0.6, 1.1, 1.6])
PATHS = np.array(
    [[0.17, 0.21, 0.245, 0.195, 0.15], [-0.08, -0.105, -0.035, -0.115, -0.05]]
)
INITIAL = np.array([0.40, 0.29])
UPSTREAM = np.array([0.7, -1.3])
OBSERVABLES = ["value", "survival_slope", "c_integral", "k"]
SOURCE_FILES = [
    "torch_smooth_risk.py",
    "torch_boundary.py",
    "smooth_risk.py",
    "moving_boundary.py",
    "audit/torch_smooth_review/independent_probe.py",
]


def hashes():
    return {
        name: hashlib.sha256((RESEARCH / name).read_bytes()).hexdigest()
        for name in SOURCE_FILES
    }


def split(vector):
    return vector[:10].reshape(2, 5), vector[10:12], vector[12], vector[13]


def reference(vector):
    boundary, initial, drift, sigma = split(vector)
    values = []
    for b, x in zip(boundary, initial):
        channel = SmoothRiskChannel(TIMES, b, drift, sigma, discount=0.7)
        norm = channel.normalization
        values.append(
            [
                channel.evaluate(x - b[0]).value,
                norm.survival_slope,
                norm.c_integral,
                norm.k,
            ]
        )
    return (np.array(values) * UPSTREAM[:, None]).sum(axis=0)


def tensor_inputs(vector):
    return [
        torch.tensor(value, dtype=torch.float64, requires_grad=True)
        for value in split(vector)
    ]


def flatten(parts):
    return np.concatenate([part.detach().numpy().reshape(-1) for part in parts])


def torch_observables(model, inputs):
    result = model.evaluate(*inputs)
    norm = result.normalization
    observables = torch.stack(
        [result.value, norm.survival_slope, norm.c_integral, norm.k], dim=-1
    )
    projected = (observables * torch.tensor(UPSTREAM[:, None])).sum(dim=0)
    derivatives = [
        flatten(torch.autograd.grad(value, inputs, retain_graph=True))
        for value in projected
    ]
    detached_k = norm.k.detach()
    detached_value = result.first_hit_probability - detached_k * result.discounted_hit
    detached_value = detached_value / (1 - detached_k)
    loss = (detached_value * torch.tensor(UPSTREAM)).sum()
    detached_gradient = flatten(torch.autograd.grad(loss, inputs))
    return result, projected.detach().numpy(), np.array(derivatives), detached_gradient


def probe_gradients():
    vector = np.concatenate([PATHS.reshape(-1), INITIAL, [0.03, 0.28]])
    _, values, gradients, detached = torch_observables(
        TorchSmoothRiskChannel(TIMES, discount=0.7), tensor_inputs(vector)
    )
    finite_differences = []
    for step in [1e-6, 5e-7]:
        jacobian = np.zeros_like(gradients)
        for coordinate in range(vector.size):
            increment = np.zeros_like(vector)
            increment[coordinate] = step
            jacobian[:, coordinate] = (
                reference(vector + increment) - reference(vector - increment)
            ) / (2 * step)
        error = np.abs(gradients - jacobian)
        finite_differences.append(
            {
                "step": step,
                "jacobian": jacobian.tolist(),
                "maximum_absolute_error": float(error.max()),
                "per_observable_maximum_absolute_error": error.max(axis=1).tolist(),
                "passed": bool(np.all(error <= 5e-7 + 2e-6 * np.abs(jacobian))),
                "detached_k_value_gradient_maximum_absolute_error": float(
                    np.max(np.abs(detached - jacobian[0]))
                ),
            }
        )
    _, refined_values, refined_gradients, _ = torch_observables(
        TorchSmoothRiskChannel(TIMES, discount=0.7, nodes=384, time_nodes=64),
        tensor_inputs(vector),
    )
    refinement_value_error = float(np.max(np.abs(values - refined_values)))
    refinement_gradient_error = float(np.max(np.abs(gradients - refined_gradients)))
    translation_residual = float(abs(gradients[0, :12].sum()))
    return {
        "boundary": PATHS.tolist(),
        "initial": INITIAL.tolist(),
        "drift": 0.03,
        "sigma": 0.28,
        "upstream": UPSTREAM.tolist(),
        "observables": OBSERVABLES,
        "coordinate_count": vector.size,
        "torch_values": values.tolist(),
        "numpy_values": reference(vector).tolist(),
        "torch_jacobian": gradients.tolist(),
        "detached_k_value_gradient": detached.tolist(),
        "finite_difference_checks": finite_differences,
        "refined_torch_values": refined_values.tolist(),
        "refined_torch_jacobian": refined_gradients.tolist(),
        "refinement_maximum_value_error": refinement_value_error,
        "refinement_maximum_gradient_error": refinement_gradient_error,
        "joint_translation_gradient_residual": translation_residual,
        "passed": (
            all(row["passed"] for row in finite_differences)
            and refinement_value_error <= 2e-8
            and refinement_gradient_error <= 2e-7
            and translation_residual <= 5e-10
        ),
    }


def probe_contact():
    margins = np.array([0.01, 0.0025, 0.000625])
    records = []
    for nodes, time_nodes in [(192, 32), (384, 64)]:
        model = TorchSmoothRiskChannel(
            TIMES, discount=0.7, nodes=nodes, time_nodes=time_nodes
        )
        boundary = torch.tensor(PATHS[:, None, :], dtype=torch.float64)
        initial = torch.tensor(PATHS[:, 0, None] + margins, requires_grad=True)
        drift = torch.full((2, 3), 0.03, dtype=torch.float64, requires_grad=True)
        sigma = torch.full((2, 3), 0.28, dtype=torch.float64, requires_grad=True)
        result = model.evaluate(boundary, initial, drift, sigma)
        parts = torch.autograd.grad(
            result.value.sum(), (initial, drift, sigma), retain_graph=True
        )
        k = result.normalization.k.detach()
        detached_value = (result.first_hit_probability - k * result.discounted_hit) / (
            1 - k
        )
        detached_drift = torch.autograd.grad(detached_value.sum(), drift)[0]
        coefficient = (
            (
                result.normalization.survival_slope
                / (sigma.square() * result.normalization.c_integral)
            )
            .detach()
            .numpy()
        )
        values = result.value.detach().numpy()
        gradients = [part.detach().numpy() for part in parts]
        records.append(
            {
                "nodes": nodes,
                "time_nodes": time_nodes,
                "margins": margins.tolist(),
                "values": values.tolist(),
                "initial_derivative": gradients[0].tolist(),
                "drift_derivative": gradients[1].tolist(),
                "sigma_derivative": gradients[2].tolist(),
                "quadratic_coefficient": coefficient.tolist(),
                "value_quadratic_relative_error": (
                    (1 - values) / (coefficient * margins**2) - 1
                ).tolist(),
                "initial_derivative_linear_relative_error": (
                    gradients[0] / (-2 * coefficient * margins) - 1
                ).tolist(),
                "drift_derivative_over_margin_squared": (
                    gradients[1] / margins**2
                ).tolist(),
                "detached_k_drift_derivative_over_margin": (
                    detached_drift.detach().numpy() / margins
                ).tolist(),
            }
        )
    return {
        "records": records,
        "status": "diagnostic_only_not_an_exact_finite_grid_C1_proof",
    }


def probe_fixed_configuration():
    results = []
    for label, kwargs in [
        ("trainable_discount", {"discount": torch.tensor(0.7, requires_grad=True)}),
        ("non_scalar_discount", {"discount": torch.tensor([0.7])}),
        ("trainable_times", {"times": torch.tensor(TIMES, requires_grad=True)}),
    ]:
        configuration = {"times": TIMES, "discount": 0.7}
        configuration.update(kwargs)
        try:
            TorchSmoothRiskChannel(**configuration)
            results.append({"case": label, "rejected": False})
        except (ValueError, TypeError) as error:
            results.append(
                {
                    "case": label,
                    "rejected": True,
                    "exception_type": type(error).__name__,
                    "message": str(error),
                }
            )
    model = TorchSmoothRiskChannel(
        TIMES, discount=torch.tensor(0.7, dtype=torch.float64)
    )
    repeated_gradients = []
    for _ in range(2):
        initial = torch.tensor(0.4, dtype=torch.float64, requires_grad=True)
        value = model(torch.tensor(PATHS[0]), initial, 0.03, 0.28)
        repeated_gradients.append(float(torch.autograd.grad(value, initial)[0]))
    return {
        "cases": results,
        "repeated_forward_backward": repeated_gradients,
        "passed": all(result["rejected"] for result in results)
        and repeated_gradients[0] == repeated_gradients[1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new output; previous evidence is immutable")
    torch.set_num_threads(1)
    started = datetime.now(timezone.utc).isoformat()
    before = hashes()
    with threadpool_limits(limits=1):
        gradients = probe_gradients()
        contact = probe_contact()
        configuration = probe_fixed_configuration()
    after = hashes()
    report = {
        "schema": "torch_smooth_independent_review_v1",
        "started_utc": started,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "FP64 fixed q>0 and times; knots/absolute initial/drift/sigma VJP",
        "not_claimed": [
            "q or time-grid gradients",
            "uniform integral error bound",
            "exact finite-grid C1",
            "performance improvement",
        ],
        "source_sha256_before": before,
        "source_sha256_after": after,
        "source_unchanged": before == after,
        "versions": {"numpy": np.__version__, "torch": torch.__version__},
        "thread_configuration": {
            "torch": torch.get_num_threads(),
            "threadpool_limits": 1,
            "environment": {
                name: os.environ.get(name)
                for name in [
                    "OMP_NUM_THREADS",
                    "OPENBLAS_NUM_THREADS",
                    "MKL_NUM_THREADS",
                ]
            },
        },
        "gradients": gradients,
        "contact": contact,
        "fixed_configuration": configuration,
        "passed": gradients["passed"] and configuration["passed"] and before == after,
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "passed": report["passed"],
                "fd_max_error": max(
                    row["maximum_absolute_error"]
                    for row in gradients["finite_difference_checks"]
                ),
                "refinement_gradient_error": gradients[
                    "refinement_maximum_gradient_error"
                ],
            }
        )
    )
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
