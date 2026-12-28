#!/usr/bin/env python3
"""Independently replay a frozen bounded-observer development artifact.

Only stdlib and NumPy are imported. No observer, policy, risk, development,
generator, or existing memory implementation is imported or executed.

Required inputs: --result RESULT.json --trace TRACE.npz --output NEW_DIRECTORY.
The optional --source-root is the research directory whose source bytes must
match the run manifest. It defaults to ./cell-latest/research beside this file.
This is an artifact check, not another experiment or an observer/policy replay.
"""

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np


SEEDS = (2026122301, 2026122302)
FAMILIES = (
    "hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared",
    "noise_shift_iid", "noise_shift_shared",
)
BINS = (2, 16, 64)
POLICIES = ("MAP", "HOLD-margin-0.100", "myopic-own-state-risk")
OBSERVERS = tuple("uniform_bins_" + str(b) for b in BINS) + ("frozen_gaussian_joint",)
ARMS = tuple(observer + "/" + policy for observer in OBSERVERS for policy in POLICIES)
STREAMS = tuple((seed, family) for seed in SEEDS for family in FAMILIES)
HORIZON = 512
PAYLOAD_SCALE = 2048
Q = 1 << 24
COST_Q24 = 167772
SOURCE_REFERENCE = "c7828c267f05a406269b9a65d7851ec73241ce02"
BASELINE_ARM = "frozen_gaussian_joint/HOLD-margin-0.100"
RESULT_SCHEMA = "hepta.bounded-uniform.development-result.v1"
METRIC_ATOL = 5e-13
METRIC_RTOL = 5e-13
MAX_ERROR_SAMPLES = 80

CURRENT_SOURCE = "cell_system_audit_20261223/bounded_uniform_v1/"
REFERENCE_SOURCE = "cell_system_audit_20261222/state_risk_v1/"
SOURCE_KEYS = tuple(CURRENT_SOURCE + name for name in (
    "development.py", "bounded_filter.py", "qualify.py", "PROTOCOL.json",
)) + tuple(REFERENCE_SOURCE + name for name in (
    "belief_kernel.py", "original/observations.py", "v2/data.py",
    "v2/joint_observer.py", "v2/FROZEN_MODEL.json",
    "uniform_mixture_v1/mixture_filter.py", "uniform_filter_v1/quantized_filter.py",
))
TRACE_KEYS = {
    "observation_q24", "payload_code", "event", "actions", "values", "flags",
    "calls", "completed", "arms", "stream_seeds", "stream_families",
}
METRICS = (
    "memory_error", "objective", "numeric_squared_error_per_step",
    "flag_squared_error_per_step", "event_error_rate_secondary",
    "projected_mem_calls_total", "projected_mem_calls_per_step",
)
DIFFERENCE_METRICS = (
    "memory_error", "objective", "event_error_rate_secondary",
    "projected_mem_calls_total", "projected_mem_calls_per_step",
)


class AuditFailure(Exception):
    """A malformed or inconsistent artifact prevents further checking."""


class Audit:
    def __init__(self):
        self.checks = 0
        self.failures = Counter()
        self.samples = []
        self.details = {}

    def failure(self, category, message, **context):
        self.failures[category] += 1
        if len(self.samples) < MAX_ERROR_SAMPLES:
            self.samples.append(dict(category=category, message=message, **context))

    def require(self, condition, category, message, **context):
        self.checks += 1
        if not bool(condition):
            self.failure(category, message, **context)
            raise AuditFailure(message)

    def equal(self, actual, expected, category, **context):
        self.checks += 1
        if actual != expected:
            self.failure(category, "exact mismatch", actual=actual, expected=expected, **context)

    def metric(self, actual, expected, name, **context):
        self.checks += 1
        if type(actual) not in (int, float) or not math.isfinite(actual):
            self.failure("metric", "finite JSON number required", metric=name,
                         actual=repr(actual), **context)
            return
        target = float(expected)
        error = abs(float(actual) - target)
        tolerance = METRIC_ATOL + METRIC_RTOL * abs(target)
        self.details["maximum_metric_absolute_error"] = max(
            self.details.get("maximum_metric_absolute_error", 0.0), error)
        if error > tolerance:
            self.failure("metric", "recomputed metric differs", metric=name,
                         actual=actual, expected=target, expected_exact=str(expected),
                         absolute_error=error, tolerance=tolerance, **context)


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AuditFailure("duplicate JSON key: " + key)
        result[key] = value
    return result


