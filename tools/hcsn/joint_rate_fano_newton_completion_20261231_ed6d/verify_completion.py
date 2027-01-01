"""Independent Fraction/byte checks; never calls a scientific oracle."""
from fractions import Fraction as F
import json
from pathlib import Path
import struct

from completion_contract import COUNTS, CONTROL_NAMES, ENCODINGS, require, sha


def pair(values):
    require(len(values) == 2, "Two interval endpoints required")
    low, high = map(F, values)
    require(low <= high, "Unordered interval")
    return low, high


def error_bound(box, target):
    return max(abs(value - target) for value in box)


def validate_proposals(record, raw_domain, directory, checks):
    """Recompute target, clock encoding and interval outputs from actual queries."""
    directory = Path(directory)
    old = json.loads(raw_domain)["domain"]
    drift = pair(old["drift_domain"])
    rates = pair(old["rate_domain"])
    normalized = pair(old["normalized_target_domain"])
    old_point = pair(old["ideal_cv2_interval"])
    rate, h, reset = F(21, 50), F(1, 5), F(17, 20)
    target_c = (old_point[1] + normalized[1]) / 2
    fano = target_c * (1 - rate * h)**2
    checks["fixed_target_inside_original_small_domain"] = (
        rates[0] < rate < rates[1] and old_point[1] < target_c
        and normalized[0] < target_c < normalized[1]
        and record["targets"] == dict(rate=rate, normalized=target_c, fano=fano)
        and record["target_candidates"] == 1)
    controls = record["controls"]
    checks["ten_arithmetic_controls_without_oracle"] = (
        tuple(row["name"] for row in controls["records"]) == CONTROL_NAMES
        and all(row["passed"] is True for row in controls["records"])
        and controls["passed"] is True and controls["custom_real_conversions"] == 0
        and controls["new_scientific_oracle_calls"] == 0)
    calls, formats = record["point_calls"], record["formats"]
    require(len(calls) == len(formats) == 2, "Two actual point calls and format records required")
    checks["two_saved_encodings_two_actual_strict_queries"] = (
        [row["kind"] for row in calls] == ["stored_format"] * 2
        and [row["format"] for row in formats] == ["F64", "F32"]
        and all(row["status"] == "completed" and row["query"]["c"] == row["c"]
                and row["query"]["run_index"] == index and row["query"]["x"] == reset
                for index, row in enumerate(calls)))
    independent = []
    for index, (entry, (name, code, c_hex), tolerance) in enumerate(zip(
            formats, ENCODINGS, (F(1, 10**9), F(1, 10**7)))):
        path = directory / ("PROPOSED_" + name + ".bin")
        require(path.is_file() and not path.is_symlink(), "Regular proposed parameter file required")
        raw = path.read_bytes()
        require(len(raw) == struct.calcsize("<2" + code), "Wrong parameter-pair length")
        actual_c, actual_s = map(F, struct.unpack("<2" + code, raw))
        query = calls[index]["query"]
        mean = pair(query["ideal_intervals"]["r"])
        variance = pair(query["ideal_intervals"]["w"])
        require(mean[0] > 0 and variance[0] > 0, "Positive rigorous moments required")
        proposed_s = (1 / rate - h) / ((mean[0] + mean[1]) / 2)
        expected_raw = struct.pack("<2" + code, float(actual_c), float(proposed_s))
        denominator = (h + actual_s * mean[0], h + actual_s * mean[1])
        require(denominator[0] > 0 and F(1) < actual_s < F(3, 2), "Positive in-domain clock")
        rate_box = (1 / denominator[1], 1 / denominator[0])
        fano_box = (actual_s**2 * variance[0] / denominator[1]**2,
                    actual_s**2 * variance[1] / denominator[0]**2)
        normalized_box = (variance[0] / mean[1]**2, variance[1] / mean[0]**2)
        observed = entry["observation"]
        rate_error, fano_error = error_bound(rate_box, rate), error_bound(fano_box, fano)
        c_error = error_bound(normalized_box, target_c)
        checks[name + "_independent_clock_and_interval_identity"] = (
            pair(observed["ideal_intervals"]["rate"]) == rate_box
            and pair(observed["ideal_intervals"]["fano"]) == fano_box
            and pair(observed["ideal_intervals"]["cv2"]) == normalized_box
            and pair(observed["physical_mean_interval"]) == tuple(actual_s*x for x in mean)
            and pair(observed["physical_variance_interval"]) == tuple(actual_s**2*x for x in variance)
            and pair(observed["cycle_mean_interval"]) == denominator
            and observed["numerical"]["rate"] == 1 / (h + actual_s * query["mean"])
            and observed["numerical"]["fano"] == actual_s**2 * query["variance"]
                / (h + actual_s * query["mean"])**2
            and entry["proposed_s"] == proposed_s and entry["point_call_index"] == index
            and entry["actual_c"] == entry["stored_c"] == actual_c == query["c"] == observed["c"]
            and entry["stored_s"] == actual_s == observed["clock"]
            and observed["physical_refractory"] == h and observed["x"] == reset
            and raw == expected_raw and raw[:struct.calcsize("<" + code)].hex() == c_hex
            and raw.hex() == entry["storage"]["hex"] == entry["proposed_storage_hex"]
            and sha(raw) == entry["storage"]["sha256"])
        checks[name + "_joint_target_gate"] = (
            entry["status"] == "accepted" and entry["accepted"] is True
            and all(entry["checks"].values()) and drift[0] < actual_c < drift[1]
            and entry["rate_error_gate"] == entry["fano_error_gate"] == tolerance
            and rate_error == entry["rate_error_upper"] <= tolerance
            and fano_error == entry["fano_error_upper"] <= tolerance
            and c_error == entry["normalized_error_upper"])
        if name == "F64":
            checks["actual_F64_normalized_residual_1e_minus_10"] = c_error <= F(1, 10**10)
        independent.append(dict(format=name, actual_c=actual_c, actual_s=actual_s,
            mean_interval=mean, variance_interval=variance, proposed_s=proposed_s,
            rate_interval=rate_box, fano_interval=fano_box, normalized_interval=normalized_box,
            rate_error_upper=rate_error, fano_error_upper=fano_error,
            normalized_error_upper=c_error, bytes=raw.hex(), sha256=sha(raw)))
    require(all(checks.values()), "Independent proposal qualification failed")
    return independent


