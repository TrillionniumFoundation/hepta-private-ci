"""Checkpointed row-wise repeat of the frozen independent C1 VJP audit."""

import argparse
from datetime import datetime, timezone
import gc
import hashlib
import json
import os
from pathlib import Path
import traceback

import numpy as np
import torch
from threadpoolctl import threadpool_limits

import independent_probe as frozen


def source_hashes():
    names = frozen.SOURCE_FILES + [
        "audit/torch_smooth_review/independent_probe_v2.py",
        "audit/torch_smooth_review/protocol_v1.json",
        "audit/torch_smooth_review/protocol_v2.json",
    ]
    return {
        name: hashlib.sha256((frozen.RESEARCH / name).read_bytes()).hexdigest()
        for name in names
    }


def one_graph(model, row, initial, observable, *, detached_k=False):
    inputs = [
        torch.tensor(value, dtype=torch.float64, requires_grad=True)
        for value in (frozen.PATHS[row], initial, 0.03, 0.28)
    ]
    result = model.evaluate(*inputs)
    norm = result.normalization
    outputs = [result.value, norm.survival_slope, norm.c_integral, norm.k]
    values = np.array([float(value.detach()) for value in outputs])
    chosen = outputs[observable]
    if detached_k:
        k = norm.k.detach()
        chosen = (result.first_hit_probability - k * result.discounted_hit) / (1 - k)
    parts = torch.autograd.grad(chosen, inputs)
    gradient = frozen.flatten(parts)
    del inputs, result, norm, outputs, chosen, parts
    gc.collect()
    return values, gradient


def row_summed_profile(nodes, time_nodes, emit, *, ablation):
    model = frozen.TorchSmoothRiskChannel(
        frozen.TIMES, discount=0.7, nodes=nodes, time_nodes=time_nodes
    )
    values = np.zeros(4)
    jacobian = np.zeros((4, 14))
    detached = np.zeros(14)
    for observable in range(4):
        for row in range(2):
            raw_values, gradient = one_graph(
                model, row, frozen.INITIAL[row], observable
            )
            weight = frozen.UPSTREAM[row]
            values[observable] += weight * raw_values[observable]
            jacobian[observable, 5 * row : 5 * row + 5] += weight * gradient[:5]
            jacobian[observable, 10 + row] += weight * gradient[5]
            jacobian[observable, 12:] += weight * gradient[6:]
            emit(
                "row_vjp",
                {
                    "nodes": nodes,
                    "time_nodes": time_nodes,
                    "row": row,
                    "observable": frozen.OBSERVABLES[observable],
                    "raw_values": raw_values.tolist(),
                    "gradient": gradient.tolist(),
                },
            )
    if ablation:
        for row in range(2):
            _, gradient = one_graph(model, row, frozen.INITIAL[row], 0, detached_k=True)
            weight = frozen.UPSTREAM[row]
            detached[5 * row : 5 * row + 5] += weight * gradient[:5]
            detached[10 + row] += weight * gradient[5]
            detached[12:] += weight * gradient[6:]
            emit("detached_k_row_vjp", {"row": row, "gradient": gradient.tolist()})
    with torch.no_grad():
        result = model.evaluate(
            torch.tensor(frozen.PATHS), torch.tensor(frozen.INITIAL), 0.03, 0.28
        )
        norm = result.normalization
        observables = torch.stack(
            [result.value, norm.survival_slope, norm.c_integral, norm.k], -1
        )
        batch_values = (
            (observables * torch.tensor(frozen.UPSTREAM[:, None])).sum(0).numpy()
        )
    batch_residual = float(np.max(np.abs(values - batch_values)))
    del result, norm, observables, model
    gc.collect()
    return values, jacobian, detached, batch_residual