def no_nonfinite_json(token):
    raise AuditFailure("nonfinite JSON constant: " + token)


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=no_duplicate_keys,
                      parse_constant=no_nonfinite_json)


def file_identity(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
            size += len(block)
    return {"sha256": digest.hexdigest(), "bytes": size}


def require_identity(audit, declared, actual, label):
    audit.require(isinstance(declared, dict) and set(declared) == {"sha256", "bytes"},
                  "identity", "identity fields must be sha256 and bytes", source=label)
    audit.require(type(declared["bytes"]) is int and declared["bytes"] >= 0,
                  "identity", "identity byte count must be a nonnegative integer", source=label)
    digest = declared["sha256"]
    audit.require(isinstance(digest, str) and len(digest) == 64
                  and all(c in "0123456789abcdef" for c in digest),
                  "identity", "canonical SHA-256 string required", source=label)
    audit.require(declared == actual, "identity", "source/artifact bytes do not match manifest",
                  source=label, declared=declared, measured=actual)


def check_sources(audit, report, source_root, result_path):
    sources = report.get("sources")
    audit.require(isinstance(sources, dict) and set(sources) == set(SOURCE_KEYS),
                  "source_manifest", "exact frozen source path set required")
    measured = {}
    for key in SOURCE_KEYS:
        path = source_root / key
        audit.require(path.is_file(), "source_manifest", "source file missing", source=key)
        measured[key] = file_identity(path)
        require_identity(audit, sources[key], measured[key], key)
    protocol_path = source_root / (CURRENT_SOURCE + "PROTOCOL.json")
    protocol = read_json(protocol_path)
    audit.require(isinstance(protocol, dict), "protocol", "protocol JSON object required")
    expected = {
        "schema": "hepta.bounded-uniform.development-protocol.v1",
        "declared_before_first_run": True,
        "source_reference": SOURCE_REFERENCE,
        "development_seeds": list(SEEDS), "families": list(FAMILIES),
        "episodes_per_seed_family": 1, "horizon": HORIZON,
        "development_bins": list(BINS), "candidate_policies": list(POLICIES),
        "scientific_E_runs": 0, "native_calls": 0,
    }
    for key, value in expected.items():
        audit.require(protocol.get(key) == value, "protocol", "frozen protocol mismatch",
                      field=key, expected=value, actual=protocol.get(key))
    audit.require(report.get("source_reference") == SOURCE_REFERENCE,
                  "source_manifest", "source reference mismatch")
    for key in ("information_caveat", "cost_caveat", "label_boundary"):
        audit.require(isinstance(protocol.get(key), str) and bool(protocol[key]),
                      "protocol", "required interpretation field missing", field=key)
        audit.require(report.get(key) == protocol[key], "protocol",
                      "report interpretation differs from protocol", field=key)
    start = result_path.parent / "PROTOCOL_AT_START.json"
    if start.is_file():
        require_identity(audit, measured[CURRENT_SOURCE + "PROTOCOL.json"],
                         file_identity(start), "PROTOCOL_AT_START.json")
    audit.details["protocol_at_start_sidecar_checked"] = start.is_file()
    audit.details["source_identities"] = measured
    audit.details["source_root"] = str(source_root)
    return protocol, measured


def string_vector(audit, array, length, name):
    audit.require(array.shape == (length,) and array.dtype.kind in ("U", "S"),
                  "trace_schema", "string vector shape/dtype mismatch", array=name)
    return tuple(v.decode("utf-8") if isinstance(v, bytes) else str(v) for v in array.tolist())


def integer_array(audit, array, shape, lower, upper, name):
    audit.require(array.shape == shape and array.dtype.kind in ("i", "u"),
                  "trace_schema", "integer array shape/dtype mismatch", array=name,
                  expected_shape=list(shape), actual_shape=list(array.shape), dtype=str(array.dtype))
    audit.require(bool(np.all(array >= lower)) and bool(np.all(array <= upper)),
                  "trace_range", "integer array outside declared range", array=name,
                  lower=lower, upper=upper)


def load_trace(audit, trace_path):
    with np.load(trace_path, allow_pickle=False) as archive:
        audit.require(len(archive.files) == len(TRACE_KEYS) and set(archive.files) == TRACE_KEYS,
                      "trace_schema", "exact trace array set required")
        arrays = {key: archive[key].copy() for key in TRACE_KEYS}
    streams, arms = len(STREAMS), len(ARMS)
    integer_array(audit, arrays["observation_q24"], (streams, HORIZON, 4),
                  -(1 << 31), (1 << 31) - 1, "observation_q24")
    integer_array(audit, arrays["payload_code"], (streams, HORIZON),
                  -PAYLOAD_SCALE, PAYLOAD_SCALE, "payload_code")
    integer_array(audit, arrays["event"], (streams, HORIZON), 0, 2, "event")
    integer_array(audit, arrays["actions"], (streams, HORIZON, arms), 0, 2, "actions")
    integer_array(audit, arrays["values"], (streams, HORIZON, arms, 2),
                  -PAYLOAD_SCALE, PAYLOAD_SCALE, "values")
    integer_array(audit, arrays["calls"], (streams, HORIZON, arms), 2, 5, "calls")
    for key, shape in (("flags", (streams, HORIZON, arms, 2)),
                       ("completed", (streams, HORIZON, arms))):
        audit.require(arrays[key].shape == shape and arrays[key].dtype == np.bool_,
                      "trace_schema", "Boolean array shape/dtype mismatch", array=key)
    completed_count = int(np.count_nonzero(arrays["completed"]))
    audit.details["completed_action_count"] = completed_count
    audit.require(completed_count == streams * HORIZON * arms,
                  "completion", "incomplete action mask", completed=completed_count,
                  required=streams * HORIZON * arms)
    audit.require(string_vector(audit, arrays["arms"], arms, "arms") == ARMS,
                  "trace_order", "arm identity/order mismatch")
    audit.require(string_vector(audit, arrays["stream_families"], streams, "stream_families")
                  == tuple(family for _, family in STREAMS),
                  "trace_order", "stream family identity/order mismatch")
    integer_array(audit, arrays["stream_seeds"], (streams,), min(SEEDS), max(SEEDS), "stream_seeds")
    audit.require(tuple(map(int, arrays["stream_seeds"])) == tuple(seed for seed, _ in STREAMS),
                  "trace_order", "stream seed identity/order mismatch")
    audit.details["trace_arrays"] = {
        key: {"shape": list(value.shape), "dtype": str(value.dtype), "bytes": int(value.nbytes)}
        for key, value in sorted(arrays.items())
    }
    return arrays


def check_report_header(audit, report):
    audit.require(isinstance(report, dict), "result_schema", "JSON object required")
    audit.require(report.get("schema") == RESULT_SCHEMA, "result_schema", "result schema mismatch")
    audit.require(report.get("status") == "PASS", "completion",
                  "only completed PASS runs can receive a successful independent audit",
                  actual_status=report.get("status"))
    exact_integers = {
        "scientific_E_runs": 0, "new_training_runs": 0, "native_calls": 0,
        "completed_streams": len(STREAMS), "stream_count": len(STREAMS),
        "horizon": HORIZON, "Q": Q, "COST_Q24": COST_Q24,
    }
    for field, expected in exact_integers.items():
        audit.require(type(report.get(field)) is int and report[field] == expected,
                      "result_schema", "required integer/result scope mismatch",
                      field=field, expected=expected, actual=report.get(field))
    audit.require(report.get("arms") == list(ARMS), "trace_order", "JSON arm order mismatch")
    for field in ("wall_seconds", "cpu_seconds"):
        value = report.get(field)
        audit.require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
                      "resources", "finite nonnegative run time required", field=field)


