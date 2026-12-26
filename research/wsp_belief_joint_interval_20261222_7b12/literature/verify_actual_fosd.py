"""Independent exact-CDF review of saved Hepta payoff distributions.

No model forward, training, sampling, candidate selection or parameter write.
This verifies finite archived outcomes and explicit conditional premises.
"""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np


ARMS = ("joint", "joint_gradient", "analytic_joint", "unknown_joint", "joint_no_sign")
CERTIFIED_ARMS = frozenset(("joint", "joint_gradient", "analytic_joint", "unknown_joint"))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def load(path, provenance):
    raw = path.read_bytes()
    provenance[str(path)] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def probability(value):
    value = float(value)
    need(math.isfinite(value) and 0 <= value <= 1, "finite probability")
    return F(value)


def pmf(atoms):
    result = {}
    for atom in atoms:
        reward, mass = F(atom["payoff"]), F(atom["mass"])
        need(reward not in result and mass > 0, "unique atoms with positive mass")
        result[reward] = mass
    need(result and sum(result.values(), F(0)) == 1, "complete unit payoff distribution")
    return result


def exact_metrics(distribution):
    mean = sum((r * p for r, p in distribution.items()), F(0))
    remaining, tail = F(1, 20), F(0)
    for reward in sorted(distribution):
        used = min(remaining, distribution[reward])
        tail -= used * reward
        remaining -= used
        if remaining == 0:
            break
    need(remaining == 0, "complete partial-atom CVaR tail")
    return mean, 20 * tail


def compare_cdf(candidate, parent):
    ccdf = pcdf = F(0)
    strict, violation, witness = False, F(0), None
    support = sorted(set(candidate) | set(parent))
    for point in support:
        ccdf += candidate.get(point, F(0))
        pcdf += parent.get(point, F(0))
        difference = ccdf - pcdf
        strict |= difference < 0
        if difference > violation:
            violation, witness = difference, point
    need(ccdf == pcdf == 1, "CDF terminal mass")
    return {"fosd": violation == 0, "strict_somewhere": strict and violation == 0,
            "maximum_cdf_violation": str(violation),
            "violation_payoff": str(witness) if witness is not None else None,
            "union_breakpoints": len(support)}


