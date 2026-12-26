"""Fresh post-reset replication; never substitutes reconstructed old records."""

import time

PROCESS_STARTED = time.perf_counter()

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import sys

ROOT = Path(__file__).resolve().parent
for _module_root in (ROOT.parent, ROOT):
    if str(_module_root) not in sys.path:
        sys.path.insert(0, str(_module_root))

import mpmath as mp
import numpy as np
import scipy
import torch
import risk_calibration as rc
import moving_boundary
import torch_boundary

IMPORT_SECONDS = time.perf_counter() - PROCESS_STARTED


def source_hashes():
    paths = [
        Path(__file__),
        Path(rc.__file__),
        Path(moving_boundary.__file__),
        Path(torch_boundary.__file__),
        ROOT / "risk_calibration_protocol.json",
        ROOT / "test_risk_calibration.py",
    ]
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def independent_reference(problem, velocity, precision):
    """Separate arbitrary-precision CDF formula with positive survival."""
    with mp.workdps(precision):
        x, a, sigma, horizon, q = (
            mp.mpf(problem.distance),
            mp.mpf(problem.drift) - mp.mpf(velocity),
            mp.mpf(problem.sigma),
            mp.mpf(problem.horizon),
            mp.mpf(problem.target),
        )
        cdf = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2
        scale = sigma * mp.sqrt(horizon)
        z, u = (x + a * horizon) / scale, (x - a * horizon) / scale
        reflected = mp.exp(-2 * a * x / sigma**2) * cdf(-u)
        hit, survival = cdf(-z) + reflected, cdf(z) - reflected
        residual = mp.log(hit) - mp.log(survival) - mp.log(q) + mp.log(1 - q)
        derivative = 2 * x / sigma**2 * reflected
        return {
            "hit": float(hit),
            "survival": float(survival),
            "logit_residual": float(residual),
            "d_probability_d_velocity": float(derivative),
        }


def json_safe(value):
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return (
            "NaN" if math.isnan(value) else ("+Infinity" if value > 0 else "-Infinity")
        )
    return value


