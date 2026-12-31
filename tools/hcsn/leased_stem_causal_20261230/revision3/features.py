"""Separate research mode readouts over actual unchanged leased Stem state."""
import time
import numpy as np
from ..features import Engine


class ModeEngine(Engine):
    def __init__(self):
        super().__init__()
        self.capture, self.queries, self.swaps = None, set(), []

    def step(self, model, state, x, dt, label):
        outputs, next_state, features = super().step(model, state, x, dt, label)
        name = label.rsplit(":", 1)[-1]
        if self.capture is not None and name in self.capture and next_state.cursor - 1 in self.queries:
            self.capture[name].append(np.r_[2 * (next_state.memory.ravel() - .5), features])
        if name == "state_swap":
            self.swaps.append(np.r_[2 * (next_state.memory.ravel() - .5), features])
        return outputs, next_state, features

    def extract(self, inputs, elapsed, queries, label):
        self.capture = {key: [] for key in ("stem_full", "stem_zero", "stem_frozen")}
        self.queries = set(queries)
        values, terminal = super().extract(inputs, elapsed, queries, label)
        for key, rows in self.capture.items():
            values[key + ":bank"] = np.asarray(rows)
        self.capture = None
        return values, terminal

    def collect(self, protocol, replica, split, count, swapped=False):
        self.swaps = []
        data = super().collect(protocol, replica, split, count, swapped=swapped)
        if swapped:
            data["features"]["state_swap:bank"] = np.asarray(self.swaps)
        return data


def select_hidden(training_hidden):
    residual = training_hidden - training_hidden.mean(axis=0)
    selected, norms = [], []
    for _ in range(8):
        power = np.sum(residual * residual, axis=0)
        power[selected] = -1
        index = int(np.argmax(power))
        selected.append(index)
        norms.append(float(power[index]))
        if power[index] > 1e-30:
            direction = residual[:, index] / np.sqrt(power[index])
            residual = residual - np.outer(direction, direction @ residual)
    return selected, norms


def mode_features(bank, indices, basis):
    raw = bank[:, :60].reshape(-1, 4, 15)
    if basis == "raw":
        memory = raw.reshape(-1, 60)
    elif basis == "diff":
        memory = np.concatenate((raw[:, :, :1], np.diff(raw, axis=2) / 2), axis=2).reshape(-1, 60)
    elif basis == "compact":
        memory = np.zeros((len(bank), 60))
        memory[:, :4] = bank[:, 124:128]
    else:
        raise ValueError("unknown named feature basis")
    return np.c_[memory, bank[:, 60 + np.asarray(indices)], bank[:, -3:]]


def all_features(data, indices):
    original = data["features"]
    result = {name: original[name] for name in ("stem_full", "stem_zero", "stem_frozen", "linear_ema64", "linear_lag23", "linear_now")}
    for basis in ("raw", "diff"):
        for suffix, source in (("", "stem_full"), ("_zero", "stem_zero"), ("_frozen", "stem_frozen")):
            result["mode_" + basis + suffix] = mode_features(original[source + ":bank"], indices, basis)
        if "state_swap:bank" in original:
            result["mode_" + basis + "_swapped"] = mode_features(original["state_swap:bank"], indices, basis)
    result["compact_aggregates"] = mode_features(original["stem_full:bank"], indices, "compact")
    if "state_swap" in original:
        result["stem_swapped"] = original["state_swap"]
    if any(v.shape[1] != 71 or not np.isfinite(v).all() for v in result.values()):
        raise ValueError("finite named71 feature contract required")
    return result


def fit(features, target, lambdas):
    wall, cpu = time.perf_counter(), time.process_time()
    mean, scale = features[:, :-1].mean(0), features[:, :-1].std(0)
    scale = np.where(scale < 1e-8, 1., scale)
    x, center = (features[:, :-1] - mean) / scale, float(target.mean())
    u, singular, vt = np.linalg.svd(x, full_matrices=False)
    rhs = u.T @ (target - center)
    candidates, diagnostics = [], []
    for lam in lambdas:
        normalized = vt.T @ ((singular / (singular ** 2 + len(target) * lam)) * rhs)
        raw = np.r_[normalized / scale, center - np.dot(normalized / scale, mean)]
        stored = raw.astype(np.float32)
        if not np.isfinite(stored).all():
            raise ArithmeticError("nonfinite stored head; no candidate deletion")
        candidates.append(stored)
        diagnostics.append(dict(regularized_condition=(float(singular[0]) ** 2 + len(target) * lam) / (float(singular[-1]) ** 2 + len(target) * lam),
            stored_head_l2=float(np.linalg.norm(stored.astype(float))),
            coefficient_storage_l1=float(np.abs(stored.astype(float) - raw).sum()),
            train_prediction_storage_drift=float(np.max(np.abs(features @ (stored.astype(float) - raw))))))
    return candidates, diagnostics, dict(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
        svd_calls=1, candidates=len(lambdas), singular_values=singular.tolist(), train_mean=mean.tolist(), train_scale=scale.tolist(),
        numerical_rank=int(np.sum(singular > singular[0] * max(x.shape) * np.finfo(float).eps)),
        interpretation="Numerical diagnostics only; rank is not an exact function-class or IEEE proof")


def policy(prediction, penalty=.2):
    actions = np.array([-1, 0, 1])
    raw = -2 * prediction[:, None] * actions - (1 + penalty) * actions ** 2
    scale = np.maximum(1., np.max(np.abs(raw), axis=1))
    scores = raw / scale[:, None]
    if not np.isfinite(scores).all() or np.max(np.abs(scores), initial=0.) > 1:
        raise ArithmeticError("bounded three-action contract violated")
    return dict(prediction=prediction, action=actions[np.argmax(scores, axis=1)],
        score_max_abs=np.max(np.abs(scores), axis=1),
        raw_action=actions[np.argmax(raw, axis=1)],
        q24_action=actions[np.argmax(np.rint(scores * 2 ** 24), axis=1)])
