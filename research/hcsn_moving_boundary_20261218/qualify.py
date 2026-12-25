"""Run the frozen numerical protocol and retain every resolution attempt."""

import argparse
import hashlib
import json
import platform
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
import torch

from moving_boundary import first_passage
from torch_boundary import MovingBoundary

ROOT = Path(__file__).resolve().parent


def source_identity():
    names = [
        "moving_boundary.py",
        "torch_boundary.py",
        "qualify.py",
        "protocol.json",
        "historical_cases.json",
    ]
    return {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in names
    }


def bridge_probability(case, samples, seed):
    """Independent conditional bridge Monte Carlo, with no missed crossings."""
    rng = np.random.default_rng(seed)
    times = np.asarray(case["times"])
    boundary = np.asarray(case["boundary"])
    dt = np.diff(times)
    increments = rng.normal(size=(samples, len(dt))) * case["sigma"] * np.sqrt(dt)
    absolute = case["initial"] + case["drift"] * times[1:] + increments.cumsum(axis=1)
    distance = np.column_stack(
        (np.full(samples, case["initial"] - boundary[0]), absolute - boundary[1:])
    )
    positive = np.maximum(distance, 0)
    segment_survival = -np.expm1(
        -2 * positive[:, :-1] * positive[:, 1:] / (case["sigma"] ** 2 * dt)
    )
    hit = 1 - np.prod(segment_survival, axis=1)
    return {
        "hit_probability": float(hit.mean()),
        "standard_error": float(hit.std(ddof=1) / np.sqrt(samples)),
        "samples": samples,
        "seed": seed,
    }


def tensor_value_gradient(case, nodes, discount, cutoff):
    layer = MovingBoundary(case["times"], nodes=nodes, discount=discount, cutoff=cutoff)
    inputs = tuple(
        torch.tensor(x, dtype=torch.float64, requires_grad=True)
        for x in (case["boundary"], case["initial"], case["drift"], case["sigma"])
    )
    hit, survival, g = layer(*inputs)
    gradient = torch.autograd.grad(hit + 0.37 * g, inputs)
    return {
        "hit_probability": hit.item(),
        "survival_probability": survival.item(),
        "discounted_hit": g.item(),
        "gradient": np.concatenate(
            [x.detach().numpy().reshape(-1) for x in gradient]
        ).tolist(),
    }


