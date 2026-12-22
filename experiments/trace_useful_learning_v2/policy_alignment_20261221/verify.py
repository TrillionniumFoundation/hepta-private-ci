"""Exact finite-DAG counterexample and policy-improvement identity checks."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

WORLD = (
    {"left": (-F(1, 10), ((1, F(1)),)), "right": (F(0), ((2, F(1)),))},
    {"take": (F(1), ()), "zero": (F(0), ())},
    {"take": (F(1), ()), "tiny": (F(1, 100), ()), "zero": (F(0), ())},
)
BASE = ("left", "take", "zero")
BAD = ("right", "take", "tiny")
GOOD = ("right", "take", "take")


def need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def q_value(state: int, action: str, value: list[F]) -> F:
    reward, successors = WORLD[state][action]
    return reward + sum((p * value[j] for j, p in successors), F(0))


def values(policy: tuple[str, ...]) -> list[F]:
    need(len(policy) == len(WORLD), "policy axes")
    result = [F(0) for _ in WORLD]
    for i in reversed(range(len(WORLD))):
        need(policy[i] in WORLD[i], "illegal policy action")
        result[i] = q_value(i, policy[i], result)
    return result


def occupancy(policy: tuple[str, ...]) -> list[F]:
    result = [F(1)] + [F(0) for _ in WORLD[1:]]
    for i, action in enumerate(policy):
        for j, probability in WORLD[i][action][1]:
            result[j] += result[i] * probability
    return result


def scalar(value: F) -> dict[str, str | float]:
    return {"exact": str(value), "display": float(value)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(not args.output.exists(), "output directory already exists")
    for i, actions in enumerate(WORLD):
        for reward, successors in actions.values():
            need(isinstance(reward, F), "exact reward")
            need(all(j > i and p >= 0 for j, p in successors), "finite forward graph")
            need(not successors or sum((p for _, p in successors), F(0)) == 1, "row mass")
    optimal = [F(0) for _ in WORLD]
    for i in reversed(range(len(WORLD))):
        optimal[i] = max(q_value(i, a, optimal) for a in WORLD[i])
    need(optimal == [F(1), F(1), F(1)], "optimum mismatch")
    base = values(BASE)
    need(base == [F(9, 10), F(1), F(0)], "actual baseline")
    rows = []
    pointwise_safe = []
    for policy in itertools.product(*(tuple(actions) for actions in WORLD)):
        value = values(policy)
        flow = occupancy(policy)
        gaps = [optimal[i] - q_value(i, policy[i], optimal) for i in range(len(WORLD))]
        advantages = [q_value(i, policy[i], base) - base[i] for i in range(len(WORLD))]
        need(all(g >= 0 for g in gaps), "maximum-value gap")
        terminal_mass = sum((flow[i] for i, a in enumerate(policy) if not WORLD[i][a][1]), F(0))
        need(terminal_mass == 1, "unit terminal mass")
        regret = sum((d * g for d, g in zip(flow, gaps)), F(0))
        gain = sum((d * a for d, a in zip(flow, advantages)), F(0))
        need(regret == optimal[0] - value[0], "C-regret identity")
        need(gain == value[0] - base[0], "installed-parent improvement identity")
        local_safe = all(a >= 0 for a in advantages)
        if local_safe:
            need(value[0] >= base[0], "pointwise sufficient condition")
            pointwise_safe.append(policy)
        rows.append({
            "policy": list(policy), "root": scalar(value[0]),
            "occupancy": [str(d) for d in flow],
            "C_gaps": [str(g) for g in gaps], "A_parent": [str(a) for a in advantages],
            "regret": scalar(regret), "gain": scalar(gain), "pointwise_safe": local_safe,
        })
    need(len(rows) == 12 and len(pointwise_safe) == 3, "finite enumeration count")
    by_policy = {tuple(row["policy"]): row for row in rows}
    old_row, bad_row, good_row = (by_policy[p] for p in (BASE, BAD, GOOD))
    need(all(F(x) <= F(y) for x, y in zip(bad_row["C_gaps"], old_row["C_gaps"])), "local gaps improved")
    need(sum(F(x) < F(y) for x, y in zip(bad_row["C_gaps"], old_row["C_gaps"])) == 2, "strict local improvements")
    need(F(bad_row["gain"]["exact"]) == -F(89, 100), "global degradation counterexample")
    need(F(good_row["gain"]["exact"]) == F(1, 10) and not good_row["pointwise_safe"], "conservative-gate counterexample")
    result = {
        "schema": "hepta.finite-policy-alignment.v1", "completed": True,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "mathematical_examples": 1, "states": 3, "legal_deterministic_policies": len(rows),
        "exact_C_regret_identities": len(rows), "exact_parent_advantage_identities": len(rows),
        "pointwise_safe_policies": len(pointwise_safe),
        "new_model_calls": 0, "head196_worlds_recomputed": 0, "production_changes": False,
        "baseline": old_row, "local_gap_counterexample": bad_row,
        "coordinated_improvement": good_row, "all_policies": rows,
        "scope": "Exact mathematical finite-DAG example, independent of the exposed head196 data; no learned policy or risk guarantee.",
    }
    args.output.mkdir(parents=True)
    data = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    path = args.output / "RESULTS.json"
    with path.open("xb") as output:
        output.write(data)
    print(json.dumps({
        "completed": True, "output": str(path), "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "policies": len(rows),
        "local_gap_gain": bad_row["gain"]["exact"], "coordinated_gain": good_row["gain"]["exact"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
