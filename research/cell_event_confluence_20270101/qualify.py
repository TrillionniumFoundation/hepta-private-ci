#!/usr/bin/env python3
"""Exact finite examples for observation confluence and gain-bound composition.

Exploratory mathematics reference only; no production owner, queue, HIA, or RSI
qualification. The caller chooses immutable observation identities and a fixed
conditional observation model. All arithmetic in the examples is rational.
"""

from dataclasses import dataclass
from fractions import Fraction as Q
from itertools import permutations, product
from pathlib import Path
import argparse
import json


@dataclass(frozen=True)
class Event:
    origin: tuple[str, int, int]
    occurred: int
    likelihood: tuple[Q, ...]
    model: str = "fixed-toy-v1"


def union_records(*ledgers):
    merged = {}
    for ledger in ledgers:
        for key, event in ledger.items():
            if key != event.origin:
                raise ValueError("origin key mismatch")
            if key in merged and merged[key] != event:
                raise ValueError("same origin has conflicting immutable content")
            merged[key] = event
    return merged


def normalize(weights):
    total = sum(weights)
    if total <= 0:
        raise ValueError("zero evidence")
    return tuple(x / total for x in weights)


def advance(transition, probability):
    return tuple(sum(row[j] * probability[j] for j in range(len(probability)))
                 for row in transition)


def materialize(prior, transition, ledger, terminal):
    for event in ledger.values():
        if event.model != "fixed-toy-v1" or not 0 <= event.occurred <= terminal:
            raise ValueError("model or occurrence-time mismatch")
        if len(event.likelihood) != len(prior) or min(event.likelihood) < 0:
            raise ValueError("invalid factor")
    current = prior
    for t in range(terminal + 1):
        if t:
            current = advance(transition, current)
        events = sorted((e for e in ledger.values() if e.occurred == t),
                        key=lambda e: e.origin)
        for event in events:
            current = normalize(tuple(p * l for p, l in
                                      zip(current, event.likelihood)))
    return current


def trajectory_oracle(prior, transition, ledger, terminal):
    totals = [Q(0) for _ in prior]
    for path in product(range(len(prior)), repeat=terminal + 1):
        weight = prior[path[0]]
        for t in range(1, terminal + 1):
            weight *= transition[path[t]][path[t - 1]]
        for event in ledger.values():
            weight *= event.likelihood[path[event.occurred]]
        totals[path[-1]] += weight
    return normalize(totals)


def total_variation(p, q):
    return sum(abs(a - b) for a, b in zip(p, q)) / 2


