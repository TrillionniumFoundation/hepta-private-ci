"""Full-history replay and a finite-state spectral tail for long boundary streams."""

import argparse
import json
import time

import numpy as np

from spectrum import Modes, WINDOW


class Flow:
    def __init__(self, profile, reduced, order=12):
        if profile not in ["nominal", "discount", "center"]:
            raise ValueError(profile)
        self.profile = profile
        self.reduced = reduced
        self.m = Modes(order)
        self.q = np.zeros(2)
        self.ages = np.zeros(1)
        self.weights = np.ones(1)
        self.starts = np.array([0.2])
        self.prev = np.ones(1)
        self.disc = 0.0 if profile == "nominal" else self.m.rate
        self.stock = np.zeros_like(self.m.k)
        self.marked = np.zeros_like(self.m.k)
        self.growing = 0.0
        self.b = 0.0
        self.summed = 0.0
        self.error = 0.0
        self.low = 0.0
        self.base = self.m.op.moments(0.0, 0.2)[1:]
        self.max_items = 0

    def size(self):
        return (
            4 * len(self.weights)
            + len(self.q)
            + 1
            + (2 * len(self.stock) + 1 if self.reduced else 0)
        )

    def step(self, d, center=None):
        m = self.m
        dt = 0.1 * (1 + 0.7 * np.tanh(d + 4 * self.b))
        self.ages += dt
        a, c, p = m.op.fields(self.ages, self.starts).T
        j = self.weights @ (self.prev - a)
        active = self.weights @ a
        call = (self.weights * np.exp(-self.disc * self.ages)) @ c
        put = self.weights @ p
        if self.reduced:
            factor = np.exp(-m.lam * dt)
            j += self.stock @ (1 - factor)
            self.stock *= factor
            self.marked *= factor * np.exp(-self.disc * dt)
            self.growing *= np.exp((m.growth - self.disc) * dt)
            active += self.stock.sum()
            call += self.marked @ m.call + self.growing
            put += self.stock @ m.put
        R = self.q.sum() + j
        self.error = max(self.error, abs(R + active - 1))
        self.low = min(self.low, j, active, R, call, put)
        self.summed += j
        put += R
        c0, p0 = self.base if center is None else center
        self.b = 0.35 * self.b + 0.65 * 0.135 * np.tanh(8 * (call - c0) + 6 * (put - p0))
        release = self.q[0]
        self.q[:] = [self.q[1], j]
        k = 0
        if self.reduced and len(a) == WINDOW:
            # Absorb the oldest surviving cohort after computing this frame's fields.
            age = self.ages[0]
            v, pole = m.start(age, self.starts[0])
            if v.min() < 0 or v.sum() <= 0:
                raise ArithmeticError("tail positivity")
            w = self.weights[0]
            v *= w * a[0] / v.sum()
            self.stock += v
            self.marked += np.exp(-self.disc * age) * v
            self.growing += w * np.exp(-self.disc * age) * pole
            k = 1
        self.weights = np.append(self.weights[k:], release)
        self.starts = np.append(self.starts[k:], 0.2 - self.b)
        self.ages = np.append(self.ages[k:], 0.0)
        self.prev = np.append(a[k:], 1.0)
        self.max_items = max(self.max_items, self.size())
        return [self.b, j, R, call, put, self.summed]


def trace(x, profile, reduced, order=12):
    import copy

    f = Flow(profile, reduced, order)
    anchor = Flow("discount", reduced, order) if profile == "center" else None
    pairs = {}
    obs = []
    start = time.process_time()
    for i, d in enumerate(x, 1):
        base = None
        if anchor:
            # Uncoupled rest trajectory at b=0. Keep reset distance fixed at 0.2.
            base = anchor.step(0.0)[3:5]
            anchor.b = 0.0
            anchor.starts[-1] = 0.2
        if i in (8, 128, 512, 1024, 2048, 4096):
            alt = [copy.deepcopy(f).step(e, base)[0] for e in (-0.5, 0.5)]
            pairs[i] = float(alt[-1] - alt[0])
        obs.append(f.step(d, base))
    cpu = time.process_time() - start
    obs = np.asarray(obs)
    if f.error > 1e-10 or f.low < -1e-10 or not np.isfinite(obs).all():
        raise ArithmeticError((f.error, f.low))
    return obs, dict(
        cpu=cpu,
        peak_state_scalars=f.max_items * (1 + int(anchor is not None)),
        mass_error=float(f.error),
        minimum=float(f.low),
        response=pairs,
        last_mean=float(obs[-512:, 0].mean()),
        last_sd=float(obs[-512:, 0].std()),
        last_saturated=float((abs(obs[-512:, 0]) > 0.1349).mean()),
        expected_count=float(obs[-1, -1]),
    )


def run(profile, n):
    rng = np.random.default_rng(37)
    i = np.arange(n)
    x = 0.5 * np.sin(0.07 * i) + 0.25 * np.cos(0.013 * i) + rng.normal(size=n) * 0.45
    x[20:100] = -100
    x[250:330] = 100
    expected, full = trace(x, profile, False)
    levels = []
    for order in (5, 8, 12):
        obs, info = trace(x, profile, True, order)
        err = np.max(abs(obs - expected), 0)
        scale = np.max(abs(obs - expected) / (1 + abs(expected)), 0)
        levels.append(dict(modes=order * 8, max_error=err.tolist(), scaled=scale.tolist(), **info))
    if max(levels[-1]["scaled"]) > 1e-5:
        raise ArithmeticError(levels[-1])
    return dict(profile=profile, length=n, window=WINDOW, full=full, compressed=levels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["nominal", "discount", "center"])
    parser.add_argument("--length", choices=[512, 1024, 2048, 4096], type=int, default=4096)
    a = parser.parse_args()
    print(json.dumps(run(a.profile, a.length), allow_nan=False))
