"""Independent exact-law check of the authored eight-state baseline and fixed comparison."""
from __future__ import annotations
from functools import cache
from fractions import Fraction as F
import argparse
import hashlib
import json
from pathlib import Path

COST = F(1, 64)

@cache
def optimal(p: F, remaining: int) -> tuple[F, int, F, F]:
    action = 0 if p >= F(1, 2) else 1
    success = max(p, 1-p)
    best = (success, action, F(0), success)
    if remaining:
        positive = (1+2*p)/4
        right = optimal(3*p/(1+2*p), remaining-1)
        left = optimal(p/(3-2*p), remaining-1)
        value = -COST + positive*right[0] + (1-positive)*left[0]
        if value > success:
            best = (value, 2, 1+positive*right[2]+(1-positive)*left[2],
                    positive*right[3]+(1-positive)*left[3])
    return best

def check(baseline: bytes, candidate: bytes) -> dict:
    b, c = json.loads(baseline), json.loads(candidate)
    assert json.dumps(b, sort_keys=True, separators=(",", ":")).encode() == baseline
    assert b["objective"] == c["objective"]
    assert b["dynamics"] == c["dynamics"]
    assert b["objective"]["observation_cost"] == [1, 64]
    assert b["objective"]["horizon"] == "unbounded with finite expected stopping"
    rows = []
    for i, pair in enumerate(b["initial_domain"]["beliefs"]):
        p = F(*pair)
        remaining = 3-b["observation_count"][i]
        value, action, steps, success = optimal(p, remaining)
        assert action == b["actions"][i], (i, "action")
        assert value == F(b["value"]["numerators"][i], b["value"]["denominator"]), (i, "value")
        assert steps == F(b["expected_steps"]["numerators"][i], b["expected_steps"]["denominator"])
        assert success == F(b["success_probability"]["numerators"][i], b["success_probability"]["denominator"])
        children = b["children"][i]
        if action == 2:
            left, right = children
            assert b["observation_count"][left] == b["observation_count"][i]+1
            assert b["observation_count"][right] == b["observation_count"][i]+1
            assert F(*b["initial_domain"]["beliefs"][left]) == p/(3-2*p)
            assert F(*b["initial_domain"]["beliefs"][right]) == 3*p/(1+2*p)
        else:
            assert children is None
        rows.append({"state": i, "remaining": remaining, "value": str(value), "action": action,
                     "expected_steps": str(steps), "success_probability": str(success)})
    baseline_value = optimal(F(1, 2), 3)[0]
    candidate_value = F(c["value"]["numerators"][3], c["value"]["denominator"])
    assert baseline_value == F(413, 512)
    assert candidate_value == F(393, 448)
    assert candidate_value-baseline_value == F(253, 3584)
    return {"schema": "hepta.hcsn-three-step-exact-check.v1",
            "baseline_sha256": hashlib.sha256(baseline).hexdigest(),
            "candidate_sha256": hashlib.sha256(candidate).hexdigest(),
            "baseline_value": str(baseline_value), "candidate_value": str(candidate_value),
            "difference": str(candidate_value-baseline_value), "states": rows,
            "scope": "exact supplied-model law; no production outcome or empirical improvement",
            "optimizer_used_to_author": False}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(check(args.baseline.read_bytes(), args.candidate.read_bytes()), sort_keys=True))