def validate_final(record, directory, checks):
    """Verify actual copies, independent exact costs and zero extra-oracle counts."""
    files, budget = record["parameter_files"], record["budget"]
    expected_paths = ["PROPOSED_F64.bin", "PROPOSED_F32.bin",
                      "QUALIFIED_F64.bin", "QUALIFIED_F32.bin"]
    checks["write_attempts_and_completions_separate"] = (
        len(files) == 4 and [row["path"] for row in files] == expected_paths
        and [row["purpose"] for row in files] == ["proposal"]*2 + ["qualified_copy"]*2
        and all(row["status"] == "completed" and row["verified_complete"] is True
            and row["opened"] is True and row["flush_completed"] is True
            and row["fsync_completed"] is True and row["readback_completed"] is True
            and row["bytes_written"] == row["expected_bytes"] == row["bytes"]
            and row["attempt_count"] == index+1 and row["completion_count"] == index+1
            for index, row in enumerate(files)))
    byte_checks = []
    for name, _, _ in ENCODINGS:
        proposal, qualified = (Path(directory)/(prefix + name + ".bin")
                               for prefix in ("PROPOSED_", "QUALIFIED_"))
        require(qualified.is_file() and not qualified.is_symlink(), "Regular qualified file required")
        raw, copy = proposal.read_bytes(), qualified.read_bytes()
        entries = [row for row in files if row["path"] in (proposal.name, qualified.name)]
        byte_checks.append(raw == copy and len(entries) == 2
            and all(row["hex"] == raw.hex() and row["sha256"] == sha(raw)
                    and row["expected_sha256"] == sha(raw) for row in entries))
    checks["stored_pair_bytes_and_qualified_prefix"] = all(byte_checks)
    counts = budget["counts"]
    checks["exact_cost_identities"] = (
        counts == COUNTS and budget["request_limits"] == COUNTS
        and counts["steps"] == 157 * counts["solves"]
        and counts["coefficient_rounds"] == 128 * counts["steps"]
        and counts["recurrence_products"] == 2904 * counts["steps"]
        and counts["residual_products"] == 4950 * counts["steps"]
        and len(budget["runs"]) == 2
        and all(row["status"] == "constructed" and row["completed_steps"] == 157
                for row in budget["runs"])
        and not budget["rejections"]
        and record["field_preparation_attempts"] == record["field_preparation_completed"] == 1)
    checks["no_search_or_other_new_training_oracle"] = (
        "bisection" not in record and all(record[key] == 0 for key in (
            "new_raw_HX_calls", "new_HX_field_builds", "new_stochastic_paths",
            "finite_difference_calls", "backprop_calls", "gradient_descent_calls",
            "new_analytic_proposals", "new_root_search_calls")))
    checks["runtime_not_adopted"] = record["runtime_adopted"] is False
    require(all(checks.values()), "Final independent qualification failed")
