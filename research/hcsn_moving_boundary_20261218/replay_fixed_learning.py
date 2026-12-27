"""Replay retained observations with an algebraically cached fixed-sigma kernel.

This is a retrospective arithmetic/optimization equivalence experiment, not a
fresh generalization experiment. The original dense wall times are historical;
the paired microbenchmark separately measures the two implementations together.
"""

import argparse
import hashlib
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

from fixed_diffusion import FixedDiffusionBoundary
from learn import RiskModel, evaluate, fit

ROOT = Path(__file__).resolve().parent


class CachedRiskModel(RiskModel):
    def __init__(self, name, times, cfg):
        if name != "full_polygon":
            raise ValueError("this replay qualifies only the full polygon model")
        super().__init__(name, times, cfg)
        self.layer = FixedDiffusionBoundary(
            times,
            cfg["sigma"],
            nodes=cfg["training_spatial_nodes"],
            cutoff=cfg["cutoff"],
        )

    def forward(self, covariates, design):
        return self.layer(
            design @ self.coefficients,
            self.cfg["initial_distance"],
            self.cfg["drift"],
        )[0]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output directory to retain prior attempts")
    protocol = json.loads((ROOT / "fixed_learning_protocol.json").read_text())
    baseline_path = ROOT / protocol["baseline_summary"]
    if digest(baseline_path) != protocol["baseline_result_sha256"]:
        raise ValueError("published baseline identity differs from the frozen protocol")
    baseline = json.loads(baseline_path.read_text())
    cfg = json.loads((ROOT / "protocol.json").read_text())["learning"]
    fit_keys = (
        "initial_distance",
        "drift",
        "sigma",
        "training_spatial_nodes",
        "cutoff",
        "learning_rate",
        "train_paths_per_covariate",
        "validation_paths_per_covariate",
        "updates",
    )
    fit_cfg = {key: cfg[key] for key in fit_keys}
    sources = (
        "replay_fixed_learning.py",
        "fixed_learning_protocol.json",
        "learn.py",
        "learning_data.py",
        "fixed_diffusion.py",
        "torch_boundary.py",
        "moving_boundary.py",
        "protocol.json",
    )
    source_start = {name: digest(ROOT / name) for name in sources}
    args.output.mkdir(parents=True)
    write_json(
        args.output / "started.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_sha256": source_start,
            "fit_configuration": fit_cfg,
            "baseline_result_sha256": digest(baseline_path),
            "interpretation": protocol["interpretation"],
        },
    )
    torch.set_num_threads(1)
    start = time.perf_counter()
    warmup_start = time.perf_counter()
    parameter = torch.nn.Parameter(torch.tensor(0.0))
    optimizer = torch.optim.Adam([parameter])
    parameter.square().backward()
    optimizer.step()
    warmup_seconds = time.perf_counter() - warmup_start
    records = []
    tolerances = protocol["equivalence_tolerances"]
    for prior in baseline["results"]:
        seed = prior["seed"]
        data_path = baseline_path.parent / f"inputs_{seed}.npz"
        if digest(data_path) != protocol["data_sha256"][str(seed)]:
            raise ValueError("retained data identity differs from frozen protocol")
        if digest(data_path) != prior["data_sha256"]:
            raise ValueError("retained data identity differs from baseline results")
        with np.load(data_path, allow_pickle=False) as archive:
            dataset = {key: archive[key].copy() for key in archive.files}
        reference = prior["models"]["full_polygon"]
        record = {"seed": seed, "data_sha256": digest(data_path)}
        attempt_start = time.perf_counter()
        try:
            model, trained = fit(
                "full_polygon",
                dataset["train_covariates"],
                dataset["train_counts"],
                dataset["validation_covariates"],
                dataset["validation_counts"],
                dataset["times"],
                fit_cfg,
                model_type=CachedRiskModel,
            )
            trained.update(evaluate(model, dataset, cfg))
            errors = {
                "parameters": float(
                    np.max(
                        np.abs(
                            np.asarray(trained["parameters"]) - reference["parameters"]
                        )
                    )
                ),
                "test_predictions": float(
                    np.max(
                        np.abs(
                            np.asarray(trained["test_predictions"])
                            - reference["test_predictions"]
                        )
                    )
                ),
            }
            same_length = (
                len(trained["history"]) == len(reference["history"]) == cfg["updates"]
            )
            for key in ("train_nll", "validation_nll"):
                errors[key] = max(
                    abs(a[key] - b[key])
                    for a, b in zip(
                        trained["history"], reference["history"], strict=True
                    )
                )
            checks = {
                "history_length": same_length,
                "selection_step": trained["selection_step"]
                == reference["selection_step"],
                "parameters": errors["parameters"] <= tolerances["parameters"],
                "test_predictions": errors["test_predictions"]
                <= tolerances["test_predictions"],
                "train_nll": errors["train_nll"] <= tolerances["loss"],
                "validation_nll": errors["validation_nll"] <= tolerances["loss"],
            }
            record.update(
                {
                    "trained": trained,
                    "equivalence_errors": errors,
                    "checks": checks,
                    "passed": all(checks.values()),
                    "historical_dense_fit_wall_seconds": reference["fit_wall_seconds"],
                    "historical_dense_to_cached_fit_ratio": (
                        reference["fit_wall_seconds"] / trained["fit_wall_seconds"]
                    ),
                    "timing_note": protocol["timing_interpretation"],
                }
            )
        except (ArithmeticError, RuntimeError, ValueError) as exc:
            record.update(
                {
                    "passed": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "attempt_wall_seconds": time.perf_counter() - attempt_start,
                }
            )
        records.append(record)
        write_json(args.output / f"seed_{seed}.json", record)
        print(
            json.dumps(
                {
                    "seed": seed,
                    "passed": record["passed"],
                    "fit_wall_seconds": record.get("trained", {}).get(
                        "fit_wall_seconds"
                    ),
                }
            ),
            flush=True,
        )
    source_end = {name: digest(ROOT / name) for name in sources}
    result = {
        "schema": "hepta.hcsn.fixed-diffusion-learning-replay.v1",
        "passed": all(row["passed"] for row in records) and source_start == source_end,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - start,
        "shared_warmup_seconds": warmup_seconds,
        "source_sha256": source_start,
        "source_end_sha256": source_end,
        "source_unchanged": source_start == source_end,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "torch": torch.__version__,
            "device": "cpu",
            "torch_threads": 1,
        },
        "results": records,
        "interpretation": protocol["interpretation"],
    }
    write_json(args.output / "summary.json", result)
    print(
        json.dumps(
            {"passed": result["passed"], "wall_seconds": result["wall_seconds"]}
        ),
        flush=True,
    )
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
