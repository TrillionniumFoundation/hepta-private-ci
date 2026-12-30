"""Independent verification and cost breakdown of the frozen R17 cloud output."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import statistics

import numpy as np

from run import HERE, defaults


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "performance_analysis.json")
    args = parser.parse_args()
    result_path = args.results / "results.json"
    recorded = json.loads(result_path.read_text())
    check(recorded["completed_mode"] == "full", "incomplete experiment")
    manifest = json.loads((HERE / "FROZEN_IMPLEMENTATION.json").read_text())["files"]
    for name, expected in recorded["metadata"]["source_sha256"].items():
        actual = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
        check(actual == expected == manifest[name], "source identity differs: " + name)
    _, _, _, expected_dir = defaults()
    frozen = {}
    for width in [1, 8, 64, 256]:
        path = expected_dir / f"predictions-{width}-q24_exact.npz"
        check(hashlib.sha256(path.read_bytes()).hexdigest() == manifest["expected/" + path.name], "old archive differs")
        with np.load(path, allow_pickle=False) as data:
            frozen[width] = {key: data[key].copy() for key in data.files}
    expected_order = []
    for width in [1, 8, 64, 256]:
        expected_order += [f"semantic-w{width}-{arm}-r0" for arm in ["q24_i64", "q24_exact_blas"]]
    rng = random.Random(17014)
    for width in [8, 256]:
        for repeat in range(3):
            arms = ["r16_q24", "q24_i64", "q24_exact_blas", "float_resolve"]
            rng.shuffle(arms)
            expected_order += [f"timing-w{width}-{arm}-r{repeat}" for arm in arms]
    runs = recorded["semantic_replays"] + recorded["timing_runs"]
    check([row["identity"] for row in runs] == expected_order, "missing/reordered run")
    array_elements = arrays_checked = 0
    for row in runs:
        path = args.results / (row["identity"] + ".npz")
        check(hashlib.sha256(path.read_bytes()).hexdigest() == row["archive_sha256"], "run archive differs")
        with np.load(path, allow_pickle=False) as archive:
            expected_keys = ["predictions"] if row["arm"] == "float_resolve" else ["predictions", "proposals", "statuses"]
            check(sorted(archive.files) == sorted(expected_keys), "run array keys differ")
            for key in expected_keys:
                old_key = "float_resolve" if row["arm"] == "float_resolve" else key
                check(np.array_equal(archive[key], frozen[row["width"]][old_key]), "array differs: " + row["identity"] + "/" + key)
                digest_key = {"predictions": "prediction_sha256", "proposals": "proposal_sha256", "statuses": "status_sha256"}[key]
                check(hashlib.sha256(archive[key].tobytes()).hexdigest() == row[digest_key], "array digest differs")
                array_elements += archive[key].size
                arrays_checked += 1
            if row["arm"] != "float_resolve":
                check(int((archive["predictions"] < 0).sum()) == row["abstained_rows"], "refusal count differs")
                check(sum(row["cost_ns"].values()) + row["measured_other_cpu_ns"] == row["cpu_ns"], "unaccounted measured CPU")
                check(row["rebuild_checks"] == 88, "missing exact state reconstruction")
        check(not any(row["differences_from_frozen"].values()), "recorded semantic discrepancy")
        if row["arm"] == "q24_i64":
            check(row["branch_counts"].get("conditional_blas_products", 0) == 0, "primary arm used conditional backend")
        elif row["arm"] == "q24_exact_blas":
            check(row["branch_counts"]["conditional_blas_products"] > 0, "conditional branch unexercised")
    summary = {}
    for width in [8, 256]:
        chosen = [row for row in recorded["timing_runs"] if row["width"] == width]
        medians = {arm: statistics.median(row["cpu_ns"] for row in chosen if row["arm"] == arm)
                   for arm in ["r16_q24", "q24_i64", "q24_exact_blas", "float_resolve"]}
        check(medians == recorded["summary"][str(width)]["cpu_median_ns"], "median differs")
        details = {}
        for arm in medians:
            arm_runs = [row for row in chosen if row["arm"] == arm]
            median_run = sorted(arm_runs, key=lambda row: row["cpu_ns"])[1]
            details[arm] = dict(cpu_samples_ns=[row["cpu_ns"] for row in arm_runs],
                                wall_samples_ns=[row["wall_ns"] for row in arm_runs], median_cpu_ns=medians[arm],
                                ratio_to_float=medians[arm] / medians["float_resolve"])
            if arm != "float_resolve":
                costs = median_run["cost_ns"]
                categories = dict(state=costs["integer_state_update_ns"], recurrence=costs["recurrence_update_ns"],
                                  witness=costs["candidate_witness_ns"] + costs["fallback_witness_ns"],
                                  decision=costs["candidate_decision_ns"] + costs["fallback_decision_ns"],
                                  fallback_solve=costs["fallback_solve_ns"], other=median_run["measured_other_cpu_ns"])
                details[arm].update(median_cpu_run=median_run["identity"], costs_ns=categories,
                                    cost_fractions={key: value / median_run["cpu_ns"] for key, value in categories.items()},
                                    preserved_state_recurrence_over_float=(categories["state"] + categories["recurrence"]) / medians["float_resolve"],
                                    maximum_speedup_if_recurrence_free=median_run["cpu_ns"] / (median_run["cpu_ns"] - categories["recurrence"]))
        summary[str(width)] = details
    output = dict(schema="hepta-r17-independent-output-verification-v1",
                  results_sha256=hashlib.sha256(result_path.read_bytes()).hexdigest(),
                  semantic_replays=8, timing_runs=24, arrays_checked=arrays_checked,
                  array_elements_checked=array_elements, array_differences=0,
                  random_order_matches=True, online_cost_sums_match=True, primary_conditional_blas_calls=0,
                  source_identities_verified=True, exact_state_rebuilds=88 * 26,
                  summary=summary, scope="same-host implementation evidence; no BP/generalization advantage")
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in output.items() if key != "summary"}, sort_keys=True))


if __name__ == "__main__":
    main()
