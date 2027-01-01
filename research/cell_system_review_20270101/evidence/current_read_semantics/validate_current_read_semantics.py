"""Finite schedules for the conditional owner-snapshot argument.

This model does not execute Rust, an owner, a signer, a grant, or a Cell.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path


def schedules(owner_count: int):
    reads = (
        [("first", i) for i in range(owner_count)]
        + [("second", i) for i in range(owner_count)]
        + [("use", None)]
    )
    event_count = len(reads) + owner_count
    for positions in itertools.combinations(range(event_count), owner_count):
        for owners in itertools.permutations(range(owner_count)):
            writes = dict(zip(positions, owners, strict=True))
            remaining = iter(reads)
            yield [
                ("write", writes[index]) if index in writes else next(remaining)
                for index in range(event_count)
            ]


def evaluate(events, owner_count: int):
    state = [0] * owner_count
    first = [None] * owner_count
    second = [None] * owner_count
    cut = None
    used = None
    for kind, index in events:
        if kind == "write":
            state[index] += 1
        elif kind == "first":
            first[index] = state[index]
            if index == owner_count - 1:
                cut = tuple(state)
        elif kind == "second":
            second[index] = state[index]
        elif kind == "use":
            used = tuple(state)
        else:
            raise AssertionError(kind)
    accepted = first == second
    return accepted, cut == tuple(first), used == tuple(second)


def enumerate_monotone(owner_count: int):
    total = accepted = stale_at_use = inconsistent_middle = 0
    counterexample = None
    for events in schedules(owner_count):
        total += 1
        accept, coherent_cut, current_at_use = evaluate(events, owner_count)
        if accept:
            accepted += 1
            if not coherent_cut:
                inconsistent_middle += 1
            if not current_at_use:
                stale_at_use += 1
                if counterexample is None:
                    counterexample = events
    expected = math.factorial(3 * owner_count + 1) // math.factorial(2 * owner_count + 1)
    if total != expected:
        raise RuntimeError((total, expected))
    if not 0 < stale_at_use < accepted < total:
        raise RuntimeError((stale_at_use, accepted, total))
    if inconsistent_middle:
        raise RuntimeError(("inconsistent middle snapshots", inconsistent_middle))
    return {
        "owners": owner_count,
        "writes_per_owner": 1,
        "enumerated_schedules": total,
        "accepted_equal_double_collect": accepted,
        "rejected_double_collect": total - accepted,
        "accepted_with_inconsistent_middle_cut": inconsistent_middle,
        "accepted_but_changed_at_use": stale_at_use,
        "first_changed_at_use_counterexample": counterexample,
    }


def aba_counterexample():
    events = [
        ("first", 0, None), ("write", 0, 1),
        ("first", 1, None), ("write", 1, 1),
        ("write", 0, 0), ("second", 0, None),
        ("write", 0, 1), ("write", 1, 0),
        ("second", 1, None),
    ]
    state = [0, 0]
    first, second = [None, None], [None, None]
    middle_states, trace = [], []
    in_middle = False
    for kind, index, value in events:
        if kind == "write":
            state[index] = value
        elif kind == "first":
            first[index] = state[index]
            if index == 1:
                in_middle = True
        else:
            if index == 0:
                in_middle = False
            second[index] = state[index]
        if in_middle:
            middle_states.append(tuple(state))
        trace.append({"event": [kind, index, value], "state_after": list(state)})
    if first != [0, 0] or second != [0, 0]:
        raise RuntimeError((first, second))
    if not middle_states or any(s == (0, 0) for s in middle_states):
        raise RuntimeError(middle_states)
    return {
        "equal_double_collect": first,
        "states_between_complete_first_pass_and_second_pass": middle_states,
        "no_matching_middle_snapshot": True,
        "initial_state": [0, 0],
        "refutes_snapshot_somewhere_in_whole_operation": False,
        "refuted_claim": "a matching snapshot in the common middle interval",
        "history": trace,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [enumerate_monotone(n) for n in range(1, 5)]
    expiry = {"before_io": 1004, "after_io": 1008, "valid_until_exclusive": 1005}
    if not expiry["before_io"] < expiry["valid_until_exclusive"] <= expiry["after_io"]:
        raise RuntimeError(expiry)
    reader_expiry = {"before_io": 1004, "after_io": 1008, "expires_at_inclusive": 1005}
    if not reader_expiry["before_io"] <= reader_expiry["expires_at_inclusive"] < reader_expiry["after_io"]:
        raise RuntimeError(reader_expiry)
    result = {
        "schema": "hepta.current-read.interleaving-model.v2",
        "model": "sequential atomic reads and monotonically incremented owner versions",
        "python_execution": {"version": sys.version, "optimize": sys.flags.optimize, "debug": __debug__},
        "checks_use_explicit_exceptions": True,
        "scope": "all one-write-per-owner interleavings for one through four owners",
        "monotone": rows,
        "total_schedules": sum(r["enumerated_schedules"] for r in rows),
        "aba_without_incarnation": aba_counterexample(),
        "expiry_during_io_counterexample": expiry,
        "actual_v2_reader_inclusive_expiry_counterexample": reader_expiry,
        "time_predicate_is_separate_from_versioned_state": True,
        "rust_or_native_execution": False,
        "production_snapshot_or_authority_proved": False,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "total_schedules": result["total_schedules"],
        "monotone": [{k: v for k, v in r.items() if "counterexample" not in k} for r in rows],
        "aba_counterexample_retained": True,
        "expiry_counterexample_retained": True,
    }))


if __name__ == "__main__":
    main()

