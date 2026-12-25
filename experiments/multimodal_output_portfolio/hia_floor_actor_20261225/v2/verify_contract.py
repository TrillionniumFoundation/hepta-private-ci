"""Integer-only host checks; native/VM results are separate authoritative receipts."""
import hashlib
import itertools
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

from floor_actor_contract import (
    INVALID, PROFILE, BudgetSession, consume_word, decode_input, encode_input,
    reference_word, workload,
)


def rejects(call):
    try:
        call()
    except ValueError:
        return True
    raise AssertionError("Required rejection did not occur")


def qualify():
    counts = Counter()
    per_state = {}
    transition_checks = 0
    for code in range(256):
        try:
            bucket, horizon, budget = decode_input(code)
        except ValueError:
            counts["invalid_codes"] += 1
            continue
        counts["returned"] += 1
        assert encode_input(bucket, horizon, budget) == code
        word = reference_word(code)
        got = consume_word(code, word)
        key = f"h{horizon}_b{budget}"
        per_state.setdefault(key, Counter())[got["action"]] += 1
        assert budget == got["remaining_budget"] + got["charged_units"]
        assert got["done"] == (got["action"] == "Emit")
        if horizon == 0:
            counts["terminal"] += 1
            assert got["done"]
        else:
            counts["nonterminal"] += 1
            counts[got["action"]] += 1
        if not got["done"]:
            assert got["next_horizon"] == horizon - 1
            for next_bucket in range(16):
                next_code = encode_input(next_bucket, got["next_horizon"], got["remaining_budget"])
                assert decode_input(next_code)[1:] == (horizon - 1, budget - 18)
                transition_checks += 1
        for mutated in [word ^ 1, word ^ 4, word ^ 16, word ^ 1024, word | (1 << 31)]:
            rejects(lambda m=mutated: consume_word(code, m))
    assert counts == Counter(invalid_codes=160, returned=96, terminal=48, nonterminal=48, Emit=42, A=3, B=3)
    for state, actions in per_state.items():
        assert actions == (Counter(Emit=16) if state.startswith("h0") else Counter(Emit=14, A=1, B=1))

    frozen_cases = workload()["cases"]
    assert len(frozen_cases) == 256
    assert sum(c["expected"]["values"] == [INVALID] for c in frozen_cases) == 160
    assert all(c["expected"]["status"] == "returned" for c in frozen_cases)
    for case in frozen_cases:
        rejects(lambda c=case: consume_word(c["arguments"][0], INVALID))

    invalid_scalar = [-1, 256, 2**32, 1.0, 1.5, True, False, None, "1", [], {}]
    for value in invalid_scalar:
        rejects(lambda v=value: decode_input(v))
    invalid_structured = [
        (-1, 2, 39, PROFILE), (16, 2, 39, PROFILE), (True, 2, 39, PROFILE),
        (0, -1, 39, PROFILE), (0, 3, 39, PROFILE), (0, True, 39, PROFILE),
        (0, 2, 40, PROFILE), (0, 2, 38, PROFILE), (0, 2, 21, PROFILE),
        (0, 1, 3, PROFILE), (0, 0, 0, PROFILE), (0, 0, True, PROFILE),
        (0, 2, 39, "cap39"), (0, 2, 39, None),
    ]
    for args in invalid_structured:
        rejects(lambda a=args: encode_input(*a))
    for budget in [39, 41, True, 40.0]:
        rejects(lambda b=budget: BudgetSession(b))

    # Enumerate two independent uniform bucket draws. A third call is forced
    # Emit at h=0, and all its 16 possible buckets are already checked above.
    path_counts = Counter()
    max_calls = 0
    for first, second in itertools.product(range(16), repeat=2):
        session = BudgetSession()
        for bucket in [first, second, 0]:
            if session.done:
                break
            before = (session.charged, session.remaining, session.calls)
            code = session.issue(bucket)
            rejects(lambda: session.issue(bucket))
            rejects(lambda: session.consume(reference_word(code) ^ 1))
            assert (session.charged, session.remaining, session.calls) == before
            session.consume(reference_word(code))
            rejects(lambda: session.consume(reference_word(code)))
        assert session.done
        rejects(lambda: session.issue(0))
        assert session.charged in (4, 22, 40)
        path_counts[session.charged] += 1
        max_calls = max(max_calls, session.calls)
    assert path_counts == Counter({4: 224, 22: 28, 40: 4})
    expectation = sum(Fraction(cost * n, 256) for cost, n in path_counts.items())
    assert expectation == Fraction(209, 32)
    assert max_calls == 3
    return {
        "schema": "hepta.hia.floor-actor-cap40.host-qualification.v2",
        "all_passed": True,
        "domain_counts": dict(counts),
        "per_state_action_counts": {k: dict(v) for k, v in per_state.items()},
        "closed_refinement_transition_checks": transition_checks,
        "returned_word_mutations_rejected": 96 * 5,
        "native_invalid_sentinel_expectations": 160,
        "sentinel_consumer_rejections": 256,
        "scalar_host_rejections": len(invalid_scalar),
        "structured_host_rejections": len(invalid_structured),
        "wrong_initial_budget_rejections": 4,
        "initial_path_sequences": 256,
        "cost_sequence_counts": dict(path_counts),
        "mean_abstract_path_cost": str(expectation),
        "maximum_valid_calls": max_calls,
        "native_execution_claimed": False,
        "physical_model_execution_claimed": False,
        "unbiased_rng_claimed": False,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    result = qualify()
    for name, value in [("WORKLOAD.json", workload()), ("HOST_QUALIFICATION.json", result)]:
        data = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
        path = root / name
        if path.exists() and path.read_bytes() != data:
            raise RuntimeError(f"Refusing to replace differing retained {name}")
        if not path.exists():
            path.write_bytes(data)
        print(json.dumps({"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}))
    print(json.dumps(result, sort_keys=True))