def check_gradients(emit):
    vector = np.concatenate([frozen.PATHS.reshape(-1), frozen.INITIAL, [0.03, 0.28]])
    values, jacobian, detached, coarse_batch_residual = row_summed_profile(
        192, 32, emit, ablation=True
    )
    differences = []
    for step in [1e-6, 5e-7]:
        reference_jacobian = np.zeros_like(jacobian)
        stencils = []
        for coordinate in range(vector.size):
            increment = np.zeros_like(vector)
            increment[coordinate] = step
            positive = frozen.reference(vector + increment)
            negative = frozen.reference(vector - increment)
            reference_jacobian[:, coordinate] = (positive - negative) / (2 * step)
            stencil = {
                "step": step,
                "coordinate": coordinate,
                "positive_observables": positive.tolist(),
                "negative_observables": negative.tolist(),
                "derivative": reference_jacobian[:, coordinate].tolist(),
            }
            stencils.append(stencil)
            emit("numpy_finite_difference", stencil)
        error = np.abs(jacobian - reference_jacobian)
        differences.append(
            {
                "step": step,
                "jacobian": reference_jacobian.tolist(),
                "stencils": stencils,
                "maximum_absolute_error": float(error.max()),
                "per_observable_maximum_absolute_error": error.max(axis=1).tolist(),
                "passed": bool(
                    np.all(error <= 5e-7 + 2e-6 * np.abs(reference_jacobian))
                ),
                "detached_k_value_gradient_maximum_absolute_error": float(
                    np.max(np.abs(detached - reference_jacobian[0]))
                ),
            }
        )
    refined_values, refined_jacobian, _, fine_batch_residual = row_summed_profile(
        384, 64, emit, ablation=False
    )
    value_error = float(np.max(np.abs(values - refined_values)))
    gradient_error = float(np.max(np.abs(jacobian - refined_jacobian)))
    translation_residual = float(abs(jacobian[0, :12].sum()))
    return {
        "boundary": frozen.PATHS.tolist(),
        "initial": frozen.INITIAL.tolist(),
        "drift": 0.03,
        "sigma": 0.28,
        "upstream": frozen.UPSTREAM.tolist(),
        "observables": frozen.OBSERVABLES,
        "coordinate_count": vector.size,
        "torch_values": values.tolist(),
        "numpy_values": frozen.reference(vector).tolist(),
        "torch_jacobian": jacobian.tolist(),
        "detached_k_value_gradient": detached.tolist(),
        "finite_difference_checks": differences,
        "refined_torch_values": refined_values.tolist(),
        "refined_torch_jacobian": refined_jacobian.tolist(),
        "refinement_maximum_value_error": value_error,
        "refinement_maximum_gradient_error": gradient_error,
        "joint_translation_gradient_residual": translation_residual,
        "batched_forward_vs_row_sum_residual": [
            coarse_batch_residual,
            fine_batch_residual,
        ],
        "backward_execution": "row-wise VJPs summed into the shared-input layout",
        "passed": (
            all(row["passed"] for row in differences)
            and value_error <= 2e-8
            and gradient_error <= 2e-7
            and translation_residual <= 5e-10
            and max(coarse_batch_residual, fine_batch_residual) <= 3e-12
        ),
    }


