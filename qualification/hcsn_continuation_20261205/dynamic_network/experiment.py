"""Predeclared gradient qualification and genuine hidden-weight task training."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy
from scipy.linalg import solve as dense_solve

from model import CELLS, DELAY, DT, Network, initialize, solve


HERE = Path(__file__).resolve().parent
ARMS = ("hcsn", "hcsn_frozen", "generic_rewards", "generic_force", "tanh_state_matched")
SEEDS = (65201, 65203, 65209)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n")


def sources():
    root = HERE.parents[2]
    old = root / "qualification/hcsn_reset_identification_20261204"
    paths = [HERE/"model.py", HERE/"experiment.py", HERE/"PROTOCOL.md",
             old/"dynamic_flux_qualification/study.py", old/"hx_reset_bridge/study.py",
             old/"hx_reset_bridge/native_source/contract-edit/contract_edit.py",
             old/"hx_reset_bridge/native_source/theory/he_xiong_reference.py"]
    return {str(p.relative_to(root)): digest(p) for p in paths}


def data(seed, count):
    rng = np.random.default_rng(seed)
    a, b = rng.uniform(-1, 1, (2, count))
    query = rng.choice([-1., 1.], count)
    starts = rng.integers(14, 21, count)
    x = np.zeros((count, 40, 5))
    x[:, :4, 0], x[:, :4, 1] = a[:, None], 1.
    for j, start in enumerate(starts):
        x[j, start:start+4, 2], x[j, start:start+4, 3] = b[j], 1.
    x[:, 30:, 4] = query[:, None]
    return x, np.where(query < 0, a, b)


def checked(run, arm):
    if not np.all(np.isfinite(run["prediction"])):
        raise ArithmeticError("nonfinite model output")
    if arm != "tanh_state_matched" and (run["mass_error"] > 1e-10 or run["minimum_state"] < -1e-12):
        raise ArithmeticError("probability invariant failed")
    return run


def qualify(output):
    started = time.perf_counter()
    x, target = data(65199, 4)
    rng = np.random.default_rng(65199)
    rows, linear = [], []
    for arm in (a for a in ARMS if a != "hcsn_frozen"):
        model, params = Network(arm), initialize(65199)
        original = checked(model.forward(params, x, target, gradient=True), arm)
        for j in range(12):
            direction = {k: rng.normal(size=v.shape) for k, v in params.items()}
            norm = np.sqrt(sum(np.sum(v*v) for v in direction.values()))
            direction = {k: v/norm for k, v in direction.items()}
            analytic = sum(np.sum(original["gradient"][k]*v) for k, v in direction.items())
            for step in (1e-3, 1e-4, 1e-5):
                plus = {k: v+step*direction[k] for k, v in params.items()}
                minus = {k: v-step*direction[k] for k, v in params.items()}
                finite = (model.forward(plus, x, target)["loss"]-model.forward(minus, x, target)["loss"])/(2*step)
                rows.append({"arm": arm, "direction": j, "step": step,
                             "analytic": float(analytic), "finite_difference": float(finite),
                             "error": float(abs(analytic-finite)),
                             "passed": bool(abs(analytic-finite) <= 1e-7+1e-4*abs(finite))})
        if arm == "hcsn":
            up, down, _, _ = model.rate(np.linspace(-29, 29, 8)[None, :])
            rhs = rng.uniform(size=up.shape)
            for transpose in (False, True):
                actual = solve(up, down, rhs, transpose=transpose)
                for j in range(8):
                    matrix = np.diag(1+DT*(up[0, j]+down[0, j]))
                    matrix += np.diag(-DT*down[0, j, 1:], 1)
                    matrix += np.diag(-DT*up[0, j, :-1], -1)
                    expected = dense_solve(matrix.T if transpose else matrix, rhs[0, j])
                    linear.append(float(np.max(abs(expected-actual[0, j]))))
    result = {"source_sha256": sources(), "directions": rows,
              "linear_solve_errors": linear, "max_solve_error": max(linear),
              "passed": bool(max(linear) < 1e-11 and all(r["passed"] for r in rows if r["step"] == 1e-4)),
              "wall_seconds": time.perf_counter()-started}
    write_json(output/"qualification.json", result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("directions", "source_sha256", "linear_solve_errors")}), flush=True)
    return result


def ridge(features, target):
    design = np.column_stack([features, np.ones(len(target))])
    gram = design.T@design
    penalty = np.diag(np.r_[np.full(features.shape[1], .01), 0.])
    rhs = design.T@target
    weights = np.linalg.solve(gram+penalty, rhs)
    residual = float(np.max(abs((gram+penalty)@weights-rhs)))
    return weights, residual


def train_one(arm, seed, datasets, output):
    started = time.perf_counter()
    model = Network("hcsn" if arm == "hcsn_frozen" else arm)
    params = initialize(seed)
    original = {k: v.copy() for k, v in params.items()}
    x, target, xv, yv, xt, yt = datasets
    feature_start = time.perf_counter()
    initial = checked(model.forward(params, x, target), arm)
    feature_seconds = time.perf_counter()-feature_start
    fit_start = time.perf_counter()
    weights, normal_residual = ridge(initial["features"], target)
    params["readout"], params["offset"] = weights[:-1], weights[-1:]
    ridge_seconds = time.perf_counter()-fit_start
    validation_start = time.perf_counter()
    val = checked(model.forward(params, xv, yv), arm)["loss"]
    validation_seconds = time.perf_counter()-validation_start
    best, best_loss, best_epoch = {k: v.copy() for k, v in params.items()}, val, 0
    trace = [{"epoch": 0, "validation_loss": val, "gradient_norm": None}]
    first = {k: np.zeros_like(v) for k, v in params.items()}
    second = {k: np.zeros_like(v) for k, v in params.items()}
    training_seconds, mass_error, minimum = 0., initial["mass_error"], initial["minimum_state"]
    for epoch in range(1, 1 if arm == "hcsn_frozen" else 81):
        train_start = time.perf_counter()
        run = checked(model.forward(params, x, target, gradient=True), arm)
        gradient = run["gradient"]
        norm = float(np.sqrt(sum(np.sum(v*v) for v in gradient.values())))
        for k, value in params.items():
            g = gradient[k]/max(1., norm)
            first[k] = .9*first[k]+.1*g
            second[k] = .999*second[k]+.001*g*g
            value -= .02*(first[k]/(1-.9**epoch))/(np.sqrt(second[k]/(1-.999**epoch))+1e-8)
        training_seconds += time.perf_counter()-train_start
        mass_error = max(mass_error, run["mass_error"])
        minimum = min(minimum, run["minimum_state"])
        if epoch % 10 == 0:
            validation_start = time.perf_counter()
            val = checked(model.forward(params, xv, yv), arm)["loss"]
            validation_seconds += time.perf_counter()-validation_start
            trace.append({"epoch": epoch, "train_loss_before_step": run["loss"],
                          "validation_loss": val, "gradient_norm": norm})
            if val < best_loss:
                best, best_loss, best_epoch = {k: v.copy() for k, v in params.items()}, val, epoch
    # All candidates are chosen before any target from the held-out split is read.
    eval_start = time.perf_counter()
    final = checked(model.forward(best, xt, yt), arm)
    no_new = xt.copy()
    no_new[:, :, 2] = 0
    permuted = xt.copy()
    order = np.random.default_rng(seed+30000).permutation(len(yt))
    permuted[:, :, 4] = xt[order, :, 4]
    missing_run = checked(model.forward(best, no_new, yt), arm)
    query_run = checked(model.forward(best, permuted, yt), arm)
    evaluation_seconds = time.perf_counter()-eval_start
    fitted = sum(v.size for k, v in best.items() if arm != "hcsn_frozen" or k in ("readout", "offset"))
    record = {"arm": arm, "seed": seed, "trainable_scalars": fitted,
              "stored_state_scalars": CELLS*model.state_size,
              "state_degrees_of_freedom": CELLS*(model.state_size-(arm != "tanh_state_matched")),
              "best_epoch": best_epoch, "validation_loss": best_loss,
              "test_mse": 2*final["loss"], "zero_predictor_mse": float(np.mean(yt**2)),
              "without_new_content_mse": 2*missing_run["loss"],
              "permuted_query_mse": 2*query_run["loss"],
              "hidden_weight_delta_l2": float(np.sqrt(sum(np.sum((best[k]-original[k])**2) for k in ("input", "bias", "recurrent")))),
              "normal_equation_residual": normal_residual,
              "mass_error": max(mass_error, final["mass_error"], missing_run["mass_error"], query_run["mass_error"]),
              "minimum_state": min(minimum, final["minimum_state"], missing_run["minimum_state"], query_run["minimum_state"]),
              "feature_seconds": feature_seconds, "ridge_seconds": ridge_seconds,
              "training_seconds": training_seconds, "validation_seconds": validation_seconds,
              "evaluation_seconds": evaluation_seconds, "trace": trace}
    artifact = output/f"{seed}_{arm}.npz"
    np.savez_compressed(artifact, **{f"initial_{k}": v for k, v in original.items()},
                        **{f"selected_{k}": v for k, v in best.items()},
                        test_prediction=final["prediction"], no_new_prediction=missing_run["prediction"],
                        query_prediction=query_run["prediction"], query_permutation=order,
                        first_four_final_states=final["final_state"][:4])
    record.update({"artifact_sha256": digest(artifact), "whole_arm_seconds": time.perf_counter()-started})
    write_json(output/f"{seed}_{arm}.json", record)
    print(json.dumps({k: record[k] for k in ("arm", "seed", "test_mse", "best_epoch", "whole_arm_seconds")}), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    process_started = time.perf_counter()
    write_json(args.output/"SOURCE_SEAL.json", {"sha256": sources(), "python": sys.version,
               "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()})
    qualification = qualify(args.output)
    if not qualification["passed"]:
        raise ArithmeticError("qualification failed; training was not dispatched")
    if args.qualification_only:
        return
    records = []
    for seed in SEEDS:
        datasets = (*data(seed, 128), *data(seed+10000, 64), *data(seed+20000, 256))
        artifact = args.output/f"data_{seed}.npz"
        np.savez_compressed(artifact, **dict(zip(("train_x", "train_y", "validation_x", "validation_y", "test_x", "test_y"), datasets)))
        # Rotate order to expose, rather than silently hide, cold-start/order effects.
        index = SEEDS.index(seed)
        for arm in ARMS[index:]+ARMS[:index]:
            records.append(train_one(arm, seed, datasets, args.output))
    write_json(args.output/"SUMMARY.json", {"records": records,
               "wall_seconds_after_imports": time.perf_counter()-process_started,
               "qualification_passed": True,
               "data_sha256": {p.name: digest(p) for p in args.output.glob("data_*.npz")}})


if __name__ == "__main__":
    main()

