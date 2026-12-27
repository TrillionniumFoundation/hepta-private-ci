"""Finite-law and exhaustive-prefix checks; no neural or production claims."""

import argparse
import hashlib
import json
import platform
import random
import statistics
import time
from decimal import Decimal, localcontext
from math import exp, fsum, log
from pathlib import Path

from theory_anytime_entropic import FrozenTarget, JointRace


def problem_cases():
    continuation = (("bad", -7.5), ("low", -0.5), ("zero", 0.0), ("high", 0.5))
    return [
        {
            "name": "separated", "eta": 0.7, "emit": 0.0,
            "continuation": continuation,
            "bounds": {name: (-0.2, 1.0) for name in ("text", "audio", "image", "video")},
            "atoms": {
                "text": [(0.5, -0.1, "zero"), (0.5, 0.1, "zero")],
                "audio": [(0.5, 0.1, "zero"), (0.5, 0.3, "zero")],
                "image": [(0.5, 0.2, "high"), (0.5, 0.4, "high")],
                "video": [(0.5, 0.0, "zero"), (0.5, 0.4, "zero")],
            },
        },
        {
            "name": "paired_continuation", "eta": 1.0, "emit": -0.05,
            "continuation": continuation,
            "bounds": {name: (-1.0, 1.0) for name in ("text", "audio", "image", "video")},
            "atoms": {
                "text": [(0.5, -0.5, "low"), (0.5, 0.5, "high")],
                "audio": [(0.5, -0.5, "high"), (0.5, 0.5, "low")],
                "image": [(0.5, -0.4, "high"), (0.5, 0.4, "low")],
                "video": [(0.5, -0.2, "low"), (0.5, 0.2, "high")],
            },
        },
        {
            "name": "rare_tail", "eta": 1.0, "emit": 0.2,
            "continuation": continuation,
            "bounds": {"text": (-8.0, 1.0), "audio": (-0.2, 1.0),
                       "image": (-0.2, 1.0), "video": (-0.2, 1.0)},
            "atoms": {
                "text": [(0.999, 0.5, "high"), (0.001, -0.5, "bad")],
                "audio": [(0.5, 0.35, "zero"), (0.5, 0.45, "zero")],
                "image": [(0.5, 0.1, "zero"), (0.5, 0.3, "zero")],
                "video": [(0.5, 0.2, "zero"), (0.5, 0.4, "zero")],
            },
        },
    ]


def oracle_values(case, target):
    result = {"emit": case["emit"]}
    for action, atoms in case["atoms"].items():
        values = [(probability, target.payoff(reward, successor))
                  for probability, reward, successor in atoms]
        lower = min(value for _, value in values)
        result[action] = lower - log(fsum(
            probability * exp(-target.eta * (value - lower))
            for probability, value in values
        )) / target.eta
    return result


def run_case(case, *, decision_index, seed, budget, schedule):
    target = FrozenTarget(case["name"], "fixed-joint-outcome-v1", case["eta"],
                          case["continuation"])
    race = JointRace(target=target, bounds=case["bounds"], known={"emit": case["emit"]},
                     alpha=0.05, decision_index=decision_index)
    actions = list(case["atoms"])
    streams = {action: random.Random(1_000_003 * seed + 101 * decision_index + i)
               for i, action in enumerate(actions)}
    truth = oracle_values(case, target)
    optimal = max(truth.values())
    coverage_failed = False
    rare_events = 0
    for step in range(budget):
        if step < len(actions) or schedule == "uniform":
            action = actions[step % len(actions)]
        else:
            action = race.next_action()
        draw, cumulative = streams[action].random(), 0.0
        atoms = case["atoms"][action]
        for probability, reward, successor in atoms:
            cumulative += probability
            if draw < cumulative:
                break
        rare_events += successor == "bad"
        race.observe(target=target, action=action, reward=reward, successor=successor)
        intervals = race.intervals()
        coverage_failed |= any(
            not interval.lower - 1e-12 <= truth[name] <= interval.upper + 1e-12
            for name, interval in intervals.items()
        )
        choice = race.choose()
        if choice.resolved:
            break
    choice = race.choose()
    intervals = race.intervals()
    point_action = max(
        (action for action in intervals if intervals[action].point is not None),
        key=lambda action: intervals[action].point,
    )
    regret = optimal - truth[choice.action]
    return {
        "case": case["name"], "decision_index": decision_index, "seed": seed,
        "schedule": schedule, "samples": step + 1, "resolved": choice.resolved,
        "chosen_action": choice.action, "true_regret": regret,
        "reported_regret_upper": choice.regret_upper_bound,
        "regret_bound_failed": regret > choice.regret_upper_bound + 1e-12,
        "any_prefix_coverage_failed": coverage_failed,
        "point_rule_action": point_action, "point_rule_true_regret": optimal - truth[point_action],
        "rare_events_observed": rare_events,
        "counts": {action: intervals[action].samples for action in actions},
        "final_intervals": {action: {"lower": value.lower, "upper": value.upper}
                            for action, value in intervals.items()},
    }


