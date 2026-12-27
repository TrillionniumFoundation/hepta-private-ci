"""Independent exact first-hit reproduction and frozen-head feasibility cases.

The first-hit fixture matches the declared two-state law in main 07c9e395.
It is a mechanism experiment, not a HeptaTrader checkpoint evaluation.
"""

from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

import numpy as np
from frozen_head_diagnostics import diagnose


def first_hit():
    p = [[F(5, 8), F(3, 8)], [F(3, 8), F(5, 8)]]
    atoms = []
    for xs, xt in product(range(2), repeat=2):
        total = p[0][xs] * p[xs][xt]
        no_hit = F(1, 4) if (xs, xt) == (0, 0) else F(0)
        atoms.append((no_hit, total - no_hit))
    assert sum(sum(row) for row in atoms) == 1
    def value(mapping, read, cost=F(0)):
        return sum(mapping[i if read else i % 2] * (hit - unhit)
                   for i, (unhit, hit) in enumerate(atoms)) - (cost if read else 0)
    endpoint = value([-1, 1], False)
    collapsed = max(value(m, False) for m in product([-1, 1], repeat=2))
    joint = max(value(m, True) for m in product([-1, 1], repeat=4))
    assert (endpoint, collapsed, joint) == (F(7, 16), F(1, 2), F(23, 32))
    costs = []
    for cost in [F(1, 8), F(1, 4)]:
        policies = [(value(m, read, cost), read, list(m)) for read in [False, True]
                    for m in product([-1, 1], repeat=(4 if read else 2))]
        best = max(policies, key=lambda item: item[0])
        costs.append({"read_cost": str(cost), "policies_evaluated": len(policies),
                      "optimal_value": str(best[0]), "optimal_action": "READ" if best[1] else "SKIP",
                      "optimal_terminal_mapping": best[2]})
    assert costs[0]["optimal_value"] == "19/32" and costs[0]["optimal_action"] == "READ"
    assert costs[1]["optimal_value"] == "1/2" and costs[1]["optimal_action"] == "SKIP"
    h00 = atoms[0][1] / sum(atoms[0])
    h10 = atoms[2][1] / sum(atoms[2])
    assert (h00, h10) == (F(9, 25), F(1))
    return {"source_profile": "two-state symmetric CTMC, s=ln(2), t=2ln(2), event=ever hit 1",
            "checkpoint_evaluation": False, "arithmetic": "exact rational",
            "atoms": [[str(x) for x in row] for row in atoms],
            "endpoint_signed_reward": str(endpoint), "optimal_collapsed_signed_reward": str(collapsed),
            "joint_event_memory_signed_reward": str(joint), "information_value_before_read_cost": str(joint-collapsed),
            "same_endpoint_0_event_posteriors": [str(h00), str(h10)], "cost_ablations": costs}


def head_cases():
    unconstrained = diagnose([[2., 1.]], [[3.]], np.zeros((0, 2)))
    np.testing.assert_allclose(unconstrained["candidate_delta_output_major"], [[1.2, .6]], atol=1e-14)
    assert unconstrained["numerically_feasible"]
    retained = diagnose([[1., 1.]], [[2.]], [[0., 1.]])
    np.testing.assert_allclose(retained["candidate_delta_output_major"], [[2., 0.]], atol=1e-14)
    assert retained["numerically_feasible"]
    full_rank = diagnose([[1., 1.]], [[2.]], [[1., 0.], [0., 1.]])
    assert not full_rank["numerically_feasible"] and full_rank["retention_nullity"] == 0
    alias = diagnose([[1., 1.], [1., 1.]], [[1.], [-1.]], np.zeros((0, 2)))
    assert not alias["numerically_feasible"]
    assert abs(alias["maximum_edit_residual"] - 1.) < 1e-14
    return {"unconstrained_minimum_norm": unconstrained,
            "retention_nullspace_edit": retained,
            "full_rank_retention_obstruction": full_rank,
            "conflicting_identical_features": alias}


if __name__ == "__main__":
    result = {"schema": "hepta.neuron.audit-mechanism-reproduction.v1",
              "actual_checkpoint_used": False, "original_source_pin": "07c9e395975298ac25d63885cd376c6a5548d489",
              "first_hit": first_hit(), "head_feasibility": head_cases()}
    path = Path(__file__).with_name("mechanism_results.json")
    with path.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"status": "PASS", "first_hit_policy_evaluations": 40,
                      "affine_feasibility_cases": 4, "actual_checkpoint_used": False,
                      "output": str(path)}))
