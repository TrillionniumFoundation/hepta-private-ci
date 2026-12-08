"""Exact finite harmonic-control state abstraction checks; no neural execution."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import platform


STATES = tuple((group, variant) for group in range(2) for variant in range(2))
ACTIONS = ("action-a", "action-b")


def harmonic(probabilities, values):
    if any(p < 0 for p in probabilities) or sum(probabilities) != 1:
        raise ValueError("A complete probability law is required")
    if any(p and v <= 0 for p, v in zip(probabilities, values, strict=True)):
        raise ValueError("Positive values on the full support are required")
    return 1 / sum(p / v for p, v in zip(probabilities, values, strict=True) if p)


def make_models(horizon, delta=F(0), margin=F(1, 40), split=F(1, 3)):
    """Keep all laws explicit. Delta changes only abstract-block probabilities."""
    full, abstract = [], []
    for step in range(horizon):
        fine, coarse = {}, {}
        for group in range(2):
            coarse[group] = {"stop": 1 + F(group, 8), "actions": {}}
            for variant in range(2):
                fine[group, variant] = {"stop": 1 + F(group, 8), "actions": {}}
            for index, action in enumerate(ACTIONS):
                sign = 1 if index == 0 else -1
                base = F(2 + group, 5) + sign * margin
                coarse[group]["actions"][action] = {
                    "instant": F(1, 2),
                    "beta": F(1, 2),
                    "next": {0: 1 - base, 1: base},
                }
                for variant in range(2):
                    probability = base + sign * (2 * variant - 1) * delta
                    within = split if (variant + step) % 2 == 0 else 1 - split
                    transitions = {
                        (next_group, next_variant): (
                            probability if next_group else 1 - probability
                        )
                        * (within if next_variant else 1 - within)
                        for next_group, next_variant in STATES
                    }
                    fine[group, variant]["actions"][action] = {
                        "instant": F(1, 2),
                        "beta": F(1, 2),
                        "next": transitions,
                    }
        full.append(fine)
        abstract.append(coarse)
    return (
        full,
        abstract,
        {s: F(1 + s[0]) for s in STATES},
        {g: F(1 + g) for g in range(2)},
    )


def solve(stages, terminal, forced=None):
    values, policies = [None] * (len(stages) + 1), [None] * len(stages)
    values[-1] = dict(terminal)
    for step in reversed(range(len(stages))):
        values[step], policies[step] = {}, {}
        for state, record in stages[step].items():
            options = {"STOP": record["stop"]}
            for action, item in record["actions"].items():
                following = list(item["next"])
                h = harmonic(
                    list(item["next"].values()),
                    [values[step + 1][s] for s in following],
                )
                options[action] = item["instant"] + item["beta"] * h
            action = (
                forced[step][state]
                if forced is not None
                else max(sorted(options), key=options.get)
            )
            policies[step][state], values[step][state] = action, options[action]
    return values, policies


def check_structure(full, abstract, terminal, coarse_terminal, exact):
    for state in STATES:
        if terminal[state] != coarse_terminal[state[0]]:
            raise ValueError("Terminal utility differs inside an encoder block")
    largest_tv = F(0)
    for fine, coarse in zip(full, abstract, strict=True):
        for state, row in fine.items():
            other = coarse[state[0]]
            if row["stop"] != other["stop"] or set(row["actions"]) != set(
                other["actions"]
            ):
                raise ValueError("STOP or feasible actions were lost by the encoder")
            for action, item in row["actions"].items():
                reference = other["actions"][action]
                if (item["instant"], item["beta"]) != (
                    reference["instant"],
                    reference["beta"],
                ):
                    raise ValueError(
                        "Recursive profile differs inside an encoder block"
                    )
                pushed = {
                    g: sum(p for s, p in item["next"].items() if s[0] == g)
                    for g in range(2)
                }
                tv = sum(abs(pushed[g] - reference["next"][g]) for g in range(2)) / 2
                largest_tv = max(largest_tv, tv)
                if exact and tv:
                    raise ValueError(
                        "Controlled next-state law differs inside an encoder block"
                    )
    return largest_tv


def run():
    exact_models = exact_state_equalities = 0
    for horizon in range(1, 9):
        for margin in (F(0), F(1, 40), F(1, 20), F(1, 10)):
            for split in (F(0), F(1, 3), F(2, 3), F(1)):
                full, coarse, terminal, coarse_terminal = make_models(
                    horizon, margin=margin, split=split
                )
                assert (
                    check_structure(full, coarse, terminal, coarse_terminal, True) == 0
                )
                values, _ = solve(full, terminal)
                reduced, policy = solve(coarse, coarse_terminal)
                lifted = [{s: row[s[0]] for s in STATES} for row in policy]
                fixed, _ = solve(full, terminal, lifted)
                for step, row in enumerate(values):
                    for state in STATES:
                        assert (
                            row[state] == reduced[step][state[0]] == fixed[step][state]
                        )
                        exact_state_equalities += 1
                exact_models += 1
    negative = []
    for corruption in ("kernel", "actions", "stop", "terminal", "instant", "beta"):
        full, coarse, terminal, coarse_terminal = make_models(2)
        row = full[0][0, 1]
        if corruption == "kernel":
            row["actions"]["action-a"]["next"][(0, 0)] -= F(1, 100)
            row["actions"]["action-a"]["next"][(1, 0)] += F(1, 100)
        elif corruption == "actions":
            del row["actions"]["action-b"]
        elif corruption == "stop":
            row["stop"] += F(1, 100)
        elif corruption == "terminal":
            terminal[0, 1] += F(1, 100)
        else:
            row["actions"]["action-a"][corruption] += F(1, 100)
        try:
            check_structure(full, coarse, terminal, coarse_terminal, True)
        except ValueError as error:
            negative.append({"corruption": corruption, "rejected": str(error)})
        else:
            raise AssertionError("An information-losing abstraction was accepted")
    approximate = []
    for horizon in (1, 2, 4, 8):
        for delta in (F(1, 20), F(1, 10), F(1, 5)):
            full, coarse, terminal, coarse_terminal = make_models(horizon, delta=delta)
            actual_tv = check_structure(full, coarse, terminal, coarse_terminal, False)
            assert actual_tv == delta
            optimal, _ = solve(full, terminal)
            reduced, policy = solve(coarse, coarse_terminal)
            lifted = [{s: row[s[0]] for s in STATES} for row in policy]
            fixed, _ = solve(full, terminal, lifted)
            local_epsilon = math.log1p(float(delta / (1 + delta)))
            kappa = F(2, 3)
            value_bound = local_epsilon * float(sum(kappa**n for n in range(horizon)))
            max_error = max(
                abs(math.log(float(optimal[0][s] / reduced[0][s[0]]))) for s in STATES
            )
            max_fixed_error = max(
                abs(math.log(float(fixed[0][s] / reduced[0][s[0]]))) for s in STATES
            )
            regret = max(math.log(float(optimal[0][s] / fixed[0][s])) for s in STATES)
            assert max_error <= value_bound + 1e-14
            assert max_fixed_error <= value_bound + 1e-14
            assert regret <= 2 * value_bound + 1e-14
            approximate.append(
                {
                    "horizon": horizon,
                    "tv": str(delta),
                    "exact_worst_value_ratio": str(
                        max(optimal[0][s] / fixed[0][s] for s in STATES)
                    ),
                    "observed_log_regret": regret,
                    "proved_log_regret_bound": 2 * value_bound,
                    "observed_log_value_error": max_error,
                    "observed_fixed_policy_log_error": max_fixed_error,
                    "proved_log_value_bound": value_bound,
                }
            )
    full_information = F(2)
    collapsed = harmonic((F(1, 2), F(1, 2)), (F(1), F(2)))
    randomized_collapsed = []
    for weight in (F(n, 100) for n in range(101)):
        match = F(1, 2) * weight + F(1, 2) * (1 - weight)
        assert harmonic((match, 1 - match), (F(2), F(1))) == collapsed
        randomized_collapsed.append(str(weight))
    assert collapsed == F(4, 3) and full_information - collapsed == F(2, 3)
    return {
        "schema": "hepta.harmonic.encoder-state-reference.v1",
        "exact_models": exact_models,
        "exact_state_and_lifted_policy_equalities": exact_state_equalities,
        "negative_admissions": negative,
        "approximate_models": approximate,
        "colliding_input_counterexample": {
            "full_information_H": str(full_information),
            "best_encoded_only_H": str(collapsed),
            "absolute_loss": str(full_information - collapsed),
            "randomized_policy_weights_checked": len(randomized_collapsed),
        },
        "all_dynamic_programming_values_exact_rational": True,
        "log_comparisons_binary64_tolerance": 1e-14,
        "neural_calls": 0,
        "random_draws": 0,
        "optimizer_updates": 0,
        "actual_encoder_sufficiency_claimed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["runtime"] = {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
    }
    output = Path(args.output)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
    print(
        json.dumps(
            {
                "status": "passed",
                "exact_models": result["exact_models"],
                "approximate_models": len(result["approximate_models"]),
                "output": str(output),
            }
        )
    )


if __name__ == "__main__":
    main()
