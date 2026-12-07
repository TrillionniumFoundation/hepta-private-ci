"""Instrument the unchanged simulator, then fit predeclared bounded readouts."""

import time

import numpy as np
from scipy.linalg import svd

import receiver as R

LAMBDAS = (1e-6, 1e-2, 1.)
BASES = ("affine", "affine_rff64")
VIEWS = ("Z", "H", "U", "T")
COUNTS = {"instrumented_forward32": 0, "canonical_forward32": 0,
          "transcript_replay32": 0, "drive_replay32": 0,
          "instrumented_episodes": 0, "canonical_episodes": 0,
          "transcript_replay_episodes": 0, "drive_replay_episodes": 0,
          "svd_decompositions": 0, "candidate_heads": 0, "candidate_predictions": 0}


class Recorder:
    def __init__(self, model):
        self.model, self.features = model, model.features
        self.pre_payload, self.drive, self.states = [], [], []

    def initial(self, size):
        return self.model.initial(size)

    def step32(self, state, drive):
        # These private intermediate sender summaries are immediately filtered
        # by the simulator's actual send mask before a V0 record is returned.
        self.pre_payload.append((state @ self.features).reshape(len(state), 24)[:, :6].copy())
        self.drive.append(drive[:, 7].copy())
        result = self.model.step32(state, drive)
        self.states.append(result[:, 7].copy())
        return result


def capture(message_policy, model, params, x, policy):
    R.check_profile(model, params)
    recorder = Recorder(model)
    run = message_policy.simulate(recorder, params, x, policy, "fp32")
    if len(recorder.states) != 40:
        raise ValueError("wrong number of original recurrence steps")
    payload = np.stack(recorder.pre_payload, axis=1).reshape(len(x), 40, 2, 3)
    payload[~run["sent"]] = np.float32(0)
    record = {"payload32": payload, "received": run["sent"].copy(),
              "local_query32": x[:, :, 4].copy()}
    R.validate(record)
    COUNTS["instrumented_forward32"] += 1
    COUNTS["instrumented_episodes"] += len(x)
    return record, {"drive32": np.stack(recorder.drive, axis=1),
                    "steps32": np.stack(recorder.states, axis=1),
                    "state32": run["state32"][:, 7].copy(),
                    "features32": run["features32"], "full_state32": run["state32"],
                    "packets": run["packets"], "invariants": run["invariants"]}


def replay_guard(model, params, record, observed):
    t = R.replay_transcript(model, params, record)
    COUNTS["transcript_replay32"] += 1
    COUNTS["transcript_replay_episodes"] += len(record["payload32"])
    u = R.replay_drive(model, observed["drive32"])
    COUNTS["drive_replay32"] += 1
    COUNTS["drive_replay_episodes"] += len(record["payload32"])
    checks = {"transcript_" + key: R.bits_equal(t[key], observed[key])
              for key in ("drive32", "steps32", "state32", "features32")}
    checks.update({"drive_" + key: R.bits_equal(u[key], observed[key])
                   for key in ("steps32", "state32", "features32")})
    return checks, t, u


def views(record, observed):
    return {"Z": observed["features32"], "H": observed["state32"],
            "U": observed["drive32"], "T": R.transcript_features(record)}


def normalization(x, query):
    groups = [x[query == sign] for sign in (-1, 1)]
    if any(len(g) < 4 for g in groups):
        raise ValueError("normalizer has an insufficient query branch")
    return (np.asarray([g.mean(0) for g in groups], dtype=np.float32),
            np.asarray([np.maximum(g.std(0), 1e-6) for g in groups], dtype=np.float32))


def basis_parameters(dimension, basis):
    if basis == "affine":
        return np.zeros((dimension, 0)), np.zeros(0)
    if basis != "affine_rff64":
        raise ValueError("undeclared basis")
    rng = np.random.default_rng(510001 + dimension)
    # One fixed bandwidth: average squared standardized distance, not sum.
    return rng.normal(0, 1 / np.sqrt(dimension), (dimension, 64)), rng.uniform(0, 2 * np.pi, 64)


def design(x, query, center, scale, projection, phase):
    if x.dtype != np.float32 or not np.all(np.isfinite(x)):
        raise ValueError("view is not finite original FP32")
    result = np.empty((len(x), x.shape[1] + len(phase) + 1), dtype=np.float32)
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        z = (x[take] - center[group]) / scale[group]
        result[take, :x.shape[1]] = z
        if len(phase):
            nonlinear = np.sqrt(2. / 64) * np.cos(z.astype(np.float64) @ projection + phase)
            result[take, x.shape[1]:-1] = nonlinear.astype(np.float32)
        result[take, -1] = np.float32(1)
    if not np.all(np.isfinite(result)):
        raise ArithmeticError("nonfinite declared readout design")
    return result


def fit_grid(train_design32, target, query):
    """Two independent query intercepts; same mean-loss ridge in every view.

    Reuse each centered design's SVD across the three fixed lambda candidates.
    This is a fixed feature solve, not a nonlinear-network training procedure.
    """
    wall, cpu = time.perf_counter(), time.process_time()
    weights = np.empty((len(LAMBDAS), 2, train_design32.shape[1]), dtype=np.float64)
    diagnostics = []
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        x, y = train_design32[take, :-1].astype(np.float64), target[take].astype(np.float64)
        center, target_mean = x.mean(0), y.mean()
        xc, yc = x - center, y - target_mean
        left, singular, right = svd(xc, full_matrices=False, check_finite=True, lapack_driver="gesdd")
        COUNTS["svd_decompositions"] += 1
        coefficient = left.T @ yc
        rank_cutoff = np.finfo(np.float64).eps * max(xc.shape) * (singular[0] if len(singular) else 0.)
        for index, ridge in enumerate(LAMBDAS):
            slope = right.T @ ((singular / (singular * singular + len(y) * ridge)) * coefficient)
            intercept = target_mean - center @ slope
            weights[index, group, :-1], weights[index, group, -1] = slope, intercept
            residual = x @ slope + intercept - y
            normal = x.T @ residual + len(y) * ridge * slope
            stationarity = float(np.max(abs(normal), initial=0.) / (1 + np.max(abs(x.T @ y), initial=0.)))
            if not np.all(np.isfinite(weights[index, group])) or stationarity > 1e-7:
                raise ArithmeticError("fixed-basis ridge stationarity failed")
            diagnostics.append({"query": sign, "lambda": ridge, "rows": len(y),
                                "columns_with_intercept": train_design32.shape[1],
                                "centered_numerical_rank": int(np.count_nonzero(singular > rank_cutoff)),
                                "stationarity": stationarity,
                                "objective": float(np.mean(residual * residual) + ridge * (slope @ slope))})
    COUNTS["candidate_heads"] += len(LAMBDAS)
    return weights, {"groups": diagnostics, "wall_seconds": time.perf_counter() - wall,
                     "cpu_seconds": time.process_time() - cpu}


def predict(design32, query, weights32):
    prediction = np.empty(len(query), dtype=np.float32)
    for group, sign in enumerate((-1, 1)):
        take = query == sign
        prediction[take] = design32[take] @ weights32[group]
    if not np.all(np.isfinite(prediction)):
        raise ArithmeticError("nonfinite FP32 prediction")
    COUNTS["candidate_predictions"] += 1
    return prediction


def metrics(prediction, target, query):
    error = prediction.astype(np.float64) - target
    return {"mse": float(np.mean(error * error)),
            "a_mse": float(np.mean(error[query == -1] ** 2)),
            "b_mse": float(np.mean(error[query == 1] ** 2))}
