"""Exact two-Cell concurrency controls; no Hepta/Chain runtime is executed."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def loss(u, v):
    return (u * v - 2) ** 2


def row(u, v):
    return {"u": str(u), "v": str(v), "output": str(u * v), "loss": str(loss(u, v))}


def main():
    started = time.perf_counter_ns()
    initial = (F(1), F(1))
    u_candidate, v_candidate = F(2) / initial[1], F(2) / initial[0]
    assert loss(u_candidate, initial[1]) == loss(initial[0], v_candidate) == 0
    simultaneous = (u_candidate, v_candidate)
    assert loss(*simultaneous) == 4 > loss(*initial) == 1
    states = [row(*initial)]
    u, v = initial
    for _ in range(6):
        u, v = F(2) / v, F(2) / u
        states.append(row(u, v))
    assert states[0] == states[2] == states[4] == states[6]
    assert states[1] == states[3] == states[5]

    # Recompute the second candidate after the first dependent publication.
    serial_u = u_candidate
    serial_v = F(2) / serial_u
    assert (serial_u, serial_v) == (F(2), F(1))
    assert loss(serial_u, serial_v) == 0

    # Damping is not a universal substitute for evaluating the joint result.
    u = v = F(1, 2)
    damped_u, damped_v = (u + F(2) / v) / 2, (v + F(2) / u) / 2
    assert (damped_u, damped_v) == (F(9, 4), F(9, 4))
    assert loss(u, v) == F(49, 16)
    assert loss(damped_u, damped_v) == F(2401, 256) > loss(u, v)

    # The counterexamples do not depend on unrepresentable inputs or overflow:
    # all relevant parameters and products lie on Q24 and inside [-8,8].
    q = 1 << 24
    examples = [(*initial, initial[0] * initial[1]),
                (*simultaneous, simultaneous[0] * simultaneous[1]),
                (u, v, u * v), (damped_u, damped_v, damped_u * damped_v)]
    assert all(abs(x) <= 8 and (x * q).denominator == 1
               for example in examples for x in example)

    # A version read set illustrates why disjoint parameter writes are not
    # sufficient. This is a reference rule, not a newly implemented owner.
    original_versions = {"u": 0, "v": 0}
    current_versions = dict(original_versions)
    assert current_versions == original_versions
    current_versions["u"] += 1
    stale_second_rejected = current_versions != original_versions
    assert stale_second_rejected

    result = {
        "schema": "exact-two-cell-concurrency-v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "arithmetic": "Python Fraction; dyadic Q24-representable counterexamples",
        "independent_local_candidate_losses": ["0", "0"],
        "synchronous_cycle": states,
        "recomputed_serial_result": row(serial_u, serial_v),
        "half_damping_counterexample": {"before": row(u, v), "after": row(damped_u, damped_v)},
        "all_counterexample_parameters_and_outputs_in_q24_domain": True,
        "reference_read_set_refuses_second_stale_candidate": stale_second_rejected,
        "native_runtime_executed": False,
        "production_adoption_owner_implemented": False,
        "task_usefulness_or_reward_proven": False,
        "wall_nanoseconds": time.perf_counter_ns() - started,
    }
    output = Path(__file__).with_name("CIRCUIT_CONCURRENCY_RESULT.json")
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
