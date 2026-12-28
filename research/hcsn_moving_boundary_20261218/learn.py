"""Frozen conditional-risk learning comparison with disjoint covariate panels."""

import argparse
import hashlib
import json
import platform
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

from learning_data import make_dataset, path_design
from moving_boundary import first_passage, hit_and_survival
from torch_boundary import MovingBoundary

ROOT = Path(__file__).resolve().parent


def cross_entropy(probability, target):
    if not torch.all((probability > 0) & (probability < 1)):
        raise ArithmeticError("binomial prediction must be strictly inside (0, 1)")
    return -(
        target * probability.log() + (1 - target) * torch.log1p(-probability)
    ).mean()


class RiskModel(torch.nn.Module):
    def __init__(self, name, times, cfg):
        super().__init__()
        self.name, self.cfg = name, cfg
        self.register_buffer("times", torch.tensor(times, dtype=torch.float64))
        n = {"logistic_features": 4, "endpoint_chord": 1, "full_polygon": 3}[name]
        initial = torch.zeros(n, dtype=torch.float64)
        if name == "logistic_features":
            p, _ = hit_and_survival(
                cfg["initial_distance"], cfg["drift"], cfg["sigma"], times[-1]
            )
            initial[0] = np.log(p / (1 - p))
        self.coefficients = torch.nn.Parameter(initial)
        layer_times = times[[0, -1]] if name == "endpoint_chord" else times
        self.layer = MovingBoundary(
            layer_times, nodes=cfg["training_spatial_nodes"], cutoff=cfg["cutoff"]
        )

    def forward(self, covariates, design):
        if self.name == "logistic_features":
            features = torch.column_stack(
                (torch.ones_like(covariates[:, 0]), covariates, covariates.prod(dim=1))
            )
            return torch.sigmoid(features @ self.coefficients)
        if self.name == "endpoint_chord":
            boundary = design[:, [0, -1], :1] @ self.coefficients
        else:
            boundary = design @ self.coefficients
        return self.layer(
            boundary, self.cfg["initial_distance"], self.cfg["drift"], self.cfg["sigma"]
        )[0]


def fit(
    name,
    train_covariates,
    train_counts,
    validation_covariates,
    validation_counts,
    times,
    cfg,
    *,
    model_type=RiskModel,
):
    """No test data or generating parameters cross this function boundary."""
    start = time.perf_counter()
    model = model_type(name, times, cfg)
    optimizer = torch.optim.Adam(model.parameters(), lr=cfg["learning_rate"])
    z_train = torch.tensor(train_covariates, dtype=torch.float64)
    z_val = torch.tensor(validation_covariates, dtype=torch.float64)
    design_train = torch.tensor(
        path_design(train_covariates, times), dtype=torch.float64
    )
    design_val = torch.tensor(
        path_design(validation_covariates, times), dtype=torch.float64
    )
    target_train = torch.tensor(
        train_counts / cfg["train_paths_per_covariate"], dtype=torch.float64
    )
    target_val = torch.tensor(
        validation_counts / cfg["validation_paths_per_covariate"], dtype=torch.float64
    )
    best_loss, best_step, best_parameters = float("inf"), None, None
    records = []
    for step in range(cfg["updates"]):
        optimizer.zero_grad(set_to_none=True)
        prediction = model(z_train, design_train)
        loss = cross_entropy(prediction, target_train)
        loss.backward()
        if not torch.isfinite(model.coefficients.grad).all():
            raise ArithmeticError("nonfinite training gradient")
        optimizer.step()
        with torch.no_grad():
            validation_loss = cross_entropy(model(z_val, design_val), target_val).item()
        records.append(
            {
                "step": step + 1,
                "train_nll": loss.item(),
                "validation_nll": validation_loss,
            }
        )
        if validation_loss < best_loss:
            best_loss, best_step = validation_loss, step + 1
            best_parameters = model.coefficients.detach().clone()
    with torch.no_grad():
        model.coefficients.copy_(best_parameters)
    return model, {
        "fit_wall_seconds": time.perf_counter() - start,
        "selection_step": best_step,
        "validation_nll": best_loss,
        "parameters": best_parameters.tolist(),
        "history": records,
    }


