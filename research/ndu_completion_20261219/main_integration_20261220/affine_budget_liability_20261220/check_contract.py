#!/usr/bin/env python3
"""One exact finite check of the affine liability contract, not a runtime test."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import time


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def vector(values):
    return tuple(F(value) for value in values)


def add(*values):
    return tuple(sum(items, F(0)) for items in zip(*values, strict=True))


def subtract(left, right):
    return tuple(a - b for a, b in zip(left, right, strict=True))


def leq(left, right):
    return all(a <= b for a, b in zip(left, right, strict=True))


def nonnegative(value):
    return all(item >= 0 for item in value)


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    return value


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check(plan):
    p, resources = plan["evaluation"], plan["resources"]
    discount = F(p["discount_per_time_unit"])
    gross_old, gross_new = F(p["current_gross_terminal_utility"]), F(p["accepted_gross_terminal_utility"])
    completion, begin = F(p["completion_fee"]), F(p["begin_fee"])
    pa, pr = F(p["accept_probability"]), F(p["reject_probability"])
    ta, tr = p["accept_duration"], p["reject_duration"]
    ca, cr = F(p["accept_end_fee"]), F(p["reject_end_fee"])
    require(pa > 0 and pr > 0 and pa + pr == 1, "normalized two-outcome law")
    require(max(ta, tr) <= p["deadline"], "declared finite durations")
    require(p["completion_duration"] == 0 and p["maximum_decisions"] == 2, "fixed finite fixture")

    # Oracle 1: the entire initial-time cashflow stream, without the Bellman expression.
    def stream(gross, finish, payments):
        return discount ** finish * gross - sum(
            (discount ** when * charge for when, charge in payments), F(0)
        )

    stop = stream(gross_old, 0, [(0, completion)])
    accepted = stream(gross_new, ta, [(0, begin), (ta, ca), (ta, completion)])
    rejected = stream(gross_old, tr, [(0, begin), (tr, cr), (tr, completion)])
    actual = pa * accepted + pr * rejected

    # Oracle 2: a one-step affine backup followed by compulsory completion.
    bellman = -begin + pa * discount ** ta * (gross_new - completion - ca)
    bellman += pr * discount ** tr * (gross_old - completion - cr)
    require(actual == bellman == F(109, 320), "stream/Bellman identity")
    require(stop == F(7, 20) and accepted == F(3, 4) and rejected == F(-11, 160),
            "rational branch values")

    conditioned_accept = accepted
    free_rejection = pa * accepted + pr * stream(gross_old, tr, [(0, begin), (tr, completion)])
    delayed_begin = pa * stream(gross_new, ta, [(ta, begin), (ta, ca), (ta, completion)])
    delayed_begin += pr * stream(gross_old, tr, [(tr, begin), (tr, cr), (tr, completion)])
    require(free_rejection == F(57, 160) and delayed_begin == F(67, 160), "negative controls")
    require(actual < stop < min(conditioned_accept, free_rejection, delayed_begin),
            "each altered objective reverses the strict decision")
    threshold = (stop - rejected) / (accepted - rejected)
    require(threshold == F(67, 131), "acceptance threshold")
    require(threshold * accepted + (1 - threshold) * rejected == stop, "true tie")

    budget, reserve = vector(resources["budget"]), vector(resources["completion_reserve"])
    cap, paid_begin = vector(resources["refine_liability_cap"]), vector(resources["begin_confirmed_charge"])
    remaining = subtract(cap, paid_begin)
    zero = (F(0), F(0))
    require(all(nonnegative(v) for v in (budget, reserve, cap, paid_begin, remaining)), "nonnegative units")
    require(leq(add(cap, reserve), budget), "first admission")
    free_while_unknown = subtract(budget, add(paid_begin, remaining, reserve))
    require(free_while_unknown == (F(3, 16), F(2)), "unknown-liability free budget")
    require(not leq(cap, free_while_unknown), "new physical retry is refused by resource admission")

    accounting = {}
    for name, end_key in (("accepted", "accept_end_charge"), ("rejected_but_billed", "reject_end_charge")):
        charge = vector(resources[end_key])
        require(nonnegative(charge) and leq(charge, remaining), "B3 final settlement")
        confirmed = add(paid_begin, charge)
        after_completion = add(confirmed, reserve)
        states = [
            {"event": "initial", "confirmed": zero, "pending": zero, "completion": reserve},
            {"event": "reserve_before_effect", "confirmed": zero, "pending": cap, "completion": reserve},
            {"event": "begin_charge_confirmed", "confirmed": paid_begin, "pending": remaining, "completion": reserve},
            {"event": "billing_still_unknown", "confirmed": paid_begin, "pending": remaining, "completion": reserve},
            {"event": "authoritative_final_usage", "confirmed": confirmed, "pending": zero, "completion": reserve},
            {"event": "completion_reserved_as_operation", "confirmed": confirmed, "pending": reserve, "completion": zero},
            {"event": "completion_settled", "confirmed": after_completion, "pending": zero, "completion": zero},
        ]
        for state in states:
            encumbered = add(state["confirmed"], state["pending"], state["completion"])
            require(leq(encumbered, budget), "two-dimensional invariant")
            state["encumbered"], state["free"] = encumbered, subtract(budget, encumbered)
        accounting[name] = states
    require(accounting["accepted"][-1]["confirmed"] == (F(7, 16), F(5)), "accepted actual total")
    require(accounting["rejected_but_billed"][-1]["confirmed"] == (F(5, 16), F(2)), "billed rejection total")
    incorrectly_freed = subtract(budget, add(paid_begin, reserve))
    eventual_if_second_call_sent = add(paid_begin, remaining, cap, reserve)
    require(incorrectly_freed == (F(7, 16), F(6)) and leq(cap, incorrectly_freed),
            "premature-release accounting admits a second call")
    require(eventual_if_second_call_sent == (F(13, 16), F(9)), "eventual exposure")
    require(all(a > b for a, b in zip(eventual_if_second_call_sent, budget, strict=True)),
            "both independent resource dimensions exceeded")

    return {
        "status": "PASS",
        "fixture": "one finite two-outcome affine call with vector liability accounting",
        "branches": 2,
        "accounting_states_per_branch": 7,
        "stop_value": stop,
        "accepted_path_return": accepted,
        "rejected_path_return": rejected,
        "direct_path_expectation": actual,
        "affine_bellman": bellman,
        "correct_choice": "STOP",
        "strict_margin_stop_minus_refine": stop - actual,
        "acceptance_threshold": threshold,
        "incorrect_objectives": {
            "condition_on_acceptance": {"value": conditioned_accept, "choice": "REFINE"},
            "omit_rejection_fee": {"value": free_rejection, "choice": "REFINE"},
            "discount_begin_fee_as_end_fee": {"value": delayed_begin, "choice": "REFINE"},
        },
        "budget": budget,
        "completion_reserve": reserve,
        "accounting": accounting,
        "unknown_billing": {
            "correct_free_budget": free_while_unknown,
            "new_physical_retry_admitted": False,
            "wrongly_freed_budget": incorrectly_freed,
            "wrongly_admitted_retry_actual_exposure": eventual_if_second_call_sent,
        },
        "limits": [
            "B1 physical caps and receipt authenticity are assumptions, not established by this calculator",
            "finite synthetic utility, not accuracy or a media-generation score",
            "not a production owner, concurrency, persistence, native, model, GPU or cloud test",
            "zero completion duration does not establish a deployment latency bound",
            "second-call accounting tests resource admission alone; the two-decision controller permits no second REFINE",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    plan_path, sources_path = base / "PLAN.json", base / "REVIEWED_SOURCES.json"
    require(not args.output.exists(), "refuse to overwrite an earlier execution")
    started = datetime.now(timezone.utc).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()
    before_source, before_plan, before_sources = identity(Path(__file__)), identity(plan_path), identity(sources_path)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    result = check(plan)
    require(identity(Path(__file__)) == before_source and identity(plan_path) == before_plan
            and identity(sources_path) == before_sources, "fixed inputs changed")
    result.update({
        "execution_started_utc": started,
        "execution_finished_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - wall,
        "cpu_seconds": time.process_time() - cpu,
        "timing_scope": "input identities, plan decode, exact arithmetic and final identity checks; excludes process startup and result write",
        "source": before_source,
        "plan": before_plan,
        "reviewed_sources_manifest": before_sources,
        "no_model_calls_or_network_operations_by_checker": True,
        "no_production_source_or_queue_mutation": True,
    })
    raw = (json.dumps(encode(result), ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"status": result["status"], "output": args.output.name,
                      "identity": identity(args.output), "wall_seconds": result["wall_seconds"],
                      "cpu_seconds": result["cpu_seconds"]}, sort_keys=True))


if __name__ == "__main__":
    main()
