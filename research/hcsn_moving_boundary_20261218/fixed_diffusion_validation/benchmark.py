"""Frozen interleaved forward/backward benchmark; refuses output overwrite."""

import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent
CODE = ROOT.parent
SOURCES = [ROOT / "protocol.json", Path(__file__).resolve()] + [
    CODE / name
    for name in (
        "fixed_diffusion.py",
        "test_fixed_diffusion.py",
        "moving_boundary.py",
        "torch_boundary.py",
    )
]


def hashes():
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in SOURCES
    }


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def execute(layer, kind, path, cfg):
    boundary = path.clone().requires_grad_()
    initial = torch.full(
        (len(path),), cfg["initial"], dtype=torch.float64, requires_grad=True
    )
    drift = torch.full(
        (len(path),), cfg["drift"], dtype=torch.float64, requires_grad=True
    )
    values = (
        layer(boundary, initial, drift, cfg["sigma"])
        if kind == "dense"
        else layer(boundary, initial, drift)
    )
    loss = (values[0] + 0.17 * values[1] + 0.37 * values[2]).mean()
    derivatives = torch.autograd.grad(loss, (boundary, initial, drift))
    return torch.stack(values).detach(), tuple(value.detach() for value in derivatives)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    source_hashes = hashes()
    started = time.perf_counter()
    dump(
        output / "started.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_hashes,
        },
    )
    sys.path.insert(0, str(CODE))
    from fixed_diffusion import FixedDiffusionBoundary
    from moving_boundary import quadrature_grid
    from torch_boundary import MovingBoundary

    cfg = json.loads((ROOT / "protocol.json").read_text())
    torch.set_num_threads(cfg["torch_threads"])
    rng = np.random.default_rng(cfg["covariate_seed"])
    order_rng = np.random.default_rng(cfg["pair_order_seed"])
    t = np.linspace(0, cfg["horizon"], cfg["time_segments"] + 1)
    setup_started = time.perf_counter()
    quadrature_grid(cfg["spatial_nodes"], cfg["cutoff"])
    shared_grid_warmup_seconds = time.perf_counter() - setup_started
    results = []
    try:
        for batch in cfg["batch_sizes"]:
            z = rng.uniform(-1, 1, (batch, 2))
            sine = np.sin(np.pi * t / t[-1])
            sine[[0, -1]] = 0
            design = np.stack(
                (
                    z[:, 0, None] * t,
                    z[:, 1, None] * sine,
                    (z[:, 0] * z[:, 1])[:, None] * t * (t[-1] - t),
                ),
                axis=-1,
            )
            path = torch.tensor(
                design @ np.array(cfg["boundary_coefficients"]), dtype=torch.float64
            )
            for discount in cfg["discounts"]:
                case_started = time.perf_counter()
                layers, construction = {}, {}
                for name in order_rng.permutation(["dense", "cached"]):
                    tick = time.perf_counter()
                    layers[name] = (
                        MovingBoundary(
                            t,
                            nodes=cfg["spatial_nodes"],
                            cutoff=cfg["cutoff"],
                            discount=discount,
                        )
                        if name == "dense"
                        else FixedDiffusionBoundary(
                            t,
                            cfg["sigma"],
                            nodes=cfg["spatial_nodes"],
                            cutoff=cfg["cutoff"],
                            discount=discount,
                        )
                    )
                    construction[name] = time.perf_counter() - tick
                warmup_started = time.perf_counter()
                for _ in range(cfg["warmup_calls_per_implementation"]):
                    for name in ("dense", "cached"):
                        execute(layers[name], name, path, cfg)
                warmup_seconds = time.perf_counter() - warmup_started
                records, maximum_value_error, maximum_gradient_error = [], 0.0, 0.0
                for repetition in range(cfg["timed_pairs_per_case"]):
                    order = order_rng.permutation(["dense", "cached"]).tolist()
                    times, values = {}, {}
                    for name in order:
                        tick = time.perf_counter()
                        values[name] = execute(layers[name], name, path, cfg)
                        times[name] = time.perf_counter() - tick
                    value_error = float(
                        (values["dense"][0] - values["cached"][0]).abs().max()
                    )
                    gradient_error = max(
                        float((before - after).abs().max())
                        for before, after in zip(
                            values["dense"][1], values["cached"][1]
                        )
                    )
                    maximum_value_error = max(maximum_value_error, value_error)
                    maximum_gradient_error = max(maximum_gradient_error, gradient_error)
                    records.append(
                        {
                            "repetition": repetition,
                            "order": order,
                            "wall_seconds": times,
                            "value_max_absolute_difference": value_error,
                            "gradient_max_absolute_difference": gradient_error,
                        }
                    )
                medians = {
                    name: statistics.median(
                        row["wall_seconds"][name] for row in records
                    )
                    for name in ("dense", "cached")
                }
                cache = layers["cached"].zero_drift_kernels
                row = {
                    "batch_size": batch,
                    "discount": discount,
                    "module_construction_wall_seconds": construction,
                    "cached_kernel_buffer_bytes": cache.numel() * cache.element_size(),
                    "warmup_wall_seconds": warmup_seconds,
                    "pairs": records,
                    "median_forward_backward_seconds": medians,
                    "ratio_of_medians_dense_over_cached": medians["dense"]
                    / medians["cached"],
                    "median_paired_ratio_dense_over_cached": statistics.median(
                        pair["wall_seconds"]["dense"] / pair["wall_seconds"]["cached"]
                        for pair in records
                    ),
                    "maximum_value_absolute_difference": maximum_value_error,
                    "maximum_gradient_absolute_difference": maximum_gradient_error,
                    "checks": {
                        "value_equivalence": maximum_value_error
                        <= cfg["maximum_value_absolute_difference"],
                        "gradient_equivalence": maximum_gradient_error
                        <= cfg["maximum_gradient_absolute_difference"],
                    },
                    "case_wall_seconds": time.perf_counter() - case_started,
                }
                dump(output / f"batch_{batch}_discount_{discount}.json", row)
                results.append(row)
                print(
                    json.dumps(
                        {
                            key: row[key]
                            for key in (
                                "batch_size",
                                "discount",
                                "ratio_of_medians_dense_over_cached",
                                "maximum_value_absolute_difference",
                                "maximum_gradient_absolute_difference",
                                "checks",
                            )
                        }
                    ),
                    flush=True,
                )
        if source_hashes != hashes():
            raise RuntimeError(
                "Source changed during benchmark; reject source attribution"
            )
        summary = {
            "schema": "hepta.hcsn.fixed-diffusion-microbenchmark-result.v1",
            "finished_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_hashes,
            "environment": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "torch": torch.__version__,
                "torch_threads": torch.get_num_threads(),
                "device": "cpu",
                "dtype": "float64",
            },
            "shared_grid_warmup_seconds": shared_grid_warmup_seconds,
            "wall_seconds": time.perf_counter() - started,
            "results": results,
            "all_equivalence_checks_pass": all(
                all(row["checks"].values()) for row in results
            ),
            "interpretation": cfg["interpretation"],
        }
        dump(output / "summary.json", summary)
        if not summary["all_equivalence_checks_pass"]:
            raise ArithmeticError("Frozen value/gradient equivalence criteria failed")
    except Exception:
        dump(
            output / "failure.json",
            {
                "source_sha256": source_hashes,
                "wall_seconds": time.perf_counter() - started,
                "traceback": traceback.format_exc(),
            },
        )
        raise


if __name__ == "__main__":
    main()