def write_json(path, value):
    path.write_text(json.dumps(json_safe(value), indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--source-commit",
        required=True,
        help="Published immutable 40-character source commit for this fresh run",
    )
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.source_commit):
        parser.error("--source-commit must be an immutable full Git commit SHA")
    if args.output.exists():
        raise FileExistsError(
            "Use a fresh output directory to retain previous observations"
        )
    args.output.mkdir(parents=True)
    protocol = json.loads((ROOT / "risk_calibration_protocol.json").read_text())
    start_hashes = source_hashes()
    torch.set_num_threads(1)
    environment = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "torch": torch.__version__,
        "mpmath": mp.__version__,
        "device": "cpu",
        "torch_threads": 1,
        "platform": platform.platform(),
        "logical_cpu_count": os.cpu_count(),
        "thread_environment": {
            key: os.environ.get(key)
            for key in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]
        },
        "load_average_start": list(os.getloadavg())
        if hasattr(os, "getloadavg")
        else None,
    }
    write_json(
        args.output / "run_manifest.json",
        {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "run_label": protocol["run_label"],
            "source_commit": args.source_commit,
            "source_sha256": start_hashes,
            "environment": environment,
            "protocol": protocol,
            "shared_import_seconds": IMPORT_SECONDS,
        },
    )
    warmup_start = time.perf_counter()
    p = torch.tensor(0.1, dtype=torch.float64, requires_grad=True)
    optimizer = torch.optim.Adam([p])
    p.square().backward()
    optimizer.step()
    warmup_seconds = time.perf_counter() - warmup_start
    cases = []
    for category in ["ordinary", "stress"]:
        for physical in protocol[f"{category}_physical_cases"]:
            for target in protocol[f"{category}_targets"]:
                case = dict(physical)
                name = case.pop("name")
                cases.append((category, name, rc.RiskProblem(target=target, **case)))
    rng = np.random.default_rng(protocol["order_seed"])
    outcomes = []
    reference_seconds = 0.0
    for repetition in range(protocol["repetitions"]):
        for case_index, (category, name, problem) in enumerate(cases):
            for method in rng.permutation(protocol["methods"]).tolist():
                if method == "adam":
                    outcome = rc.calibrate_adam(
                        problem,
                        tolerance=protocol["acceptance_absolute_logit_residual"],
                        max_iterations=protocol["adam_max_updates"],
                        learning_rate=protocol["adam_learning_rate"],
                    )
                else:
                    outcome = rc.calibrate(
                        problem,
                        method=method,
                        tolerance=protocol["acceptance_absolute_logit_residual"],
                        max_iterations=protocol["root_max_iterations"],
                        max_expansions=protocol["bracket_max_expansions"],
                    )
                verify_start = time.perf_counter()
                reference = independent_reference(
                    problem, outcome["velocity"], protocol["independent_reference_dps"]
                )
                independent_seconds = time.perf_counter() - verify_start
                reference_seconds += independent_seconds
                reference_ok = (
                    abs(reference["logit_residual"])
                    <= protocol["independent_acceptance_absolute_logit_residual"]
                )
                result = {
                    "repetition": repetition,
                    "case_index": case_index,
                    "category": category,
                    "case": name,
                    "problem": asdict(problem),
                    "outcome": outcome,
                    "reference": reference,
                    "independent_reference_seconds": independent_seconds,
                    "accepted": bool(outcome["converged"] and reference_ok),
                }
                outcomes.append(result)
                write_json(
                    args.output / f"r{repetition}_c{case_index:02d}_{method}.json",
                    result,
                )
            print(
                json.dumps(
                    {
                        "repetition": repetition,
                        "case": name,
                        "target": problem.target,
                        "accepted": {
                            r["outcome"]["method"]: r["accepted"] for r in outcomes[-4:]
                        },
                    }
                ),
                flush=True,
            )
    end_hashes = source_hashes()
    summary = {
        "schema": "hepta.hcsn.affine-risk-calibration.result.v2-post-reset",
        "run_label": protocol["run_label"],
        "source_commit": args.source_commit,
        "finished_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256_start": start_hashes,
        "source_sha256_end": end_hashes,
        "source_unchanged": start_hashes == end_hashes,
        "environment": environment,
        "protocol": protocol,
        "shared_import_seconds": IMPORT_SECONDS,
        "shared_optimizer_warmup_seconds": warmup_seconds,
        "independent_reference_seconds": reference_seconds,
        "complete_process_wall_seconds": time.perf_counter() - PROCESS_STARTED,
        "outcomes": outcomes,
        "aggregate": {},
    }
    for category in ["ordinary", "stress", "all"]:
        summary["aggregate"][category] = {}
        for method in protocol["methods"]:
            rows = [
                r
                for r in outcomes
                if r["outcome"]["method"] == method
                and (category == "all" or r["category"] == category)
            ]
            summary["aggregate"][category][method] = {
                "attempts": len(rows),
                "accepted": sum(r["accepted"] for r in rows),
                "total_seconds_including_failures": sum(
                    r["outcome"]["seconds"] for r in rows
                ),
                "median_seconds_including_failures": float(
                    np.median([r["outcome"]["seconds"] for r in rows])
                ),
                "median_objective_evaluations": float(
                    np.median([r["outcome"]["evaluations"] for r in rows])
                ),
                "total_backwards": sum(
                    r["outcome"].get("backward_calls", 0) for r in rows
                ),
                "max_absolute_independent_residual_of_accepted": max(
                    [
                        abs(r["reference"]["logit_residual"])
                        for r in rows
                        if r["accepted"]
                    ],
                    default=None,
                ),
            }
    write_json(args.output / "summary.json", summary)
    print(
        json.dumps(
            {
                "source_unchanged": summary["source_unchanged"],
                "aggregate": summary["aggregate"],
            }
        ),
        flush=True,
    )
    if not summary["source_unchanged"]:
        raise RuntimeError(
            "Sources changed during experiment; observations retained but not qualified"
        )


if __name__ == "__main__":
    main()
