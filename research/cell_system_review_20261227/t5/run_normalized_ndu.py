"""Run the fixed-proposal-scale followup on new finite-model family seeds."""
import json
import math
from pathlib import Path
import resource
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "t4" / "source"))

from native_updates import S
from native_journal import JournaledNativeUpdates
from ndu_model import bellman_sensitivity, credit_gradient, evaluate, exact_checks, family, worlds

ROOT = Path(__file__).resolve().parent


def save(path, value):
    with path.open("x") as output:
        json.dump(value, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")


def score(theta, data, horizon):
    return statistics.mean(evaluate(theta, world, horizon)[0] for world in data)


def fit(seed, method, data, protocol, native, curves):
    raw = [0, 0]
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    wrong_directions, adverse_updates, objective_decreases = 0, 0, 0
    normalized_nonzero_steps = 0
    max_gradient_discrepancy = 0.0
    initial_value = score((0.0, 0.0), data, protocol["horizon"])
    for iteration in range(protocol["iterations"]):
        theta = [x / S for x in raw]
        values, gradients, references = [], [], []
        for world in data:
            value, gradient = credit_gradient(theta, world, protocol["horizon"], method)
            reference_value, reference = bellman_sensitivity(theta, world, protocol["horizon"])
            if abs(value - reference_value) > 1e-12:
                raise AssertionError("Independent objective evaluation differs")
            if abs(value) > 1 + 1e-12:
                raise AssertionError("Finite-model value bound violated")
            if method == "recursive":
                discrepancy = max(abs(gradient[i] - reference[i]) for i in range(2))
                max_gradient_discrepancy = max(max_gradient_discrepancy, discrepancy)
                if discrepancy > 1e-12 * (1 + max(map(abs, reference))):
                    raise AssertionError("Recursive gradient differs from sensitivity")
            values.append(value)
            gradients.append(gradient)
            references.append(reference)
        gradient = [statistics.mean(row[i] for row in gradients) for i in range(2)]
        reference = [statistics.mean(row[i] for row in references) for i in range(2)]
        raw_gradient = list(gradient)
        scale = max(map(abs, gradient))
        if scale:
            gradient = [value / scale for value in gradient]
            normalized_nonzero_steps += 1
        if any(not math.isfinite(value) or abs(value) > 1 for value in gradient):
            raise AssertionError("Invalid normalized direction")
        dot = sum(gradient[i] * reference[i] for i in range(2))
        wrong_directions += dot < 0
        # NativeUpdates minimizes its argument. Negation produces NDU ascent.
        delta = [native.delta(-value) for value in gradient]
        bound = protocol["parameter_bound_q32"]
        updated = [max(-bound, min(bound, raw[i] + delta[i])) for i in range(2)]
        actual_dot = sum(reference[i] * (updated[i] - raw[i]) / S for i in range(2))
        adverse_updates += actual_dot < 0
        after_value = score([x / S for x in updated], data, protocol["horizon"])
        observed_change = after_value - statistics.mean(values)
        objective_decreases += observed_change < -1e-12
        curves.write(json.dumps({"seed": seed, "method": method, "iteration": iteration,
            "parameters_q32": raw, "ndu_before_update": statistics.mean(values),
            "raw_gradient": raw_gradient, "normalization_scale": scale,
            "gradient": gradient, "reference_gradient": reference,
            "ndu_after_update": after_value, "observed_training_change": observed_change,
            "gradient_dot_reference": dot, "native_wrapper_input": [-x for x in gradient],
            "native_delta_q32": delta, "next_parameters_q32": updated,
            "reference_dot_actual_update": actual_dot}, sort_keys=True, allow_nan=False) + "\n")
        raw = updated
    final = [x / S for x in raw]
    final_value = score(final, data, protocol["horizon"])
    return {"seed": seed, "method": method, "parameters_q32": raw, "parameters": final,
            "initial_training_ndu": initial_value, "final_training_ndu": final_value,
            "gradient_wrong_directions": wrong_directions,
            "actual_adverse_first_order_updates": adverse_updates,
            "actual_training_objective_decreases": objective_decreases,
            "normalized_nonzero_steps": normalized_nonzero_steps,
            "max_recursive_sensitivity_discrepancy": max_gradient_discrepancy
                if method == "recursive" else None,
            "logical_counts": {"method_world_evaluations": len(data) * protocol["iterations"],
                "independent_sensitivity_world_evaluations": len(data) * protocol["iterations"],
                "initial_and_final_world_scores": 2 * len(data),
                "after_update_world_scores": len(data) * protocol["iterations"],
                "native_updates": 2 * protocol["iterations"], "horizon": protocol["horizon"]},
            "training_cpu_seconds_including_reference": time.process_time() - start_cpu,
            "training_wall_seconds_including_reference": time.perf_counter() - start_wall}


def main():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    output = Path.cwd() / "results"
    output.mkdir(exist_ok=False)
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    save(output / "CHILD_ENVIRONMENT.json", {"python": sys.version,
         "limits": {key: list(resource.getrlimit(getattr(resource, key))) for key in
                    ("RLIMIT_CORE", "RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")}})
    save(output / "EXACT_CHECKS.json", exact_checks())
    specs = {seed: family(seed) for seed in protocol["replicate_seeds"]}
    training = {seed: worlds(specs[seed], seed + protocol["training_seed_offset"],
                            protocol["training_worlds"]) for seed in protocol["replicate_seeds"]}
    save(output / "TRAINING_INPUTS.json", {"families": specs, "worlds": training})
    fits = []
    native = JournaledNativeUpdates(protocol, output / "NATIVE_CALLS.jsonl")
    try:
        with (output / "TRAINING_CURVES.jsonl").open("x") as curves:
            for seed in protocol["replicate_seeds"]:
                for method in protocol["methods"]:
                    fits.append(fit(seed, method, training[seed], protocol, native, curves))
                curves.flush()
        save(output / "FIT_RESULTS.json", fits)
        save(output / "NATIVE_RECEIPT.json", native.receipt())
    finally:
        native.close()
    # All policies are frozen before these development assessment worlds exist.
    assessment = {seed: worlds(specs[seed], seed + protocol["assessment_seed_offset"],
                              protocol["assessment_worlds"]) for seed in protocol["replicate_seeds"]}
    save(output / "ASSESSMENT_INPUTS.json", assessment)
    rows = []
    for seed in protocol["replicate_seeds"]:
        initial = score((0.0, 0.0), assessment[seed], protocol["horizon"])
        row = {"seed": seed, "gamma": specs[seed]["gamma"], "initial_ndu": initial, "methods": {}}
        for fitted in fits:
            if fitted["seed"] == seed:
                value = score(fitted["parameters"], assessment[seed], protocol["horizon"])
                row["methods"][fitted["method"]] = {"ndu": value, "gain_over_initial": value - initial}
        rows.append(row)
    summaries = {}
    for method in protocol["methods"]:
        selected = [row for row in fits if row["method"] == method]
        differences = [row["methods"][method]["gain_over_initial"] for row in rows]
        summaries[method] = {"mean_assessment_ndu": statistics.mean(row["methods"][method]["ndu"] for row in rows),
            "mean_gain_over_initial": statistics.mean(differences),
            "worst_gain_over_initial": min(differences),
            "improved_families": sum(x > 0 for x in differences),
            "worsened_families": sum(x < 0 for x in differences),
            "equal_families": sum(x == 0 for x in differences),
            "gradient_wrong_directions": sum(x["gradient_wrong_directions"] for x in selected),
            "actual_adverse_first_order_updates": sum(x["actual_adverse_first_order_updates"] for x in selected),
            "actual_training_objective_decreases": sum(x["actual_training_objective_decreases"] for x in selected),
            "normalized_nonzero_steps": sum(x["normalized_nonzero_steps"] for x in selected),
            "training_cpu_seconds_including_reference": sum(x["training_cpu_seconds_including_reference"] for x in selected),
            "training_wall_seconds_including_reference": sum(x["training_wall_seconds_including_reference"] for x in selected)}
    comparisons = {}
    for method in protocol["methods"]:
        if method == "recursive":
            continue
        gaps = [row["methods"]["recursive"]["ndu"] - row["methods"][method]["ndu"] for row in rows]
        comparisons[method] = {"mean_recursive_minus_other": statistics.mean(gaps),
            "worst_recursive_minus_other": min(gaps), "recursive_wins": sum(x > 0 for x in gaps),
            "recursive_losses": sum(x < 0 for x in gaps), "ties": sum(x == 0 for x in gaps)}
    record = {"schema": "hepta.cell.ndu-credit-T5-results.v1", "protocol": protocol["id"],
        "scope": protocol["scope"], "families": rows, "methods": summaries,
        "paired_comparisons": comparisons, "all_fits_completed_before_assessment_generation": True,
        "independent_data_custody": False, "true_model_known": True,
        "new_agentd_acknowledgements": 0, "production_nonlinear_ndu_registered": False,
        "native_forward_or_gradient": False, "full_lifecycle_net_benefit_claimed": False,
        "native": json.loads((output / "NATIVE_RECEIPT.json").read_text()),
        "total_child_cpu_seconds": time.process_time() - start_cpu,
        "total_child_wall_seconds": time.perf_counter() - start_wall}
    save(output / "RESULT.json", record)
    print(json.dumps({"methods": summaries, "paired_comparisons": comparisons,
                      "native": record["native"]}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
