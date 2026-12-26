"""Actor-paired evaluation on the complete stored mixtures, with post-payment interruption."""

import argparse
import json
from pathlib import Path

import assessment as ae
import compare_memory as common
import empirical as emp
import numpy as np
import optimum as op
import reservation as pr
import scoring
from train_coverage import frozen_context

import freeze

HERE = Path(__file__).resolve().parent
ARMS = ("joint", "naive")
TESTS = {"purchases": ("joint", "early"), "interruption": ("joint", "naive")}


def flows(law, bank, seed, arm, denom, policy, c):
    weight = np.zeros(len(law.b))
    values = np.zeros((len(law.b), len(scoring.FIELDS)))
    for b in range(4):
        item = policy[f"{seed}-{denom}-{b}-{arm}"]["deployed"][str(c)]
        entries = [(pr.parse(p), n) for p, n in item["policy"]]
        if (
            sum(n for _, n in entries) != op.TICK
            or sum(n * pr.valid(arm, p) for p, n in entries) > c * op.TICK
        ):
            raise ArithmeticError("invalid deployed plan")
        for z in pr.STATES:
            rows = np.flatnonzero((law.b == b) & (law.z == z))
            if not len(rows):
                continue
            for plan, n in entries:
                q = bank[str(seed) + plan[0] + "HE"][rows]
                for event in pr.trace(plan, z, 1):
                    freq = event.prob * n / (pr.DEN * op.TICK)
                    values[rows] += freq * scoring.outcome(q, plan, event, denom)
                    weight[rows] += freq
    if not np.all(weight == 1.0) or not np.isfinite(values).all():
        raise ValueError("path measure")
    if not (
        np.all(values[:, 4] <= c)
        and np.all(values[:, 3] <= values[:, 4])
        and np.all(values[:, 5] <= 8)
    ):
        raise ArithmeticError("capacity")
    np.testing.assert_allclose(values[:, 6] / 8, values[:, 8], atol=1e-14, rtol=0)
    return values


def panel(law, bank, policy, denom, draw):
    individual = {}
    samples = {}
    for seed in emp.SEEDS:
        for c in freeze.SAMPLES:
            for arm in ARMS:
                tag = str(seed) + arm + str(c)
                row = flows(law, bank, seed, arm, denom, policy, c)
                x, v = scoring.summary(law, row, draw)
                if c == 65:
                    if v["attempts"] != 0 or abs(v["early"] - 1) > 1e-13:
                        raise ArithmeticError("65 bytes should send early")
                    samples[str(seed) + "early"] = x
                if c == 99:
                    samples[str(seed) + arm] = x
                individual[tag] = v
    average = common.mean(
        individual, [a + str(c) for a in ARMS for c in freeze.SAMPLES]
    )
    comparisons = common.compare(samples, len(np.unique(law.actor)), TESTS, 12)
    return {"individual": individual, "average": average, "comparisons": comparisons}


def run(repo, root, rav, folder):
    policies = freeze.verified()["records"]
    index, parent, *_ = frozen_context(repo, root)
    records = {}
    for stage in ("ieo", "rav"):
        law, bank, stamp = scoring.inputs(
            index, root, rav, stage, folder, parent["cut"]
        )
        n = len(np.unique(law.actor))
        draw = ae.draws(n)
        panels = {}
        for rate in pr.PRICES:
            d = panel(law, bank, policies, rate, draw)
            panels[str(rate)] = d
            print(
                stage,
                rate,
                d["average"]["joint99"]["J"],
                d["average"]["naive99"]["J"],
                flush=True,
            )
        records[stage] = {
            "materials": stamp,
            "actors": n,
            "requests": len(law.b),
            "panels": panels,
        }
    return {
        "policy": emp.digest(freeze.LOCK),
        "program": emp.digest(Path(__file__)),
        "ledger": emp.digest(Path(scoring.__file__)),
        "results": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root", "rav", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = run(args.repo, args.root, args.rav, args.folder)
    with (HERE / "live_value_v1.json").open("x") as f:
        print(
            json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False),
            file=f,
        )