def build_cases(protocol):
    historical = json.loads((ROOT / "historical_cases.json").read_text())
    cases = []
    for name, item in historical["cases"].items():
        cases.append(
            {
                "name": name,
                "times": historical["times"],
                "boundary": item["log_barrier"],
                "initial": historical["initial_absolute_log_state"],
                "drift": historical["drift"],
                "sigma": historical["sigma"],
                "historical_probability_interval": item["quadrature_F"],
                "historical_bridge_probability": item["bridge_F"],
                "historical_bridge_half_width": historical[
                    "probability_hoeffding_half_width"
                ],
            }
        )
    rng = np.random.default_rng(protocol["random_seed"])
    for i in range(protocol["random_cases"]):
        segments = int(rng.choice([2, 4, 8, 16]))
        horizon = float(rng.uniform(0.7, 2.5))
        times = np.linspace(0, horizon, segments + 1)
        phase = times / horizon
        boundary = rng.uniform(-0.1, 0.1) * times
        boundary += rng.uniform(-0.1, 0.1) * np.sin(rng.uniform(1, 3) * np.pi * phase)
        cases.append(
            {
                "name": f"fresh_{i:02d}",
                "times": times.tolist(),
                "boundary": boundary.tolist(),
                "initial": float(rng.uniform(0.08, 0.6)),
                "drift": float(rng.uniform(-0.2, 0.2)),
                "sigma": float(rng.uniform(0.15, 0.45)),
            }
        )
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain existing results; choose a fresh output path")
    torch.set_num_threads(1)
    protocol = json.loads((ROOT / "protocol.json").read_text())["numeric"]
    initial_sources = source_identity()
    started = time.perf_counter()
    records = []
    all_passed = True
    for case_index, case in enumerate(build_cases(protocol)):
        record = {"case": case, "resolutions": []}
        for nodes in protocol["spatial_nodes"]:
            attempt = {"nodes": nodes}
            before = time.perf_counter()
            try:
                numpy_result = first_passage(
                    case["times"],
                    case["boundary"],
                    case["initial"],
                    case["drift"],
                    case["sigma"],
                    nodes=nodes,
                    discount=protocol["discount"],
                    cutoff=protocol["cutoff"],
                )
                attempt["numpy"] = asdict(numpy_result)
                attempt["torch"] = tensor_value_gradient(
                    case, nodes, protocol["discount"], protocol["cutoff"]
                )
                attempt["accepted"] = True
            except (ArithmeticError, ValueError) as exc:
                attempt.update(accepted=False, error=str(exc))
            attempt["wall_seconds"] = time.perf_counter() - before
            record["resolutions"].append(attempt)
        previous, final = record["resolutions"][-2:]
        checks = {"final_two_accepted": previous["accepted"] and final["accepted"]}
        if checks["final_two_accepted"]:
            keys = ["hit_probability", "survival_probability", "discounted_hit"]
            value_error = max(
                abs(final["torch"][k] - previous["torch"][k]) for k in keys
            )
            gradient_error = float(
                np.max(
                    np.abs(
                        np.array(final["torch"]["gradient"])
                        - previous["torch"]["gradient"]
                    )
                )
            )
            cross_error = max(abs(final["torch"][k] - final["numpy"][k]) for k in keys)
            record.update(
                value_refinement_error=value_error,
                gradient_refinement_error=gradient_error,
                numpy_torch_value_error=cross_error,
            )
            checks.update(
                value_refinement=value_error
                <= protocol["final_value_refinement_absolute_tolerance"],
                gradient_refinement=gradient_error
                <= protocol["final_gradient_refinement_absolute_tolerance"],
                independent_implementation=cross_error
                <= protocol["final_value_refinement_absolute_tolerance"],
                mass_balance=abs(final["numpy"]["unallocated_mass"])
                <= (
                    final["numpy"]["endpoint_tail_bound"]
                    + protocol["mass_balance_absolute_tolerance"]
                ),
            )
            if "historical_probability_interval" in case:
                lo, hi = case["historical_probability_interval"]
                estimate = final["numpy"]["hit_probability"]
                checks["historical_bracket"] = lo <= estimate <= hi
                checks["historical_bridge"] = (
                    abs(estimate - case["historical_bridge_probability"])
                    <= case["historical_bridge_half_width"]
                )
            if case_index < protocol["independent_bridge_cases"]:
                bridge = bridge_probability(
                    case,
                    protocol["independent_bridge_samples"],
                    protocol["random_seed"] + 1000 + case_index,
                )
                half_width = np.sqrt(
                    np.log(
                        2
                        * protocol["independent_bridge_cases"]
                        / protocol["bridge_family_alpha"]
                    )
                    / (2 * protocol["independent_bridge_samples"])
                )
                bridge["simultaneous_hoeffding_half_width"] = float(half_width)
                record["fresh_bridge"] = bridge
                checks["fresh_bridge"] = (
                    abs(bridge["hit_probability"] - final["numpy"]["hit_probability"])
                    <= half_width
                )
                parameters = np.array(
                    [*case["boundary"], case["initial"], case["drift"], case["sigma"]]
                )
                finite_difference = []
                step = protocol["finite_difference_step"]
                for coordinate in range(len(parameters)):
                    losses = []
                    for sign in [-1, 1]:
                        perturbed = parameters.copy()
                        perturbed[coordinate] += sign * step
                        value = first_passage(
                            case["times"],
                            perturbed[:-3],
                            *perturbed[-3:],
                            nodes=protocol["spatial_nodes"][-1],
                            discount=protocol["discount"],
                            cutoff=protocol["cutoff"],
                        )
                        losses.append(
                            value.hit_probability + 0.37 * value.discounted_hit
                        )
                    finite_difference.append((losses[1] - losses[0]) / (2 * step))
                fd_error = float(
                    np.max(
                        np.abs(np.array(finite_difference) - final["torch"]["gradient"])
                    )
                )
                record["finite_difference"] = {
                    "values": finite_difference,
                    "max_absolute_error": fd_error,
                }
                checks["finite_difference"] = (
                    fd_error <= protocol["finite_difference_absolute_tolerance"]
                )
        record["checks"] = {key: bool(value) for key, value in checks.items()}
        record["passed"] = bool(all(checks.values()))
        all_passed = all_passed and record["passed"]
        records.append(record)
        print(
            json.dumps({"case": case["name"], "passed": record["passed"]}), flush=True
        )
    if source_identity() != initial_sources:
        raise RuntimeError(
            "source files changed during execution; reject source attribution"
        )
    result = {
        "schema": "hepta.hcsn.moving-boundary.numeric-results.v1",
        "passed": all_passed,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - started,
        "source_sha256": initial_sources,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "torch": torch.__version__,
            "torch_threads": torch.get_num_threads(),
            "device": "cpu",
        },
        "records": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not all_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
