"""Exact finite enumerations and explicit assumption counterexamples; no model fit."""

from dataclasses import replace
from fractions import Fraction
from functools import cache
from itertools import product
from math import comb
from pathlib import Path
import argparse
import hashlib
import json
import platform
import time

from paired_promotion_math import Plan, budget, conservative_pair, evaluate, fraction_json, tail


@cache
def exact_tail(a, b):
    return tail(a, b)


def enumerate_iid():
    scenarios = 0
    worst = {}
    for alpha in (Fraction(1, 20), Fraction(1, 40), Fraction(1, 160)):
        maximum = Fraction(0)
        witness = None
        for n in range(1, 25):
            for plus in range(9):
                for minus in range(plus, 9 - plus):
                    zero = 8 - plus - minus
                    accepted = total = 0
                    for a in range(n + 1):
                        for b in range(n - a + 1):
                            multiplicity = comb(n, a) * comb(n - a, b)
                            mass = multiplicity * plus**a * minus**b * zero**(n - a - b)
                            total += mass
                            if exact_tail(a, b) <= alpha:
                                accepted += mass
                    assert total == 8**n
                    error = Fraction(accepted, total)
                    assert error <= alpha, (n, plus, minus, error, alpha)
                    if error > maximum:
                        maximum, witness = error, [n, plus, minus]
                    scenarios += 1
        worst[str(alpha)] = {"max_error": fraction_json(maximum),
                             "n_plus_eighths_minus_eighths": witness}
    return {"scenarios": scenarios, "worst_on_finite_grid": worst,
            "all_distributions_proved_by_symbolic_argument_not_this_finite_grid": True}


def enumerate_missing():
    cases = 0
    for n in range(1, 5):
        for truth in product(((0, 0), (0, 1), (1, 0), (1, 1)), repeat=n):
            a = sum(c > p for c, p in truth)
            b = sum(c < p for c, p in truth)
            full = exact_tail(a, b)
            for erased in range(1 << (2 * n)):
                completed = []
                for i, pair in enumerate(truth):
                    values = ["unobserved" if erased & (1 << (2*i+j)) else
                              ("success" if value else "failure")
                              for j, value in enumerate(pair)]
                    completed.append(conservative_pair(*values))
                ca = sum(c > p for c, p in completed)
                cb = sum(c < p for c, p in completed)
                assert exact_tail(ca, cb) >= full
                cases += 1
    return {"true_outcomes_and_all_selective_erasure_patterns": cases,
            "maximum_episode_count_enumerated": 4, "monotonicity_violations": 0}


def prefix_error(n, alpha):
    # Count all 2**n fair paths exactly, absorbing any prefix rejected by fixed-N p.
    alive = {0: 1}
    rejected_full_length_paths = 0
    for length in range(1, n + 1):
        following = {}
        for wins, count in alive.items():
            for new_wins in (wins, wins + 1):
                if exact_tail(new_wins, length - new_wins) <= alpha:
                    rejected_full_length_paths += count * 2**(n - length)
                else:
                    following[new_wins] = following.get(new_wins, 0) + count
        alive = following
    assert sum(alive.values()) + rejected_full_length_paths == 2**n
    return Fraction(rejected_full_length_paths, 2**n)


def qualify_contract():
    plan = Plan(Fraction(1, 20), 1, 1, 0, "a"*64, "b"*64, "c"*64, "d"*64,
                tuple(f"original-slot-{i}" for i in range(16)))
    rows = [{"episode_id": x, "candidate": "success", "parent": "failure"}
            for x in plan.episode_ids]
    passed = evaluate(plan, rows)
    assert passed["statistical_condition_passed"] and not passed["authorized_promotion"]
    missing = evaluate(plan, rows[:8])
    assert missing["unknown_slots"] == 8 and not missing["statistical_condition_passed"]
    negative_cases = [
        (replace(plan, global_update=True), rows),
        (replace(plan, comparisons=0), rows),
        (replace(plan, comparison_slot=1), rows),
        (replace(plan, sampling_design="fixed-strata-8-plus-8"), rows),
        (replace(plan, episode_ids=("same", "same")), []),
        (replace(plan, candidate_sha256="b"*64), rows),
        (plan, rows + [rows[0]]),
        (plan, [{"episode_id": "new-retry-id", "candidate": "success", "parent": "failure"}]),
        (plan, [{"episode_id": plan.episode_ids[0], "candidate": True, "parent": "failure"}]),
    ]
    for bad_plan, bad_rows in negative_cases:
        try:
            evaluate(bad_plan, bad_rows)
        except ValueError:
            continue
        raise AssertionError("invalid contract accepted")
    return {"complete_16_wins": passed, "eight_unobserved": missing,
            "invalid_contracts_refused": len(negative_cases)}


def counterexamples():
    alpha = Fraction(1, 40)
    copied_p = exact_tail(16, 0)
    copied_error = Fraction(1, 2)
    hidden_error = Fraction(sum(comb(16, a) for a in range(17)
                               if exact_tail(a, 0) <= alpha), 2**16)
    prefix = prefix_error(64, alpha)
    assert copied_p <= alpha < copied_error and hidden_error > alpha and prefix > alpha
    return {"copied_one_fair_sign_16_times": {"naive_p": fraction_json(copied_p),
                                             "actual_false_accept_probability": fraction_json(copied_error)},
            "drop_negative_slots_from_16_iid_fair_pairs": fraction_json(hidden_error),
            "peek_each_prefix_through_64_without_correction": fraction_json(prefix),
            "nominal_alpha": fraction_json(alpha),
            "distribution_shift": {"validation_delta": "1/2", "deployment_delta": "-1/2"},
            "counterexamples_are_synthetic_not_observed_chain_exploits": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    intent = {"schema": "hepta.promotion-math-qualification-intent.v1", "python": platform.python_version(),
              "models_encoder_native_calls": 0, "new_training_or_semantic_samples": 0,
              "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                (Path(__file__), Path(__file__).with_name("paired_promotion_math.py"))}}
    (args.output / "INTENT.json").write_text(json.dumps(intent, indent=2) + "\n")
    try:
        result = {"iid": enumerate_iid(), "missing": enumerate_missing(),
                  "contract": qualify_contract(), "counterexamples": counterexamples()}
        allocated = sum((budget(Fraction(1, 20), t, 1) for t in range(1, 10001)), Fraction(0))
        assert allocated == Fraction(1, 20) * Fraction(10000, 10001)
        result["first_10000_global_update_budgets"] = fraction_json(allocated)
        result["all_tests_passed"] = True
    except BaseException as error:
        result = {"all_tests_passed": False, "error": repr(error)}
        raise
    finally:
        result["wall_seconds"] = time.perf_counter() - wall
        result["cpu_seconds"] = time.process_time() - cpu
        (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
