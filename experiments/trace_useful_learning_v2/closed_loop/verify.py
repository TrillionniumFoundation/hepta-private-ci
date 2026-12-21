"""Scalar replay of retained evidence without importing the experiment driver."""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import io
from itertools import combinations
import json
from math import comb
from math import isfinite
from pathlib import Path

H, LIMIT, Q = 16, 24, 1 << 24
DENOMINATOR = 3840


def identity(policy):
    assert set(policy) == {"schema", "generation", "weights_q24"}
    assert policy["schema"] == "closed-loop.five-bin-affine.q24.v1"
    weights = policy["weights_q24"]
    assert len(weights) == 6 and all(len(row) == 2 for row in weights)
    assert all(isinstance(v, int) and abs(v) <= 8 * Q for row in weights for v in row)
    assert all(abs(row[a] + weights[-1][a]) <= 8 * Q for row in weights[:-1] for a in range(2))
    return hashlib.sha256(json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def decisions(policy):
    identity(policy)
    w = policy["weights_q24"]
    return [int(row[1] + w[-1][1] > row[0] + w[-1][0]) for row in w[:-1]]


def read_rows(directory, entry):
    stored = (directory / entry["path"]).read_bytes()
    raw = gzip.decompress(stored)
    assert hashlib.sha256(stored).hexdigest() == entry["stored_sha256"]
    assert hashlib.sha256(raw).hexdigest() == entry["raw_sha256"]
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    assert len(rows) == entry["rows"]
    return [{k: v if k == "role" else int(v) for k, v in row.items()} for row in rows]


def check_training(rows, behavior, role, round_number, seed, cost):
    assert len(rows) == 256
    table = None if behavior is None else decisions(behavior)
    previous = None
    seen = set()
    for row in rows:
        assert row["seed"] == seed and row["role"] == role and row["round"] == round_number
        key = row["episode"], row["step"]
        assert key not in seen
        seen.add(key)
        pos, recovery = row["position"], row["recovery"]
        assert 0 <= pos < H and recovery in (0, 1) and 0 <= row["step"] < LIMIT
        mask = row["task_mask"]
        assert 0 <= mask < (1 << H) and mask.bit_count() <= 3
        if previous is None or row["episode"] != previous["episode"]:
            assert row["step"] == 0 and pos == recovery == 0
            if previous is not None:
                assert row["episode"] == previous["episode"] + 1
                assert previous["next_position"] == H or previous["step"] == LIMIT - 1
        else:
            assert row["step"] == previous["step"] + 1
            assert mask == previous["task_mask"]
            assert (pos, recovery) == (previous["next_position"], previous["next_recovery"])
        label = int(bool(recovery) or bool(mask & (1 << pos)))
        assert row["label"] == label
        action = label if table is None else table[4 if recovery else pos // 4]
        assert row["action"] == action
        expected_next = (pos + 1, 0) if action == label else (pos, 1)
        assert (row["next_position"], row["next_recovery"]) == expected_next
        previous = row
    expected_cost = {"teacher_queries": len(rows), "environment_actions": len(rows),
                     "episodes_started": len({row["episode"] for row in rows}),
                     "budget_interrupted_episodes": int(previous["next_position"] != H and previous["step"] + 1 < LIMIT),
                     "recovery_labels": sum(row["recovery"] for row in rows)}
    assert cost == expected_cost


def check_teacher_probe(policy, probe):
    # Every raw position is an instruction with probability E[k]/16=3/32.
    # A main bin covers four of sixteen positions. Flipping its action from 0
    # to 1 therefore adds (1/4)*(1-2*3/32)=13/64 to the probe error.
    rate = Fraction(3, 32) + Fraction(13, 64) * sum(decisions(policy)[:4])
    assert Fraction(probe["numerator"], probe["denominator"]) == rate
    assert probe["decimal"] == float(rate)


def solve_exact(matrix, rhs):
    """Rational Gauss-Jordan reference, independent of float64 normal solves."""
    augmented = [[Fraction(v) for v in matrix[i] + rhs[i]] for i in range(6)]
    for column in range(6):
        pivot = next(row for row in range(column, 6) if augmented[row][column])
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [v / divisor for v in augmented[column]]
        for row in range(6):
            if row != column:
                coefficient = augmented[row][column]
                augmented[row] = [a - coefficient * b for a, b in zip(augmented[row], augmented[column])]
    return [row[6:] for row in augmented]


def closed_form_episode(table, task):
    """Coalesce each main/recovery pair, independently of the step simulator."""
    used = 0
    for position in range(H):
        if used == LIMIT:
            return position, LIMIT
        wrong = table[position // 4] != int(position in task)
        if wrong and table[4] == 0:
            return position, LIMIT
        required = 1 + int(wrong)
        if used + required > LIMIT:
            return position, LIMIT
        used += required
    return H, used


def check_population(policy, rows, metrics):
    assert len(rows) == 697
    table = decisions(policy)
    by_mask = {row["task_mask"]: row for row in rows}
    assert len(by_mask) == len(rows)
    risk = success = action_cost = Fraction()
    total_actions = 0
    for k in range(4):
        for task in combinations(range(H), k):
            weight = Fraction(1, 4 * comb(H, k))
            row = by_mask[sum(1 << i for i in task)]
            pos, steps = closed_form_episode(table, task)
            numerator = 9 * (H - pos) * LIMIT + steps * H
            assert row == {"task_mask": sum(1 << i for i in task), "instructions": k,
                           "position": pos, "actions": steps, "loss_numerator": numerator}
            risk += weight * Fraction(numerator, DENOMINATOR)
            success += weight * int(pos == H)
            action_cost += weight * steps
            total_actions += steps
    old = Fraction(by_mask[0]["loss_numerator"], DENOMINATOR)
    expected = {"risk": risk, "success": success, "actions": action_cost, "old_loss": old}
    for key, value in expected.items():
        recorded = metrics[key]
        assert Fraction(recorded["numerator"], recorded["denominator"]) == value
        assert recorded["decimal"] == float(value)
    assert metrics["simulated_actions"] == total_actions
    return expected


def check_fit(rows, prior, candidate, diagnostic):
    assert candidate["generation"] == prior["generation"] + 1
    assert diagnostic["prior_digest"] == identity(prior) and diagnostic["rows"] == len(rows)
    gram = [[int(i == j) for j in range(6)] for i in range(6)]
    rhs = [[0, 0] for _ in range(6)]
    for row in rows:
        active = [4 if row["recovery"] else row["position"] // 4, 5]
        for i in active:
            rhs[i][row["label"]] += 1
            for j in active:
                gram[i][j] += 1
    residual = [[sum(gram[i][j] * candidate["weights_q24"][j][a] for j in range(6))
                 - Q * rhs[i][a] - prior["weights_q24"][i][a] for a in range(2)]
                for i in range(6)]
    assert residual == diagnostic["exact_normal_residual_q24"]
    gap = Fraction(sum(v * v for row in residual for v in row), Q * Q)
    assert gap == Fraction(diagnostic["objective_gap_bound"]["numerator"],
                           diagnostic["objective_gap_bound"]["denominator"])
    exact = solve_exact(gram, [[Q * rhs[i][a] + prior["weights_q24"][i][a]
                               for a in range(2)] for i in range(6)])
    error = [[candidate["weights_q24"][i][a] - exact[i][a] for a in range(2)] for i in range(6)]
    maximum_error = max(abs(v) for row in error for v in row)
    assert maximum_error <= Fraction(500001, 1000000)
    exact_gap = sum(residual[i][a] * error[i][a] for i in range(6) for a in range(2)) / (Q * Q)
    assert 0 <= exact_gap <= gap
    return {"maximum_parameter_error_q24_units": float(maximum_error),
            "exact_objective_gap": float(exact_gap), "residual_gap_bound": float(gap)}


def check_summary(summary, studies):
    """Bind the published summary to the independently replayed seed results."""
    methods = ("extra_expert", "learner_visited")
    if set(summary) != {"studies", "cpu_seconds", "wall_seconds", "base_success", "methods"}:
        raise ValueError("unexpected summary fields")
    if summary["studies"] != len(studies):
        raise ValueError("summary study count differs from replay")
    for key in ("cpu_seconds", "wall_seconds"):
        value = summary[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
            raise ValueError("invalid observed runtime")
    expected_base = [study["base"]["metrics"]["success"]["decimal"] for study in studies]
    if summary["base_success"] != expected_base or set(summary["methods"]) != set(methods):
        raise ValueError("summary baseline or method identities differ from replay")
    for name in methods:
        expected = {
            "success": [study["methods"][name]["metrics"]["success"]["decimal"] for study in studies],
            "accepted": sum(trial["accepted"] for study in studies for trial in study["methods"][name]["trials"]),
        }
        if summary["methods"][name] != expected:
            raise ValueError("summary method outcome differs from replay")


def main():
    if not __debug__:
        raise RuntimeError("verification requires Python assertions; do not use -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    protocol = json.loads((args.directory / "protocol.json").read_text())
    assert protocol["schema"] == "hepta.closed-loop.frozen-run.v1"
    assert protocol["statistical_alpha_spent"] == 0
    assert protocol["execution_authority"] is False and protocol["reward_authority"] is False
    assert protocol["seeds"] == list(range(620190, 620210))
    source = gzip.decompress((args.directory / "source.py.gz").read_bytes())
    assert hashlib.sha256(source).hexdigest() == protocol["source_sha256"]
    archived_protocol = gzip.decompress((args.directory / "protocol.md.gz").read_bytes())
    assert hashlib.sha256(archived_protocol).hexdigest() == protocol["protocol_sha256"]
    totals = {"studies": 0, "training_rows": 0, "candidate_gates": 0,
              "rejections_unchanged": 0, "population_tasks_replayed": 0}
    fits = []
    studies = []
    zero = {"weights_q24": [[0, 0] for _ in range(6)], "generation": 0,
            "schema": "closed-loop.five-bin-affine.q24.v1"}
    for seed in protocol["seeds"]:
        directory = args.directory / str(seed)
        study = json.loads((directory / "study.json").read_text())
        studies.append(study)
        assert study["seed"] == seed
        base = study["base"]
        base_rows = read_rows(directory, base["training"])
        check_training(base_rows, None, "base", 0, seed, base["cost"])
        fits.append(check_fit(base_rows, zero, base["policy"], base["fit"]))
        check_teacher_probe(base["policy"], base["teacher_state_error"])
        assert identity(base["policy"]) == base["digest"]
        base_metrics = check_population(base["policy"], read_rows(directory, base["population"]), base["metrics"])
        totals["training_rows"] += len(base_rows)
        totals["population_tasks_replayed"] += 697
        for method in ("extra_expert", "learner_visited"):
            state, metrics, accumulated = base["policy"], base_metrics, list(base_rows)
            outcome = study["methods"][method]
            assert len(outcome["trials"]) == 2
            for round_number, trial in enumerate(outcome["trials"], 1):
                assert trial["round"] == round_number and trial["parent"] == state
                assert trial["before"] == identity(state)
                for key, value in metrics.items():
                    assert Fraction(trial["parent_metrics"][key]["numerator"], trial["parent_metrics"][key]["denominator"]) == value
                extra = read_rows(directory, trial["training"])
                check_training(extra, None if method == "extra_expert" else state, method, round_number, seed, trial["training_cost"])
                accumulated.extend(extra)
                assert trial["training_cost"]["teacher_queries"] == len(extra)
                assert trial["training_cost"]["environment_actions"] == len(extra)
                assert trial["training_cost"]["recovery_labels"] == sum(row["recovery"] for row in extra)
                fits.append(check_fit(accumulated, state, trial["candidate"], trial["fit"]))
                candidate = check_population(trial["candidate"], read_rows(directory, trial["population"]), trial["candidate_metrics"])
                assert trial["candidate_digest"] == identity(trial["candidate"])
                accepted = metrics["risk"] - candidate["risk"] >= Fraction(1, 100) and candidate["old_loss"] <= base_metrics["old_loss"] + Fraction(1, 200)
                assert trial["accepted"] == accepted
                if accepted:
                    state, metrics = trial["candidate"], candidate
                else:
                    totals["rejections_unchanged"] += 1
                assert trial["after"] == identity(state)
                totals["candidate_gates"] += 1
                totals["population_tasks_replayed"] += 697
                totals["training_rows"] += len(extra)
            assert outcome["installed"] == state and outcome["installed_digest"] == identity(state)
            check_teacher_probe(state, outcome["teacher_state_error"])
            for key, value in metrics.items():
                assert Fraction(outcome["metrics"][key]["numerator"], outcome["metrics"][key]["denominator"]) == value
        totals["studies"] += 1
        assert study["evaluation_cost"] == {
            "population_policy_forwards": base["metrics"]["simulated_actions"] + sum(
                trial["candidate_metrics"]["simulated_actions"]
                for outcome in study["methods"].values() for trial in outcome["trials"]),
            "teacher_probe_policy_forwards": 3 * 697 * H,
            "teacher_probe_simulator_truth_labels": 3 * 697 * H,
            "training_teacher_query_calls": 256 * 5,
        }
    check_summary(json.loads((args.directory / "summary.json").read_text()), studies)
    result = {"result": "PASS", **totals, "statistical_alpha_spent": 0,
              "summary_reconciled": True,
              "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "independent_rational_solves": len(fits),
              "maximum_fit_diagnostics": {key: max(fit[key] for fit in fits) for key in fits[0]}}
    (args.directory / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