def check_profiles(audit, report):
    profiles = report.get("observer_profiles")
    audit.require(isinstance(profiles, list) and len(profiles) == len(STREAMS) * len(OBSERVERS),
                  "completion", "exactly 48 observer profiles required")
    for index, profile in enumerate(profiles):
        audit.require(isinstance(profile, dict), "profile", "profile object required", index=index)
        stream, observer_index = divmod(index, len(OBSERVERS))
        seed, family = STREAMS[stream]
        expected = {
            "stream": stream, "seed": seed, "family": family,
            "observer": OBSERVERS[observer_index], "observer_updates": HORIZON,
            "completed_policy_steps": HORIZON, "zero_evidence_rejects": 0,
            "three_policy_state_array_bytes": 3 * 2 * (8 + 1),
        }
        for field, value in expected.items():
            audit.equal(profile.get(field), value, "profile", index=index, field=field)
        for field in ("observer_cpu_seconds", "wall_seconds", "cpu_seconds"):
            value = profile.get(field)
            audit.require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
                          "resources", "finite nonnegative profile time required",
                          index=index, field=field)
        violation = profile.get("maximum_invariant_violation")
        audit.require(type(violation) in (int, float) and math.isfinite(violation)
                      and 0 <= violation < 3e-12,
                      "profile", "reported invariant maximum outside admitted tolerance", index=index)
        size = profile.get("state_array_bytes")
        audit.require(type(size) is int and size > 0, "resources",
                      "positive integer observer state array size required", index=index)
        if observer_index < len(BINS):
            expected_size = 8 * 8 * (7 * BINS[observer_index] + 1)
            audit.equal(size, expected_size, "resources", index=index, field="state_array_bytes")
    audit.details["observer_profile_count"] = len(profiles)


