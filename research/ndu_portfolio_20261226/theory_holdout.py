"""Predeclared finite-law holdout for one starvation-prevention schedule."""

import hashlib
import json
import random
import statistics
import time
from pathlib import Path

from theory_anytime_entropic import FrozenTarget, JointRace
from theory_anytime_experiment import oracle_values, problem_cases


def run_scheduled_case(case, *, decision_index, seed, budget, schedule):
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
        elif schedule == "adaptive_widest":
            action = race.next_action()
        elif schedule == "fair_two_then_widest":
            if (step - len(actions)) % 3 < 2:
                intervals = race.intervals()
                action = min(actions, key=lambda name: intervals[name].samples)
            else:
                action = race.next_action()
        else:
            raise ValueError("unregistered schedule")
        draw, cumulative = streams[action].random(), 0.0
        for probability, reward, successor in case["atoms"][action]:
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


def paired_summary(rows, *, case, left, right, metric):
    left_rows = {row["seed"]: row for row in rows if row["case"] == case and row["schedule"] == left}
    right_rows = {row["seed"]: row for row in rows if row["case"] == case and row["schedule"] == right}
    differences = [left_rows[seed][metric] - right_rows[seed][metric] for seed in sorted(left_rows)]
    generator = random.Random(20261226)
    means = sorted(statistics.mean(generator.choices(differences, k=len(differences)))
                   for _ in range(2000))
    return {
        "case": case, "contrast": f"{left} minus {right}", "metric": metric,
        "mean_difference": statistics.mean(differences),
        "paired_bootstrap_percentile_95": [means[49], means[1949]],
        "bootstrap_note": "descriptive paired seed bootstrap, 2000 resamples; not a population guarantee",
    }


def main():
    root = Path(__file__).resolve().parent
    protocol_path = root / "theory_holdout_protocol.json"
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    for name, expected in protocol["source_sha256"].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"frozen source changed: {name}")
    schedules = protocol["schedules"]
    seeds = range(protocol["seed_start"], protocol["seed_start"] + protocol["seed_count"])
    start = time.perf_counter()
    rows = [run_scheduled_case(case, decision_index=index, seed=seed,
                               budget=protocol["budget_per_decision"], schedule=schedule)
            for index, case in enumerate(problem_cases(), start=1)
            for schedule in schedules for seed in seeds]
    summary = []
    for case in problem_cases():
        for schedule in schedules:
            selected = [row for row in rows if row["case"] == case["name"] and row["schedule"] == schedule]
            summary.append({
                "case": case["name"], "schedule": schedule, "replications": len(selected),
                "resolved": sum(row["resolved"] for row in selected),
                "wrong_resolved": sum(row["resolved"] and row["true_regret"] > 1e-12 for row in selected),
                "coverage_failures": sum(row["any_prefix_coverage_failed"] for row in selected),
                "regret_bound_failures": sum(row["regret_bound_failed"] for row in selected),
                "mean_samples": statistics.mean(row["samples"] for row in selected),
                "mean_regret": statistics.mean(row["true_regret"] for row in selected),
                "mean_reported_regret_upper": statistics.mean(row["reported_regret_upper"] for row in selected),
                "mean_point_rule_regret": statistics.mean(row["point_rule_true_regret"] for row in selected),
                "mean_counts": {action: statistics.mean(row["counts"][action] for row in selected)
                                for action in case["atoms"]},
            })
    lookup = {(row["case"], row["schedule"]): row for row in summary}
    easy_fair = lookup["separated", "fair_two_then_widest"]
    rare_fair = lookup["rare_tail", "fair_two_then_widest"]
    criteria = {
        "all_resolved_decisions_correct": not any(row["wrong_resolved"] for row in summary),
        "easy_all_fair_resolved": easy_fair["resolved"] == protocol["seed_count"],
        "easy_fair_mean_samples_below_uniform": easy_fair["mean_samples"] < lookup["separated", "uniform"]["mean_samples"],
        "rare_fair_excess_regret_vs_uniform_at_most_001": rare_fair["mean_regret"] <= lookup["rare_tail", "uniform"]["mean_regret"] + 0.01,
        "rare_fair_regret_below_widest": rare_fair["mean_regret"] < lookup["rare_tail", "adaptive_widest"]["mean_regret"],
    }
    family_failures = {
        schedule: sum(any(row["any_prefix_coverage_failed"] for row in rows
                          if row["seed"] == seed and row["schedule"] == schedule) for seed in seeds)
        for schedule in schedules
    }
    contrasts = [paired_summary(rows, case=case, left="fair_two_then_widest", right=right, metric=metric)
                 for case, metric in (("separated", "samples"), ("rare_tail", "true_regret"))
                 for right in ("uniform", "adaptive_widest")]
    report = {
        "scope": "fresh finite-law seed holdout; no neural, natural-generation or production claim",
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "protocol": protocol, "elapsed_seconds": time.perf_counter() - start,
        "criteria": criteria, "all_predeclared_criteria_pass": all(criteria.values()),
        "family_any_prefix_coverage_failures": family_failures,
        "summary": summary, "paired_contrasts": contrasts, "records": rows,
    }
    (root / "theory_holdout_results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in (
        "elapsed_seconds", "criteria", "summary", "paired_contrasts"
    )}, indent=2))


if __name__ == "__main__":
    main()
