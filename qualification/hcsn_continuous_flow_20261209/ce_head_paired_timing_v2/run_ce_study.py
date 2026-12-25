"""One or more predeclared frozen-feature CE fits; no validation/test scoring.

Data source is the original read-only head-phase evidence root. Every source is
bound by bytes and SHA256. A fresh output directory is mandatory.
"""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"

import argparse
import hashlib
import json
import platform
import struct
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from ce_newton import CEProblem, Options, solve


LAMBDA = (1e-6, 1e-4, 1e-2)
INPUTS = {
    "source/model.bin": (10664, "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"),
    "training/features.bin": (3312360, "3b2432137f32100754a317027fed05c3ff2f839f3930dace448ec5277034d0e9"),
    "training/labels.u8": (7494, "05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7"),
    "fit_001/h48.coordinates.json": (3820, "fec7997d48a52239bd22c4e0471e96e815c2fcbf68e88d1a746340aa01ff8c48"),
    "fit_001/h48_q48.coordinates.json": (7415, "3c1e8071b6b4a35d875e59e23e7f2015b37b9322699a6663f02706ead094bbca"),
}
DTYPE = np.dtype([("raw", "u1", (16,)), ("spike", "<u2"),
                  ("h", "<f4", (48,)), ("q", "<f4", (48,)),
                  ("parent", "<f4", (10,))], align=False)
