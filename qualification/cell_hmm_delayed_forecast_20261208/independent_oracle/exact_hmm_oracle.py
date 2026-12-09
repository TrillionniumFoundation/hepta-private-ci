"""Exact fixed HMM joint enumeration; no Model, RNG, training or hyperparameter search."""

import csv
import hashlib
import itertools
import json
import math
import platform
import time
from fractions import Fraction
from pathlib import Path


Q = Fraction(1, 8)
ETA = Fraction(1, 4)
T = 8
DIRECTORY = Path(__file__).resolve().parent


def ratio(value):
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal": float(value)}


def main():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    rows = []
    total_mass = Fraction(0)
    bayes_error = Fraction(0)
    last_error = Fraction(0)
    bayes_brier = Fraction(0)
    last_brier = Fraction(0)
    disagreement_mass = Fraction(0)
    bayes_nll_terms, last_nll_terms = [], []
    memory_advantage_nll_terms, nll_advantage_second_moment_terms = [], []
    history_probability_sq = Fraction(0)

    for history in itertools.product((0, 1), repeat=T):
        joint = [Fraction(1, 2), Fraction(1, 2)]
        for ordinal, observation in enumerate(history):
            joint = [mass * ((1 - ETA) if state == observation else ETA)
                     for state, mass in enumerate(joint)]
            if ordinal < T - 1:
                joint = [joint[0] * (1 - Q) + joint[1] * Q,
                         joint[0] * Q + joint[1] * (1 - Q)]
        # Predict the unobserved state Z_(T+1), not the current observed Z_T.
        future = [joint[0] * (1 - Q) + joint[1] * Q,
                  joint[0] * Q + joint[1] * (1 - Q)]
        mass = sum(future)
        assert mass == sum(joint) and mass > 0
        p1 = future[1] / mass
        last_conditional_error = Q * (1 - ETA) + (1 - Q) * ETA
        memoryless_p1 = (1 - last_conditional_error) if history[-1] else last_conditional_error
        predicted_class = int(p1 >= Fraction(1, 2))
        memoryless_class = history[-1]
        if predicted_class != memoryless_class:
            disagreement_mass += mass
        bayes_error += min(future)
        last_error += future[1 - memoryless_class]
        bayes_brier += mass * p1 * (1 - p1)
        last_brier += future[0] * memoryless_p1**2 + future[1] * (1 - memoryless_p1)**2
        for state in (0, 1):
            oracle_probability = float(p1 if state else 1 - p1)
            last_probability = float(memoryless_p1 if state else 1 - memoryless_p1)
            oracle_loss = -math.log(oracle_probability)
            last_loss = -math.log(last_probability)
            actual_mass = float(future[state])
            bayes_nll_terms.append(actual_mass * oracle_loss)
            last_nll_terms.append(actual_mass * last_loss)
            advantage = last_loss - oracle_loss
            memory_advantage_nll_terms.append(actual_mass * advantage)
            nll_advantage_second_moment_terms.append(actual_mass * advantage * advantage)
        history_probability_sq += mass * mass
        total_mass += mass
        rows.append({"history": "".join(str(bit) for bit in history),
                     "joint_z9_0_numerator": future[0].numerator,
                     "joint_z9_0_denominator": future[0].denominator,
                     "joint_z9_1_numerator": future[1].numerator,
                     "joint_z9_1_denominator": future[1].denominator,
                     "history_mass": float(mass), "posterior_z9_1": float(p1),
                     "posterior_numerator": p1.numerator, "posterior_denominator": p1.denominator,
                     "memoryless_p_z9_1": float(memoryless_p1),
                     "bayes_class": predicted_class, "memoryless_class": memoryless_class})

    assert total_mass == 1
    assert last_error == Fraction(5, 16)
    assert last_brier == Fraction(55, 256)
    assert bayes_error < last_error and bayes_brier < last_brier
    assert len(rows) == 256
    by_history = {row["history"]: row for row in rows}
    for row in rows:
        opposite = "".join("1" if bit == "0" else "0" for bit in row["history"])
        other = by_history[opposite]
        assert row["joint_z9_0_numerator"] == other["joint_z9_1_numerator"]
        assert row["joint_z9_0_denominator"] == other["joint_z9_1_denominator"]
        assert Fraction(row["posterior_numerator"], row["posterior_denominator"]) + Fraction(other["posterior_numerator"], other["posterior_denominator"]) == 1
    witness = by_history["11111110"]
    assert witness["bayes_class"] == 1 and witness["memoryless_class"] == 0
    bayes_nll = math.fsum(bayes_nll_terms)
    last_nll = math.fsum(last_nll_terms)
    advantage = math.fsum(memory_advantage_nll_terms)
    advantage_variance = math.fsum(nll_advantage_second_moment_terms) - advantage**2
    assert abs(last_nll - (-5 / 16 * math.log(5 / 16) - 11 / 16 * math.log(11 / 16))) < 1e-15
    assert last_nll > bayes_nll

    csv_path = DIRECTORY / "all_256_histories.csv"
    with csv_path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    result = {"schema": "hepta.fixed-hmm.exact-enumeration.v1", "passed": True,
              "fixed_configuration": {"q": ratio(Q), "observation_flip": ratio(ETA), "history_length": T,
                                      "initial_state_probability_one": ratio(Fraction(1, 2)),
                                      "target": "unobserved future Z9 after observations Y1..Y8",
                                      "independent_episodes": True},
              "history_count": len(rows), "exact_joint_mass": ratio(total_mass),
              "bayes": {"classification_error": ratio(bayes_error),
                        "binary_brier": ratio(bayes_brier), "expected_nll_nats": bayes_nll},
              "memoryless_last_observation": {"classification_error": ratio(last_error),
                                             "binary_brier": ratio(last_brier), "expected_nll_nats": last_nll},
              "oracle_advantage": {"classification_error_reduction": ratio(last_error - bayes_error),
                                   "binary_brier_reduction": ratio(last_brier - bayes_brier),
                                   "expected_nll_reduction_nats": advantage,
                                   "per_episode_paired_nll_difference_variance": advantage_variance,
                                   "ideal_oracle_paired_nll_mean_sd_for_64_iid_episodes": math.sqrt(advantage_variance / 64),
                                   "scope": "Exact fixed population and hypothetical iid evaluation sampling; not a measured learned-model gain, power guarantee, or confidence interval."},
              "classifier_disagreement_probability": ratio(disagreement_mass),
              "opposite_last_observation_witness": witness,
              "history_collision_probability": ratio(history_probability_sq),
              "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "method": "Fraction arithmetic for joint, posterior, classification and Brier; math.log/fsum only for entropy and sampling variance.",
              "model_imports": 0, "model_calls": 0, "optimizer_steps": 0, "rng_draws": 0,
              "hyperparameter_configurations": 1, "new_independent_tasks": 0,
              "observed_cost": {"wall_s": time.perf_counter() - start_wall, "cpu_s": time.process_time() - start_cpu},
              "environment": {"python": platform.python_version()},
              "limits": ["Known stationary generative model; no unknown drift or action intervention.",
                         "Bayes filter knows q and noise; reference ceiling, not a trained equal-information competitor.",
                         "History reuse is expected in a finite discrete task and does not by itself imply data leakage.",
                         "One fixed synthetic family; does not establish production forecasting, agent usefulness or RSI."]}
    (DIRECTORY / "EXACT_ORACLE.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": True, "histories": 256,
                      "bayes_error": float(bayes_error), "last_error": float(last_error),
                      "bayes_nll": bayes_nll, "last_nll": last_nll,
                      "bayes_advantage_nats": advantage,
                      "paired_mean_sd_64": math.sqrt(advantage_variance / 64),
                      "witness_history": witness["history"], "witness_p_z9_1": witness["posterior_z9_1"],
                      "model_calls": 0}))


if __name__ == "__main__":
    main()