def review(root):
    cpu, wall = time.process_time(), time.perf_counter()
    provenance = {}
    status = load(root / "summary.json", provenance)
    need(status["status"] == "completed", "complete experiment required")
    worlds = load(root / "confirmation/worlds.json", provenance)
    need(len(worlds) == 128, "all 128 confirmation worlds required")
    sealed = load(root / "ALL_ACTIONS_SEALED_BEFORE_EVALUATION.json", provenance)
    sealed_map = {r["world_id"]: r for r in sealed["worlds"]}
    rows, summary = [], defaultdict(lambda: {"worlds": 0, "fosd": 0,
        "strict_fosd": 0, "covered_reachable": 0, "covered_nonfosd": 0,
        "stopping_paths_preserved": 0, "pointwise_brier_nonregression": 0})
    for world in worlds:
        folder = root / "confirmation" / str(world["world_index"])
        physical = load(folder / "physical.json.gz", provenance)
        expected = sealed_map[world["world_id"]]
        need(provenance[str(folder / "physical.json.gz")] == expected["physical_states"], "physical seal identity")
        raw = (folder / "full_forwards.npz").read_bytes()
        actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        need(actual == expected["forward_payload"], "forward seal identity")
        provenance[str(folder / "full_forwards.npz")] = actual
        with np.load(folder / "full_forwards.npz", allow_pickle=False) as payload:
            forward = {k: payload[k].copy() for k in payload.files}
        parent_actions = forward["parent_actions"]
        for law in ("learned", "independent"):
            law_graph = load(folder / law / "law_graph.json.gz", provenance)
            parent = load(folder / law / "parent.json.gz", provenance)
            parent_pmf = pmf(parent["payoff"])
            parent_mean, parent_cvar = exact_metrics(parent_pmf)
            need((parent_mean, parent_cvar) == (F(parent["mean"]), F(parent["cvar95"])), "parent independent metric replay")
            occupied = [(int(i), F(m)) for i, m in parent["occupancy"]]
            need(all(m > 0 for _, m in occupied), "positive occupied states")
            posteriors = list(map(probability, law_graph["posterior"]))
            bounds = [(probability(lo), probability(hi)) for lo, hi in forward["bounds"]]
            need(len(posteriors) == len(bounds) == len(physical["states"]), "complete posterior axis")
            covered = [lo <= q <= hi for q, (lo, hi) in zip(posteriors, bounds)]
            uncovered_visits = sum((m for i, m in occupied if not covered[i]), F(0))
            for arm in ARMS:
                candidate = load(folder / law / (arm + ".json.gz"), provenance)
                candidate_pmf = pmf(candidate["payoff"])
                mean, cvar = exact_metrics(candidate_pmf)
                need((mean, cvar) == (F(candidate["mean"]), F(candidate["cvar95"])), "candidate independent metric replay")
                actions = forward[arm + "_actions"]
                stable = (np.array_equal(actions[parent_actions < 4], parent_actions[parent_actions < 4])
                          and bool(np.all(actions[parent_actions >= 4] >= 4)))
                same_occupancy = candidate["occupancy"] == parent["occupancy"]
                same_costs = all(F(candidate[k]) == F(parent[k]) for k in ("calls", "fees", "completion", "continuation"))
                brier_increase = F(0)
                terminal_decrease = F(0)
                for i, _ in occupied:
                    p0 = probability(forward["parent_belief"][i])
                    p1 = probability(forward[arm + "_belief"][i])
                    q = posteriors[i]
                    brier_increase = max(brier_increase, (p1-p0)*(p1+p0-2*q))
                    old, new = int(parent_actions[i]), int(actions[i])
                    if old in (4, 5) and new in (4, 5):
                        reward = lambda a: 1-2*q if a == 4 else 2*q-1
                        terminal_decrease = max(terminal_decrease, reward(old)-reward(new))
                result = compare_cdf(candidate_pmf, parent_pmf)
                conditions = uncovered_visits == 0 and stable and same_occupancy and same_costs
                row = {"world_id": world["world_id"], "law": law, "split": world["split"], "arm": arm,
                    "candidate_mean_change": str(mean-parent_mean), "candidate_cvar_change": str(cvar-parent_cvar),
                    "parent_uncovered_expected_visits": str(uncovered_visits),
                    "stopping_paths_preserved": stable, "identical_occupancy": same_occupancy,
                    "identical_calls_fees_completion": same_costs,
                    "maximum_reachable_brier_increase": str(brier_increase),
                    "maximum_reachable_terminal_reward_decrease": str(terminal_decrease),
                    "posterior_and_stopping_premises_observed": conditions,
                    "conditional_theorem_premises_observed": conditions and terminal_decrease == 0, **result}
                rows.append(row)
                group = summary[law + "/" + arm]
                group["worlds"] += 1
                group["fosd"] += result["fosd"]
                group["strict_fosd"] += result["strict_somewhere"]
                group["covered_reachable"] += uncovered_visits == 0
                group["covered_nonfosd"] += conditions and not result["fosd"]
                group["stopping_paths_preserved"] += stable
                group["pointwise_brier_nonregression"] += brier_increase == 0
                if arm in CERTIFIED_ARMS and conditions:
                    need(result["fosd"] and mean >= parent_mean and cvar <= parent_cvar
                         and brier_increase == 0 and terminal_decrease == 0, "conditional guard theorem violated on archived evidence")
                if arm == "unknown_joint":
                    need(candidate_pmf == parent_pmf and brier_increase == 0, "unknown-law identity control")
    return {"schema": "hepta.wsp.independent_exact_fosd_review.v1",
        "scope": "finite saved confirmation PMFs; no guarantee for unknown future worlds or production NDU",
        "worlds": len(worlds), "comparisons": len(rows), "provenance": provenance,
        "summary": dict(summary), "rows": rows, "model_forwards": 0, "optimizer_steps": 0,
        "candidate_changes": 0, "cpu_seconds": time.process_time()-cpu,
        "wall_seconds": time.perf_counter()-wall}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = review(args.evidence_directory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"worlds": result["worlds"], "comparisons": result["comparisons"], "summary": result["summary"]}))


if __name__ == "__main__":
    main()