assert DTYPE.itemsize == 442


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def create(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def save(path, value):
    create(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def load_pinned(root, relative):
    path = root / relative
    if path.is_symlink():
        raise ValueError("input file must not be a symbolic link")
    raw = path.read_bytes()
    expected_bytes, expected_sha = INPUTS[relative]
    if len(raw) != expected_bytes or sha(raw) != expected_sha:
        raise ValueError("input identity mismatch: " + relative)
    return raw


def prepare(root, family):
    began = time.monotonic()
    raw = load_pinned(root, "training/features.bin")
    if raw[:8] != b"HCPHQF01" or struct.unpack_from("<I", raw, 8)[0] != 7494:
        raise ValueError("unexpected feature packet")
    indices = np.arange(7494)[np.arange(7494) % 5 != 0]
    # Only the selected fit records are copied/decoded. Whole-file bytes were
    # read above for identity; this is not a claim of zero validation-byte reads.
    selected = np.frombuffer(raw, dtype=DTYPE, offset=12)[indices].copy()
    labels_raw = load_pinned(root, "training/labels.u8")
    labels = np.frombuffer(labels_raw, dtype=np.uint8)[indices].astype(np.int64)
    if len(indices) != 5995 or np.any(labels > 9):
        raise ValueError("invalid fixed fit split")
    h = selected["h"].astype(np.float64)
    physical = h if family == "h48" else np.concatenate((h, selected["q"].astype(np.float64)), axis=1)
    if not np.isfinite(physical).all():
        raise ValueError("nonfinite fit feature")
    dimension = physical.shape[1]
    coordinates = json.loads(load_pinned(root, "fit_001/" + family + ".coordinates.json"))
    mean = np.array(coordinates["mean"], dtype=np.float64)
    sd = np.array(coordinates["sd"], dtype=np.float64)
    if (coordinates["dimensions"] != dimension or mean.shape != (dimension,)
        or sd.shape != (dimension,) or np.any(sd <= 0) or not np.isfinite(mean).all()
        or not np.isfinite(sd).all()):
        raise ValueError("invalid frozen coordinate map")
    recomputed_mean = physical.mean(axis=0)
    recomputed_raw_sd = np.sqrt(np.square(physical - recomputed_mean).mean(axis=0))
    recomputed_sd = np.where(recomputed_raw_sd < 1e-12, 1.0, recomputed_raw_sd)
    # JSON contains round-trip F64 values. Require the actual original coordinate
    # bytes, rather than silently accepting a new preprocessing convention.
    if mean.tobytes() != recomputed_mean.tobytes() or sd.tobytes() != recomputed_sd.tobytes():
        raise ValueError("fit-only coordinate recomputation differs from the frozen coordinates")
    design = np.column_stack(((physical - mean) / sd, np.ones(len(indices))))
    model_raw = load_pinned(root, "source/model.bin")
    values = np.frombuffer(model_raw, dtype="<f4", offset=8)
    parent_w = values[2174:2654].reshape(10, 48).astype(np.float64)
    parent_b = values[2654:2664].astype(np.float64)
    if family == "h48_q48":
        parent_w = np.concatenate((parent_w, np.zeros_like(parent_w)), axis=1)
    start = np.vstack((sd[:, None] * parent_w.T, parent_b + parent_w @ mean))
    restored_w = (start[:-1] / sd[:, None]).T
    restored_b = start[-1] - restored_w @ mean
    if (restored_w.astype("<f4").tobytes() != parent_w.astype("<f4").tobytes()
        or restored_b.astype("<f4").tobytes() != parent_b.astype("<f4").tobytes()):
        raise ValueError("parent coordinate round-trip changed F32 bytes")
    return design, labels, start, mean, sd, {
        "family": family, "dimensions": dimension, "fit_rows": len(indices),
        "validation_rows_decoded": 0, "test_bytes_read": 0, "model_forward_calls": 0,
        "feature_extraction_calls": 0, "parent_roundtrip_bit_exact": True,
        "frozen_coordinates_recomputed_bit_exact": True,
        "fit_indices_sha256": sha(indices.astype("<u4").tobytes()),
        "design_sha256": sha(design.astype("<f8").tobytes()),
        "parent_start_sha256": sha(start.astype("<f8").tobytes()),
        "preparation_wall_seconds": time.monotonic() - began,
    }


def torch_callback(design, labels, lam):
    import torch
    x = torch.tensor(design, dtype=torch.float64)
    y = torch.tensor(labels, dtype=torch.int64)

    def evaluate(theta):
        parameter = torch.tensor(theta, dtype=torch.float64, requires_grad=True)
        logits = x @ parameter
        value = torch.nn.functional.cross_entropy(logits, y)
        value = value + lam * parameter[:-1].square().sum() / 2
        value.backward()
        probabilities = torch.softmax(logits.detach(), dim=1).cpu().numpy().copy()
        return float(value.detach()), parameter.grad.detach().cpu().numpy().copy(), probabilities
    return evaluate


def run_lbfgs(design, labels, start, lam, options):
    import torch
    began = time.monotonic()
    x = torch.tensor(design, dtype=torch.float64)
    y = torch.tensor(labels, dtype=torch.int64)
    # PyTorch LBFGS flattens gradients using view(-1). The original parent
    # coordinate map may be Fortran-contiguous; normalize layout, not values.
    parameter = torch.nn.Parameter(torch.tensor(start, dtype=torch.float64).contiguous())
    maximum_evaluations = 8000
    optimizer = torch.optim.LBFGS([parameter], lr=1.0, max_iter=4000,
        max_eval=maximum_evaluations, history_size=100, tolerance_grad=1e-9,
        tolerance_change=0.0, line_search_fn="strong_wolfe")
    record = {"method": "autograd_ce_lbfgs", "lambda": lam, "backward_calls": 0,
              "closure_attempts": 0, "encoder_backward_calls": 0,
              "options": {"max_iter": 4000, "max_eval": maximum_evaluations,
                          "history_size": 100, "tolerance_grad": 1e-9,
                          "tolerance_change": 0.0, "line_search_fn": "strong_wolfe",
                          "max_seconds": options.max_seconds,
                          "external_gradient_tolerance": options.gradient_tolerance}}

    def closure():
        record["closure_attempts"] += 1
        if time.monotonic() - began > options.max_seconds:
            raise TimeoutError("fixed CE solver wall limit")
        if record["closure_attempts"] > maximum_evaluations:
            raise TimeoutError("fixed CE closure limit")
        optimizer.zero_grad(set_to_none=True)
        value = torch.nn.functional.cross_entropy(x @ parameter, y)
        value = value + lam * parameter[:-1].square().sum() / 2
        if not torch.isfinite(value):
            raise ArithmeticError("nonfinite baseline objective")
        value.backward()
        record["backward_calls"] += 1
        if not torch.isfinite(parameter.grad).all():
            raise ArithmeticError("nonfinite baseline gradient")
        return value

    try:
        optimizer.step(closure)
        record.update(status="optimizer_returned", termination="lbfgs_returned",
                      optimizer_iterations=int(optimizer.state[parameter].get("n_iter", 0)),
                      optimizer_function_evaluations=int(optimizer.state[parameter].get("func_evals", 0)))
    except Exception as exc:
        record.update(status="failed", termination="exception", exception_type=type(exc).__name__,
                      exception=str(exc))
    optimization_end = time.monotonic()
    theta = parameter.detach().cpu().numpy().copy()
    try:
        problem = CEProblem(design, labels, theta.shape[1], lam)
        objective, gradient, _ = problem.terms(theta)
        maximum = float(np.max(np.abs(gradient)))
        record.update(objective=objective, gradient_max=maximum,
                      gradient_gate=bool(maximum <= options.gradient_tolerance))
        if record["status"] == "optimizer_returned":
            record["status"] = "converged" if record["gradient_gate"] else "not_converged"
    except Exception as exc:
        record.update(status="failed", termination="terminal_diagnostic_failed",
                      diagnostic_exception_type=type(exc).__name__, diagnostic_exception=str(exc))
    record.update(optimization_wall_seconds=optimization_end - began,
                  final_diagnostic_seconds=time.monotonic() - optimization_end,
                  wall_seconds=time.monotonic() - began)
    return theta, record


def write_head(out, identifier, theta, mean, sd):
    if not np.isfinite(theta).all():
        return {"materialized": False, "reason": "nonfinite_theta"}
    theta_path = out / (identifier + ".theta.f64")
    theta_bytes = theta.astype("<f8", order="C").tobytes()
    create(theta_path, theta_bytes)
    weights = (theta[:-1] / sd[:, None]).T
    bias = theta[-1] - weights @ mean
    w32, b32 = weights.astype("<f4"), bias.astype("<f4")
    if not np.isfinite(w32).all() or not np.isfinite(b32).all():
        return {"materialized": False, "reason": "nonfinite_physical_f32", "theta_sha256": sha(theta_bytes)}
    raw = b"HCPHEAD1" + struct.pack("<I", weights.shape[1]) + w32.tobytes() + b32.tobytes()
    create(out / (identifier + ".head"), raw)
    return {"materialized": True, "theta_sha256": sha(theta_bytes), "head_sha256": sha(raw),
            "head_bytes": len(raw), "physical_weight_l2": float(np.linalg.norm(weights)),
            "physical_bias_l2": float(np.linalg.norm(bias)),
            "native_forward_evaluated": False, "calibrated": False}


def main(args):
    began = time.monotonic()
    root = args.data_dir.resolve()
    out = args.out.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_default_dtype(torch.float64)
    families = ("h48", "h48_q48") if args.family == "all" else (args.family,)
    methods = ("analytic", "autograd_newton", "lbfgs") if args.method == "all" else (args.method,)
    lambda_indices = range(3) if args.lambda_index is None else (args.lambda_index,)
    options = Options()
    source_pins = [{"path": name, "sha256": sha((Path(__file__).parent / name).read_bytes())}
                   for name in ("ce_newton.py", "run_ce_study.py", "qualify_ce_newton.py", "PROTOCOL.md")]
    manifest = {"schema": "hepta.hcsn.explicit_ce.v1", "created_unix_ns": time.time_ns(),
                "data_dir": str(root), "schedule": {"families": families, "methods": methods,
                "lambda_indices": list(lambda_indices)}, "options": asdict(options),
                "numpy": np.__version__, "torch": torch.__version__,
                "platform": platform.platform(), "python": sys.version,
                "torch_threads": torch.get_num_threads(), "source_pins": source_pins,
                "input_pins": {k: {"bytes": v[0], "sha256": v[1]} for k, v in INPUTS.items()},
                "test_access_planned": False, "validation_scoring_planned": False}
    save(out / "START.json", manifest)
    results = []
    preparations = []
    for family in families:
        design, labels, start, mean, sd, prepared = prepare(root, family)
        preparations.append(prepared)
        save(out / (family + ".prepared.json"), prepared)
        for li in lambda_indices:
            for method in methods:
                identifier = family + "_" + method + "_l" + str(li)
                save(out / (identifier + ".start.json"), {"identifier": identifier,
                     "time_unix_ns": time.time_ns(), "lambda": LAMBDA[li],
                     "start_sha256": prepared["parent_start_sha256"]})
                progress = out / (identifier + ".progress.jsonl")
                def report_step(step):
                    with progress.open("a") as stream:
                        stream.write(json.dumps(step, sort_keys=True, allow_nan=False) + "\n")
                        stream.flush()
                        os.fsync(stream.fileno())
                outer_started = time.monotonic()
                if method == "analytic":
                    theta, record = solve(design, labels, start, LAMBDA[li], options,
                                          progress_callback=report_step)
                elif method == "autograd_newton":
                    callback = torch_callback(design, labels, LAMBDA[li])
                    theta, record = solve(design, labels, start, LAMBDA[li], options,
                                          derivative_callback=callback, progress_callback=report_step)
                else:
                    theta, record = run_lbfgs(design, labels, start, LAMBDA[li], options)
                record["solver_dispatch_wall_seconds"] = time.monotonic() - outer_started
                record.update(identifier=identifier, family=family, lambda_index=li,
                              actual_head=write_head(out, identifier, theta, mean, sd))
                save(out / (identifier + ".result.json"), record)
                results.append(record)
                print(json.dumps({"identifier": identifier, "status": record["status"],
                                  "gradient_max": record.get("gradient_max"),
                                  "wall_seconds": record["wall_seconds"]}), flush=True)
    # Final read-only identities detect changes in the shared source evidence.
    for relative in INPUTS:
        load_pinned(root, relative)
    expected = len(families) * len(methods) * len(list(lambda_indices))
    result = {"schema": "hepta.hcsn.explicit_ce.result.v1", "status": "all_attempts_terminated",
              "planned_fits": expected, "terminal_fits": len(results),
              "converged_fits": sum(r["status"] == "converged" for r in results),
              "test_bytes_read": 0, "validation_rows_scored": 0, "model_forward_calls": 0,
              "encoder_backward_calls": 0, "calibrations": 0,
              "wall_seconds": time.monotonic() - began, "preparations": preparations,
              "fits": results, "manifest_sha256": sha((out / "START.json").read_bytes())}
    save(out / "RESULT.json", result)
    freeze = {"created_unix_ns": time.time_ns(), "files": [
        {"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
        for p in sorted(out.iterdir()) if p.is_file()]}
    save(out / "SEALED.json", freeze)
    print(json.dumps({"status": result["status"], "terminal_fits": len(results),
                      "converged_fits": result["converged_fits"], "out": str(out)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--family", choices=("h48", "h48_q48", "all"), default="all")
    parser.add_argument("--method", choices=("analytic", "autograd_newton", "lbfgs", "all"), default="all")
    parser.add_argument("--lambda-index", type=int, choices=(0, 1, 2))
    main(parser.parse_args())
