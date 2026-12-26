"""Account for pilot trials and compare four transition-sampling designs."""

import json
from pathlib import Path

import numpy as np
from confidence import Controller
from scipy.special import betaincinv

SCALE = 1 << 18
DENOM = 1 << 18
SEEDS = range(41001, 41033)
BUDGET = (4096, 8192, 12288, 16384, 24576, 32768)
PILOT = 64
FLOOR = 32
DESIGNS = ("uniform", "pilot_uniform", "variance", "targeted")


def simulate(seed):
    a, b = np.random.SeedSequence(seed).spawn(2)
    # Only this simulator and the independent evaluation know the true law.
    numerators = np.array(
        [6 + 3 * (j >> 2) + 2 * ((j >> 1) & 1) + 5 * (j & 1) for j in range(8)]
    )
    pilot = (
        np.random.default_rng(a).integers(0, 16, (8, PILOT), dtype=np.uint8)
        < numerators[:, None]
    ).sum(1)
    stream = np.random.default_rng(b).integers(0, 16, (8, max(BUDGET)), dtype=np.uint8)
    counts = np.cumsum(stream < numerators[:, None], axis=1)
    return pilot, counts, numerators / 16


def binomial_band(counts, trials):
    if (
        counts.shape != (8,)
        or trials.shape != (8,)
        or np.any(counts < 0)
        or np.any(counts > trials)
        or np.any(trials <= 0)
    ):
        raise ValueError("counts")
    alpha = 1 / DENOM
    lower = np.zeros(8)
    upper = np.ones(8)
    x = counts.astype(np.int64)
    mask = x > 0
    lower[mask] = betaincinv(x[mask], trials[mask] - x[mask] + 1, alpha)
    mask = x < trials
    upper[mask] = betaincinv(x[mask] + 1, trials[mask] - x[mask], 1 - alpha)
    lo = np.floor(lower * SCALE) / SCALE
    hi = np.ceil(upper * SCALE) / SCALE
    if not np.all(
        (lo >= 0) & (lo <= counts / trials) & (hi >= counts / trials) & (hi <= 1)
    ):
        raise ArithmeticError("interval")
    return lo, hi


def evaluate(control, lo, hi, nominal):
    adaptive, policy = control.feedback(lo, hi)
    bound = control.blind_upper(lo, hi, nominal)
    return float((adaptive[-1][:, 0] - bound).mean()), policy


def sensitivities(control, mean):
    reference, _ = control.feedback(mean, mean)
    center, _ = evaluate(control, mean, mean, reference)
    weight = []
    for j in range(8):
        shift = np.eye(8)[j] / 64
        lo = np.maximum(mean - shift, 0)
        hi = np.minimum(mean + shift, 1)
        value, _ = evaluate(control, lo, hi, reference)
        weight.append(max(0, (center - value) * 64))
    return np.array(weight)


def assignments(name, budget, scale, sensitivity):
    if name not in DESIGNS or budget not in BUDGET:
        raise ValueError("unregistered design")
    if name == "uniform":
        return np.full(8, budget // 8, dtype=np.int64)
    if name == "variance":
        raw = scale
    elif name == "targeted":
        raw = scale * sensitivity
    else:
        raw = np.ones(8)
    w = np.maximum(raw, 1e-12) ** (2 / 3)
    remaining = budget - 8 * (PILOT + FLOOR)
    fractional = remaining * w / w.sum()
    integer = fractional.astype(np.int64)
    priority = np.argsort(integer - fractional, kind="stable")
    integer[priority[: remaining - integer.sum()]] += 1
    counts = integer + FLOOR
    if counts.sum() + 8 * PILOT != budget:
        raise AssertionError("unaccounted pilot")
    return counts


def fit(control, n, counts):
    lo, hi = binomial_band(counts, n)
    nominal, _ = control.feedback(counts / n, counts / n)
    value, policy = evaluate(control, lo, hi, nominal)
    return value, policy, lo, hi


def run():
    control = Controller()
    data = {(b, a): [] for b in BUDGET for a in DESIGNS}
    witness = []
    for seed in SEEDS:
        pilot, stream, truth = simulate(seed)
        mean = (pilot + 0.5) / (PILOT + 1)
        stdev = np.sqrt(mean * (1 - mean))
        change = sensitivities(control, mean)
        for b in BUDGET:
            for name in DESIGNS:
                n = assignments(name, b, stdev, change)
                x = stream[np.arange(8), n - 1]
                value, policy, lo, hi = fit(control, n, x)
                realized = float(control.evaluate(policy, truth).mean())
                contained = bool(np.all((lo <= truth) & (truth <= hi)))
                data[b, name].append((value, realized, contained))
                if seed == SEEDS.start and b == 16384:
                    witness.append(
                        {
                            "design": name,
                            "pilot_counts": pilot.tolist()
                            if name != "uniform"
                            else None,
                            "n": n.tolist(),
                            "x": x.tolist(),
                            "lo_int": (lo * SCALE).astype(int).tolist(),
                            "hi_int": (hi * SCALE).astype(int).tolist(),
                            "gap": value,
                            "realized": realized,
                        }
                    )
        if seed % 8 == 0:
            print("completed through seed", seed, flush=True)
    rows = []
    for key, measure in data.items():
        budget, name = key
        gaps, actual, inside = np.asarray(measure).T
        delta = gaps - np.asarray(data[budget, "uniform"])[:, 0]
        rows.append(
            {
                "budget": budget,
                "design": name,
                "mean_bound": float(gaps.mean()),
                "positive": int((gaps > 0).sum()),
                "smallest": float(gaps.min()),
                "mean_actual": float(actual.mean()),
                "coverage": int(inside.sum()),
                "mean_difference_to_uniform": float(delta.mean()),
                "higher_lower_bound_than_uniform": int((delta > 0).sum()),
            }
        )
    return {
        "synthetic": True,
        "seeds": [SEEDS.start, SEEDS.stop - 1],
        "primary": 16384,
        "pilot_per_bin": PILOT,
        "max_joint_failure": 2 * 8 * len(data) * len(SEEDS) / DENOM,
        "outward_scale": SCALE,
        "alpha_one_sided": 1 / DENOM,
        "results": rows,
        "witness": witness,
    }


if __name__ == "__main__":
    result = run()
    with Path("sampling_v1.json").open("x") as file:
        print(json.dumps(result, indent=2, allow_nan=False), file=file)
    for row in result["results"]:
        if row["budget"] == 16384:
            print(row)
