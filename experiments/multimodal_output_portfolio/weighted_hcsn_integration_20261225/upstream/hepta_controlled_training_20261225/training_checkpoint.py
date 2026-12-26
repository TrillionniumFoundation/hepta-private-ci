"""Exact Adam continuation state; wall-time segmentation is not optimization."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

from controlled_qvi import MISSING, SHAPES


@dataclass
class AdamState:
    parameters: dict
    first: dict
    second: dict
    step: int
    base_initial: np.ndarray


def validate(state):
    if not isinstance(state.step, int) or state.step < 0:
        raise ValueError("invalid global optimizer step")
    for arrays in (state.parameters, state.first, state.second):
        if set(arrays) != set(SHAPES):
            raise ValueError("optimizer parameter layout mismatch")
        if any(a.shape != SHAPES[k] or a.dtype != np.float64 or not np.isfinite(a).all()
               for k, a in arrays.items()):
            raise ValueError("invalid optimizer array")
    if (state.base_initial.shape != (8,) or state.base_initial.dtype != np.float64 or not np.isfinite(state.base_initial).all()
            or not np.array_equal(state.parameters["body"][68:76], state.base_initial)
            or np.any(state.first["body"][68:76] != 0)
            or np.any(state.second["body"][68:76] != 0)
            or any(np.any(a < 0) for a in state.second.values())
            or any(np.any(np.abs(a) > 16) for a in state.parameters.values())):
        raise ValueError("frozen bias, parameter box or Adam second-moment contract violated")


def initialize(parameters):
    p = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parameters.items()}
    state = AdamState(p, {k: np.zeros_like(v) for k, v in p.items()},
                      {k: np.zeros_like(v) for k, v in p.items()}, 0, p["body"][68:76].copy())
    validate(state)
    return state


def update(state, gradient):
    validate(state)
    if set(gradient) != set(SHAPES):
        raise ValueError("gradient layout mismatch")
    g = {k: np.array(v, dtype=np.float64, copy=True) for k, v in gradient.items()}
    if any(a.shape != SHAPES[k] or not np.isfinite(a).all() for k, a in g.items()):
        raise ValueError("invalid optimizer gradient")
    g["body"][68:76] = 0.
    norm = float(np.sqrt(sum(np.sum(a*a) for a in g.values())))
    if not np.isfinite(norm):
        raise FloatingPointError("unrepresentable gradient norm")
    scale, step = min(1., 5./max(norm, 1e-300)), state.step+1
    first, second, p = {}, {}, {}
    for name, value in state.parameters.items():
        scaled = scale*g[name]
        first[name] = .9*state.first[name]+.1*scaled
        second[name] = .999*state.second[name]+.001*scaled**2
        direction = (first[name]/(1-.9**step))/(np.sqrt(second[name]/(1-.999**step))+1e-8)
        p[name] = np.clip(value-.01*direction, -16., 16.)
    p["body"][68:76] = state.base_initial
    result = AdamState(p, first, second, step, state.base_initial.copy())
    validate(result)
    return result, {"global_step": step, "trainable_gradient_norm": norm, "gradient_scale": scale}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_mean(mean):
    if (mean.shape != (64,) or mean.dtype != np.float64 or not np.isfinite(mean).all()
            or np.any(mean < 0) or np.any(mean > 1) or np.any(mean[MISSING] != 0)):
        raise ValueError("invalid model-fit-only observed normalizer")


def save(path, state, mean, identity, history, optimizer_seconds, provenance):
    validate(state)
    validate_mean(mean)
    if (len(history) != state.step or [r["global_step"] for r in history] != list(range(1, state.step+1))
            or not np.isfinite(optimizer_seconds) or optimizer_seconds < 0):
        raise ValueError("incomplete training history or invalid duration")
    arrays = {"schema": np.array("hepta.controlled-qvi.adam-checkpoint.v1"),
              "identity_json": np.array(json.dumps(identity, sort_keys=True, allow_nan=False)),
              "history_json": np.array(json.dumps(history, allow_nan=False)),
              "provenance_json": np.array(json.dumps(provenance, sort_keys=True, allow_nan=False)),
              "global_step": np.array(state.step, dtype=np.int64),
              "optimizer_seconds": np.array(optimizer_seconds, dtype=np.float64),
              "observed_fit_mean": mean, "base_initial": state.base_initial}
    for prefix, values in (("parameter", state.parameters), ("adam_m", state.first), ("adam_v", state.second)):
        arrays.update({prefix+"__"+name: value for name, value in values.items()})
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    return sha(path)


def load(path, expected_identity=None, expected_sha256=None):
    if expected_sha256 is not None and sha(path) != expected_sha256:
        raise ValueError("resume checkpoint byte identity differs")
    metadata = {"schema", "identity_json", "history_json", "provenance_json", "global_step",
                "optimizer_seconds", "observed_fit_mean", "base_initial"}
    keys = metadata | {prefix+"__"+name for prefix in ("parameter", "adam_m", "adam_v") for name in SHAPES}
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != keys or str(data["schema"].item()) != "hepta.controlled-qvi.adam-checkpoint.v1":
            raise ValueError("unknown checkpoint schema")
        identity = json.loads(str(data["identity_json"].item()))
        if expected_identity is not None and identity != expected_identity:
            raise ValueError("optimizer run/input/source identity differs")
        if data["global_step"].shape != () or data["global_step"].dtype.kind not in "iu":
            raise ValueError("optimizer step is not an integer scalar")
        fields = [{name: data[prefix+"__"+name].copy() for name in SHAPES}
                  for prefix in ("parameter", "adam_m", "adam_v")]
        state = AdamState(*fields, int(data["global_step"]), data["base_initial"].copy())
        mean = data["observed_fit_mean"].copy()
        history = json.loads(str(data["history_json"].item()))
        provenance = json.loads(str(data["provenance_json"].item()))
        optimizer_seconds = float(data["optimizer_seconds"])
    validate(state)
    validate_mean(mean)
    if (len(history) != state.step or [r["global_step"] for r in history] != list(range(1, state.step+1))
            or not np.isfinite(optimizer_seconds) or optimizer_seconds < 0):
        raise ValueError("restored history or duration differs from global optimizer step")
    return state, mean, identity, history, optimizer_seconds, provenance