def evaluate(model, dataset, cfg):
    start = time.perf_counter()
    with torch.no_grad():
        z = torch.tensor(dataset["test_covariates"], dtype=torch.float64)
        design = torch.tensor(
            path_design(dataset["test_covariates"], dataset["times"]),
            dtype=torch.float64,
        )
        prediction = model(z, design).numpy()
    truth = dataset["test_true_risk"]
    expected_nll = -np.mean(
        truth * np.log(prediction) + (1 - truth) * np.log1p(-prediction)
    )
    result = {
        "test_expected_nll": float(expected_nll),
        "test_risk_rmse": float(np.sqrt(np.mean((prediction - truth) ** 2))),
        "test_predictions": prediction.tolist(),
        "test_wall_seconds": time.perf_counter() - start,
    }
    if model.name in ("full_polygon", "endpoint_chord"):
        reference_start = time.perf_counter()
        boundary = path_design(dataset["test_covariates"], dataset["times"])
        times = dataset["times"]
        if model.name == "endpoint_chord":
            boundary, times = boundary[:, [0, -1], :1], times[[0, -1]]
        boundary = boundary @ model.coefficients.detach().numpy()
        refined = np.array(
            [
                first_passage(
                    times,
                    b,
                    cfg["initial_distance"],
                    cfg["drift"],
                    cfg["sigma"],
                    nodes=cfg["reference_spatial_nodes"],
                    cutoff=cfg["cutoff"],
                ).hit_probability
                for b in boundary
            ]
        )
        result["test_prediction_refinement_max_absolute_error"] = float(
            np.max(np.abs(refined - prediction))
        )
        result["test_refinement_wall_seconds"] = time.perf_counter() - reference_start
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output directory to preserve prior attempts")
    args.output.mkdir(parents=True)
    cfg = json.loads((ROOT / "protocol.json").read_text())["learning"]
    sources = [
        "learn.py",
        "learning_data.py",
        "moving_boundary.py",
        "torch_boundary.py",
        "protocol.json",
    ]
    source_hashes = {
        n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in sources
    }
    fit_keys = [
        "initial_distance",
        "drift",
        "sigma",
        "training_spatial_nodes",
        "cutoff",
        "learning_rate",
        "train_paths_per_covariate",
        "validation_paths_per_covariate",
        "updates",
    ]
    fit_cfg = {key: cfg[key] for key in fit_keys}
    (args.output / "started.json").write_text(
        json.dumps(
            {
                "started_utc": datetime.now(timezone.utc).isoformat(),
                "source_sha256": source_hashes,
                "fit_configuration": fit_cfg,
            },
            indent=2,
        )
        + "\n"
    )
    torch.set_num_threads(1)
    started = time.perf_counter()
    # One shared optimizer import/dispatch warm-up, recorded separately.
    warmup_start = time.perf_counter()
    parameter = torch.nn.Parameter(torch.tensor(0.0))
    optimizer = torch.optim.Adam([parameter])
    parameter.square().backward()
    optimizer.step()
    warmup_seconds = time.perf_counter() - warmup_start
    results = []
    for seed in cfg["seeds"]:
        preparation_start = time.perf_counter()
        dataset = make_dataset(cfg, seed)
        data_path = args.output / f"inputs_{seed}.npz"
        np.savez_compressed(data_path, **dataset)
        preparation_seconds = time.perf_counter() - preparation_start
        record = {
            "seed": seed,
            "preparation_wall_seconds": preparation_seconds,
            "data_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
            "models": {},
        }
        (args.output / f"seed_{seed}_progress.json").write_text(
            json.dumps(record, indent=2) + "\n"
        )
        for name in cfg["comparators"]:
            if name == "frozen_boundary":
                p, _ = hit_and_survival(
                    cfg["initial_distance"], cfg["drift"], cfg["sigma"], cfg["horizon"]
                )
                truth = dataset["test_true_risk"]
                record["models"][name] = {
                    "test_expected_nll": float(
                        -np.mean(truth * np.log(p) + (1 - truth) * np.log1p(-p))
                    ),
                    "test_risk_rmse": float(np.sqrt(np.mean((p - truth) ** 2))),
                    "test_predictions": np.full(len(truth), p).tolist(),
                    "fit_wall_seconds": 0.0,
                    "cost_note": "No parameter fitting; shared data preparation and execution are reported separately.",
                }
                (args.output / f"seed_{seed}_{name}.json").write_text(
                    json.dumps(record["models"][name], indent=2) + "\n"
                )
                (args.output / f"seed_{seed}_progress.json").write_text(
                    json.dumps(record, indent=2) + "\n"
                )
                continue
            # Only the train/validation observations are handed to fit.
            model_start = time.perf_counter()
            try:
                model, trained = fit(
                    name,
                    dataset["train_covariates"],
                    dataset["train_counts"],
                    dataset["validation_covariates"],
                    dataset["validation_counts"],
                    dataset["times"],
                    fit_cfg,
                )
                trained.update(evaluate(model, dataset, cfg))
            except (ArithmeticError, RuntimeError, ValueError) as exc:
                trained = {
                    "failed": True,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "attempt_wall_seconds": time.perf_counter() - model_start,
                }
            record["models"][name] = trained
            (args.output / f"seed_{seed}_{name}.json").write_text(
                json.dumps(trained, indent=2, allow_nan=False) + "\n"
            )
            (args.output / f"seed_{seed}_progress.json").write_text(
                json.dumps(record, indent=2, allow_nan=False) + "\n"
            )
            print(
                json.dumps(
                    {
                        "seed": seed,
                        "model": name,
                        "failed": trained.get("failed", False),
                        "rmse": trained.get("test_risk_rmse"),
                        "nll": trained.get("test_expected_nll"),
                        "fit_seconds": trained.get("fit_wall_seconds"),
                    }
                ),
                flush=True,
            )
        results.append(record)
    if source_hashes != {
        n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in sources
    }:
        raise RuntimeError(
            "source files changed during execution; reject source attribution"
        )
    summary = {
        "schema": "hepta.hcsn.conditional-risk-learning.v1",
        "passed": not any(
            m.get("failed", False) for r in results for m in r["models"].values()
        ),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": source_hashes,
        "wall_seconds": time.perf_counter() - started,
        "shared_warmup_seconds": warmup_seconds,
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "torch": torch.__version__,
            "device": "cpu",
            "torch_threads": torch.get_num_threads(),
        },
        "results": results,
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
