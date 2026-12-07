"""Source-pinned HCSN ingress edits and the same-subspace adjoint comparator."""

import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import lstsq

COUNTS = {"forward64": 0, "forward32": 0, "episodes64": 0,
          "episodes32": 0, "backward": 0, "head_fits": 0,
          "reference_forward32": 0, "reference_episodes32": 0}
RIDGE = 1e-6
LOWER = np.array([0.25, 0.25, 0.0])
UPPER = np.array([16.0, 16.0, 12.0])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def load_upstream(root, manifest):
    declaration = json.loads(Path(manifest).read_text())
    if declaration["commit"] != "951e6f06b6b5a0595a3714df7767426f8e71c546":
        raise ValueError("unexpected upstream revision")
    for row in declaration["files"]:
        data = (Path(root) / row["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != row["git_blob"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("source identity differs: " + row["path"])
    source = Path(root) / "qualification/hcsn_continuation_20261205/dynamic_network"
    sys.path[:0] = [str(source), str(source / "deployment_precision")]
    from model import Network, initialize
    from backend import Network32
    from experiment import data
    return Network("hcsn"), Network32("hcsn"), initialize, data


def masks():
    inputs = np.zeros((8, 5))
    inputs[0, :2], inputs[1, 2:4], inputs[7, 4] = 1, 1, 1
    graph = np.eye(8)
    graph[7, :2] = 1
    return inputs, np.repeat(graph, 3, axis=1)


def parent_parameters(initialize, seed):
    # Match the published FP32 initializer before ANY method chooses an edit.
    params = {k: v.astype(np.float32).astype(np.float64)
              for k, v in initialize(seed).items()}
    inputs, graph = masks()
    params["input"] *= inputs
    params["recurrent"] *= graph
    params["readout"][:] = 0
    params["offset"][:] = 0
    return params


def initial_theta(parent):
    return np.array([abs(parent["input"][0, 0]), abs(parent["input"][1, 2]), 0.0])


def edited_parameters(parent, theta, quantize=True):
    params = {k: v.copy() for k, v in parent.items()}
    params["input"][0, 0] = np.sign(parent["input"][0, 0]) * theta[0]
    params["input"][1, 2] = np.sign(parent["input"][1, 2]) * theta[1]
    params["bias"][:2] += theta[2]
    if quantize:
        params = {k: v.astype(np.float32).astype(np.float64) for k, v in params.items()}
    return params


def forward64(model, params, x, keep_tape=False):
    COUNTS["forward64"] += 1
    COUNTS["episodes64"] += len(x)
    state = model.initial(len(x))
    tape, drives = [], []
    mass_error, minimum = 0.0, 0.0
    for t in range(x.shape[1]):
        messages = (state @ model.features).reshape(len(x), 24)
        raw = x[:, t] @ params["input"].T + params["bias"] + messages @ params["recurrent"].T
        drive = 30 * np.tanh(raw / 30)
        state, step_tape = model.step(state, drive)
        if keep_tape:
            tape.append((messages, drive, step_tape))
        drives.append(drive[:, [0, 1, 7]])
        mass_error = max(mass_error, float(np.max(abs(state.sum(-1) - 1))))
        minimum = min(minimum, float(state.min()))
    if not np.all(np.isfinite(state)) or mass_error > 1e-10 or minimum < -1e-12:
        raise ArithmeticError("FP64 probability invariant failed")
    return {"features": state[:, 7] @ model.features, "state": state,
            "tape": tape, "drives": np.asarray(drives),
            "mass_error": mass_error, "minimum_state": minimum}


def forward32(model, params, x, stride=1, cut_source=None):
    """Only cross-Cell messages are held; self-feedback remains current."""
    COUNTS["forward32"] += 1
    COUNTS["episodes32"] += len(x)
    p = {k: v.astype(np.float32) for k, v in params.items()}
    x = x.astype(np.float32)
    state = model.initial(len(x))
    mass_error, minimum = 0.0, 0.0
    for t in range(x.shape[1]):
        messages = (state @ model.features).reshape(len(x), 24)
        if t % stride == 0:
            cached = messages[:, :6].copy()
        recurrent = messages @ p["recurrent"].T
        to_sink = messages.copy()
        to_sink[:, :6] = cached
        if cut_source is not None:
            to_sink[:, 3 * cut_source:3 * cut_source + 3] = 0
        # Identical reduction path at every stride; only cache age changes.
        recurrent[:, 7] = to_sink @ p["recurrent"][7]
        raw = x[:, t] @ p["input"].T + p["bias"] + recurrent
        state = model.step32(state, np.float32(30) * np.tanh(raw / np.float32(30)))
        mass_error = max(mass_error, float(np.max(abs(state.sum(-1) - np.float32(1)))))
        minimum = min(minimum, float(state.min()))
    if state.dtype != np.float32 or not np.all(np.isfinite(state)) or mass_error > 1e-4 or minimum < -1e-7:
        raise ArithmeticError("FP32 probability invariant failed")
    return {"features": state[:, 7] @ model.features, "state": state,
            "mass_error": mass_error, "minimum_state": minimum}


def normalizer(features, query):
    groups = [features[query == sign] for sign in (-1, 1)]
    if any(len(x) < 4 for x in groups):
        raise ValueError("missing query branch")
    return (np.asarray([g.mean(0) for g in groups], dtype=np.float32),
            np.asarray([np.maximum(g.std(0), 1e-6) for g in groups], dtype=np.float32))


def design(features, query, center, scale):
    if not np.all((query == -1) | (query == 1)):
        raise ValueError("invalid local query")
    result = np.zeros((len(query), 8), dtype=features.dtype)
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        result[take, 4 * group:4 * group + 3] = (features[take] - center[group]) / scale[group]
        result[take, 4 * group + 3] = 1
    return result


def fit_head(d, target):
    COUNTS["head_fits"] += 1
    penalty = np.array([1., 1., 1., 0., 1., 1., 1., 0.])
    a = np.vstack([d, np.diag(np.sqrt(len(target) * RIDGE * penalty))])
    rhs = np.r_[target, np.zeros(8)]
    cutoff = np.finfo(np.float64).eps * max(a.shape)
    w, _, rank, singular = lstsq(a, rhs, cond=cutoff, lapack_driver="gelsd")
    normal = d.T @ (d @ w - target) + len(target) * RIDGE * penalty * w
    residual = float(np.max(abs(normal)) / (1 + np.max(abs(d.T @ target))))
    if not np.all(np.isfinite(w)) or residual > 1e-7:
        raise ArithmeticError("ridge stationarity failed")
    error = d @ w - target
    objective = 0.5 * (float(error @ error) / len(target) + RIDGE * float((penalty * w) @ w))
    return w, {"rank": int(rank), "stationarity": residual,
               "singular_values": singular.tolist(), "objective": objective}


def objective_gradient(model, parent, theta, x, target, center, scale, quantize=True):
    params = edited_parameters(parent, theta, quantize)
    run = forward64(model, params, x, keep_tape=True)
    query = x[:, -1, 4]
    d = design(run["features"], query, center, scale)
    w, solve = fit_head(d, target)
    error = (d @ w - target) / len(target)
    feature_bar = np.empty((len(x), 3))
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        feature_bar[take] = error[take, None] * w[4 * group:4 * group + 3] / scale[group]
    state_bar = np.zeros_like(run["state"])
    state_bar[:, 7] = feature_bar @ model.features.T
    grad_input, grad_bias = np.zeros((8, 5)), np.zeros(8)
    COUNTS["backward"] += 1
    for t in range(x.shape[1] - 1, -1, -1):
        _, drive, tape = run["tape"][t]
        state_bar, drive_bar = model.reverse_step(state_bar, tape)
        raw_bar = drive_bar * (1 - (drive / 30) ** 2)
        grad_input += raw_bar.T @ x[:, t]
        grad_bias += raw_bar.sum(0)
        state_bar += (raw_bar @ params["recurrent"]).reshape(len(x), 8, 3) @ model.features.T
    grad = np.array([grad_input[0, 0] * np.sign(parent["input"][0, 0]),
                     grad_input[1, 2] * np.sign(parent["input"][1, 2]),
                     grad_bias[:2].sum()])
    return solve["objective"], grad


def metrics(prediction, target, query):
    error = (prediction.astype(np.float64) - target) ** 2
    return {"mse": float(error.mean()),
            "a_mse": float(error[query == -1].mean()),
            "b_mse": float(error[query == 1].mean())}


def candidate(model64, model32, parent, theta, datasets, center, scale):
    started, cpu = time.perf_counter(), time.process_time()
    params = edited_parameters(parent, theta)
    x, y, xv, yv = datasets
    run = forward64(model64, params, x)
    w, solved = fit_head(design(run["features"], x[:, -1, 4], center, scale), y)
    valid = forward32(model32, params, xv)
    prediction = design(valid["features"], xv[:, -1, 4], center, scale) @ w.astype(np.float32)
    changed = sum(np.count_nonzero(params[k] != parent[k]) for k in params)
    record = {"theta": theta.tolist(), **metrics(prediction, yv, xv[:, -1, 4]),
              "head": solved, "changed_hidden_scalars": int(changed),
              "drive_min": run["drives"].min(axis=(0, 1)).tolist(),
              "drive_max": run["drives"].max(axis=(0, 1)).tolist(),
              "saturation_fraction": (abs(run["drives"]) > 28.5).mean(axis=(0, 1)).tolist(),
              "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu}
    arrays = {"theta": theta, "weights64": w, "weights32": w.astype(np.float32),
              "train_features64": run["features"], "validation_features32": valid["features"],
              "validation_prediction32": prediction, "center32": center, "scale32": scale,
              **{"param_" + k: v.astype(np.float32) for k, v in params.items()}}
    return record, arrays
