"""Independent mathematical oracle and frozen native validation workload.

The selector consumes externally estimated integer Q scores. It neither estimates
utility nor proves the quality of a generative model. STOP (-1) wins ties; then
the smallest refine index wins. A result -1 does not authorize emission when its
reserve is unavailable: the caller must enforce the delivery contract separately.
"""

import hashlib
import itertools
import json
from pathlib import Path
import random

U64_MAX = 2**64 - 1
I64_MIN = -(2**63)
I64_MAX = 2**63 - 1


def oracle(budget, reserved_emit, costs, qstop, scores):
    if len(costs) != 4 or len(scores) != 4:
        raise ValueError("exactly four refine actions are required")
    if any(type(x) is not int or not 0 <= x <= U64_MAX
           for x in [budget, reserved_emit, *costs]):
        raise ValueError("budget, reserve and costs must be u64 integers")
    if any(type(x) is not int or not I64_MIN <= x <= I64_MAX
           for x in [qstop, *scores]):
        raise ValueError("Q scores must be i64 integers")
    candidates = [(qstop, -1)] + [
        (q, i) for i, (cost, q) in enumerate(zip(costs, scores, strict=True))
        if cost + reserved_emit <= budget
    ]
    return min(candidates, key=lambda item: (-item[0], item[1]))[1]


def native_cases():
    cases = []
    for mask in range(1, 16):
        costs = [16 if mask & (1 << i) else 17 for i in range(4)]
        for values in itertools.product((-7, 11), repeat=5):
            cases.append([19, 3, *costs, *values])
    edges = [
        [0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1],
        [0, 1, 0, 0, 0, 0, I64_MIN, I64_MAX, 0, 0, 0],
        [1, 2, 0, 1, 2, 3, -9, 9, 8, 7, 6],
        [U64_MAX, U64_MAX, 1, 1, 1, 1, -1, 1, 2, 3, 4],
        [U64_MAX, U64_MAX, 0, 0, 0, 0, 0, 1, 2, 3, 4],
        [U64_MAX, 0, U64_MAX, U64_MAX, U64_MAX, U64_MAX,
         I64_MIN, I64_MAX, I64_MIN, 0, I64_MAX],
        [U64_MAX - 1, 1, U64_MAX, U64_MAX - 2, U64_MAX - 1, 0,
         I64_MIN, I64_MAX, -1, I64_MAX, -2],
        [2**63, 2**63 - 1, 1, 2, 0, U64_MAX,
         I64_MIN, I64_MIN + 1, I64_MAX, -1, I64_MAX],
    ]
    for qstop in (I64_MIN, -1, 0, I64_MAX):
        edges.append([7, 7, 1, 2, 3, 4, qstop, I64_MAX, 1, 1, 1])
        edges.append([8, 7, 1, 2, 3, 4, qstop, qstop, I64_MAX, 1, 1])
    rng = random.Random(20261213)
    while len(edges) < 32:
        budget, reserve = rng.randrange(10), rng.randrange(10)
        costs = [rng.randrange(10) for _ in range(4)]
        scores = [rng.choice([I64_MIN, -1, 0, 1, I64_MAX]) for _ in range(5)]
        edges.append([budget, reserve, *costs, *scores])
    cases.extend(edges)
    return [{"function": "select_action", "arguments": row,
             "expected": {"status": "returned", "values": [
                 oracle(row[0], row[1], row[2:6], row[6], row[7:])
             ]}} for row in cases]


def main():
    root = Path(__file__).resolve().parent
    cases = native_cases()
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    objective = {"schema": "hepta.hia.agent.objective.v1",
                 "metric": "artifact_bytes", "required_claims": ["core_admission", "encoding_check"],
                 "allow_unchanged": True, "min_improvement_ratio": 0.0}
    cost_policy = {"schema": "hepta.hia.agent.cost-policy.v1",
                   "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                      "discovery_wall_ns": None},
                   "external_costs_complete": False, "expected_invocations": "0"}
    for name, value in [("workload.json", workload), ("objective.json", objective),
                        ("cost_policy.json", cost_policy)]:
        raw = (json.dumps(value, separators=(",", ":")) + "\n").encode()
        (root / name).write_bytes(raw)
    print(json.dumps({"native_cases": len(cases), "nonempty_feasibility_masks": 15,
                      "binary_q_assignments_each": 32, "boundary_cases": 32,
                      "workload_sha256": hashlib.sha256((root / "workload.json").read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
