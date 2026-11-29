#!/usr/bin/env python3
"""Read exactly six historical law-state arrays; no model execution.

The exact original d5a046 NumPy producer was recovered and source-reviewed.
Execution still requires the frozen protocol's single-run authorization.
"""
import argparse
import array
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import zipfile

ARCHIVE_BYTES = 3202905
ARCHIVE_SHA256 = "b5c2ac69d52cf6deb92bec6876dc0b8d3f70755f98d5ef24676a82e25a744032"
PRODUCER_SHA256 = "d5a046e04c1cbbcde539250c49c1a5ab83e7d4a325cd18e0c2448c98330d7c0e"
ROWS, TICKS, GROUPS, CHANNELS, LAYERS = 72, 12, 16, 10, 6
PAYLOAD_BYTES = ROWS * TICKS * GROUPS * CHANNELS * 4
EXPECTED_MEMBERS = {
    "tokens.npy", "pre.npy", "embedding.npy",
    "reference_pre.npy", "reference_embedding.npy",
} | {f"layer{i}_{kind}.npy" for i in range(LAYERS) for kind in ("state", "hidden")}
# Exact d5a046 forward_text concatenation after mass/ref/oldb update.
COLUMNS = {
    "mass0": 0, "mass1": 1, "mass2": 2, "mass3": 3,
    "flow": 4, "active": 5, "mark": 6,
    "price0": 7, "price1": 8, "predictive_zero_shift": 9,
}
THRESHOLDS_LOW = (1e-6, 1e-3, 1e-2)
THRESHOLDS_HIGH = (0.5, 0.99)


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, maximum, expected_bytes=None, expected_sha256=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "not a regular single-link input")
        require(0 <= before.st_size <= maximum, "input extent")
        if expected_bytes is not None:
            require(before.st_size == expected_bytes, "input size mismatch")
        chunks, remaining = [], before.st_size
        while remaining:
            chunk = os.read(fd, min(remaining, 1 << 20))
            require(bool(chunk), "early input EOF")
            chunks.append(chunk)
            remaining -= len(chunk)
        require(os.read(fd, 1) == b"", "input grew")
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "input changed during read")
        raw = b"".join(chunks)
    finally:
        os.close(fd)
    if expected_sha256 is not None:
        require(digest(raw) == expected_sha256, "input SHA256 mismatch")
    return raw


def decode_state(raw):
    require(raw[:6] == b"\x93NUMPY", "NPY magic")
    version = tuple(raw[6:8])
    if version == (1, 0):
        require(len(raw) >= 10, "short NPY")
        size, offset = struct.unpack("<H", raw[8:10])[0], 10
    elif version == (2, 0):
        require(len(raw) >= 12, "short NPY")
        size, offset = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise ValueError("unqualified NPY version")
    require(1 <= size <= 1024 and offset + size <= len(raw), "NPY header extent")
    header_raw = raw[offset:offset + size]
    require(header_raw.endswith(b"\n"), "NPY header terminator")
    header = ast.literal_eval(header_raw.decode("ascii"))
    require(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}, "NPY header keys")
    require(header["descr"] == "<f4" and header["fortran_order"] is False, "NPY dtype/order")
    require(type(header["shape"]) is tuple and header["shape"] == (ROWS, TICKS, GROUPS, CHANNELS)
            and all(type(v) is int for v in header["shape"]), "NPY shape")
    payload = raw[offset + size:]
    require(len(payload) == PAYLOAD_BYTES, "NPY payload extent")
    values = array.array("f")
    require(values.itemsize == 4, "host float extent")
    values.frombytes(payload)
    if sys.byteorder != "little":
        values.byteswap()
    require(len(values) == ROWS * TICKS * GROUPS * CHANNELS, "decoded count")
    require(all(math.isfinite(v) for v in values), "nonfinite historical state")
    return values, {
        "npy_version": list(version), "npy_bytes": len(raw), "npy_sha256": digest(raw),
        "payload_bytes": len(payload), "payload_sha256": digest(payload),
        "dtype": "<f4", "shape": [ROWS, TICKS, GROUPS, CHANNELS], "fortran_order": False,
    }


