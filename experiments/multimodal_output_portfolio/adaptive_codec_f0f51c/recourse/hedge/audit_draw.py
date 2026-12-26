"""Reconstruct every asset selection and interruption count from the original stream."""

import argparse
import json
from pathlib import Path

import numpy as np
from assessment import SEEDS
from recursive_value import history
from screen import groups, load
from select_rule import sha

import realize
import ticketing
from market_joint import ARMS, MENU, UNIT, route


def check(case, policy, law, seed):
    draw = np.random.Generator(np.random.PCG64(seed + realize.DRAW)).integers(
        0, UNIT, size=(len(law.actor), 2), dtype=np.uint32
    )
    arms, segments = ticketing.ranges(policy[0], policy[1])
    interruptions = draw[:, 1] < UNIT // 4
    tickets = draw[:, 0]
    indices = np.full(len(tickets), -1)
    for i, b, lo, hi in segments:
        hit = (law.b == b) & (tickets >= lo) & (tickets < hi)
        if np.any(indices[hit] >= 0):
            raise ArithmeticError("duplicate")
        indices[hit] = i
    if np.any(indices < 0):
        raise ArithmeticError("missing")
    steps = dict.fromkeys(ARMS, 0)
    for mode in ("ordinary", "stress"):
        counts = dict.fromkeys(ARMS, 0)
        cost = purchases = bits = 0
        for a, k, j in zip(indices, law.z, interruptions, strict=True):
            unit = arms[a]
            counts[unit.arm] += 1
            if mode == "stress" and j:
                steps[unit.arm] += 1
                continue
            ids, n = route(unit.tree)
            act = MENU[ids[k]]
            bits += int(n[k])
            cost += act.cost
            purchases += len(act.path)
            if mode == "ordinary":
                steps[unit.arm] += 1 + len(act.path)
        row = case[mode]
        if (
            row["draws"] != counts
            or row["cost"] != cost
            or row["purchases"] != purchases
            or row["bits"] != bits
        ):
            raise ValueError("incorrect ledger")
    if (
        case["steps"] != {k: v for k, v in steps.items() if k in case["steps"]}
        or sum(steps.values()) != sum(case["steps"].values())
        or case["offline"] != int(interruptions.sum())
        or case["rendered"] != len(tickets) + case["offline"]
        or case["files"] != 4 * case["rendered"]
        or case["max_err"] > 1e-14
    ):
        raise ValueError("coverage")


def run(repo, study):
    base = Path(__file__).resolve().parent
    deployed = json.loads((base / "lock_hedge_v1.json").read_bytes())
    primary = base / "../lock_v1.json"
    if sha(primary) != deployed["primary"]:
        raise ValueError("primary")
    main = json.loads(primary.read_bytes())
    raw, info = load(study, "final", groups(repo))
    if info["panel_sha256"] != main["integrity"]["final"]["panel_sha256"]:
        raise ValueError("test")
    law = history(raw, main["cut"])
    sizes = []
    for t in ("R", "N", "SN"):
        r = json.loads((base / f"rollout_{t}_v1.json").read_bytes())
        hashes = {
            "source": base / "realize.py",
            "original": base / "../final_v1.json",
            "receipt": base / "dispatch_v1.json",
            "experiments": base / "../reserve/score_guard_v1.json",
            "policies": base / "lock_hedge_v1.json",
            "protocol": base / "REALIZE_ZH.md",
        }
        if r["task"] != t or any(r[k] != sha(v) for k, v in hashes.items()):
            raise ValueError("binding")
        for seed in SEEDS:
            for kind in ("hepta", "direct"):
                name = f"{kind}-{seed}"
                a = r["cases"][name]
                check(
                    a, (deployed["models"][name]["plans"][t]["lottery"], t), law, seed
                )
                sizes.append(
                    [
                        a["rendered"],
                        a["files"],
                        sum(a["steps"].values()),
                        a["offline"],
                        a["ordinary"]["purchases"],
                    ]
                )
    print(len(sizes), np.sum(sizes, axis=0).tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("study", type=Path)
    run(**vars(parser.parse_args()))