def exhaustive_prefix_failure(*, numerator, denominator, horizon, mode):
    """Absorbing prefix DP, with exact integer path weights.

    The reference crossing predicate uses independently evaluated 80-digit
    Decimal thresholds. Numerator/denominator of its probability are exact.
    """
    with localcontext() as context:
        context.prec = 80
        probability = Decimal(numerator) / Decimal(denominator)
        alive, failed, minimum_margin = [1], 0, Decimal(1)
        first_crossing = None
        for n in range(1, horizon + 1):
            next_alive = [0] * (n + 1)
            for k, weight in enumerate(alive):
                next_alive[k] += weight * (denominator - numerator)
                next_alive[k + 1] += weight * numerator
            if mode == "fixed_n_reused_family_05":
                scale = Decimal(40)
            elif mode == "fixed_n_reused_scope_025":
                scale = Decimal(80)
            elif mode == "anytime":
                scale = Decimal(80 * n * (n + 1))
            else:
                raise ValueError("unknown enumeration mode")
            threshold_squared = scale.ln() / Decimal(2 * n)
            new_failed = 0
            for k, weight in enumerate(next_alive):
                if not weight:
                    continue
                deviation_squared = (Decimal(k) / Decimal(n) - probability) ** 2
                minimum_margin = min(minimum_margin, abs(deviation_squared - threshold_squared))
                if deviation_squared > threshold_squared:
                    new_failed += weight
                    next_alive[k] = 0
            if new_failed and first_crossing is None:
                first_crossing = n
            failed = failed * denominator + new_failed
            alive = next_alive
        total = denominator ** horizon
        assert sum(alive) + failed == total
        return {
            "mode": mode, "bernoulli_p": f"{numerator}/{denominator}",
            "horizon": horizon, "failure_probability": float(Decimal(failed) / Decimal(total)),
            "decision_scope_alpha": 0.025,
            "exact_numerator": str(failed), "exact_denominator": str(total),
            "first_possible_crossing": first_crossing,
            "minimum_threshold_comparison_margin": str(minimum_margin),
        }


def summarize(records):
    output = []
    for case in problem_cases():
        for schedule in ("uniform", "adaptive_widest"):
            rows = [row for row in records if row["case"] == case["name"]
                    and row["schedule"] == schedule]
            output.append({
                "case": case["name"], "schedule": schedule, "replications": len(rows),
                "resolved": sum(row["resolved"] for row in rows),
                "coverage_failures": sum(row["any_prefix_coverage_failed"] for row in rows),
                "regret_bound_failures": sum(row["regret_bound_failed"] for row in rows),
                "mean_samples": statistics.mean(row["samples"] for row in rows),
                "mean_regret": statistics.mean(row["true_regret"] for row in rows),
                "mean_reported_regret_upper": statistics.mean(row["reported_regret_upper"] for row in rows),
                "mean_point_rule_regret": statistics.mean(row["point_rule_true_regret"] for row in rows),
                "no_rare_event_runs": sum(not row["rare_events_observed"] for row in rows),
            })
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=64)
    parser.add_argument("--budget", type=int, default=2048)
    parser.add_argument("--enumeration-horizon", type=int, default=512)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seeds < 1 or args.budget < 4 or args.enumeration_horizon < 1:
        parser.error("positive seeds/horizon and budget >= 4 required")
    start = time.perf_counter()
    records = [run_case(case, decision_index=index, seed=seed, budget=args.budget, schedule=schedule)
               for index, case in enumerate(problem_cases(), start=1)
               for schedule in ("uniform", "adaptive_widest") for seed in range(args.seeds)]
    enumeration = [exhaustive_prefix_failure(numerator=p, denominator=q,
                                            horizon=args.enumeration_horizon, mode=mode)
                   for p, q in ((1, 2), (1, 10), (1, 100))
                   for mode in ("anytime", "fixed_n_reused_scope_025", "fixed_n_reused_family_05")]
    source_paths = [Path(__file__), Path(__file__).with_name("theory_anytime_entropic.py")]
    report = {
        "scope": "finite frozen joint laws; no natural-model, HIA, or production efficacy claim",
        "alpha_per_algorithm_family": 0.05,
        "ledger": "j=1,2,3 are three sequential decision scopes within each replication",
        "seed_count": args.seeds, "budget_per_decision": args.budget,
        "hardware": platform.platform(), "python": platform.python_version(),
        "elapsed_seconds": time.perf_counter() - start,
        "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths},
        "oracle": {case["name"]: oracle_values(case, FrozenTarget(
            case["name"], "fixed-joint-outcome-v1", case["eta"], case["continuation"]
        )) for case in problem_cases()},
        "summary": summarize(records), "exhaustive_prefix_probabilities": enumeration,
        "records": records,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("elapsed_seconds", "summary")}, indent=2))


if __name__ == "__main__":
    main()