def moments(values):
    n = len(values)
    require(n > 0, "empty diagnostic series")
    mean = math.fsum(values) / n
    var = math.fsum((v - mean) ** 2 for v in values) / n
    return {
        "count": n, "min": min(values), "max": max(values),
        "mean": mean, "std_population": math.sqrt(var),
        "constant": min(values) == max(values),
    }


def flow_stats(values):
    result = moments(values)
    ordered = sorted(values)
    result["quantile_method"] = "nearest_rank"
    result["q05_q50_q95"] = [ordered[max(0, math.ceil(q * len(ordered)) - 1)] for q in (0.05, 0.5, 0.95)]
    result["exact_zero_count"] = sum(v == 0.0 for v in values)
    result["exact_one_count"] = sum(v == 1.0 for v in values)
    result["negative_count"] = sum(v < 0.0 for v in values)
    result["above_one_count"] = sum(v > 1.0 for v in values)
    result["low_threshold_counts"] = {str(t): sum(v <= t for v in values) for t in THRESHOLDS_LOW}
    result["high_threshold_counts"] = {str(t): sum(v >= t for v in values) for t in THRESHOLDS_HIGH}
    result["low_threshold_fractions"] = {key: count / len(values)
                                         for key, count in result["low_threshold_counts"].items()}
    result["high_threshold_fractions"] = {key: count / len(values)
                                          for key, count in result["high_threshold_counts"].items()}
    return result


def price_stats(left, right):
    a, b = moments(left), moments(right)
    covariance = math.fsum((x - a["mean"]) * (y - b["mean"]) for x, y in zip(left, right)) / len(left)
    denominator = a["std_population"] * b["std_population"]
    difference = [x - y for x, y in zip(left, right)]
    return {
        "price0": a, "price1": b, "covariance_population": covariance,
        "pearson": covariance / denominator if denominator else None,
        "pearson_defined": bool(denominator),
        "difference": {**moments(difference), "rms": math.sqrt(math.fsum(v * v for v in difference) / len(difference))},
    }


def longest_run(values, predicate):
    current, longest = 0, 0
    for value in values:
        current = current + 1 if predicate(value) else 0
        longest = max(longest, current)
    return longest



def excess_description(values):
    positive = [v for v in values if v > 0.0]
    return {"count": len(values), "minimum_signed_excess": min(values),
            "maximum_signed_excess": max(values), "positive_excess_count": len(positive),
            "maximum_positive_excess_or_null": max(positive) if positive else None,
            "no_clipping_or_correction": True}


def conditional_gate_coefficients(series):
    # Binary64 evaluation of the ideal real recursion conditional on archived F32 gates.
    # It is not a reconstruction of the source's F32 memory contents.
    survival = 1.0
    coefficients = [0.0] * TICKS
    for tick in range(TICKS - 1, -1, -1):
        coefficients[tick] = series[tick] * survival
        survival = survival * (1.0 - series[tick])
    total = math.fsum(coefficients)
    squared = math.fsum(value * value for value in coefficients)
    return {"r0": survival, "first6": math.fsum(coefficients[:6]),
            "recent6": math.fsum(coefficients[6:]), "sum_a": total,
            "sum_a_plus_r0_minus_one": math.fsum((total, survival, -1.0)),
            "effective_contributions": total * total / squared if squared else None,
            "coefficients": coefficients, "convex_gate_condition": all(0.0 <= v <= 1.0 for v in series)}


