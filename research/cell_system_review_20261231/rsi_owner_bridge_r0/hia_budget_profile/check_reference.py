"""Bounded independent arithmetic checks; no task outcomes or budget writes."""

import hashlib
import json
from pathlib import Path

from make_workload import workload
from reference import (INVALID, MAX_A, MAX_D, MAX_K, U64_MAX, inverse_alpha,
                       range_certificate, valid_inverse_alpha)


def integer_formula(alpha, count):
    if (type(alpha) is not int or type(count) is not int
            or not 1 <= alpha <= MAX_A or not 1 <= count <= MAX_K):
        return INVALID
    value = (1000000 * count + alpha - 1) // alpha
    return value if value <= MAX_D else INVALID


def main():
    domain_cases = set()
    for count in range(1, MAX_K + 1):
        # 1e6*K <= A*MAX_D is the exact acceptance frontier, without division.
        first_allowed = (1000000 * count + MAX_D - 1) // MAX_D
        for alpha in (1, MAX_A, first_allowed - 1, first_allowed, first_allowed + 1):
            domain_cases.add((alpha, count))
    for case in workload()["cases"]:
        domain_cases.add(tuple(case["arguments"]))
    allowed = 0
    for alpha, count in sorted(domain_cases):
        actual = inverse_alpha(alpha, count)
        assert actual == integer_formula(alpha, count)
        legal_shape = 1 <= alpha <= MAX_A and 1 <= count <= MAX_K
        admitted = legal_shape and 1000000 * count <= alpha * MAX_D
        assert valid_inverse_alpha(actual) == admitted
        if admitted:
            allowed += 1
            assert range_certificate(alpha, count, actual)
        else:
            assert actual == INVALID
    host_invalid = ((True, 1), (1, False), (1.0, 1), (1, 2.0), ("10", 1),
                    (None, 1), (-1, 1), (1, -1), (U64_MAX + 1, 1), (1, U64_MAX + 1))
    assert all(inverse_alpha(*values) == INVALID for values in host_invalid)
    assert all(not range_certificate(alpha, count, 1000000) for alpha, count in host_invalid)
    assert not any(valid_inverse_alpha(value) for value in (INVALID, 0, 1, 9, MAX_D + 1, True, 10.0))
    assert inverse_alpha(3, 1) == 333334
    assert inverse_alpha(100000, 1) == 10
    assert inverse_alpha(976, 1024) == INVALID
    assert inverse_alpha(977, 1024) == 1048107
    assert inverse_alpha(1, 2) == INVALID
    # The floor and cap mistakes each spend more than the specified family bound.
    assert 3 * (1000000 // 3) < 1000000
    assert 1 * MAX_D < 1000000 * 2
    root = Path(__file__).parent
    sources = {}
    for name in ("reference.py", "make_workload.py", "check_reference.py", "rsi_budget_inverse_alpha.hepta"):
        raw = (root / name).read_bytes()
        sources[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    result = {"schema": "hepta.rsi-budget-profile.exact-reference-check.v1", "status": "passed",
              "distinct_u64_pairs_checked": len(domain_cases), "admitted_pairs": allowed,
              "rejected_pairs": len(domain_cases) - allowed, "all_1024_count_frontiers_checked": True,
              "host_type_or_outside_u64_rejections": len(host_invalid),
              "certificate_rejects_same_host_invalid_inputs": True,
              "native_workload_cases": len(workload()["cases"]),
              "whole_102400000_pair_domain_exhausted": False,
              "floor_and_clamp_counterexamples_confirmed": True, "sources": sources,
              "owner_writes": 0, "allocated_budget": 0, "task_episodes": 0, "adoptions": 0}
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
