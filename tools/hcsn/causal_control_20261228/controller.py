"""Causal CTRL replacement for the 64-tick numeric Cell task, CPU only.

Weights are analytic. The fixed unrolled planner optimizes future *commands*
during inference. There is no parameter fitting. See RESULT_ZH.md for scope.
"""
import hashlib
import json
from pathlib import Path

import numpy as np


HORIZON = 64
DEPTH = 20
PARENT = "808929563a9cc54d93ab5ede87079a8736955b28c597111f649d37c5488165cc"
SHAPES = {"transition": (6, 6), "control": (6,), "noise": (6, 6),
          "initial_cov": (6, 6), "templates": (4, HORIZON),
          "observation": (HORIZON, 3), "response": (HORIZON,),
          "rate": (HORIZON,), "profile": (5,)}


def compile_weights():
    """A 6-state delayed-sensor observer and the position-response operator."""
    dt, damping, stiffness = .1, .7, .15
    a = np.zeros((6, 6))
    a[1, :3] = [-dt * stiffness, 1 - dt * damping, dt]
    a[0] = dt * a[1]
    a[0, 0] += 1
    a[2, 2] = a[3, 0] = a[4, 3] = a[5, 4] = 1
    b = np.array([dt * dt, dt, 0, 0, 0, 0])
    # Stationary approximation to the independent force and four-tick burst.
    noise = np.outer(b, b) * (.02**2 / 3 + .2**2 * 4 / HORIZON)
    p = np.diag([.25**2 / 3, .08**2 / 3, .03**2 / 3, 0, 0, 0])
    observation, response, rate = [], [], []
    power = np.eye(3)
    for n in range(1, HORIZON + 1):
        response.append(float(power[0] @ b[:3]))
        power = power @ a[:3, :3]
        observation.append(power[0].copy())
        # Conservative inverse Lipschitz factor from the induced 1/inf norms.
        rate.append(sum(abs(x) for x in response)**-2)
    templates = np.array([np.ones(64), np.repeat([1, -1], 32),
                          np.repeat([0, 1, -1, 0], 16),
                          np.r_[np.linspace(0, 1, 32), np.linspace(-1, 0, 32)]])
    profile = [dt, .9, HORIZON * .05 * dt / (2 * .9), .12, .06]
    tensors = dict(transition=a, control=b, noise=noise, initial_cov=p,
                   templates=templates, observation=observation,
                   response=response, rate=rate, profile=profile)
    return {name: np.asarray(value, dtype="<f4").tolist() for name, value in tensors.items()}


def encode(weights):
    return (json.dumps(weights, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n").encode()


def load(path, expected_sha):
    payload = Path(path).read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_sha:
        raise ValueError("unexpected controller weights")
    table = json.loads(payload)
    if set(table) != set(SHAPES):
        raise ValueError("unexpected tensor inventory")
    weights = {}
    for name, shape in SHAPES.items():
        t = np.asarray(table[name], dtype=np.float64)
        if t.shape != shape or not np.isfinite(t).all() or not np.array_equal(t, t.astype("<f4")):
            raise ValueError("invalid controller tensor " + name)
        t.flags.writeable = False
        weights[name] = t
    return weights


def causal_target(templates, seen):
    """Equal prior over consistent schedules. Amplitude has symmetric prior."""
    n = len(seen)
    guesses = []
    for row in templates:
        k = int(np.argmax(np.abs(row[:n])))
        amp = seen[k] / row[k] if row[k] else 0.
        if np.max(np.abs(row[:n] * amp - seen)) <= 1e-6:
            guesses.append(row[n-1:] * amp)
    # A new pattern invalidates the template model. Fall back to holding now.
    if not guesses:
        return np.full(HORIZON + 1 - n, seen[-1])
    return np.mean(guesses, axis=0)


def proximal(command, penalty, radius):
    """Soft threshold with box and remaining l1 budget, using sorted knots."""
    magnitude = np.abs(command) - penalty
    active = np.clip(magnitude, 0, 1)
    if active.sum() > radius:
        # As the threshold decreases from the largest knot, the sum grows
        # linearly. An item enters at magnitude and saturates one unit below.
        knots = np.r_[magnitude, magnitude - 1.]
        order = np.argsort(-knots)
        knots = knots[order]
        slopes = np.cumsum(np.where(order < len(command), 1, -1))
        values = np.r_[0., np.cumsum(-np.diff(knots) * slopes[:-1])]
        k = int(np.searchsorted(values, radius, side="right") - 1)
        threshold = knots[k] - (radius - values[k]) / slopes[k]
        active = np.clip(magnitude - threshold, 0, 1)
    return np.sign(command) * active


class Controller:
    """Use the compact CTRL innovation, forecast setpoints and plan causally."""

    def __init__(self, base, weights, mode="causal"):
        if base.model_digest != PARENT or mode not in ("causal", "persistence", "raw"):
            raise ValueError("unexpected compact parent or controller mode")
        self.base, self.w, self.mode = base, weights, mode
        self.belief, self.cov = np.zeros(6), weights["initial_cov"].copy()
        self.targets = []
        self.sigma = None
        idx = np.arange(HORIZON)
        self.g = np.tril(weights["response"][idx[:, None] - idx[None, :]])

    def __call__(self, public):
        tick = len(self.targets)
        if tick >= HORIZON or self.base.model_digest != PARENT:
            raise ValueError("expired episode or changed parent")
        x, target, u, budget = map(float, public)
        dt, initial, penalty, scale, delay = self.w["profile"]
        if self.mode != "raw":
            features = self.base.field("CTRL", public).copy()
            target, u = x + features[3], features[6]
        # Uncertainty discloses sigma at t=0, then the age of the measurement.
        if tick == 0:
            self.sigma = u * scale
        age = int(round((u - self.sigma / scale) / delay))
        if not 0 <= age <= min(3, tick) or self.sigma <= 0:
            raise ValueError("incompatible sensor profile")
        column = (0, 3, 4, 5)[age]
        gain = self.cov[:, column] / (self.cov[column, column] + self.sigma**2)
        state = self.belief + gain * (x - self.belief[column])
        post = self.cov - np.outer(gain, self.cov[column])
        self.targets.append(target)
        n = HORIZON - tick
        forecast = (np.full(n, target) if self.mode == "persistence" else
                    causal_target(self.w["templates"], np.asarray(self.targets)))
        residual = forecast - self.w["observation"][:n] @ state[:3]
        g, rate = self.g[:n, :n], self.w["rate"][n-1]
        radius = initial * budget / dt
        # Twenty fixed acceleration layers, no label access, no weight updates.
        previous = z = np.zeros(n)
        for k in range(DEPTH):
            step = z + rate * (g.T @ (residual - g @ z))
            candidate = proximal(step, rate * penalty, radius)
            z = candidate + k / (k + 3) * (candidate - previous)
            previous = candidate
        command = float(np.clip(previous[0], -min(1., radius), min(1., radius)))
        a = self.w["transition"]
        self.belief = a @ state + self.w["control"] * command
        self.cov = a @ post @ a.T + self.w["noise"]
        if self.mode == "raw":
            return command, {}
        features[0] = command
        return command, dict(features=features)