def summarize_conditional_gates(records):
    effective = [r["effective_contributions"] for r in records
                 if r["effective_contributions"] is not None]
    errors = [r["sum_a_plus_r0_minus_one"] for r in records]
    return {
        "trajectories": len(records),
        "arithmetic": "Binary64 evaluation of the ideal real gate formula on archived F32 flows.",
        "formula": "a_s=f_s*product_{t>s}(1-f_t); r0=product_t(1-f_t)",
        "flow_within_unit_interval_trajectories": sum(r["convex_gate_condition"] for r in records),
        "r0_initial_zero_memory_coefficient": moments([r["r0"] for r in records]),
        "first6_contribution": moments([r["first6"] for r in records]),
        "recent6_contribution": moments([r["recent6"] for r in records]),
        "sum_contributions": moments([r["sum_a"] for r in records]),
        "sum_a_plus_r0_minus_one": {"minimum": min(errors), "maximum": max(errors),
                                  "maximum_absolute": max(abs(v) for v in errors)},
        "effective_contributions_formula": "(sum(a))**2 / sum(a**2)",
        "effective_contributions": moments(effective) if effective else None,
        "effective_contributions_null_count": len(records) - len(effective),
        "coefficient_min": min(min(r["coefficients"]) for r in records),
        "coefficient_max": max(max(r["coefficients"]) for r in records),
        "coefficient_mean_by_tick_zero_based": [
            math.fsum(r["coefficients"][tick] for r in records) / len(records)
            for tick in range(TICKS)],
        "measured_F32_memory_content": False,
        "causal_forgetting_or_optimization_quality_inferred": False,
    }


