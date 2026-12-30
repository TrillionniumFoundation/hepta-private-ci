"""Derivative-free integral identification of a frozen HCSN recurrent edge.

Measured margins and adaptation states are inputs. Recovery trajectories are
excluded from fitting. This identifies a known model family, not new features.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.integrate import cumulative_trapezoid, solve_ivp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "guarded_clock"))
from guarded_clock import GuardedClock
from liquidity_field import channels_numpy


def integrate(model, theta, initial, times, settings):
    calls = 0
    def rhs(t, y):
        nonlocal calls
        calls += 1
        if calls > settings["max_rhs_calls"]:
            raise RuntimeError("frozen RHS budget exhausted")
        return model.rhs(y, theta)
    start = time.perf_counter()
    solution = solve_ivp(rhs, (0., float(times[-1])), model.initial(theta, relative=initial),
                         t_eval=times, method="DOP853", rtol=settings["rtol"],
                         atol=settings["atol"], max_step=settings["max_step"])
    if not solution.success or not np.isfinite(solution.y).all():
        raise RuntimeError(solution.message)
    states = solution.y.T.copy()
    states[:, 0::3] = model.margin(states[:, 0::3])
    return {"states_x_h_z": states, "rhs_calls": calls,
            "wall_seconds": time.perf_counter()-start, "solver_message": solution.message}


def observations(states):
    # The fit API never receives the h columns or the unknown edge weight.
    return np.asarray(states)[:, [0, 2, 3, 5]].copy()


def design(model, measured_xz, times, eta, amplitude):
    x, z = measured_xz[:, 2], measured_xz[:, 3]
    theta = np.array([0., eta, amplitude])
    all_z = measured_xz[:, [1, 3]]
    conditioned, bz = model.boundary(all_z, theta)
    all_x = measured_xz[:, [0, 2]]
    values = channels_numpy(conditioned, all_x)
    A, R = values[:, 1, 1], values[:, 1, 2]
    q = (x-model.low)*(model.high-x)/(-model.low*model.high)
    f = -(1+.25*A/(1+A))*(x-.05)-1.62*R + model.guard(x)-bz[:, 1]*eta*(2*x-z)
    message = conditioned["b"][:, 0]/.001
    # Midpoint exponential quadrature for the forced recovery H and rho.
    H = np.zeros(len(times)); rho = np.ones(len(times))
    mid = .5*(measured_xz[:-1]+measured_xz[1:])
    cmid, _ = model.boundary(mid[:, [1, 3]], theta)
    Rmid = channels_numpy(cmid, mid[:, [0, 2]])[:, 1, 2]
    xm = mid[:, 2]
    qm = (xm-model.low)*(model.high-xm)/(-model.low*model.high)
    for j, dt in enumerate(np.diff(times)):
        a = .03*qm[j]*dt
        decay = np.exp(-a)
        H[j+1] = decay*H[j]-np.expm1(-a)*1.62*Rmid[j]
        rho[j+1] = rho[j]*decay
    target = x-x[0]-cumulative_trapezoid(q*(f+H), times, initial=0)
    initial_column = (1-rho)/.03
    edge_column = cumulative_trapezoid(q*message, times, initial=0)
    return np.column_stack([edge_column, initial_column]), target


def fit_edge(model, measurement_sets, times, eta, amplitude, fit_times):
    n = len(measurement_sets)
    row_indices = np.rint(np.asarray(fit_times)/(times[1]-times[0])).astype(int)
    if not np.allclose(times[row_indices], fit_times, atol=1e-12, rtol=0):
        raise ValueError("fit times not on measurement grid")
    blocks, targets = [], []
    for k, data in enumerate(measurement_sets):
        local, target = design(model, data, times, eta, amplitude)
        block = np.zeros((len(row_indices), n+1))
        block[:, 0] = local[row_indices, 0]
        block[:, k+1] = local[row_indices, 1]
        blocks.append(block); targets.append(target[row_indices])
    X, y = np.concatenate(blocks), np.concatenate(targets)
    scale = np.linalg.norm(X, axis=0)
    if np.any(scale == 0):
        return {"status": "unidentifiable_zero_column", "design_shape": list(X.shape)}
    scaled, residuals, rank, singular = np.linalg.lstsq(X/scale, y, rcond=None)
    if rank < X.shape[1]:
        return {"status": "unidentifiable_rank", "rank": int(rank), "singular_values": singular.tolist()}
    coefficients = scaled/scale
    return {"status": "identified", "coefficients_w_then_h0": coefficients.tolist(),
            "rank": int(rank), "design_shape": list(X.shape),
            "column_scales": scale.tolist(), "scaled_singular_values": singular.tolist(),
            "scaled_condition": float(singular[0]/singular[-1]),
            "integral_residual_rmse": float(np.sqrt(np.mean((X@coefficients-y)**2)))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    p = json.loads((HERE/"protocol.json").read_text())
    for name, expected in p["source_sha256"].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("source identity mismatch: "+name)
    out = args.output; out.mkdir(parents=True, exist_ok=True)
    if any((out/n).exists() for n in ("RESULTS.json", "raw_trajectories.json.gz")):
        raise FileExistsError("refuse to overwrite existing evidence")
    model, theta = GuardedClock(), np.array(p["teacher_theta"])
    base_dt = min(p["measurement_steps"])
    times = np.arange(round(p["duration"]/base_dt)+1)*base_dt
    started = time.perf_counter()
    train = [integrate(model, theta, initial, times, p["solver"]) for initial in p["train_initials"]]
    clean = [observations(run["states_x_h_z"]) for run in train]
    fits, chosen = [], None
    for dt in p["measurement_steps"]:
        stride = round(dt/base_dt)
        ts = times[::stride]
        for noise in p["observation_noise_std"]:
            rng = np.random.default_rng(p["noise_seed"])
            measured = [(data+rng.normal(0, noise, data.shape))[::stride] for data in clean]
            start = time.perf_counter()
            fit = fit_edge(model, measured, ts, theta[1], theta[2], p["fit_times"])
            fit.update(measurement_step=dt, observation_noise_std=noise,
                       identification_wall_seconds=time.perf_counter()-start)
            if fit["status"] == "identified":
                coefficients = np.array(fit["coefficients_w_then_h0"])
                truth = np.array([theta[0]]+[initial[4] for initial in p["train_initials"]])
                fit.update(coefficient_errors=(coefficients-truth).tolist(),
                           parameters_within_parent_guard=bool(abs(coefficients[0])<=.5 and
                           np.all((coefficients[1:]>=0)&(coefficients[1:]<=1.62))))
            fits.append(fit)
            if dt == p["holdout_fit"]["measurement_step"] and noise == p["holdout_fit"]["observation_noise_std"]:
                chosen = fit
    holdout = []
    if chosen is None or chosen["status"] != "identified" or not chosen["parameters_within_parent_guard"]:
        holdout_status = "frozen_fit_not_usable"
    else:
        holdout_status = "completed"
        theta_fit = theta.copy(); theta_fit[0] = chosen["coefficients_w_then_h0"][0]
        theta_zero = theta.copy(); theta_zero[0] = 0.
        for initial in p["holdout_initials"]:
            reference = integrate(model, theta, initial, times, p["solver"])
            fitted = integrate(model, theta_fit, initial, times, p["solver"])
            zero = integrate(model, theta_zero, initial, times, p["solver"])
            y = observations(reference["states_x_h_z"])
            error = observations(fitted["states_x_h_z"])-y
            error0 = observations(zero["states_x_h_z"])-y
            holdout.append({"initial": initial, "reference": reference, "fitted": fitted,
                            "zero_edge": zero, "measured_state_rmse": float(np.sqrt(np.mean(error**2))),
                            "measured_state_max_error": float(abs(error).max()),
                            "zero_edge_rmse": float(np.sqrt(np.mean(error0**2)))})
    # Two identical incoming messages determine only their summed weight.
    local, _ = design(model, clean[0], times, theta[1], theta[2])
    duplicated = np.column_stack([local[:, 0], local[:, 0], local[:, 1]])
    null = np.array([1., -1., 0.])
    duplicate_control = {"rank": int(np.linalg.matrix_rank(duplicated)),
                         "column_count": 3, "null_vector": null.tolist(),
                         "null_residual_max": float(abs(duplicated@null).max()),
                         "claim": "Identical observed input messages identify at most the sum of their weights, regardless of whether their shared boundary varies."}
    assert duplicate_control["rank"] < 3 and duplicate_control["null_residual_max"] == 0
    result = {"schema": "hcsn-integral-edge-identification-v1", "protocol_sha256": hashlib.sha256((HERE/"protocol.json").read_bytes()).hexdigest(),
              "source_sha256": p["source_sha256"], "versions": {"numpy": np.__version__, "scipy": scipy.__version__},
              "fits": fits, "holdout_status": holdout_status,
              "holdout": [{k:v for k,v in run.items() if k not in ("reference", "fitted", "zero_edge")} for run in holdout],
              "duplicate_message_control": duplicate_control,
              "training_rhs_calls": sum(run["rhs_calls"] for run in train),
              "all_wall_seconds": time.perf_counter()-started,
              "scope": p["scope"], "limits": p["limits"]}
    def serial(v):
        if isinstance(v, np.ndarray): return v.tolist()
        raise TypeError(type(v).__name__)
    raw = json.dumps({"times": times, "train": train, "holdout": holdout}, default=serial, allow_nan=False).encode()
    (out/"raw_trajectories.json.gz").write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    result["raw_uncompressed_sha256"] = hashlib.sha256(raw).hexdigest()
    (out/"RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"output": str(out), "fits": fits, "holdout": result["holdout"],
                      "duplicate_message_control": duplicate_control, "seconds": result["all_wall_seconds"]}))


if __name__ == "__main__":
    main()
