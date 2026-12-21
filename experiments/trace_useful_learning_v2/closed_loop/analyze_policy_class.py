"""Independent recovery revision: finite policy enumeration and scalar rational fits.

Reconstructed after the cloud workspace disconnected. This is a new source
revision, not a byte-identical restoration. It imports neither run nor verify.
"""
import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import io
from itertools import combinations, product
import json
from math import comb, isfinite
import os
from pathlib import Path
import random

Q = 1 << 24
HORIZON = 16
ACTION_BUDGET = 24
BINS = 5
ROWS_PER_BATCH = 256
SEEDS = tuple(range(620190, 620210))
POLICY_SCHEMA = "closed-loop.five-bin-affine.q24.v1"
DRIVER_SHA = "156c2692236fd284fd59e702f509b3035f815c2dd7d95f64ae7e96c58ae9a914"
PROTOCOL_SHA = "6121b893103771312f59dc5a060c6b491ebb71e4da148e155f1c6e2ff3a84529"
TRAIN_FIELDS = (
    "seed", "role", "round", "episode", "step", "task_mask", "position",
    "recovery", "action", "label", "next_position", "next_recovery",
)
POP_FIELDS = ("task_mask", "instructions", "position", "actions", "loss_numerator")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def reject_duplicate_keys(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(), object_pairs_hook=reject_duplicate_keys)


def exact(value):
    require(type(value["numerator"]) is int, "noninteger numerator")
    require(type(value["denominator"]) is int and value["denominator"] > 0,
            "invalid denominator")
    answer = Fraction(value["numerator"], value["denominator"])
    require((answer.numerator, answer.denominator) ==
            (value["numerator"], value["denominator"]), "noncanonical fraction")
    if "decimal" in value:
        decimal = value["decimal"]
        require(isinstance(decimal, (int, float)) and isfinite(decimal),
                "invalid fraction decimal")
        require(abs(decimal - float(answer)) <= 1e-15, "fraction decimal mismatch")
    return answer


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal": float(value)}


def identity(policy):
    require(set(policy) == {"weights_q24", "generation", "schema"}, "policy fields")
    require(policy["schema"] == POLICY_SCHEMA, "policy schema")
    require(type(policy["generation"]) is int and policy["generation"] >= 0,
            "invalid generation")
    weights = policy["weights_q24"]
    require(len(weights) == BINS + 1 and all(len(row) == 2 for row in weights),
            "policy dimensions")
    require(all(type(v) is int and abs(v) <= 8 * Q for row in weights for v in row),
            "policy parameter bound")
    require(all(abs(weights[j][a] + weights[-1][a]) <= 8 * Q
                for j in range(BINS) for a in range(2)), "policy forward bound")
    return sha(canonical(policy))


def behavior(policy):
    identity(policy)
    weights = policy["weights_q24"]
    return tuple(int(weights[j][1] + weights[-1][1] >
                     weights[j][0] + weights[-1][0]) for j in range(BINS))


def feature_bin(position, recovery):
    return 4 if recovery else position // 4


TASKS = tuple((tuple(task), Fraction(1, 4 * comb(HORIZON, k)))
              for k in range(4) for task in combinations(range(HORIZON), k))


def rollout(bits, task):
    position = used = 0
    recovery = False
    while position < HORIZON and used < ACTION_BUDGET:
        desired = 1 if recovery or position in task else 0
        chosen = desired if bits is None else bits[feature_bin(position, recovery)]
        used += 1
        if chosen == desired:
            position += 1
            recovery = False
        else:
            recovery = True
    numerator = 9 * (HORIZON - position) * ACTION_BUDGET + used * HORIZON
    return {"task_mask": sum(1 << p for p in task), "instructions": len(task),
            "position": position, "actions": used, "loss_numerator": numerator}


def population(bits):
    rows = [rollout(bits, task) for task, _ in TASKS]
    denominator = 10 * HORIZON * ACTION_BUDGET
    values = {
        "risk": sum((w * Fraction(row["loss_numerator"], denominator)
                     for (_, w), row in zip(TASKS, rows)), Fraction()),
        "success": sum((w * int(row["position"] == HORIZON)
                        for (_, w), row in zip(TASKS, rows)), Fraction()),
        "actions": sum((w * row["actions"] for (_, w), row in zip(TASKS, rows)),
                       Fraction()),
        "old_loss": Fraction(rows[0]["loss_numerator"], denominator),
        "simulated_actions": sum(row["actions"] for row in rows),
    }
    return values, rows


