"""Audit original scalar decisions and metadata; no fit, Jacobian or NPZ read."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import time

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "common_step_evidence_v1"
ROOT = EVIDENCE / "functional_K20_common_joint_finite_steps_v1"
ARCHIVE = EVIDENCE / "functional_K20_common_joint_finite_steps_complete_v1"
COMMON = HERE / "common_protection_evidence_v1"
COMMIT = "cefc098330bd2ba0c09fda65053cf9eebaeffe23"
ALPHAS = [0.5, 0.25, 0.125, 0.0625, 0.03125]
NAMES = ["J", "view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]
CACHE, READS = {}, {}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw(path):
    path = Path(path)
    if path not in CACHE:
        require(path.suffix != ".npz" and not path.is_symlink(), "metadata only")
        value = path.read_bytes()
        CACHE[path] = value
        READS[str(path.relative_to(HERE))] = {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    return CACHE[path]


def load(path):
    return json.loads(raw(path))


def same(a, b):
    require(struct.pack("<d", a) == struct.pack("<d", b), "original FP64 scalar identity")


def six(value):
    risk = value["risk_per_view_family"]
    return [value["J"], risk[0][0], risk[0][1], risk[1][0], risk[1][1], value["mesh"]]


def metrics(value):
    return {key: value[key] for key in ("J", "data", "mesh", "ridge", "risk_per_view_family", "risk_per_family")}


def checkpoint(directory, event, point, pins):
    manifest = load(directory / "MANIFEST.json")
    intent = load(directory / "INTENT.json")
    record = load(directory / "RECORD.json")
    receipt = event["checkpoint"]
    require(receipt["directory"] == directory.name and hashlib.sha256(raw(directory / "MANIFEST.json")).hexdigest() == receipt["manifest_sha256"], "actual checkpoint receipt")
    require(intent["point"] == point and intent["source_commit"] == COMMIT, "same original endpoint and source")
    require(manifest["intent_sha256"] == receipt["intent_sha256"], "same original intent")
    require(set(manifest["members"]) == {"INTENT.json", "RECORD.json", "ARRAYS.npz"}, "complete checkpoint members")
    for name, pin in manifest["members"].items():
        key = str((directory / name).relative_to(EVIDENCE))
        require({"size": pin["bytes"], "sha256": pin["sha256"], "name": key} == pins[key], "complete full-artifact member commitment")
        if name != "ARRAYS.npz":
            require(len(raw(directory / name)) == pin["bytes"] and hashlib.sha256(raw(directory / name)).hexdigest() == pin["sha256"], "actual metadata member bytes")
    expected = {key: value for key, value in event.items() if key not in ("checkpoint", "cost_including_checkpoint")}
    require(record["record"] == expected, "event equals the full original RECORD")
    descriptors = record["array_index"]
    require(len({item["key"] for item in descriptors}) == len(descriptors), "unique complete returned array descriptors")
    for item in descriptors:
        width = {"float64": 8, "int64": 8, "int32": 4}[item["dtype"]]
        require(math.prod(item["shape"]) * width == item["bytes"] and len(item["raw_sha256"]) == 64, "full original array descriptor")
    return len(descriptors), sum(item["bytes"] for item in descriptors)


def main():
    began, cpu = time.perf_counter(), time.process_time()
    index = load(ARCHIVE / "INDEX.json")
    require(hashlib.sha256(raw(ARCHIVE / "INDEX.json")).hexdigest() == "652372c3393f010bbd91301fbc2906cb343da58a3756d69631a415ca6d28ddd0", "independent full index")
    pins = {item["name"]: item for item in index["members"]}
    require(len(pins) == len(index["members"]) == 283, "unique original full index")
    for name, pin in pins.items():
        if not name.endswith(".npz"):
            value = raw(EVIDENCE / name)
            require(len(value) == pin["size"] and hashlib.sha256(value).hexdigest() == pin["sha256"], "complete original non-NPZ member")
    result = load(ROOT / "results/RESULTS.json")
    returned = load(HERE / "common_step_execution_v1/NUMERICAL-RETURN.json")
    require(result["source_commit"] == COMMIT and result["known_named_fits_including_this_run"] == 872, "same actual numerical run")
    common_index = load(COMMON / "functional_K20_common_protection_complete_v1/INDEX.json")
    require(hashlib.sha256(raw(COMMON / "functional_K20_common_protection_complete_v1/INDEX.json")).hexdigest() == "dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930", "original common-direction archive index")
    scalar_name = "functional_K20_common_protection_complete_v1/SELECTED_ORIGINAL_SCALARS.json"
    scalar_pin = next(item for item in common_index["members"] if item["name"] == scalar_name)
    require(len(raw(COMMON / scalar_name)) == scalar_pin["size"] and hashlib.sha256(raw(COMMON / scalar_name)).hexdigest() == scalar_pin["sha256"], "original six directional dots")
    scalar_points = {item["point"]: item for item in load(COMMON / scalar_name)["points"]}
    points, trials, violations, combinations = [], [], Counter(), Counter()
    array_count = array_bytes = checkpoint_count = 0
    roster = [f"{seed}__{model}__{backend}" for seed in (930823, 930827) for model in (860201, 860203) for backend in ("hcsn", "ordinary_linear")]
    require([row["point"] for row in result["rows"]] == roster, "all fixed endpoints, without filtering")
    for row in result["rows"]:
        name = row["point"]
        historic, baseline = row["original_initial"], row["initial"]["initial"]
        small = scalar_points[name]["original_small_arrays"]["final_direction"]
        values = small["six_original_unit_directional_dots"]
        encoded = bytes.fromhex(values["fp64_le_hex"])
        require(hashlib.sha256(encoded).hexdigest() == values["descriptor"]["raw_sha256"], "raw original dot array digest")
        dots = values["original_values"]
        require(b"".join(struct.pack("<d", value) for value in dots) == encoded, "six original raw FP64 dots")
        same(dots[0], row["initial"]["common_gradient_dot"])
        require(all(value == 0 for value in row["initial"]["identity_linf_checks"].values()), "exact observed original restore")
        require([event["alpha"] for event in row["trials"]] == ALPHAS, "same complete five-step grid")
        cases = [("initial", row["initial"]), ("final", row["final"])]
        cases += [(f"trial{i + 1:02d}", event) for i, event in enumerate(row["trials"])]
        for stage, event in cases:
            count, size = checkpoint(ROOT / "results" / name / stage, event, name, pins)
            array_count += count
            array_bytes += size
            checkpoint_count += 1
        for event in row["trials"]:
            alpha = event["alpha"]
            actual = event["original_J_trial"]["proposal"]
            old_six, base_six, actual_six = six(historic), six(baseline), six(actual)
            upper = [min(old, new) for old, new in zip(old_six, base_six, strict=True)]
            rhs = upper[0] + 1e-4 * alpha * dots[0]
            checks = {"original_J_gate": event["original_J_trial"]["accepted"],
                "J_strictly_below_historical": actual["J"] < historic["J"],
                "J_strictly_below_reconstructed": actual["J"] < baseline["J"],
                "conservative_Armijo": actual["J"] <= rhs,
                **{key: value <= bound for key, value, bound in zip(NAMES[1:], actual_six[1:], upper[1:], strict=True)}}
            require(checks == event["checks"] and all(checks.values()) == event["joint_accepted"], "all original joint-gate decisions")
            require(event["positive_gate_tolerance"] == 0 and not event["common_alpha_one_ever_executed"], "original frozen gate and no common alpha-one execution")
            same(rhs, event["conservative_Armijo_rhs"])
            same(actual["J"] - historic["J"], event["J_delta_from_historical"])
            failed = sorted(key for key, passed in checks.items() if not passed)
            violations.update(failed)
            combinations[" | ".join(failed) if failed else "PASS"] += 1
            deltas = [value - initial for value, initial in zip(actual_six, base_six, strict=True)]
            predicted = [alpha * dot for dot in dots]
            margins = {key: value - bound for key, value, bound in zip(NAMES[1:], actual_six[1:], upper[1:], strict=True)}
            for key, margin in margins.items():
                same(event["candidate_protected"][key], dict(zip(NAMES, actual_six, strict=True))[key])
                same(event["conservative_protected_upper"][key], dict(zip(NAMES, upper, strict=True))[key])
            trials.append({"point": name, "alpha": alpha, "passed": event["joint_accepted"], "failed_checks": failed,
                "original_proposal": metrics(actual), "baseline_six": dict(zip(NAMES, base_six, strict=True)),
                "raw_approximate_original_directional_dots": dict(zip(NAMES, dots, strict=True)),
                "first_order_predicted_delta": dict(zip(NAMES, predicted, strict=True)),
                "actual_finite_delta": dict(zip(NAMES, deltas, strict=True)),
                "finite_minus_approximate_linear_remainder": dict(zip(NAMES, [d - p for d, p in zip(deltas, predicted, strict=True)], strict=True)),
                "actual_J_decrease_over_predicted_J_decrease": deltas[0] / predicted[0],
                "Armijo_rhs": rhs, "Armijo_violation_margin_positive_fails": actual["J"] - rhs,
                "protected_violation_margins_positive_fail": margins,
                "protected_relative_margins": {key: margin / event["conservative_protected_upper"][key] for key, margin in margins.items()},
                "full_original_solver": event["original_J_trial"]["solver"],
                "original_trial_cost_including_checkpoint": event["cost_including_checkpoint"],
                "original_checkpoint": event["checkpoint"], "linear_remainder_is_not_certified_curvature": True})
        passing = [event for event in row["trials"] if event["joint_accepted"]]
        require(row["selected_alpha"] == (passing[0]["alpha"] if passing else None), "largest actual passing step only")
        final = row["final"]["final"]
        chosen = passing[0]["original_J_trial"]["proposal"] if passing else baseline
        require(metrics(final) == metrics(chosen), "complete chosen endpoint or unchanged baseline")
        points.append({"point": name, "selected_alpha": row["selected_alpha"], "status": row["status"],
            "historical_baseline": metrics(historic), "reconstructed_baseline": metrics(baseline), "selected": metrics(final),
            "selected_six_relative_changes": {key: (after - before) / before for key, after, before in zip(NAMES, six(final), six(baseline), strict=True)},
            "raw_original_common_dots": dict(zip(NAMES, dots, strict=True)), "selected_lambda": small["selected_lambda"]["original_values"],
            "capped_direction_norm": small["capped_direction_norm"]["original_values"],
            "point_wall_seconds": row["wall_seconds_including_all_checkpoints"], "point_CPU_seconds": row["CPU_seconds_including_all_checkpoints"],
            "original_cost": row["cost_including_all_checkpoints"]})
    require((checkpoint_count, array_count, array_bytes) == (56, 3592, 29431648), "complete original array descriptors and checkpoints")
    require(len(trials) == 40 and sum(item["passed"] for item in trials) == 17, "all original trial decisions")
    require(returned["cost_including_summary_io"]["joint_trial_rejected"] == 23, "all rejected work preserved")
    paired = []
    for h, ordinary in zip(points[::2], points[1::2], strict=True):
        paired.append({"pair": h["point"].removesuffix("__hcsn"), "H_selected_alpha": h["selected_alpha"],
            "ordinary_selected_alpha": ordinary["selected_alpha"],
            "H_over_ordinary_selected_family_MSE": [a / b for a, b in zip(h["selected"]["risk_per_family"], ordinary["selected"]["risk_per_family"], strict=True)],
            "H_selected_family_MSE": h["selected"]["risk_per_family"], "ordinary_unchanged_family_MSE": ordinary["selected"]["risk_per_family"],
            "same_train_only_not_system_or_future_gain": True})
    report = {"schema": "hepta.common-step-original-metadata-scalar-audit.v1", "status": "PASS",
        "source_commit": COMMIT, "all_eight_points": points, "all_forty_trials": trials, "paired_absolute_quality": paired,
        "failed_check_occurrences_not_distinct_trials": dict(violations), "distinct_trial_check_combinations": dict(combinations),
        "checkpoints": checkpoint_count, "array_descriptors": array_count, "remote_array_bytes_described": array_bytes,
        "new_fits_gradients_Jacobians_directions_finite_trials_or_future": 0, "local_NPZ_reads": 0,
        "scalar_arithmetic": "original gate comparisons, differences, ratios and alpha times already sealed slopes only",
        "derivative_or_interval_certificate": False, "ordinary_Pareto_infeasibility_claim": False,
        "original_cost": returned["cost_including_summary_io"], "original_driver_wall_seconds": returned["wall_seconds_including_summary_io"],
        "original_driver_CPU_seconds": returned["CPU_seconds_including_summary_io"], "original_maxrss_kib": returned["maxrss_kib"],
        "known_predictive_fit_count": 872, "known_block_fit_count": 464, "prior_target_dependent_common_KKT_solves": 504,
        "original_UNKNOWN_execution_effect_and_cost": "UNKNOWN", "old_clock": "5 observed + 1 UNKNOWN",
        "old_curvature_signs": "600 UNRESOLVED remain unchanged", "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "metadata_files_read": len(READS), "metadata_bytes_read_and_hashed": sum(item["bytes"] for item in READS.values()),
        "read_manifest": READS, "wall_seconds_before_encoding": time.perf_counter() - began, "CPU_seconds_before_encoding": time.process_time() - cpu}
    with (HERE / "COMMON_STEP_METADATA_AUDIT.json").open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key not in ("all_eight_points", "all_forty_trials", "read_manifest", "original_cost")}))


if __name__ == "__main__":
    main()