def literal_replay(audit, arrays):
    """Replay H/W/R literally; retain no dependency on the tested primitives."""
    recomputed = []
    for stream, (seed, family) in enumerate(STREAMS):
        ideal_value, ideal_flag = [0, 0], [False, False]
        actual_values = [[0, 0] for _ in ARMS]
        actual_flags = [[False, False] for _ in ARMS]
        numeric_q2 = [0 for _ in ARMS]
        validity_errors = [0 for _ in ARMS]
        event_errors = [0 for _ in ARMS]
        call_totals = [0 for _ in ARMS]
        for step in range(HORIZON):
            payload = int(arrays["payload_code"][stream, step])
            event = int(arrays["event"][stream, step])

            # The ideal state is a separate literal machine driven by events.
            if event == 1:
                if not ideal_flag[0]:
                    ideal_value[0] = payload
                ideal_value[1] = payload
                ideal_flag[0] = True
                ideal_flag[1] = True
            elif event == 2:
                ideal_value[0] = 0
                ideal_value[1] = 0
                ideal_flag[0] = False
                ideal_flag[1] = False
            # event == 0: retain both values and flags, including valid zero.

            for arm, name in enumerate(ARMS):
                action = int(arrays["actions"][stream, step, arm])
                value, flag = actual_values[arm], actual_flags[arm]
                if action == 0:
                    calls = 2
                elif action == 1:
                    was_empty = not flag[0]
                    calls = 4 + int(was_empty)
                    if was_empty:
                        value[0] = payload
                    value[1] = payload
                    flag[0] = True
                    flag[1] = True
                else:  # action == 2 has already been range-validated.
                    calls = 4
                    value[0] = 0
                    value[1] = 0
                    flag[0] = False
                    flag[1] = False

                context = {"stream": stream, "step": step, "arm": name}
                audit.equal(int(arrays["calls"][stream, step, arm]), calls,
                            "literal_calls", **context)
                for slot in range(2):
                    audit.equal(int(arrays["values"][stream, step, arm, slot]), value[slot],
                                "literal_values", slot=slot, **context)
                    audit.equal(bool(arrays["flags"][stream, step, arm, slot]), flag[slot],
                                "literal_flags", slot=slot, **context)
                    difference = value[slot] - ideal_value[slot]
                    numeric_q2[arm] += difference * difference
                    validity_errors[arm] += int(flag[slot] != ideal_flag[slot])
                event_errors[arm] += int(action != event)
                call_totals[arm] += calls

        for arm, name in enumerate(ARMS):
            numeric = Fraction(numeric_q2[arm], HORIZON * PAYLOAD_SCALE * PAYLOAD_SCALE)
            flags = Fraction(validity_errors[arm], HORIZON)
            memory = (numeric + flags) / 10
            operation_cost = Fraction(COST_Q24 * call_totals[arm], Q * 5 * HORIZON)
            metrics = {
                "memory_error": memory,
                "objective": memory + operation_cost,
                "numeric_squared_error_per_step": numeric,
                "flag_squared_error_per_step": flags,
                "event_error_rate_secondary": Fraction(event_errors[arm], HORIZON),
                "projected_mem_calls_total": Fraction(call_totals[arm]),
                "projected_mem_calls_per_step": Fraction(call_totals[arm], HORIZON),
            }
            recomputed.append({
                "stream": stream, "seed": seed, "family": family, "arm": name,
                "observer": OBSERVERS[arm // len(POLICIES)],
                "policy": POLICIES[arm % len(POLICIES)], "metrics": metrics,
                "integer_accumulators": {
                    "numeric_squared_code_error": numeric_q2[arm],
                    "slot_flag_mismatches": validity_errors[arm],
                    "action_event_mismatches": event_errors[arm],
                    "projected_mem_calls": call_totals[arm],
                },
            })
    audit.details.update(
        ideal_transitions_replayed=len(STREAMS) * HORIZON,
        actual_arm_transitions_replayed=len(STREAMS) * len(ARMS) * HORIZON,
        literal_values_compared=len(STREAMS) * len(ARMS) * HORIZON * 2,
        literal_flags_compared=len(STREAMS) * len(ARMS) * HORIZON * 2,
        literal_calls_compared=len(STREAMS) * len(ARMS) * HORIZON,
    )
    return recomputed


def check_report_metrics(audit, report, recomputed):
    measured = report.get("per_stream_policy")
    audit.require(isinstance(measured, list) and len(measured) == len(STREAMS) * len(ARMS),
                  "completion", "exactly 144 stream/arm score records required")
    for index, (actual, expected) in enumerate(zip(measured, recomputed)):
        audit.require(isinstance(actual, dict), "metric", "score record object required", index=index)
        arm_index = index % len(ARMS)
        identifiers = {key: expected[key] for key in ("stream", "seed", "family", "observer", "policy")}
        identifiers["observer_profile_index"] = len(OBSERVERS) * expected["stream"] + arm_index // len(POLICIES)
        for key, value in identifiers.items():
            audit.equal(actual.get(key), value, "score_identity", index=index, field=key)
        context = {"stream": expected["stream"], "arm": expected["arm"]}
        for name in METRICS:
            target = expected["metrics"][name]
            if name == "projected_mem_calls_total":
                audit.require(type(actual.get(name)) is int, "metric",
                              "integer projected call total required", **context)
                audit.equal(actual[name], int(target), "metric_calls_total", **context)
            else:
                audit.metric(actual.get(name), target, name, **context)
    audit.details["score_records_compared"] = len(measured)


def json_recomputed(rows):
    result = []
    for row in rows:
        output = {key: value for key, value in row.items() if key != "metrics"}
        output["metrics"] = {key: (int(value) if key == "projected_mem_calls_total" else float(value))
                             for key, value in row["metrics"].items()}
        output["exact_memory_error"] = str(row["metrics"]["memory_error"])
        output["exact_objective"] = str(row["metrics"]["objective"])
        result.append(output)
    return result


def exact_mean(rows, metric):
    return sum((row["metrics"][metric] for row in rows), Fraction(0)) / len(rows)


def grouped_arm_means(rows):
    result = []
    for arm in ARMS:
        members = [row for row in rows if row["arm"] == arm]
        result.append({
            "arm": arm, "stream_count": len(members),
            "mean_per_stream": {metric: float(exact_mean(members, metric)) for metric in METRICS},
            "projected_mem_calls_all_streams": int(sum(
                (row["metrics"]["projected_mem_calls_total"] for row in members), Fraction(0))),
        })
    return result


def paired_means(rows):
    return {metric: float(sum((row["differences"][metric] for row in rows), Fraction(0)) / len(rows))
            for metric in DIFFERENCE_METRICS}


def paired_comparisons(rows):
    indexed = {(row["stream"], row["arm"]): row for row in rows}
    comparisons = []
    for arm in ARMS[:len(BINS) * len(POLICIES)]:
        paired = []
        for stream, (seed, family) in enumerate(STREAMS):
            candidate = indexed[stream, arm]["metrics"]
            baseline = indexed[stream, BASELINE_ARM]["metrics"]
            paired.append({
                "stream": stream, "seed": seed, "family": family,
                "differences": {key: candidate[key] - baseline[key] for key in DIFFERENCE_METRICS},
            })
        comparisons.append({
            "candidate_arm": arm, "baseline_arm": BASELINE_ARM,
            "difference_direction": "candidate minus baseline; negative means lower error/objective/calls",
            "paired_stream_count": len(paired),
            "overall_mean_difference": paired_means(paired),
            "per_family": [
                {"family": family, "paired_stream_count": len(SEEDS),
                 "mean_difference": paired_means([row for row in paired if row["family"] == family])}
                for family in FAMILIES
            ],
            "per_seed_six_family_mean": [
                {"seed": seed, "family_count": len(FAMILIES),
                 "mean_difference": paired_means([row for row in paired if row["seed"] == seed])}
                for seed in SEEDS
            ],
            "per_stream": [
                {"stream": row["stream"], "seed": row["seed"], "family": row["family"],
                 "differences": {key: float(value) for key, value in row["differences"].items()}}
                for row in paired
            ],
        })
    return comparisons


def reported_resources(report):
    summaries = []
    for observer in OBSERVERS:
        profiles = [p for p in report["observer_profiles"] if p["observer"] == observer]
        summaries.append({
            "observer": observer, "stream_count": len(profiles),
            "shared_by_three_policies": True,
            "observer_cpu_seconds_total": math.fsum(p["observer_cpu_seconds"] for p in profiles),
            "rollout_cpu_seconds_total": math.fsum(p["cpu_seconds"] for p in profiles),
            "rollout_wall_seconds_total": math.fsum(p["wall_seconds"] for p in profiles),
            "state_array_bytes_min": min(p["state_array_bytes"] for p in profiles),
            "state_array_bytes_max": max(p["state_array_bytes"] for p in profiles),
            "maximum_reported_invariant_violation": max(p["maximum_invariant_violation"] for p in profiles),
        })
    return {
        "scope": "Reported run resources; clocks and posterior invariants are not independently replayed.",
        "development_wall_seconds": report["wall_seconds"],
        "development_cpu_seconds": report["cpu_seconds"],
        "by_observer": summaries,
        "accounting": report.get("accounting"),
    }


def make_summary(report, protocol, rows, input_identities):
    return {
        "schema": "hepta.bounded-uniform.independent-summary.v1", "status": "PASS",
        "input_identities": input_identities,
        "scope": {
            "kind": "fixed development D; no additional experimental run",
            "stream_count": len(STREAMS), "arm_count": len(ARMS), "horizon": HORIZON,
            "seeds": list(SEEDS), "family_strata": list(FAMILIES),
            "independent_seed_count": len(SEEDS), "episodes_per_seed_family": 1,
            "scientific_E_runs": 0, "new_training_runs": 0, "native_calls": 0,
            "averaging": "Equal stream weights; each seed contributes all six fixed families."
        },
        "statistical_interpretation": (
            "Descriptive paired results only. Two seeds do not support a significance claim here. "
            "The six families are fixed strata, not six independent seed replications. "
            "No confidence intervals, p-values, best-arm selection, or confirmatory E claim are produced."
        ),
        "information_caveat": protocol["information_caveat"],
        "cost_caveat": protocol["cost_caveat"],
        "overall": grouped_arm_means(rows),
        "per_family": [
            {"family": family, "seed_count": len(SEEDS),
             "arms": grouped_arm_means([row for row in rows if row["family"] == family])}
            for family in FAMILIES
        ],
        "per_seed_six_family_mean": [
            {"seed": seed, "family_count": len(FAMILIES),
             "arms": grouped_arm_means([row for row in rows if row["seed"] == seed])}
            for seed in SEEDS
        ],
        "uniform_minus_frozen_gaussian_margin": paired_comparisons(rows),
        "reported_resources": reported_resources(report),
        "audit_limits": [
            "The checker replays recorded actions and events, not the observer or policy decision rule.",
            "Source byte consistency and a completed trace do not independently prove historical execution ordering.",
            "The checker does not regenerate data or turn declared generator constants into learned parameters.",
        ],
    }


def write_json(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory; existing outputs are never overwritten")
    parser.add_argument("--source-root", type=Path,
                        default=Path(__file__).resolve().parent / "cell-latest" / "research",
                        help="research root with frozen source files matching RESULT.json")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    result_path, trace_path = args.result.resolve(), args.trace.resolve()
    source_root = args.source_root.resolve()
    wall, cpu = time.perf_counter(), time.process_time()
    audit = Audit()
    report, protocol, rows = {}, {}, []
    identities = {}
    phase, status, error = "inputs", "FAIL", None
    try:
        identities = {
            "result": file_identity(result_path), "trace": file_identity(trace_path),
            "checker": file_identity(Path(__file__).resolve()),
        }
        report = read_json(result_path)
        phase = "result_header"
        check_report_header(audit, report)
        require_identity(audit, report.get("trace"), identities["trace"], "TRACE.npz")
        phase = "source_and_protocol_identity"
        protocol, source_identities = check_sources(audit, report, source_root, result_path)
        phase = "trace_schema_and_completion"
        arrays = load_trace(audit, trace_path)
        phase = "observer_profile_completeness"
        check_profiles(audit, report)
        phase = "independent_literal_replay"
        rows = literal_replay(audit, arrays)
        phase = "score_comparison"
        check_report_metrics(audit, report, rows)
        phase = "final_identity_stability"
        require_identity(audit, identities["trace"], file_identity(trace_path), "TRACE.npz after replay")
        require_identity(audit, identities["result"], file_identity(result_path), "RESULT.json after replay")
        for key in SOURCE_KEYS:
            require_identity(audit, source_identities[key], file_identity(source_root / key), key + " after replay")
        status = "PASS" if not audit.failures else "FAIL"
        phase = "completed"
    except (AuditFailure, OSError, ValueError) as caught:
        error = str(caught)
        if not audit.failures:
            audit.failure("artifact_error", error, phase=phase)
        status = "FAIL"
    except Exception as caught:
        error = repr(caught)
        audit.failure("checker_error", error, phase=phase, traceback=traceback.format_exc())
        status = "ERROR"

    if status == "PASS":
        summary = make_summary(report, protocol, rows, identities)
    else:
        summary = {
            "schema": "hepta.bounded-uniform.independent-summary.v1",
            "status": "NOT_VALIDATED", "input_identities": identities,
            "reason": "Independent completeness/replay/identity checks did not all pass; no aggregate is promoted.",
            "check_status": status, "error": error, "failure_counts": dict(audit.failures),
        }
    write_json(output / "SUMMARY.json", summary)
    check = {
        "schema": "hepta.bounded-uniform.independent-check.v1", "status": status,
        "phase": phase, "error": error,
        "result_path": str(result_path), "trace_path": str(trace_path),
        "input_identities": identities, "summary_identity": file_identity(output / "SUMMARY.json"),
        "python": platform.python_version(), "numpy": np.__version__,
        "checks_performed": audit.checks, "failure_count": sum(audit.failures.values()),
        "failure_counts": dict(audit.failures), "error_samples": audit.samples,
        "maximum_error_samples": MAX_ERROR_SAMPLES,
        "details": audit.details,
        "metric_comparison_tolerance": {"absolute": METRIC_ATOL, "relative": METRIC_RTOL},
        "scoring_constants": {"payload_scale": PAYLOAD_SCALE, "Q": Q, "COST_Q24": COST_Q24,
                              "memory_denominator": 10, "calls_denominator": 5},
        "recomputed_per_stream_policy": json_recomputed(rows),
        "method": (
            "Independent literal first/latest state machines from empty state for actions and events; "
            "integer squared code errors and mismatch counts; Fraction scoring before float JSON comparison. "
            "No tested observer, risk, memory, policy, development, or data-generator function is imported."
        ),
        "statistical_scope": "Two seed clusters with six fixed family strata; no significance or confidence interval.",
        "scientific_E_runs": 0, "new_training_runs": 0, "native_calls": 0,
        "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
    }
    write_json(output / "CHECK.json", check)
    print(json.dumps({"status": status, "output": str(output),
                      "failure_count": sum(audit.failures.values()),
                      "replayed_arm_steps": audit.details.get("actual_arm_transitions_replayed", 0)}, sort_keys=True))
    return 0 if status == "PASS" else (2 if status == "ERROR" else 1)


if __name__ == "__main__":
    sys.exit(main())