def qualify():
    prior = (Q(3, 7), Q(4, 7))
    transition = ((Q(4, 5), Q(1, 5)), (Q(1, 5), Q(4, 5)))
    events = (
        Event(("sensor-a", 0, 1), 0, (Q(9, 10), Q(1, 10))),
        Event(("sensor-b", 0, 1), 1, (Q(2, 5), Q(3, 5))),
        Event(("sensor-c", 0, 1), 1, (Q(3, 4), Q(1, 4))),
        Event(("sensor-a", 0, 2), 2, (Q(1, 3), Q(2, 3))),
    )
    complete = {e.origin: e for e in events}
    expected = trajectory_oracle(prior, transition, complete, 3)
    orders = sorted(set(permutations((0, 1, 0, 2, 3, 1))))
    prefix_checks = 0
    duplicate_noops = 0
    for order in orders:
        state = {}
        for idx in order:
            event = events[idx]
            before = materialize(prior, transition, state, 3)
            was_seen = event.origin in state
            state = union_records(state, {event.origin: event})
            actual = materialize(prior, transition, state, 3)
            assert actual == trajectory_oracle(prior, transition, state, 3)
            prefix_checks += 1
            if was_seen:
                assert before == actual
                duplicate_noops += 1
        assert materialize(prior, transition, state, 3) == expected

    branches = [
        {events[j].origin: events[j] for j in indices}
        for indices in ((0, 1), (0, 2), (0, 1, 3))
    ]
    for order in permutations(range(3)):
        merged = union_records(*(branches[j] for j in order))
        assert merged == complete
        assert union_records(merged, merged, complete) == merged
        assert materialize(prior, transition, merged, 3) == expected

    conflict = Event(events[0].origin, 1, events[0].likelihood)
    try:
        union_records(complete, {conflict.origin: conflict})
    except ValueError:
        conflict_rejected = True
    else:
        raise AssertionError("conflicting occurrence time accepted")

    fair = (Q(1, 2), Q(1, 2))
    clone = Event(("origin", 0, 1), 0, (Q(9, 10), Q(1, 10)))
    identity = ((Q(1), Q(0)), (Q(0), Q(1)))
    correct = materialize(fair, identity, {clone.origin: clone}, 0)
    # Renaming a cloned observation falsely declares new independent evidence.
    invented = Event(("child-copy", 0, 1), 0, clone.likelihood)
    double = materialize(fair, identity,
                         {clone.origin: clone, invented.origin: invented}, 0)
    assert correct[0] == Q(9, 10) and double[0] == Q(81, 82)

    flip = ((Q(0), Q(1)), (Q(1), Q(0)))
    late_correct = materialize(fair, flip, {clone.origin: clone}, 1)
    retimed = Event(clone.origin, 1, clone.likelihood)
    late_wrong = materialize(fair, flip, {retimed.origin: retimed}, 1)
    assert total_variation(late_correct, late_wrong) == Q(4, 5)

    # Same current posterior can hide different old-state dependence.
    coarse = ((Q(9, 10), Q(1, 2), Q(1, 10)),
              (Q(1, 10), Q(1, 2), Q(9, 10)),
              (Q(0), Q(0), Q(0)))
    old_a = (Q(2, 5), Q(1, 5), Q(2, 5))
    old_b = (Q(1, 10), Q(4, 5), Q(1, 10))
    likelihood = (Q(9, 10), Q(1, 2), Q(1, 10))
    same_checkpoint = advance(coarse, old_a)
    assert same_checkpoint == advance(coarse, old_b)
    post_a = advance(coarse, normalize(tuple(p * l for p, l in zip(old_a, likelihood))))
    post_b = advance(coarse, normalize(tuple(p * l for p, l in zip(old_b, likelihood))))
    assert total_variation(post_a, post_b) == Q(24, 125)

    tilt_checks = 0
    sharp_cases = []
    for root_ratio in (1, 2, 3, 4, 5):
        upper = Q(root_ratio**2)
        bound = Q(root_ratio - 1, root_ratio + 1)
        for numerator in range(33):
            p = (Q(32 - numerator, 32), Q(numerator, 32))
            tilted = normalize((p[0], upper * p[1]))
            assert total_variation(p, tilted) <= bound
            tilt_checks += 1
        sharp_prior = (Q(root_ratio, root_ratio + 1), Q(1, root_ratio + 1))
        sharp_post = normalize((sharp_prior[0], upper * sharp_prior[1]))
        assert total_variation(sharp_prior, sharp_post) == bound
        sharp_cases.append({"likelihood_ratio": upper, "bound": bound,
                            "prior": sharp_prior, "posterior": sharp_post})

    # Connect a TV error <= 1/2 to an input gain beta=1/4, hence R=1/8.
    # This checks the repository's existing asynchronous comparison envelope.
    q, beta, delta = Q(1, 2), Q(1, 4), Q(1, 2)
    r = beta * delta
    radius = r / (1 - q)
    gain = ((Q(1, 4), Q(1, 4)), (Q(1, 8), Q(3, 8)))
    initial = (Q(1), Q(1, 3))
    excess = max(max(e - radius, Q(0)) for e in initial)
    gain_checks = 0
    peak_ratio = Q(0)
    for mask in range(64):
        history = {-1: initial, 0: initial}
        for t in range(24):
            coordinate = t % 2
            row = gain[coordinate]
            updated = sum(row[j] * history[t - ((mask >> ((t + j) % 6)) & 1)][j]
                          for j in range(2)) + r
            next_state = list(history[t])
            next_state[coordinate] = updated
            history[t + 1] = tuple(next_state)
            actual = max(*history[t], *history[t + 1])
            bound = radius + q**((t + 1) // 3) * excess
            assert actual <= bound
            peak_ratio = max(peak_ratio, actual / bound)
            gain_checks += 1

    return {
        "schema": "hepta.cell.event-confluence-exploration.v1",
        "scope": "finite rational toy models; immutable declared factors; fixed action/model history",
        "agentd_qualified": False,
        "native_hia_executed": False,
        "rsi_demonstrated": False,
        "confluence": {"unique_arrival_orders": len(orders), "prefix_oracle_checks": prefix_checks,
                       "duplicate_noops": duplicate_noops, "split_merge_orders": 6,
                       "posterior": expected, "conflict_rejected": conflict_rejected},
        "shared_ancestor_counterexample": {"correct": correct, "invented_child_origin": double,
                                           "total_variation_error": total_variation(correct, double)},
        "late_retiming_counterexample": {"chronological_replay": late_correct,
                                         "arrival_time_reinterpretation": late_wrong,
                                         "total_variation_error": total_variation(late_correct, late_wrong)},
        "checkpoint_insufficiency": {"same_checkpoint": same_checkpoint,
                                     "history_a_correct_result": post_a, "history_b_correct_result": post_b,
                                     "total_variation_difference": total_variation(post_a, post_b)},
        "bounded_missing_factor": {"grid_checks": tilt_checks, "sharp_cases": sharp_cases},
        "existing_gain_envelope_composition": {"traces": 64, "event_checks": gain_checks,
                                               "q": q, "beta": beta, "posterior_tv_bound": delta,
                                               "per_update_forcing": r, "steady_radius": radius,
                                               "B": 2, "D": 1, "peak_observed_to_bound_ratio": peak_ratio},
    }


def json_safe(obj):
    if isinstance(obj, Q):
        return str(obj)
    if isinstance(obj, dict):
        return {k: json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(x) for x in obj]
    return obj


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = qualify()
    args.out.write_text(json.dumps(json_safe(result), ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(json_safe(result), ensure_ascii=False, sort_keys=True))