def layer_stats(values, layer):
    flow = values[COLUMNS["flow"]::CHANNELS]
    active = values[COLUMNS["active"]::CHANNELS]
    prices0 = values[COLUMNS["price0"]::CHANNELS]
    prices1 = values[COLUMNS["price1"]::CHANNELS]
    marks = values[COLUMNS["mark"]::CHANNELS]
    predictive = values[COLUMNS["predictive_zero_shift"]::CHANNELS]
    masses = [values[COLUMNS[f"mass{i}"]::CHANNELS] for i in range(4)]
    active_errors, total_errors = [], []
    for i in range(len(flow)):
        total = math.fsum(part[i] for part in masses)
        active_errors.append(abs(total - active[i]))
        total_errors.append(abs(total + flow[i] - 1.0))
    run_hist_low, run_hist_high = [0] * (TICKS + 1), [0] * (TICKS + 1)
    all_last_six_low, all_last_six_high = 0, 0
    group_all_12_low, group_all_12_high = [0] * GROUPS, [0] * GROUPS
    adjacent_excess, twelve_tick_excess, next_flow_minus_prior_active = [], [], []
    gate_records = []
    for row in range(ROWS):
        for group in range(GROUPS):
            series = [flow[(row * TICKS + tick) * GROUPS + group] for tick in range(TICKS)]
            gate_records.append(conditional_gate_coefficients(series))
            adjacent_excess.extend(math.fsum((series[t], series[t + 1], -1.0)) for t in range(TICKS - 1))
            twelve_tick_excess.append(math.fsum(series) - 6.0)
            next_flow_minus_prior_active.extend(
                series[t + 1] - active[(row * TICKS + t) * GROUPS + group]
                for t in range(TICKS - 1))
            low_run = longest_run(series, lambda v: v <= 1e-3)
            high_run = longest_run(series, lambda v: v >= 0.99)
            run_hist_low[low_run] += 1
            run_hist_high[high_run] += 1
            group_all_12_low[group] += low_run == TICKS
            group_all_12_high[group] += high_run == TICKS
            all_last_six_low += all(v <= 1e-3 for v in series[-6:])
            all_last_six_high += all(v >= 0.99 for v in series[-6:])
    by_tick = []
    for tick in range(TICKS):
        series = [flow[(row * TICKS + tick) * GROUPS + group] for row in range(ROWS) for group in range(GROUPS)]
        by_tick.append({
            "tick": tick, "count": len(series), "mean": math.fsum(series) / len(series),
            "low_le_0_001_count": sum(v <= 1e-3 for v in series),
            "high_ge_0_99_count": sum(v >= 0.99 for v in series),
        })
    by_group = []
    for group in range(GROUPS):
        group_flow = flow[group::GROUPS]
        group_prices = price_stats(prices0[group::GROUPS], prices1[group::GROUPS])
        by_group.append({
            "group": group, "count": len(group_flow),
            "all_12_low_trajectory_count": group_all_12_low[group],
            "all_12_high_trajectory_count": group_all_12_high[group],
            "flow_mean": math.fsum(group_flow) / len(group_flow),
            "flow_low_le_0_001_count": sum(v <= 1e-3 for v in group_flow),
            "flow_high_ge_0_99_count": sum(v >= 0.99 for v in group_flow),
            "price0_min_max_mean_std": [group_prices["price0"][k] for k in ("min", "max", "mean", "std_population")],
            "price1_min_max_mean_std": [group_prices["price1"][k] for k in ("min", "max", "mean", "std_population")],
            "price_pearson": group_prices["pearson"],
            "price_difference_rms": group_prices["difference"]["rms"],
            "conditional_gate_r0_mean": math.fsum(r["r0"] for r in gate_records[group::GROUPS]) / ROWS,
            "conditional_gate_first6_mean": math.fsum(r["first6"] for r in gate_records[group::GROUPS]) / ROWS,
            "conditional_gate_recent6_mean": math.fsum(r["recent6"] for r in gate_records[group::GROUPS]) / ROWS,
        })
    return {
        "layer": layer, "state_observations": len(flow), "flow": flow_stats(flow),
        "mass_components": [moments(part) for part in masses],
        "negative_mass_components": sum(v < 0 for part in masses for v in part),
        "above_one_mass_components": sum(v > 1 for part in masses for v in part),
        "recorded_active": moments(active),
        "recorded_active_domain_counts": {"negative_count": sum(v < 0.0 for v in active),
                                          "above_one_count": sum(v > 1.0 for v in active)},
        "mark": moments(marks), "predictive_zero_shift": moments(predictive),
        "conditional_content_gate": summarize_conditional_gates(gate_records),
        "conservation_double_sums_of_archived_f32": {
            "max_abs_sum_mass_minus_active": max(active_errors),
            "mean_abs_sum_mass_minus_active": math.fsum(active_errors) / len(active_errors),
            "max_abs_sum_mass_plus_flow_minus_one": max(total_errors),
            "mean_abs_sum_mass_plus_flow_minus_one": math.fsum(total_errors) / len(total_errors),
            "same_reduction_as_original_numpy": False,
        },
        "temporal": {
            "observed_ticks": TICKS, "trajectories": ROWS * GROUPS,
            "low_le_0_001_longest_run_counts_by_length_0_to_12": run_hist_low,
            "high_ge_0_99_longest_run_counts_by_length_0_to_12": run_hist_high,
            "all_12_low_count": run_hist_low[TICKS],
            "all_12_high_count": run_hist_high[TICKS],
            "all_last_six_low_count": all_last_six_low,
            "all_last_six_high_count": all_last_six_high,
            "by_tick": by_tick,
            "zero_based_even_tick_flow_mean": math.fsum(x["mean"] for x in by_tick[::2]) / 6,
            "zero_based_odd_tick_flow_mean": math.fsum(x["mean"] for x in by_tick[1::2]) / 6,
            "ideal_reset_bounds": {
                "arithmetic": "Unclamped binary64 combinations of archived F32 flow/active values; not an invented F32 reduction order.",
                "adjacent_flow_sum_minus_one": excess_description(adjacent_excess),
                "twelve_tick_flow_sum_minus_six": excess_description(twelve_tick_excess),
                "next_flow_minus_prior_active": excess_description(next_flow_minus_prior_active),
                "conditions": "Ideal proof assumes nonnegative mass, hit probabilities in [0,1], and normalized probability transport/reset. This trace read does not re-audit law.kernel.",
                "derivation": "f_(t+1)<=active_t=1-f_t; sum of six disjoint adjacent pairs <=6.",
                "expected_reset_timing_is_not_a_fault": True,
            },
        },
        "prices": price_stats(prices0, prices1), "by_group": by_group,
    }


