"""One predeclared three-arm interior-curvature mechanism experiment."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import time

from interior_worlds import catalog, worlds
from rules import fit, summarize, score, subtract
from native_journal import JournaledNativeUpdates
from interval_model import fixed_checks

ROOT = Path(__file__).resolve().parent


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def validate(protocol):
    if protocol["replicate_seeds"] != list(range(277001, 277025)):
        raise ValueError("Unexpected frozen seeds")
    if protocol["methods"] != ["fixed_unconditional", "fixed_monotone_gate", "monotone_backtracking"]:
        raise ValueError("Unexpected arms")
    if protocol["family_catalog_order"] != {
        "absolute_center_numerators": [9, 27, 53], "signs": [-1, 1],
        "q_denominators": [64, 32], "gamma_binary64": [-0.125, -0.15],
        "nested_order": ["absolute_center_numerator", "sign", "q_denominator", "gamma"],
    }:
        raise ValueError("Unexpected catalog")
    fields = ["horizon", "training_worlds", "assessment_worlds", "max_candidate_proposals_per_fit",
              "initial_step_q32", "delta_bound_q32", "minimum_step_q32", "parameter_bound_q32",
              "maximum_native_calls", "training_seed_offset", "assessment_seed_offset",
              "center_denominator", "jitter_denominator"]
    expected = [10, 12, 32, 48, 134217728, 134217728, 1, 3865470566, 6912,
                19000000, 57000000, 128, 1024]
    if [protocol[name] for name in fields] != expected or protocol["initial_parameters_q32"] != [0, 0]:
        raise ValueError("Unexpected model or numerical budgets")
    if protocol["jitter_numerators"] != [-1, 0, 1]:
        raise ValueError("Unexpected jitter distribution")
    rule = protocol["adaptive_acceptance"]
    if Fraction(rule["armijo_fraction_numerator"], rule["armijo_fraction_denominator"]) != Fraction(1, 4):
        raise ValueError("Unexpected Armijo coefficient")
    if Fraction(rule["strict_improvement_floor_decimal"]) != Fraction(1, 10**12):
        raise ValueError("Unexpected utility floor")


def main():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    validate(protocol)
    output = Path.cwd() / "results"
    output.mkdir(exist_ok=False)
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    save(output / "CHILD_ENVIRONMENT.json", {
        "python": sys.version,
        "launch_mode_label": os.environ.get("HEPTA_T7_LAUNCH_MODE", "direct-local-process"),
        "provider_identity_source": "External owned router lifecycle when run in the cloud",
        "limits": {name: list(resource.getrlimit(getattr(resource, name)))
                   for name in ("RLIMIT_CORE", "RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
    })
    save(output / "INTERVAL_CHECKS.json", fixed_checks())
    specs = catalog(protocol)
    training = {seed: worlds(spec, seed + protocol["training_seed_offset"],
                            protocol["training_worlds"], protocol)
                for seed, spec in specs.items()}
    save(output / "TRAINING_INPUTS.json", {"families": specs, "worlds": training,
                                           "unconditional_catalog_generation": True})
    native_config = {"learning_rate_q32": protocol["initial_step_q32"],
                     "delta_bound_q32": protocol["delta_bound_q32"],
                     "gradient_absolute_limit": protocol["gradient_absolute_limit"],
                     "native_image_sha256": protocol["native_image_sha256"]}
    native = JournaledNativeUpdates(native_config, output / "NATIVE_CALLS.jsonl")
    fits = []
    try:
        with (output / "CANDIDATE_CURVES.jsonl").open("x") as curves, (output / "FIT_RESULTS.jsonl").open("x") as completed:
            for index, seed in enumerate(protocol["replicate_seeds"]):
                arms = protocol["methods"]
                offset = index % len(arms)
                for arm in arms[offset:] + arms[:offset]:
                    fitted = fit("constructed_interior_families", seed, arm, training[seed],
                                 protocol, native, curves)
                    completed.write(json.dumps(fitted, sort_keys=True, allow_nan=False) + "\n")
                    completed.flush()
                    os.fsync(completed.fileno())
                    fits.append(fitted)
        if native.calls > protocol["maximum_native_calls"] or native.calls != sum(f["native_calls"] for f in fits):
            raise AssertionError("Native accounting or budget mismatch")
        save(output / "FIT_RESULTS.json", fits)
        save(output / "NATIVE_RECEIPT.json", native.receipt())
    finally:
        native.close()

    # Assessment is first generated only after all fits and their receipt exist.
    save(output / "PREASSESSMENT_BARRIER.json", {
        "completed_fits": len(fits), "expected_fits": 72,
        "files": {name: hashlib.sha256((output / name).read_bytes()).hexdigest()
                  for name in ("FIT_RESULTS.json", "FIT_RESULTS.jsonl", "NATIVE_RECEIPT.json", "TRAINING_INPUTS.json",
                               "CANDIDATE_CURVES.jsonl", "NATIVE_CALLS.jsonl")},
        "assessment_generated": False,
    })
    assessment = {seed: worlds(spec, seed + protocol["assessment_seed_offset"],
                              protocol["assessment_worlds"], protocol)
                  for seed, spec in specs.items()}
    save(output / "ASSESSMENT_INPUTS.json", assessment)
    summarize_result(protocol, output, specs, fits, assessment, start_cpu, start_wall)


def summarize_result(protocol, output, specs, fits, assessment, start_cpu, start_wall):
    by_key = {(row["seed"], row["arm"]): row for row in fits}
    curves = [json.loads(line) for line in (output / "CANDIDATE_CURVES.jsonl").read_text().splitlines()]
    rows = []
    for seed in protocol["replicate_seeds"]:
        initial = score([0, 0], assessment[seed], protocol["horizon"])
        row = {"seed": seed, "catalog": specs[seed], "initial_assessment_ndu": initial, "arms": {}}
        for arm in protocol["methods"]:
            fitted = by_key[seed, arm]
            value = score(fitted["parameters_q32"], assessment[seed], protocol["horizon"])
            row["arms"][arm] = {"assessment_ndu": value, "assessment_gain": value - initial}
        adaptive, fixed = by_key[seed, "monotone_backtracking"], by_key[seed, "fixed_monotone_gate"]
        difference = subtract(adaptive["final_interval"]["utility"], fixed["final_interval"]["utility"])
        history = [c for c in curves if c["seed"] == seed and c["arm"] == "monotone_backtracking"]
        first_reject = next((c for c in history if not c["accepted"]), None)
        activated = first_reject is not None and any(
            c["accepted"] and c["candidate_index"] > first_reject["candidate_index"]
            and c["step_q32"] < first_reject["step_q32"] for c in history)
        row["adaptive_minus_fixed_gate_training_interval"] = difference
        row["adaptation_activated"] = activated
        row["mechanism_qualified"] = activated and difference[0] > 0
        rows.append(row)
    summaries = {}
    for arm in protocol["methods"]:
        selected = [f for f in fits if f["arm"] == arm]
        gains = [row["arms"][arm]["assessment_gain"] for row in rows]
        summaries[arm] = {**summarize(selected),
                          "mean_assessment_ndu": statistics.mean(row["arms"][arm]["assessment_ndu"] for row in rows),
                          "mean_assessment_gain": statistics.mean(gains), "worst_assessment_gain": min(gains),
                          "improved_families": sum(g > 0 for g in gains),
                          "worsened_families": sum(g < 0 for g in gains), "equal_families": sum(g == 0 for g in gains)}
    contrasts = {}
    for control in ("fixed_monotone_gate", "fixed_unconditional"):
        gaps = [row["arms"]["monotone_backtracking"]["assessment_ndu"]
                - row["arms"][control]["assessment_ndu"] for row in rows]
        contrasts[control] = {"mean": statistics.mean(gaps), "worst": min(gaps),
                              "wins": sum(g > 0 for g in gaps), "losses": sum(g < 0 for g in gaps),
                              "ties": sum(g == 0 for g in gaps)}
    result = {"schema": "hepta.cell.ndu-T7-results.v1", "protocol": protocol["id"],
              "scope": protocol["scope"], "families": rows, "arms": summaries,
              "adaptive_minus_control_assessment": contrasts,
              "adaptation_activated_families": sum(r["adaptation_activated"] for r in rows),
              "mechanism_qualified_families": sum(r["mechanism_qualified"] for r in rows),
              "all_fits_completed_before_assessment_generation": True,
              "independent_data_custody": False, "true_model_known": True,
              "native": json.loads((output / "NATIVE_RECEIPT.json").read_text()),
              "maximum_native_calls": protocol["maximum_native_calls"],
              "additional_assessment_world_scores": 24 * 32 * 4,
              "total_child_cpu_seconds": time.process_time() - start_cpu,
              "total_child_wall_seconds": time.perf_counter() - start_wall,
              **protocol["production_claims"]}
    save(output / "RESULT.json", result)
    print(json.dumps({k: result[k] for k in ("arms", "adaptive_minus_control_assessment",
                                            "adaptation_activated_families", "mechanism_qualified_families", "native")},
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