def check_contact(emit):
    margins = np.array([0.01, 0.0025, 0.000625])
    records = []
    for nodes, time_nodes in [(192, 32), (384, 64)]:
        model = frozen.TorchSmoothRiskChannel(
            frozen.TIMES, discount=0.7, nodes=nodes, time_nodes=time_nodes
        )
        values, dx, da, ds, coefficient, detached_da = [
            np.zeros((2, 3)) for _ in range(6)
        ]
        for row in range(2):
            for column, margin in enumerate(margins):
                initial = frozen.PATHS[row, 0] + margin
                outputs, gradient = one_graph(model, row, initial, 0)
                _, ablated = one_graph(model, row, initial, 0, detached_k=True)
                values[row, column] = outputs[0]
                dx[row, column], da[row, column], ds[row, column] = gradient[5:]
                coefficient[row, column] = outputs[1] / (0.28**2 * outputs[2])
                detached_da[row, column] = ablated[6]
                emit(
                    "contact",
                    {
                        "nodes": nodes,
                        "time_nodes": time_nodes,
                        "row": row,
                        "margin": float(margin),
                        "values": outputs.tolist(),
                        "gradient": gradient.tolist(),
                        "detached_k_gradient": ablated.tolist(),
                    },
                )
        records.append(
            {
                "nodes": nodes,
                "time_nodes": time_nodes,
                "margins": margins.tolist(),
                "values": values.tolist(),
                "initial_derivative": dx.tolist(),
                "drift_derivative": da.tolist(),
                "sigma_derivative": ds.tolist(),
                "quadratic_coefficient": coefficient.tolist(),
                "value_quadratic_relative_error": (
                    (1 - values) / (coefficient * margins**2) - 1
                ).tolist(),
                "initial_derivative_linear_relative_error": (
                    dx / (-2 * coefficient * margins) - 1
                ).tolist(),
                "drift_derivative_over_margin_squared": (da / margins**2).tolist(),
                "detached_k_drift_derivative_over_margin": (
                    detached_da / margins
                ).tolist(),
            }
        )
        del model
        gc.collect()
    return {
        "records": records,
        "status": "diagnostic_only_not_an_exact_finite_grid_C1_proof",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if len(args.source_commit) != 40 or any(
        c not in "0123456789abcdef" for c in args.source_commit
    ):
        raise ValueError("source commit must be a full hexadecimal SHA")
    partial = args.output.with_suffix(".partial.json")
    if args.output.exists() or partial.exists():
        raise FileExistsError("choose a new output; prior evidence is immutable")
    torch.set_num_threads(1)
    before = source_hashes()
    report = {
        "schema": "torch_smooth_independent_review_v2",
        "source_commit": args.source_commit,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256_before": before,
        "scope": "FP64 fixed q>0 and times; knots/absolute initial/drift/sigma row-summed VJP",
        "not_claimed": [
            "q or time-grid gradients",
            "uniform integral error bound",
            "exact finite-grid C1",
            "large-batch retained-graph performance",
        ],
        "prior_attempt": "failure_v1.json",
        "completed_stages": [],
        "status": "running",
        "versions": {"numpy": np.__version__, "torch": torch.__version__},
        "thread_configuration": {
            "torch": torch.get_num_threads(),
            "threadpool_limits": 1,
            "environment": {
                key: os.environ.get(key)
                for key in [
                    "OMP_NUM_THREADS",
                    "OPENBLAS_NUM_THREADS",
                    "MKL_NUM_THREADS",
                ]
            },
        },
    }

    def emit(stage, data):
        report["completed_stages"].append({"stage": stage, "data": data})
        temporary = partial.with_suffix(".tmp.json")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        temporary.replace(partial)
        print(
            json.dumps(
                {
                    "completed_stage": stage,
                    "stage_count": len(report["completed_stages"]),
                }
            ),
            flush=True,
        )

    emit("started", {"source_commit": args.source_commit})
    try:
        with threadpool_limits(limits=1):
            report["gradients"] = check_gradients(emit)
            emit("gradients_complete", {"passed": report["gradients"]["passed"]})
            report["contact"] = check_contact(emit)
            emit("contact_complete", {})
            report["fixed_configuration"] = frozen.probe_fixed_configuration()
            emit("configuration_complete", report["fixed_configuration"])
        report["passed"] = (
            report["gradients"]["passed"] and report["fixed_configuration"]["passed"]
        )
        report["status"] = "completed"
    except Exception as error:
        report["passed"] = False
        report["status"] = "failed"
        report["exception"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    report["source_sha256_after"] = source_hashes()
    report["source_unchanged"] = before == report["source_sha256_after"]
    report["passed"] = report["passed"] and report["source_unchanged"]
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "status": report["status"],
                "passed": report["passed"],
            }
        ),
        flush=True,
    )
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
