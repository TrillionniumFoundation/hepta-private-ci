"""Fresh seeds: shrink targeted sampling and price uncertainty beyond a local slope."""

import json
from pathlib import Path

import numpy as np
from confidence import Controller
from sampling import DENOM, PILOT, SCALE, assignments, fit, sensitivities, simulate

SEEDS = range(42101, 42133)
GRID = (8192, 12288, 16384, 24576)
ARMS = ("uniform", "variance", "targeted", "half_uniform", "finite_menu")


def distribute(weight, total):
    quota = weight / weight.sum() * total
    base = quota.astype(np.int64)
    order = np.argsort(base - quota, kind="stable")
    base[order[: total - int(base.sum())]] += 1
    if sum(base) != total:
        raise ValueError("rounding error")
    return base


def choose(world, b, mu, std, impact):
    # Each non-uniform candidate has the same pilot deduction.
    sizes = {a: assignments(a, b, std, impact) for a in ARMS[:3]}
    total = b - 8 * PILOT
    reference = np.ones(8) / 8
    target = sizes["targeted"] / total
    variance = sizes["variance"] / total
    sizes["half_uniform"] = distribute(0.5 * reference + 0.5 * target, total)
    proposals = []
    for mixture in (0, 0.25, 0.5, 0.75, 1.0):
        blended = (1 - mixture) * target + mixture * variance
        for floor in (0.25, 0.5, 0.75):
            n = distribute(floor * reference + (1 - floor) * blended, total)
            proposals.append(n)
    proposals.append(distribute(reference, total))
    # The score uses only the pilot and pseudo-counts at candidate sample sizes.
    # Final independent calibration outcomes cannot affect design choice.
    estimates = []
    for n in proposals:
        pseudo = np.rint(n * mu).astype(np.int64)
        value, *_ = fit(world, n, pseudo)
        estimates.append(value)
    sizes["finite_menu"] = proposals[int(np.argmax(estimates))]
    if (
        sizes["finite_menu"].min() < total // 32
        or sizes["half_uniform"].min() < total // 16
    ):
        raise ValueError("trial sacrifice")
    return sizes


def run():
    world = Controller()
    data = {(b, name): [] for b in GRID for name in ARMS}
    witness = []
    for seed in SEEDS:
        pilot, stream, truth = simulate(seed)
        mu = (pilot + 0.5) / (PILOT + 1)
        std = np.sqrt(mu * (1 - mu))
        impact = sensitivities(world, mu)
        for b in GRID:
            sizes = choose(world, b, mu, std, impact)
            for name in ARMS:
                n = sizes[name]
                x = stream[np.arange(8), n - 1]
                value, policy, lo, hi = fit(world, n, x)
                realized = float(world.evaluate(policy, truth).mean())
                inside = bool(((lo <= truth) & (truth <= hi)).all())
                data[b, name].append((value, realized, inside))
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
        if (seed - SEEDS.start + 1) % 8 == 0:
            print("through", seed, flush=True)
    rows = []
    for (b, name), observed in data.items():
        gaps, actual, inside = np.asarray(observed).T
        paired = {}
        for ref in ("uniform", "variance", "targeted", "half_uniform"):
            diff = gaps - np.asarray(data[b, ref])[:, 0]
            paired[ref] = {
                "mean": float(diff.mean()),
                "wins": int((diff > 0).sum()),
                "ties": int((diff == 0).sum()),
            }
        rows.append(
            {
                "budget": b,
                "design": name,
                "mean_bound": float(gaps.mean()),
                "positive": int((gaps > 0).sum()),
                "smallest": float(gaps.min()),
                "mean_actual": float(actual.mean()),
                "coverage": int(inside.sum()),
                "paired": paired,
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
    with Path("guarded_v2.json").open("x") as file:
        print(json.dumps(result, indent=2, allow_nan=False), file=file)
    for row in result["results"]:
        if row["budget"] == 16384:
            print(row["design"], row["mean_bound"], row["positive"], row["smallest"])
