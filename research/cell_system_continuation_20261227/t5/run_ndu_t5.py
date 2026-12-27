"""Run raw and equal-step credit arms on frozen, newly generated families."""
from contextlib import ExitStack
import json
import math
from pathlib import Path
import random
import resource
import statistics
import sys
import time

from native_journal import JournaledNativeUpdates
from native_updates import S
from ndu_model import bellman_sensitivity, credit_gradient, evaluate, exact_checks, family, worlds
from optimizer_control import controlled_gradient, native_protocol, require_equal_step, unclamped_ascent_q32

ROOT = Path(__file__).resolve().parent


def save(path, value):
    with path.open("x") as out:
        json.dump(value, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def score(theta, data, horizon):
    return statistics.mean(evaluate(theta, world, horizon)[0] for world in data)


def fit(seed, method, optimizer, data, protocol, native, curves):
    raw = [0, 0]
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    counters = {name: 0 for name in ("wrong_directions", "adverse_updates", "delta_clipped_components",
                                    "parameter_projected_components", "zero_gradients")}
    step_norms, max_discrepancy = [], 0.0
    initial_value = score((0.0, 0.0), data, protocol["horizon"])
    rate = protocol["optimizers"][optimizer]["learning_rate_q32"]
    for iteration in range(protocol["iterations"]):
        theta = [x / S for x in raw]
        values, gradients, references = [], [], []
        for world in data:
            value, gradient = credit_gradient(theta, world, protocol["horizon"], method)
            reference_value, reference = bellman_sensitivity(theta, world, protocol["horizon"])
            if abs(value - reference_value) > 1e-12 or abs(value) > 1 + 1e-12:
                raise AssertionError("Independent value or finite-model bound differs")
            if method == "recursive":
                discrepancy = max(abs(gradient[i] - reference[i]) for i in range(2))
                max_discrepancy = max(max_discrepancy, discrepancy)
                if discrepancy > 1e-12 * (1 + max(map(abs, reference))):
                    raise AssertionError("Recursive gradient differs from independent sensitivity")
            values.append(value); gradients.append(gradient); references.append(reference)
        gradient = [statistics.mean(row[i] for row in gradients) for i in range(2)]
        reference = [statistics.mean(row[i] for row in references) for i in range(2)]
        if max(map(abs, gradient)) > protocol["gradient_absolute_limit"]:
            raise AssertionError("Unnormalized model gradient exceeds bound")
        controlled, gradient_norm = controlled_gradient(gradient, optimizer)
        counters["zero_gradients"] += gradient_norm == 0
        dot = sum(gradient[i] * reference[i] for i in range(2))
        counters["wrong_directions"] += dot < 0
        delta = [native.delta(-value) for value in controlled]
        unclamped = [unclamped_ascent_q32(value, rate) for value in controlled]
        clipped = sum(unclamped[i] != delta[i] for i in range(2))
        bound = protocol["parameter_bound_q32"]
        updated = [max(-bound, min(bound, raw[i] + delta[i])) for i in range(2)]
        projected = sum(updated[i] != raw[i] + delta[i] for i in range(2))
        actual = [(updated[i] - raw[i]) / S for i in range(2)]
        step_norm = math.hypot(*actual)
        if optimizer == "l2_normalized":
            require_equal_step(delta, rate, protocol["step_norm_tolerance_q32_units"], gradient_norm == 0)
            if clipped or projected:
                raise AssertionError("Normalized arm lost its declared equal-step control")
        counters["delta_clipped_components"] += clipped
        counters["parameter_projected_components"] += projected
        actual_dot = sum(reference[i] * actual[i] for i in range(2))
        counters["adverse_updates"] += actual_dot < 0
        step_norms.append(step_norm)
        curves.write(json.dumps({"seed": seed, "method": method, "optimizer": optimizer,
            "iteration": iteration, "parameters_q32": raw, "ndu_before_update": statistics.mean(values),
            "gradient": gradient, "gradient_l2": gradient_norm, "controlled_gradient": controlled,
            "reference_gradient": reference, "gradient_dot_reference": dot,
            "learning_rate_q32": rate, "native_wrapper_input": [-x for x in controlled],
            "native_delta_q32": delta, "next_parameters_q32": updated,
            "actual_step_l2": step_norm, "delta_clipped_components": clipped,
            "parameter_projected_components": projected, "reference_dot_actual_update": actual_dot,
            "same_point_first_order_optimum_at_actual_step_norm": math.hypot(*reference) * step_norm},
            sort_keys=True, allow_nan=False) + "\n")
        raw = updated
    final = [x / S for x in raw]
    return {"seed": seed, "method": method, "optimizer": optimizer,
        "parameters_q32": raw, "parameters": final, "initial_training_ndu": initial_value,
        "final_training_ndu": score(final, data, protocol["horizon"]), "counts": counters,
        "actual_step_l2": {"min": min(step_norms), "max": max(step_norms), "mean": statistics.mean(step_norms)},
        "max_recursive_sensitivity_discrepancy": max_discrepancy if method == "recursive" else None,
        "logical_counts": {"method_world_evaluations": len(data) * protocol["iterations"],
            "independent_sensitivity_world_evaluations": len(data) * protocol["iterations"],
            "initial_and_final_world_scores": 2 * len(data), "native_updates": 2 * protocol["iterations"]},
        "training_cpu_seconds_including_reference": time.process_time() - start_cpu,
        "training_wall_seconds_including_reference": time.perf_counter() - start_wall}


def paired_summary(rows, optimizer, other, config):
    gaps = [row["scores"][optimizer]["recursive"]["ndu"] - row["scores"][optimizer][other]["ndu"] for row in rows]
    strata = [[gaps[i] for i, row in enumerate(rows) if row["gamma"] == gamma]
              for gamma in sorted({row["gamma"] for row in rows})]
    rng = random.Random(config["seed"])
    bootstrap = sorted(statistics.mean([rng.choice(group) for group in strata for _ in group])
                       for _ in range(config["replicates"]))
    def percentile(q):
        index = q * (len(bootstrap) - 1)
        left = int(index)
        return bootstrap[left] + (bootstrap[min(left + 1, len(bootstrap) - 1)] - bootstrap[left]) * (index - left)
    return {"mean_recursive_minus_other": statistics.mean(gaps),
        "median_recursive_minus_other": statistics.median(gaps), "worst_recursive_minus_other": min(gaps),
        "recursive_wins": sum(x > 0 for x in gaps), "recursive_losses": sum(x < 0 for x in gaps),
        "ties": sum(x == 0 for x in gaps), "paired_stratified_percentile_95": [percentile(.025), percentile(.975)]}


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
    training = {seed: worlds(specs[seed], seed + protocol["training_seed_offset"], protocol["training_worlds"])
                for seed in protocol["replicate_seeds"]}
    save(output / "TRAINING_INPUTS.json", {"families": specs, "worlds": training})
    fits = []
    with ExitStack() as cleanup:
        natives = {}
        for optimizer in protocol["optimizer_order"]:
            natives[optimizer] = JournaledNativeUpdates(native_protocol(protocol, optimizer),
                                                        output / ("NATIVE_CALLS." + optimizer + ".jsonl"))
            cleanup.callback(natives[optimizer].close)
        with (output / "TRAINING_CURVES.jsonl").open("x") as curves:
            for seed in protocol["replicate_seeds"]:
                for optimizer in protocol["optimizer_order"]:
                    for method in protocol["methods"]:
                        fits.append(fit(seed, method, optimizer, training[seed], protocol, natives[optimizer], curves))
                curves.flush()
        receipts = {optimizer: native.receipt() for optimizer, native in natives.items()}
        if len(fits) != protocol["expected_fits"] or sum(x["calls"] for x in receipts.values()) != protocol["expected_native_calls"]:
            raise AssertionError("Incomplete fit or actual native call count")
        save(output / "FIT_RESULTS.json", fits)
        save(output / "NATIVE_RECEIPT.json", receipts)
    assessment = {seed: worlds(specs[seed], seed + protocol["assessment_seed_offset"], protocol["assessment_worlds"])
                  for seed in protocol["replicate_seeds"]}
    save(output / "ASSESSMENT_INPUTS.json", assessment)
    rows = []
    for seed in protocol["replicate_seeds"]:
        initial = score((0.0, 0.0), assessment[seed], protocol["horizon"])
        row = {"seed": seed, "gamma": specs[seed]["gamma"], "initial_ndu": initial,
               "scores": {optimizer: {} for optimizer in protocol["optimizer_order"]}}
        for fitted in fits:
            if fitted["seed"] == seed:
                value = score(fitted["parameters"], assessment[seed], protocol["horizon"])
                row["scores"][fitted["optimizer"]][fitted["method"]] = {"ndu": value, "gain_over_initial": value - initial}
        rows.append(row)
    summaries, comparisons = {}, {}
    for optimizer in protocol["optimizer_order"]:
        summaries[optimizer], comparisons[optimizer] = {}, {}
        for method in protocol["methods"]:
            selected = [x for x in fits if x["optimizer"] == optimizer and x["method"] == method]
            gains = [row["scores"][optimizer][method]["gain_over_initial"] for row in rows]
            summaries[optimizer][method] = {"mean_assessment_ndu": statistics.mean(row["scores"][optimizer][method]["ndu"] for row in rows),
                "mean_gain_over_initial": statistics.mean(gains), "worst_gain_over_initial": min(gains),
                "improved_families": sum(x > 0 for x in gains), "worsened_families": sum(x < 0 for x in gains),
                "counts": {key: sum(x["counts"][key] for x in selected) for key in selected[0]["counts"]},
                "training_cpu_seconds_including_reference": sum(x["training_cpu_seconds_including_reference"] for x in selected),
                "training_wall_seconds_including_reference": sum(x["training_wall_seconds_including_reference"] for x in selected)}
            if method != "recursive":
                comparisons[optimizer][method] = paired_summary(rows, optimizer, method, protocol["bootstrap"])
    record = {"schema": "hepta.cell.ndu-credit-T5-results.v1", "protocol": protocol["id"], "scope": protocol["scope"],
        "families": rows, "methods": summaries, "paired_comparisons": comparisons,
        "primary_endpoint": comparisons["l2_normalized"]["unit"],
        "all_fits_completed_before_assessment_generation": True, "independent_data_custody": False,
        "true_model_known": True, "new_agentd_acknowledgements": 0, "production_nonlinear_ndu_registered": False,
        "native_forward_or_gradient": False, "full_lifecycle_net_benefit_claimed": False, "native": receipts,
        "total_child_cpu_seconds": time.process_time() - start_cpu, "total_child_wall_seconds": time.perf_counter() - start_wall}
    save(output / "RESULT.json", record)
    print(json.dumps({"methods": summaries, "paired_comparisons": comparisons, "native": receipts}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
