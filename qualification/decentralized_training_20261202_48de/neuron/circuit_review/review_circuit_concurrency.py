"""Independent finite arithmetic/scheduling review; no production owner runs."""

import argparse
from fractions import Fraction as F
import hashlib
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def loss(u, v):
    return (u * v - 2) ** 2


def q24_product(u, v):
    q = 1 << 24
    a, b = u * q, v * q
    assert a.denominator == b.denominator == 1
    raw = a.numerator * b.numerator
    truncated = abs(raw) // q
    return F(-truncated if raw < 0 else truncated, q)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-script", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source_script.read_bytes()
    with tempfile.TemporaryDirectory(prefix="circuit-independent-48de-") as temp:
        copy = Path(temp) / args.source_script.name
        copy.write_bytes(source)
        run = subprocess.run([sys.executable, str(copy)], capture_output=True, timeout=5, check=True)
        assert run.stderr == b""
        original = json.loads(run.stdout)
    assert args.source_script.read_bytes() == source
    assert original["independent_local_candidate_losses"] == ["0", "0"]
    assert loss(F(2), F(2)) == 4 > loss(F(1), F(1)) == 1
    half_old, half_new = F(1, 2), F(9, 4)
    assert loss(half_new, half_old) == loss(half_old, half_new) == F(49, 64)
    assert loss(half_new, half_new) == F(2401, 256) > loss(half_old, half_old) == F(49, 16)
    for u, v in [(F(1), F(1)), (F(2), F(2)), (half_old, half_old),
                 (half_new, half_old), (half_old, half_new), (half_new, half_new)]:
        assert q24_product(u, v) == u * v and abs(u * v) <= 8

    stale = {"u": 0, "v": 0}
    schedules = []
    for order in permutations(("check_u", "write_u", "check_v", "write_v")):
        if any(order.index("check_" + k) > order.index("write_" + k) for k in "uv"):
            continue
        versions, values, passed = dict(stale), {"u": F(1), "v": F(1)}, {}
        for event in order:
            action, key = event.split("_")
            if action == "check":
                passed[key] = versions == stale
            elif passed[key]:
                values[key] = F(2)
                versions[key] += 1
        schedules.append({"order": order, "checks_passed": passed,
                          "final_loss": str(loss(**values))})
    assert len(schedules) == 6
    assert sum(row["final_loss"] == "4" for row in schedules) == 4
    atomic = []
    for order in permutations("uv"):
        versions, values, accepted = dict(stale), {"u": F(1), "v": F(1)}, []
        for key in order:
            # One abstract conditional transaction, with no intervening commit.
            if versions == stale:
                values[key] = F(2)
                versions[key] += 1
                accepted.append(key)
        assert len(accepted) == 1 and loss(**values) == 0
        atomic.append({"order": order, "accepted": accepted, "final_loss": "0"})
    result = {"schema": "independent-circuit-concurrency-review-v1",
              "review_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "reviewed_script_sha256": hashlib.sha256(source).hexdigest(),
              "original_replay": original,
              "q24_products_exact_in_six_joint_and_local_cases": True,
              "half_step_local_loss": "49/64",
              "non_atomic_full_read_set_schedules": schedules,
              "unsafe_schedules_of_six": 4,
              "atomic_conditional_commit_orders": atomic,
              "separable_objective_proof": "For fixed Fj depending only on Wj, the joint delta is the sum of the individual nonpositive deltas.",
              "required_qualification": "Read-set validation and publication must be atomic relative to conflicting writers. The finite model is not a production concurrency test.",
              "native_cell_evaluator_executed": False,
              "production_adoption_owner_executed": False}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"unsafe_non_atomic": 4, "schedules": 6,
                      "atomic_orders_safe": 2, "reviewed_script_sha256": result["reviewed_script_sha256"]}))


if __name__ == "__main__":
    main()
