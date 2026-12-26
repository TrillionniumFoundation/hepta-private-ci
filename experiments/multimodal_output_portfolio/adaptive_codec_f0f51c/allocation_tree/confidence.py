"""Observation-only calibration and a bound for all outcome-blind policies.

Generate Bernoulli trials once per structural bin. A known G, costs and
response features are part of the experiment. The estimator receives counts,
not true probabilities. The true law is used only in the final checks.
"""

import json
import math
from pathlib import Path

import numpy as np
from exact import stop

NS = (128, 512, 2048, 8192, 32768)
SEEDS = tuple(range(71, 103))
ONES = 1 << 24


def generate(seed):
    # Key j = 4*input + 2*partner_success + rule.
    probability = np.array(
        [6 + 3 * (j >> 2) + 2 * ((j >> 1) & 1) + 5 * (j & 1) for j in range(8)]
    )
    rng = np.random.default_rng(seed)
    bernoulli = rng.integers(0, 16, (8, NS[-1]), dtype=np.uint8) < probability[:, None]
    return np.stack(
        [bernoulli[:, :n].sum(1, dtype=np.int64) for n in NS]
    ), probability / 16


def radii(n):
    # Round upward to a dyadic number. n is a power of two here.
    target = 6 * ONES**2
    k = math.isqrt((target - 1) // n) + 1
    if n * k * k < target or n * (k - 1) ** 2 >= target:
        raise ValueError("invalid outward rounding")
    return k / ONES


def estimate(counts, n):
    if (
        counts.shape != (8,)
        or not np.issubdtype(counts.dtype, np.integer)
        or counts.min() < 0
        or counts.max() > n
        or n not in NS
    ):
        raise ValueError("illegal observation table")
    mean = counts / n
    width = radii(n)
    return mean, np.maximum(0, mean - width), np.minimum(1, mean + width)


class Controller:
    def __init__(self):
        self.g = np.array([[float(stop(z, s)) for s in range(16)] for z in range(16)])
        z = np.arange(16)[:, None, None]
        state = np.arange(16)[None, :, None]
        m = np.arange(8) // 2
        r = np.arange(8) % 2
        self.ix = 4 * ((z >> m) & 1) + 2 * ((state >> (m ^ 1)) & 1) + r
        self.succ = state[0] | (1 << m)
        self.cost = (2 + m + 3 * r) / 128
        self.chi = (1 + r) / 32

    def feedback(self, lo, hi):
        """Return a robust adaptive lower value and the actions attaining it."""
        lower = lo[self.ix]
        upper = hi[self.ix]
        value = [self.g]
        policy = []
        for _ in range(3):
            same = value[-1][:, :, None]
            win = value[-1][:, self.succ]
            fail = same - self.chi * same**2 - self.cost
            ok = win - self.chi * win**2 - self.cost
            p = np.where(ok >= fail, lower, upper)
            bids = np.concatenate([self.g[:, :, None], fail + p * (ok - fail)], axis=2)
            value.append(bids.max(2))
            policy.append(bids.argmax(2))
        return value, policy

    def evaluate(self, policy, prob):
        pi = prob[self.ix]
        tail = self.g
        for action in policy:
            same = tail[:, :, None]
            win = tail[:, self.succ]
            bids = np.concatenate(
                [
                    self.g[:, :, None],
                    (1 - pi) * (same - self.chi * same**2)
                    + pi * (win - self.chi * win**2)
                    - self.cost,
                ],
                axis=2,
            )
            tail = np.take_along_axis(bids, action[:, :, None], axis=2)[:, :, 0]
        return tail[:, 0]

    def blind_upper(self, lo, hi, anchor):
        """Concave tangents turn hidden-outcome randomization into a path mixture."""
        lower = lo[self.ix]
        upper = hi[self.ix]
        values = self.g[None]
        for remaining in range(1, 4):
            z = anchor[remaining - 1]
            options = [self.g[None]]
            for j in range(8):
                # g(y) <= (1-2 chi z)y + chi z^2 - cost, slope >= 0.
                envelope = (
                    (1 - 2 * self.chi[j] * z) * values
                    + self.chi[j] * z * z
                    - self.cost[j]
                )
                delta = envelope[:, :, self.succ[:, j]] - envelope
                p = np.where(delta >= 0, upper[:, :, j], lower[:, :, j])
                options.append(envelope + p * delta)
            values = np.concatenate(options)
        if values.shape != (585, 16, 16):
            raise AssertionError("uncovered sequences")
        return values[:, :, 0].max(0)


def single(controller, counts, n, truth):
    mu, lo, hi = estimate(counts, n)
    nominal, plug_policy = controller.feedback(mu, mu)
    robust, pol = controller.feedback(lo, hi)
    lower = robust[-1][:, 0]
    blind = controller.blind_upper(lo, hi, nominal)
    realized = controller.evaluate(pol, truth)
    plug = controller.evaluate(plug_policy, truth)
    contained = bool(((lo <= truth) & (hi >= truth)).all())
    if contained and (realized < lower - 1e-12).any():
        raise AssertionError("lower bound failure")
    return {
        "observations": 8 * n,
        "included": contained,
        "lower": float(lower.mean()),
        "blind_upper": float(blind.mean()),
        "certificate": float((lower - blind).mean()),
        "realized_robust": float(realized.mean()),
        "realized_plugin": float(plug.mean()),
    }


def run():
    controller = Controller()
    results = {n: [] for n in NS}
    representative = []
    for seed in SEEDS:
        counts, truth = generate(seed)
        for n, successes in zip(NS, counts, strict=True):
            row = single(controller, successes, n, truth)
            results[n].append(row)
            if seed == 71:
                representative.append({**row, "successes": successes.tolist()})
    report = []
    for n, values in results.items():
        summary = {
            "n_per_bin": n,
            "observations": 8 * n,
            "width": radii(n),
            "enclosures": sum(v["included"] for v in values),
            "positive": sum(v["certificate"] > 0 for v in values),
            "min_certificate": min(v["certificate"] for v in values),
        }
        for key in (
            "lower",
            "blind_upper",
            "certificate",
            "realized_robust",
            "realized_plugin",
        ):
            summary["mean_" + key] = float(np.mean([v[key] for v in values]))
        report.append(summary)
        print(summary, flush=True)
    ref, _ = controller.feedback(truth, truth)
    upper = controller.blind_upper(truth, truth, ref)
    return {
        "synthetic": True,
        "seeds": [SEEDS[0], SEEDS[-1]],
        "budgets": report,
        "uniform_failure_bound": 2 * 8 * len(NS) * len(SEEDS) * math.exp(-12),
        "truth_reference": {
            "adaptive": float(ref[-1][:, 0].mean()),
            "blind_upper": float(upper.mean()),
        },
        "seed71": representative,
    }


if __name__ == "__main__":
    result = run()
    with Path("confidence_v1.json").open("x") as stream:
        print(json.dumps(result, indent=2, allow_nan=False), file=stream)