def teacher_error(bits):
    return sum((weight * Fraction(sum(
        bits[position // 4] != int(position in task) for position in range(HORIZON)
    ), HORIZON) for task, weight in TASKS), Fraction())


def check_metrics(stored, calculated):
    require(set(stored) == set(calculated), "metric fields differ")
    for name, value in calculated.items():
        got = exact(stored[name]) if isinstance(value, Fraction) else stored[name]
        require(got == value, "metric mismatch: " + name)


def checked_csv(directory, metadata, filename, fields):
    require(metadata["path"] == filename and Path(filename).name == filename,
            "CSV path mismatch")
    stored = (directory / filename).read_bytes()
    require(sha(stored) == metadata["stored_sha256"], "stored CSV digest mismatch")
    raw = gzip.decompress(stored)
    require(sha(raw) == metadata["raw_sha256"], "raw CSV digest mismatch")
    reader = csv.DictReader(io.StringIO(raw.decode(), newline=""))
    require(tuple(reader.fieldnames) == fields, "CSV field schema")
    rows = []
    for row in reader:
        require(set(row) == set(fields), "CSV row fields")
        rows.append({key: value if key == "role" else int(value)
                     for key, value in row.items()})
    require(len(rows) == metadata["rows"], "CSV row count")
    return rows


def check_training(rows, cost, seed, role, round_number, bits):
    require(len(rows) == ROWS_PER_BATCH, "training query budget")
    rng = random.Random(f"closed-loop.v1:{seed}:{role}:{round_number}")
    episode = -1
    position = HORIZON
    recovery = False
    step = ACTION_BUDGET
    for row in rows:
        if position == HORIZON or step == ACTION_BUDGET:
            episode += 1
            k = rng.randrange(4)
            task = tuple(sorted(rng.sample(range(HORIZON), k)))
            mask = sum(1 << p for p in task)
            position, recovery, step = 0, False, 0
        label = int(recovery or position in task)
        action = label if bits is None else bits[feature_bin(position, recovery)]
        next_position = position + int(action == label)
        next_recovery = action != label
        wanted = dict(zip(TRAIN_FIELDS, (
            seed, role, round_number, episode, step, mask, position,
            int(recovery), action, label, next_position, int(next_recovery),
        )))
        require(row == wanted, f"training transition mismatch {seed}/{role}/{round_number}")
        position, recovery, step = next_position, next_recovery, step + 1
    expected_cost = {
        "teacher_queries": len(rows), "environment_actions": len(rows),
        "episodes_started": episode + 1,
        "budget_interrupted_episodes": int(position != HORIZON and step < ACTION_BUDGET),
        "recovery_labels": sum(row["recovery"] for row in rows),
    }
    require(cost == expected_cost, "training cost mismatch")
    return expected_cost


def check_fit(rows, prior, candidate, recorded):
    require(candidate["generation"] == prior["generation"] + 1, "fit generation")
    identity(candidate)
    require(recorded["prior_digest"] == identity(prior), "fit prior digest")
    require(recorded["rows"] == len(rows), "fit row count")
    counts = [0] * BINS
    targets = [[0, 0] for _ in range(BINS)]
    for row in rows:
        j = feature_bin(row["position"], row["recovery"])
        counts[j] += 1
        targets[j][row["label"]] += 1
    p = prior["weights_q24"]
    values = candidate["weights_q24"]
    optimum = [[Fraction(), Fraction()] for _ in range(BINS + 1)]
    residual = [[0, 0] for _ in range(BINS + 1)]
    maximum_error = Fraction()
    actual_gap = Fraction()
    for a in range(2):
        rhs = [Q * targets[j][a] + p[j][a] for j in range(BINS)]
        bias_rhs = Q * sum(t[a] for t in targets) + p[-1][a]
        numerator = Fraction(bias_rhs) - sum(
            (Fraction(counts[j] * rhs[j], counts[j] + 1) for j in range(BINS)),
            Fraction())
        denominator = 1 + sum((Fraction(n, n + 1) for n in counts), Fraction())
        optimum[-1][a] = numerator / denominator
        for j, n in enumerate(counts):
            optimum[j][a] = (rhs[j] - n * optimum[-1][a]) / (n + 1)
            residual[j][a] = (n + 1) * values[j][a] + n * values[-1][a] - rhs[j]
        residual[-1][a] = (
            sum(n * values[j][a] for j, n in enumerate(counts))
            + (len(rows) + 1) * values[-1][a] - bias_rhs)
        errors = [Fraction(values[j][a]) - optimum[j][a] for j in range(BINS + 1)]
        maximum_error = max(maximum_error, *map(abs, errors))
        actual_gap += (
            sum((n * (errors[j] + errors[-1]) ** 2
                 for j, n in enumerate(counts)), Fraction())
            + sum((e * e for e in errors), Fraction())) / (Q * Q)
    bound = Fraction(sum(v * v for row in residual for v in row), Q * Q)
    require(recorded["exact_normal_residual_q24"] == residual, "normal residual mismatch")
    require(exact(recorded["objective_gap_bound"]) == bound, "residual bound mismatch")
    require(actual_gap <= bound, "quadratic objective exceeds residual bound")
    require(maximum_error <= Fraction(500001, 1000000), "Q24 fit error")
    for name in ("wall_seconds", "cpu_seconds"):
        require(isfinite(recorded[name]) and recorded[name] >= 0, "invalid fit time")
    return {
        "rows": len(rows), "counts_by_bin": counts, "targets_by_bin": targets,
        "maximum_parameter_error_q24": rational(maximum_error),
        "exact_optimum_q24": [[rational(v) for v in row] for row in optimum],
        "exact_normal_residual_q24": residual,
        "exact_objective_gap": rational(actual_gap),
        "recorded_objective_gap_bound": rational(bound),
    }


def metric_output(metrics):
    return {key: rational(value) if isinstance(value, Fraction) else value
            for key, value in metrics.items()}


def analyze(evidence):
    manifest = read_json(evidence / "protocol.json")
    require(manifest["schema"] == "hepta.closed-loop.frozen-run.v1", "run schema")
    require(tuple(manifest["seeds"]) == SEEDS, "prespecified seeds changed")
    require(manifest["statistical_alpha_spent"] == 0, "alpha is not zero")
    require(manifest["execution_authority"] is False and manifest["reward_authority"] is False,
            "authority mismatch")
    for filename, field, pinned in (
            ("source.py.gz", "source_sha256", DRIVER_SHA),
            ("protocol.md.gz", "protocol_sha256", PROTOCOL_SHA)):
        actual = sha(gzip.decompress((evidence / filename).read_bytes()))
        require(actual == manifest[field] == pinned, "frozen input identity mismatch")
    require(sum((weight for _, weight in TASKS), Fraction()) == 1, "population mass")
    cache = {bits: population(bits) for bits in product((0, 1), repeat=BINS)}
    ranked = sorted(cache, key=lambda bits: (cache[bits][0]["risk"], bits))
    best_risk = cache[ranked[0]][0]["risk"]
    optimizers = [list(bits) for bits in ranked if cache[bits][0]["risk"] == best_risk]
    full_observation, _ = population(None)
    ranked_rows = [
        {"actions_by_bin": list(bits), "metrics": metric_output(cache[bits][0]),
         "teacher_state_error": rational(teacher_error(bits))}
        for bits in ranked
    ]
    total = {
        "studies": 0, "training_rows": 0, "population_rows": 0,
        "fits": 0, "candidate_gates": 0, "accepted": 0,
        "rejected_with_unchanged_state": 0,
        "population_policy_forwards": 0, "teacher_probe_policy_forwards": 0,
        "teacher_probe_simulator_truth_labels": 0, "training_teacher_query_calls": 0,
    }
    zero = {"weights_q24": [[0, 0] for _ in range(BINS + 1)],
            "generation": 0, "schema": POLICY_SCHEMA}
    fits = []
    study_results = []
    base_successes = []
    method_successes = {name: [] for name in ("extra_expert", "learner_visited")}
    accepts_by_method = {name: 0 for name in method_successes}
    maximum_error = Fraction()
    for seed in SEEDS:
        directory = evidence / str(seed)
        study = read_json(directory / "study.json")
        require(study["seed"] == seed, "study seed")
        base = study["base"]
        base_policy = base["policy"]
        require(base["digest"] == identity(base_policy), "base digest")
        base_rows = checked_csv(directory, base["training"], "base_training.csv.gz",
                                TRAIN_FIELDS)
        check_training(base_rows, base["cost"], seed, "base", 0, None)
        fit = check_fit(base_rows, zero, base_policy, base["fit"])
        fits.append({"seed": seed, "role": "base", "round": 0, **fit})
        maximum_error = max(maximum_error, exact(fit["maximum_parameter_error_q24"]))
        base_bits = behavior(base_policy)
        base_metrics, wanted_rows = cache[base_bits]
        base_population = checked_csv(directory, base["population"],
                                      "base_population.csv.gz", POP_FIELDS)
        require(base_population == wanted_rows, "base population mismatch")
        check_metrics(base["metrics"], base_metrics)
        require(exact(base["teacher_state_error"]) == teacher_error(base_bits),
                "base teacher probe")
        base_successes.append(float(base_metrics["success"]))
        total["training_rows"] += len(base_rows)
        total["population_rows"] += len(base_population)
        total["fits"] += 1
        study_forwards = base_metrics["simulated_actions"]
        require(set(study["methods"]) == set(method_successes), "study methods")
        result = {"seed": seed, "study_sha256": sha((directory / "study.json").read_bytes()),
                  "base_actions_by_bin": list(base_bits), "methods": {}}

        for method in method_successes:
            entry = study["methods"][method]
            require([trial["round"] for trial in entry["trials"]] == [1, 2], "rounds")
            installed = base_policy
            installed_metrics = base_metrics
            accumulated = list(base_rows)
            decisions = []
            for trial in entry["trials"]:
                round_number = trial["round"]
                require(trial["parent"] == installed, "actual parent changed")
                require(trial["before"] == identity(installed), "before identity")
                check_metrics(trial["parent_metrics"], installed_metrics)
                extra = checked_csv(directory, trial["training"],
                                    f"{method}_{round_number}_training.csv.gz", TRAIN_FIELDS)
                behavior_bits = None if method == "extra_expert" else behavior(installed)
                check_training(extra, trial["training_cost"], seed, method,
                               round_number, behavior_bits)
                accumulated.extend(extra)
                candidate = trial["candidate"]
                require(trial["candidate_digest"] == identity(candidate), "candidate identity")
                fit = check_fit(accumulated, installed, candidate, trial["fit"])
                fits.append({"seed": seed, "role": method, "round": round_number, **fit})
                maximum_error = max(maximum_error, exact(fit["maximum_parameter_error_q24"]))
                candidate_bits = behavior(candidate)
                candidate_metrics, wanted_rows = cache[candidate_bits]
                population_rows = checked_csv(
                    directory, trial["population"],
                    f"{method}_{round_number}_population.csv.gz", POP_FIELDS)
                require(population_rows == wanted_rows, "candidate population mismatch")
                check_metrics(trial["candidate_metrics"], candidate_metrics)
                accepted = (installed_metrics["risk"] - candidate_metrics["risk"] >= Fraction(1, 100)
                            and candidate_metrics["old_loss"] <=
                            base_metrics["old_loss"] + Fraction(1, 200))
                require(type(trial["accepted"]) is bool and trial["accepted"] == accepted,
                        "gate decision mismatch")
                old_identity = identity(installed)
                if accepted:
                    installed = candidate
                    installed_metrics = candidate_metrics
                require(trial["after"] == identity(installed), "installed identity after gate")
                if not accepted:
                    require(trial["after"] == old_identity, "rejection changed state")
                total["training_rows"] += len(extra)
                total["population_rows"] += len(population_rows)
                total["fits"] += 1
                total["candidate_gates"] += 1
                total["accepted"] += int(accepted)
                total["rejected_with_unchanged_state"] += int(not accepted)
                accepts_by_method[method] += int(accepted)
                study_forwards += candidate_metrics["simulated_actions"]
                decisions.append({"round": round_number, "accepted": accepted,
                                  "candidate_actions_by_bin": list(candidate_bits),
                                  "installed_actions_by_bin": list(behavior(installed))})
            require(entry["installed"] == installed, "final installed policy")
            require(entry["installed_digest"] == identity(installed), "final identity")
            check_metrics(entry["metrics"], installed_metrics)
            require(exact(entry["teacher_state_error"]) == teacher_error(behavior(installed)),
                    "final teacher probe")
            method_successes[method].append(float(installed_metrics["success"]))
            result["methods"][method] = {
                "decisions": decisions, "metrics": metric_output(installed_metrics),
                "teacher_state_error": rational(teacher_error(behavior(installed))),
                "actions_by_bin": list(behavior(installed)),
            }
        expected_cost = {
            "population_policy_forwards": study_forwards,
            "teacher_probe_policy_forwards": 3 * len(TASKS) * HORIZON,
            "teacher_probe_simulator_truth_labels": 3 * len(TASKS) * HORIZON,
            "training_teacher_query_calls": len(base_rows) * 5,
        }
        require(study["evaluation_cost"] == expected_cost, "evaluation costs mismatch")
        for key, value in expected_cost.items():
            total[key] += value
        total["studies"] += 1
        result["recomputed_evaluation_cost"] = expected_cost
        study_results.append(result)

    summary = read_json(evidence / "summary.json")
    require(summary["studies"] == len(SEEDS), "summary study count")
    require(summary["base_success"] == base_successes, "summary base success")
    require(set(summary["methods"]) == set(method_successes), "summary methods")
    for method in method_successes:
        require(summary["methods"][method]["success"] == method_successes[method],
                "summary method success")
        require(summary["methods"][method]["accepted"] == accepts_by_method[method],
                "summary accepted count")
    for name in ("wall_seconds", "cpu_seconds"):
        require(isfinite(summary[name]) and summary[name] >= 0, "invalid summary time")
    return {
        "schema": "hepta.closed-loop.independent-policy-class.recovery.v1",
        "recovery_revision": "reconstructed-v1-not-byte-identical-to-offline-original",
        "status": "PASS",
        "analysis_source_sha256": sha(Path(__file__).read_bytes()),
        "protocol_manifest_sha256": sha((evidence / "protocol.json").read_bytes()),
        "summary_sha256": sha((evidence / "summary.json").read_bytes()),
        "archived_driver_sha256": manifest["source_sha256"],
        "archived_protocol_sha256": manifest["protocol_sha256"],
        "imports_experiment_driver_or_other_verifier": False,
        "independent_fit_method": "one-hot-plus-bias scalar rational Schur elimination",
        "population_tasks": len(TASKS),
        "policy_class_size": len(cache),
        "ranked_policies": ranked_rows,
        "optimal_actions_by_bin": optimizers,
        "minimum_population_risk": rational(best_risk),
        "full_observation_expert_metrics": metric_output(full_observation),
        "minimum_class_excess_risk_over_full_observation":
            rational(best_risk - full_observation["risk"]),
        "counts": total,
        "accepted_by_method": accepts_by_method,
        "maximum_parameter_error_q24": rational(maximum_error),
        "fit_diagnostics": fits,
        "studies": study_results,
        "limitations": [
            "Specified public finite simulator and fixed five-bin representation.",
            "Only memoryless deterministic action assignments are enumerated.",
            "Exact-fit comparisons do not prove a general float64 solver error bound.",
            "No real-user, foundation-model, native-installation or reward claim.",
            "Recovery result was recomputed from supplied inputs, not inherited from cloud PASS.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = analyze(args.evidence)
    output = args.output or args.evidence / "policy_class_analysis.json"
    data = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    if output.exists():
        require(output.read_bytes() == data,
                "existing different output preserved; specify a fresh --output")
    else:
        with output.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    print(json.dumps({
        "status": result["status"], "output": str(output),
        "output_sha256": sha(output.read_bytes()),
        "analysis_source_sha256": result["analysis_source_sha256"],
        "counts": result["counts"],
        "optimal_actions_by_bin": result["optimal_actions_by_bin"],
        "minimum_population_risk": result["minimum_population_risk"],
        "maximum_parameter_error_q24": result["maximum_parameter_error_q24"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