def write_once(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            require(n > 0, "short result write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(str(Path(path).parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--approved-column-binding", required=True)
    parser.add_argument("--producer-source", required=True)
    args = parser.parse_args()
    require(args.approved_column_binding == PRODUCER_SHA256, "exact producer column binding differs")
    producer_raw = read_regular(args.producer_source, 32768, 24788, PRODUCER_SHA256)
    source = read_regular(__file__, 65536)
    raw = read_regular(args.archive, ARCHIVE_BYTES, ARCHIVE_BYTES, ARCHIVE_SHA256)
    result = {
        "schema": "hepta.historical-state-trace.description.v2",
        "status": "COMPLETE_DESCRIPTIVE_READ_ONLY",
        "source_sha256": digest(source), "producer_sha256": digest(producer_raw),
        "producer_bytes": len(producer_raw),
        "snapshot_semantics": "Post-update mass/ref/active/mark/prices/predictive at each tick; ref is the current flow. Memory is separately stored as content and is absent from selected arrays.",
        "trajectory_count_all_layers": LAYERS * ROWS * GROUPS,
        "archive": {"sha256": digest(raw), "bytes": len(raw)}, "columns": COLUMNS,
        "members": [], "layers": [],
        "counts": {"selected_arrays_decoded": 0, "selected_f32_values": 0,
                   "selected_payload_bytes": 0, "hidden_arrays_decoded": 0,
                   "other_arrays_decoded": 0, "model_forwards": 0, "gradient_steps": 0,
                   "checkpoint_decodes": 0, "label_reads": 0, "weight_mutations": 0},
        "limitations": [
            "Exactly 72 already-observed text sequences, 12 ticks, 16 groups and 6 layers.",
            "Historical NumPy actual-checkpoint reproduction states, not live training or independently recorded Torch internal states.",
            "No long-horizon, stationarity or live pocket4 inference.",
            "No selected value/content-memory or hidden arrays; no measured stored-content loss.",
            "Conditional gate weights describe an ideal real recursion given observed flows, evaluated in binary64; they do not reproduce F32 memory contents or establish forgetting or optimization quality.",
            "Initial memory is zero in the producer; r0 is the coefficient on that zero initial state, not evidence of retained unknown initial content.",
            "Adjacent and 12-tick flow bounds are conditional ideal probability-law bounds. Their observed signed excesses are reported without clipping; law.kernel is not re-read.",
            "Two price channel semantics are not authenticated Call/Put economics.",
            "Correlation and flow occupancy are descriptive, not causal task or financial benefit.",
            "Serial states share trajectories; no IID assumption, significance test or confidence interval.",
            "High flow means near-one first-passage mass, not a measured tanh/activation saturation claim.",
            "No threshold selection, predictor fit, edit proposal selection or model execution.",
        ],
    }
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len(infos) == 17 and {i.filename for i in infos} == EXPECTED_MEMBERS, "archive member inventory")
        require(all(not i.is_dir() and not (i.flag_bits & 1) for i in infos), "archive member kind/encryption")
        for layer in range(LAYERS):
            name = f"layer{layer}_state.npy"
            info = archive.getinfo(name)
            require(PAYLOAD_BYTES + 10 < info.file_size <= PAYLOAD_BYTES + 1036, "selected member extent")
            member = archive.read(name)
            values, identity = decode_state(member)
            result["members"].append({"name": name, **identity})
            result["layers"].append(layer_stats(values, layer))
            result["counts"]["selected_arrays_decoded"] += 1
            result["counts"]["selected_f32_values"] += len(values)
            result["counts"]["selected_payload_bytes"] += identity["payload_bytes"]
            del values, member
    require(result["counts"]["selected_arrays_decoded"] == 6, "decode count")
    body = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    require(len(body) <= 262144, "aggregate result extent")
    write_once(args.output, body)
    print(json.dumps({"status": result["status"], "result_sha256": digest(body),
                      "result_bytes": len(body), "counts": result["counts"]},
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
