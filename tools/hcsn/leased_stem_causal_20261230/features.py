"""Actual immutable leased Stem forwards and budget-matched head features."""
from dataclasses import replace
import time
import numpy as np
from ..leased_stem_20261230.model import Stem, immutable
from .task import episode, readout_rows


class Engine:
    def __init__(self):
        self.stem = Stem.direct("smoke")
        self.initial = self.stem.initial()
        self.zero = tuple(immutable(np.zeros_like(x)) for x in
                          (self.initial.boundary, self.initial.ready, self.initial.memory))
        self.calls, self.completed, self.seconds = {}, {}, {}
        self.linear_events = 0
        self.ema_rates = np.geomspace(.02, 8., 64)
        self.models = {name: self.stem for name in ("stem_full", "stem_zero", "stem_frozen")}

    def step(self, model, state, x, dt, label):
        self.calls[label] = self.calls.get(label, 0) + 1
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            result = model.step(x, state, elapsed=float(dt))
            self.completed[label] = self.completed.get(label, 0) + 1
            return result
        finally:
            value = self.seconds.setdefault(label, dict(wall=0., cpu=0.))
            value["wall"] += time.perf_counter() - wall
            value["cpu"] += time.process_time() - cpu

    def extract(self, inputs, elapsed, queries, label):
        names = ("stem_full", "stem_zero", "stem_frozen")
        states = {name: self.stem.initial() for name in names}
        result = {name: [] for name in (*names, "linear_ema64", "linear_lag23", "linear_now")}
        for name in names:
            result[name + ":outputs"] = []
        ema, history, times, physical = np.zeros(64), [], [], 0.
        preterminal = None
        for t, (x, dt) in enumerate(zip(inputs, elapsed)):
            if t == len(inputs) - 1:
                preterminal = states["stem_full"]
            for name in names:
                state = states[name]
                if name != "stem_full":
                    arrays = self.zero if name == "stem_zero" else (
                        self.initial.boundary, self.initial.ready, self.initial.memory)
                    state = replace(state, boundary=arrays[0], ready=arrays[1], memory=arrays[2])
                outputs, states[name], features = self.step(self.models[name], state, x, dt, label + ":" + name)
                if t in queries:
                    result[name].append(features)
                    result[name + ":outputs"].append(outputs)
            y, physical = 2 * np.arctanh(x[1]), physical + float(dt)
            gain = -np.expm1(-self.ema_rates * dt)
            ema = (1 - gain) * ema + gain * y
            history = ([y] + history)[:23]
            times = ([physical] + times)[:23]
            self.linear_events += 1
            if t in queries:
                current = np.zeros(71)
                current[:3], current[-1] = [y, dt, y * dt], 1
                multi = current.copy()
                multi[3:67] = ema
                values, ages = np.zeros(23), np.zeros(23)
                values[:len(history)] = history
                ages[:len(times)] = physical - np.asarray(times)
                lag = np.r_[values, values * ages, ages, 0., 1.]
                result["linear_now"].append(current)
                result["linear_ema64"].append(multi)
                result["linear_lag23"].append(lag)
        return {key: np.asarray(value) for key, value in result.items()}, preterminal

    def collect(self, protocol, replica, split, count, swapped=False):
        queries = protocol["training_queries"] if split == "train" else [protocol["steps"] - 1]
        features, targets, hidden, kalman, last, identities, terminal = {}, [], [], [], [], [], []
        for index in range(count):
            item = episode(protocol, replica, split, index)
            values, preterminal = self.extract(item["inputs"], item["elapsed"], queries, split)
            for key, value in values.items():
                features.setdefault(key, []).append(value)
            targets.extend(item["targets"][queries])
            hidden.extend(item["hidden_mean"][queries])
            kalman.extend(item["kalman_mean"][queries])
            last.extend(2 * np.arctanh(item["inputs"][queries, 1]))
            identities.extend(dict(replica=replica, split=split, episode=index, query=q,
                                   input_sha256=item["input_sha256"]) for q in queries)
            if swapped:
                terminal.append((preterminal, item["inputs"][-1], item["elapsed"][-1]))
        features = {key: np.concatenate(value) for key, value in features.items()}
        if swapped:
            permuted, swapped_outputs = [], []
            for i, (own, x, dt) in enumerate(terminal):
                donor = terminal[(i + 1) % count][0]
                state = replace(own, boundary=donor.boundary, ready=donor.ready, memory=donor.memory)
                out, _, f = self.step(self.models["stem_full"], state, x, dt, split + ":state_swap")
                permuted.append(f)
                swapped_outputs.append(out)
            features["state_swap"] = np.asarray(permuted)
            features["state_swap:outputs"] = np.asarray(swapped_outputs)
        return dict(features=features, targets=np.asarray(targets), hidden=np.asarray(hidden),
                    kalman=np.asarray(kalman), last=np.asarray(last), identities=identities)

    def materialize(self, weights, penalty):
        readout = self.stem.readout.copy()
        readout[8] = weights
        readout[20:23] = readout_rows(weights, penalty)
        readout[23] = 0
        readout[23, -1] = -1e6
        return Stem(self.stem.config, self.stem.core, readout, self.stem.rates, self.stem.memory_weights,
                    encoder=self.stem.encoder, backend=self.stem.backend, parent=self.stem.identity,
                    contract="ou-future-position-v1;ACT-terminal-offset-v1;other-rows-numeric-probes",
                    exact_receipt=False)


def fit_candidates(features, targets, lambdas):
    wall, cpu = time.perf_counter(), time.process_time()
    mean, scale = features[:, :-1].mean(0), features[:, :-1].std(0)
    scale = np.where(scale < 1e-8, 1., scale)
    x, ymean = (features[:, :-1] - mean) / scale, float(targets.mean())
    u, s, vt = np.linalg.svd(x, full_matrices=False)
    projection = u.T @ (targets - ymean)
    candidates = []
    for lam in lambdas:
        standard = vt.T @ ((s / (s * s + len(targets) * lam)) * projection)
        weights = np.r_[standard / scale, ymean - np.dot(standard / scale, mean)].astype(np.float32)
        if not np.isfinite(weights).all():
            raise ArithmeticError("nonfinite materialized F32 head; do not discard candidate")
        candidates.append(weights)
    return candidates, dict(wall=time.perf_counter() - wall, cpu=time.process_time() - cpu,
                            svd_calls=1, ridge_candidates=len(lambdas), training_rows=len(targets),
                            feature_slots=features.shape[1], standardized_rank=int(np.sum(s > s[0] * max(x.shape) * np.finfo(float).eps)),
                            raw_head_slots=71, raw_head_bytes=284)
