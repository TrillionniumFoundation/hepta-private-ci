"""Unsigned feasibility before paying for a critic; no value prediction."""
import argparse
from itertools import product
import json
from pathlib import Path
import random

MAX_U64 = 2**64 - 1


def can_refine_after_query(remaining, reserved_emit, query_cost, min_action_cost):
    values = (remaining, reserved_emit, query_cost, min_action_cost)
    if any(type(value) is not int or not 0 <= value <= MAX_U64 for value in values):
        raise ValueError("guard arguments must be u64 integers")
    if remaining < reserved_emit:
        return 0
    after_emit = remaining - reserved_emit
    if after_emit < query_cost:
        return 0
    return int(after_emit - query_cost >= min_action_cost)


def workload():
    cases = list(product(range(4), repeat=4))
    for remaining in (0, 1631, 1632, 2160, 3888, 3983, 3984, 7968):
        for reserved in (0, 1):
            for minimum in (2352, 4176):
                cases.append((remaining, reserved, 1632, minimum))
    maximum = MAX_U64
    cases.extend([
        (maximum, maximum, 0, 0), (maximum, 0, maximum, 0),
        (maximum, 0, 0, maximum), (maximum, maximum, 1, 0),
        (maximum, maximum, 0, 1), (maximum, 0, maximum, 1),
        (maximum, 1, maximum, 0), (maximum, 1, 0, maximum),
        (maximum, 0, 1, maximum), (maximum - 1, maximum, 0, 0),
        (maximum, maximum - 1, 1, 0), (maximum, 1, maximum - 2, 1),
        (maximum, 1, maximum - 2, 2), (0, maximum, maximum, maximum),
        (maximum, maximum, maximum, maximum),
    ])
    rng = random.Random(202612140641)
    while len(cases) < 512:
        cases.append(tuple(rng.getrandbits(64) for _ in range(4)))
    rows = []
    for args in cases:
        expected = can_refine_after_query(*args)
        assert expected == int(sum(args[1:]) <= args[0])
        rows.append({"function": "can_refine_after_query", "arguments": list(args),
                     "expected": {"status": "returned", "values": [expected]}})
    assert len(rows) == 512
    return {"schema": "hepta.hia.agent.workload.v1", "cases": rows,
            "warmup_iterations": 0, "repetitions": 1}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = workload()
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"reference_cases": len(payload["cases"]), "output": str(args.output)}))
