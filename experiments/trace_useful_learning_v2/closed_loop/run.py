"""Frozen finite-MDP comparison of teacher paths and learner-visited feedback."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from fractions import Fraction
import gzip
import hashlib
import io
from itertools import combinations
import json
from math import comb
from pathlib import Path
import random
import time

import numpy as np
from threadpoolctl import threadpool_limits

HORIZON = 16
BUDGET = 24
FEATURES = 5
Q24 = 1 << 24
LABELS = 256
SEEDS = tuple(range(620190, 620210))
LOSS_DENOMINATOR = 10 * HORIZON * BUDGET


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class Policy:
    weights: tuple[tuple[int, int], ...]
    generation: int

    def action(self, position, recovery):
        row = self.weights[FEATURES - 1 if recovery else position // 4]
        bias = self.weights[-1]
        return int(row[1] + bias[1] > row[0] + bias[0])

    def encoded(self):
        return {"weights_q24": self.weights, "generation": self.generation,
                "schema": "closed-loop.five-bin-affine.q24.v1"}

    def identity(self):
        return digest(self.encoded())


def zero_policy():
    return Policy(tuple((0, 0) for _ in range(FEATURES + 1)), 0)


def required_action(task, position, recovery):
    return int(recovery or position in task)


def teacher_query(task, position, recovery):
    """One supervised training query; the synthetic expert knows the raw task."""
    return required_action(task, position, recovery)


def advance(task, position, recovery, action):
    if position >= HORIZON or action not in (0, 1):
        raise ValueError("invalid transition")
    if action == required_action(task, position, recovery):
        return position + 1, False
    return position, True


def all_tasks():
    for size in range(4):
        for task in combinations(range(HORIZON), size):
            yield task


def loss_numerator(position, actions):
    return 9 * (HORIZON - position) * BUDGET + actions * HORIZON


def episode(policy, task):
    position, recovery, actions = 0, False, 0
    while position < HORIZON and actions < BUDGET:
        action = required_action(task, position, recovery) if policy is None else policy.action(position, recovery)
        position, recovery = advance(task, position, recovery, action)
        actions += 1
    return position, actions, loss_numerator(position, actions)


def collect(seed, role, round_number, policy, label_budget=LABELS):
    rng = random.Random(f"closed-loop.v1:{seed}:{role}:{round_number}")
    rows, episode_id, interrupted = [], 0, 0
    while len(rows) < label_budget:
        size = rng.randrange(4)
        task = tuple(sorted(rng.sample(range(HORIZON), size)))
        mask = sum(1 << i for i in task)
        position, recovery = 0, False
        for step in range(BUDGET):
            if position == HORIZON:
                break
            if policy is None:
                label = teacher_query(task, position, recovery)
                action = label
            else:
                action = policy.action(position, recovery)
                label = teacher_query(task, position, recovery)
            next_position, next_recovery = advance(task, position, recovery, action)
            rows.append({"seed": seed, "role": role, "round": round_number,
                         "episode": episode_id, "step": step, "task_mask": mask,
                         "position": position, "recovery": int(recovery),
                         "action": action, "label": label,
                         "next_position": next_position, "next_recovery": int(next_recovery)})
            position, recovery = next_position, next_recovery
            if len(rows) == label_budget:
                interrupted += int(position != HORIZON and step + 1 < BUDGET)
                break
        episode_id += 1
    return rows, {"teacher_queries": len(rows), "environment_actions": len(rows),
                  "episodes_started": episode_id, "budget_interrupted_episodes": interrupted,
                  "recovery_labels": sum(row["recovery"] for row in rows)}


def fit(rows, prior):
    started, cpu_started = time.perf_counter(), time.process_time()
    x = np.zeros((len(rows), FEATURES + 1), dtype=np.int64)
    y = np.zeros((len(rows), 2), dtype=np.int64)
    for i, row in enumerate(rows):
        x[i, FEATURES - 1 if row["recovery"] else row["position"] // 4] = 1
        x[i, -1] = 1
        y[i, row["label"]] = 1
    a = x.T @ x + np.eye(FEATURES + 1, dtype=np.int64)
    rhs = x.T @ y
    prior_q24 = np.asarray(prior.weights, dtype=np.int64)
    solution = np.linalg.solve(a, rhs + prior_q24 / Q24)
    scaled = solution * Q24
    rounded = np.where(scaled >= 0, np.floor(scaled + 0.5), np.ceil(scaled - 0.5)).astype(np.int64)
    if np.abs(rounded).max() > 8 * Q24:
        raise ValueError("head parameter bound")
    residual = a.astype(object) @ rounded.astype(object) - (rhs.astype(object) * Q24 + prior_q24)
    gap = Fraction(sum(int(value) ** 2 for value in residual.flat), Q24 ** 2)
    candidate = Policy(tuple(tuple(int(v) for v in row) for row in rounded), prior.generation + 1)
    scores = rounded[:-1] + rounded[-1]
    if np.abs(scores).max() > 8 * Q24:
        raise ValueError("head forward bound")
    diagnostics = {"rows": len(rows), "prior_digest": prior.identity(),
                   "exact_normal_residual_q24": [[int(v) for v in row] for row in residual],
                   "objective_gap_bound": {"numerator": gap.numerator, "denominator": gap.denominator},
                   "wall_seconds": time.perf_counter() - started,
                   "cpu_seconds": time.process_time() - cpu_started}
    return candidate, diagnostics


def evaluate(policy):
    risk, success, actions = Fraction(), Fraction(), Fraction()
    records = []
    for task in all_tasks():
        weight = Fraction(1, 4 * comb(HORIZON, len(task)))
        position, steps, loss = episode(policy, task)
        risk += weight * Fraction(loss, LOSS_DENOMINATOR)
        success += weight * int(position == HORIZON)
        actions += weight * steps
        records.append({"task_mask": sum(1 << i for i in task), "instructions": len(task),
                        "position": position, "actions": steps, "loss_numerator": loss})
    assert len(records) == 697
    return {"risk": risk, "success": success, "actions": actions,
            "old_loss": Fraction(records[0]["loss_numerator"], LOSS_DENOMINATOR),
            "simulated_actions": sum(row["actions"] for row in records)}, records


def metric_json(metrics):
    return {key: {"numerator": value.numerator, "denominator": value.denominator,
                  "decimal": float(value)} if isinstance(value, Fraction) else value
            for key, value in metrics.items()}


def teacher_probe(policy):
    rate = Fraction()
    for task in all_tasks():
        mistakes = sum(policy.action(position, False) != required_action(task, position, False)
                       for position in range(HORIZON))
        rate += Fraction(mistakes, HORIZON * 4 * comb(HORIZON, len(task)))
    return {"numerator": rate.numerator, "denominator": rate.denominator, "decimal": float(rate)}


def write_csv(path, rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    raw = buffer.getvalue().encode()
    stored = gzip.compress(raw, mtime=0)
    if len(stored) > 512000:
        raise ValueError("evidence blob exceeds repository bound")
    path.write_bytes(stored)
    return {"path": path.name, "rows": len(rows), "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "stored_sha256": hashlib.sha256(stored).hexdigest()}


def run_seed(seed, output):
    started, cpu_started = time.perf_counter(), time.process_time()
    directory = output / str(seed)
    directory.mkdir()
    base_rows, base_cost = collect(seed, "base", 0, None)
    base, base_fit = fit(base_rows, zero_policy())
    base_metrics, base_scores = evaluate(base)
    base_training = write_csv(directory / "base_training.csv.gz", base_rows)
    base_population = write_csv(directory / "base_population.csv.gz", base_scores)
    study = {"seed": seed, "base": {"policy": base.encoded(), "digest": base.identity(),
             "cost": base_cost, "fit": base_fit, "metrics": metric_json(base_metrics),
             "training": base_training, "population": base_population,
             "teacher_state_error": teacher_probe(base)}, "methods": {}}
    for method in ("extra_expert", "learner_visited"):
        installed, installed_metrics = base, base_metrics
        rows, trials = list(base_rows), []
        for round_number in (1, 2):
            behavior = None if method == "extra_expert" else installed
            extra, cost = collect(seed, method, round_number, behavior)
            rows.extend(extra)
            before = installed.identity()
            candidate, fit_cost = fit(rows, installed)
            candidate_metrics, candidate_scores = evaluate(candidate)
            accepted = (installed_metrics["risk"] - candidate_metrics["risk"] >= Fraction(1, 100)
                        and candidate_metrics["old_loss"] <= base_metrics["old_loss"] + Fraction(1, 200))
            trial = {"round": round_number, "before": before,
                     "parent": installed.encoded(), "parent_metrics": metric_json(installed_metrics),
                     "candidate": candidate.encoded(), "candidate_digest": candidate.identity(),
                     "candidate_metrics": metric_json(candidate_metrics), "accepted": accepted,
                     "training_cost": cost, "fit": fit_cost,
                     "training": write_csv(directory / f"{method}_{round_number}_training.csv.gz", extra),
                     "population": write_csv(directory / f"{method}_{round_number}_population.csv.gz", candidate_scores)}
            if accepted:
                installed, installed_metrics = candidate, candidate_metrics
            trial["after"] = installed.identity()
            assert accepted or trial["after"] == before
            trials.append(trial)
        study["methods"][method] = {"trials": trials, "installed": installed.encoded(),
            "installed_digest": installed.identity(), "metrics": metric_json(installed_metrics),
            "teacher_state_error": teacher_probe(installed)}
    study["wall_seconds"] = time.perf_counter() - started
    study["cpu_seconds"] = time.process_time() - cpu_started
    study["evaluation_cost"] = {
        "population_policy_forwards": base_metrics["simulated_actions"] + sum(
            trial["candidate_metrics"]["simulated_actions"]
            for method in study["methods"].values() for trial in method["trials"]),
        "teacher_probe_policy_forwards": 3 * 697 * HORIZON,
        "teacher_probe_simulator_truth_labels": 3 * 697 * HORIZON,
        "training_teacher_query_calls": LABELS * 5,
    }
    (directory / "study.json").write_text(json.dumps(study, indent=2) + "\n")
    return study


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    manifest = {"schema": "hepta.closed-loop.frozen-run.v1", "seeds": SEEDS,
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "protocol_sha256": hashlib.sha256(source.with_name("PROTOCOL.md").read_bytes()).hexdigest(),
                "numpy": np.__version__, "statistical_alpha_spent": 0,
                "execution_authority": False, "reward_authority": False}
    (args.output / "protocol.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (args.output / "source.py.gz").write_bytes(gzip.compress(source.read_bytes(), mtime=0))
    (args.output / "protocol.md.gz").write_bytes(
        gzip.compress(source.with_name("PROTOCOL.md").read_bytes(), mtime=0))
    start, cpu_start = time.perf_counter(), time.process_time()
    with threadpool_limits(limits=1):
        studies = [run_seed(seed, args.output) for seed in SEEDS]
    summary = {"studies": len(studies), "cpu_seconds": time.process_time() - cpu_start,
               "wall_seconds": time.perf_counter() - start,
               "base_success": [study["base"]["metrics"]["success"]["decimal"] for study in studies],
               "methods": {name: {"success": [study["methods"][name]["metrics"]["success"]["decimal"] for study in studies],
                                  "accepted": sum(trial["accepted"] for study in studies for trial in study["methods"][name]["trials"])}
                           for name in ("extra_expert", "learner_visited")}}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
