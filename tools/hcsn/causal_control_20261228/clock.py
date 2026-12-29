"""Uncertain change point extension. It retains the frozen v1 implementation."""
import numpy as np

from .controller import Controller, DEPTH, HORIZON, PARENT, proximal

TIMES = np.arange(20, 45)


def assign_clock(steady=1.5, middle=.15):
    """Positive policy weights. steady tilts relative to the true equal prior."""
    spread = (1.-middle) / len(TIMES) + middle * (TIMES == 32)
    return np.outer(spread, [steady, 1., 1., 1.]).astype("<f4").tolist()


def build_bank(templates):
    bank = []
    for k in TIMES:
        grid = np.r_[np.linspace(0, 31, k), np.linspace(32, 63, HORIZON-k)]
        bank.extend(np.interp(grid, np.arange(HORIZON), row) for row in templates)
    return np.asarray(bank)


def predict(bank, priors, seen):
    """Infer amplitudes from the visible prefix and average consistent schedules."""
    n = len(seen)
    prefix = bank[:, :n]
    k = np.argmax(abs(prefix), axis=1)
    scale = prefix[np.arange(len(k)), k]
    divisor = np.where(scale == 0, 1., scale)
    amp = seen[k] / divisor
    matches = np.max(abs(prefix * amp[:, None] - seen), axis=1) < 1e-5
    active = matches & (((abs(amp) >= .35-1e-6) & (abs(amp) <= .55+1e-6)) | (scale == 0))
    if not active.any():
        return np.full(HORIZON + 1 - n, seen[-1])
    mass = np.where(active, priors / abs(divisor), 0.)
    return (mass * amp / mass.sum()) @ bank[:, n-1:]


class ClockController(Controller):
    """A new proposal using v1's weights, sensor and proximal map."""

    def __init__(self, base, weights, priors, mode="causal"):
        super().__init__(base, weights, mode)
        self.priors = np.asarray(priors, dtype=np.float64)
        if (self.priors.shape != (len(TIMES), 4) or not np.isfinite(self.priors).all()
                or np.any(self.priors <= 0) or mode == "persistence"):
            raise ValueError("invalid clock weights or mode")
        self.bank = build_bank(weights["templates"])

    def __call__(self, public):
        tick = len(self.targets)
        if tick >= HORIZON or self.base.model_digest != PARENT:
            raise ValueError("expired episode or changed parent")
        x, target, u, budget = map(float, public)
        dt, initial, penalty, scale, delay = self.w["profile"]
        if self.mode != "raw":
            features = self.base.field("CTRL", public).copy()
            target, u = x + features[3], features[6]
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
        forecast = predict(self.bank, self.priors.ravel(), np.asarray(self.targets))
        residual = forecast - self.w["observation"][:n] @ state[:3]
        g, rate = self.g[:n, :n], self.w["rate"][n-1]
        radius = initial * budget / dt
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
