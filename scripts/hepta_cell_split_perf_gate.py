#!/usr/bin/env python3
"""Read-only, provenance-honest comparison of four Hepta CellSplit workloads.

This compares supplied measurements; it does not run models, authenticate
hardware, verify signatures, or issue production/activation authorization.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

SCOPES = (64, 256, 1024, 4096)
MODES = ("no_split", "logical_split", "optimized_logical_split", "physical_split")
TRACE_FIELD = "attempted_request_trace_sha256"
# Host counters are exact u64 quantities. Conversion through float silently
# erases distinctions above 2**53, including terminal accounting mismatches.
COUNT_FIELDS = frozenset(
    {
        "attempted",
        "completed",
        "communication_bytes",
        "rss_peak_bytes",
        "native_backend_calls",
        "native_batch_requests",
        "fsync_count",
        "failed_requests",
    }
)
MAX_U64 = (1 << 64) - 1

FIELDS = (
    "attempted",
    "completed",
    "elapsed_seconds",
    "p50_ms",
    "p95_ms",
    "p99_ms",
    "cpu_seconds",
    "rss_peak_bytes",
    "communication_bytes",
    "native_backend_calls",
    "native_batch_requests",
    "fsync_count",
    "lock_wait_ms",
    "recovery_ms",
    "failed_requests",
    "negative_transfer_rate",
)


class InvalidEvidence(ValueError):
    """Input does not supply an exact, comparable measurement matrix."""


def _unique_json_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject contradictory keys before any independent evidence parsing."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InvalidEvidence(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_nonfinite_json(value: str) -> None:
    raise InvalidEvidence(f"non-finite JSON literal: {value}")


def strict_json_loads(raw: bytes | str) -> Any:
    """Shared strict decoder for capture, offline review and CLI inputs."""
    return json.loads(
        raw,
        object_pairs_hook=_unique_json_fields,
        parse_constant=_reject_nonfinite_json,
    )


def positive_number(value: Any, field: str, *, allow_zero: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidEvidence(f"{field}: expected numeric measurement")
    value = float(value)
    if not math.isfinite(value) or value < 0 or (not allow_zero and value == 0):
        raise InvalidEvidence(f"{field}: non-finite or invalid measurement")
    return value


def exact_count(value: Any, field: str, *, allow_zero: bool = True) -> int:
    if (
        type(value) is not int
        or value < 0
        or value > MAX_U64
        or (not allow_zero and value == 0)
    ):
        raise InvalidEvidence(
            f"{field}: expected exact unsigned 64-bit integer measurement"
        )
    return value


def validate_run_numbers(
    entry: dict[str, Any], scope: int, mode: str
) -> dict[str, Any]:
    """Check one host measurement before executing another expensive workload."""
    key = (scope, mode)
    vals = {
        field: (
            exact_count(
                entry.get(field),
                f"{scope}/{mode}/{field}",
                allow_zero=field not in ("attempted", "completed"),
            )
            if field in COUNT_FIELDS
            else positive_number(
                entry.get(field),
                f"{scope}/{mode}/{field}",
                allow_zero=field != "elapsed_seconds",
            )
        )
        for field in FIELDS
    }
    if vals["completed"] + vals["failed_requests"] != vals["attempted"]:
        raise InvalidEvidence(f"{key}: inconsistent terminal request accounting")
    if not vals["p50_ms"] <= vals["p95_ms"] <= vals["p99_ms"]:
        raise InvalidEvidence(f"{key}: percentiles out of order")
    if vals["native_batch_requests"] > vals["completed"]:
        raise InvalidEvidence(f"{key}: impossible native batch accounting")
    if vals["native_batch_requests"] and not vals["native_backend_calls"]:
        raise InvalidEvidence(f"{key}: native batch requests without a backend call")
    if vals["negative_transfer_rate"] > 1:
        raise InvalidEvidence(f"{key}: negative-transfer rate is not a fraction")
    # A run that completed real model requests cannot claim a measured
    # zero-cost CPU, zero resident memory, zero backend work or zero recovery.
    # Such packets are incomplete diagnostics, not exceptional performance.
    # This is only a plausibility check; independently signed target-host
    # provenance remains a separate required production gate.
    for field in (
        "p50_ms",
        "cpu_seconds",
        "rss_peak_bytes",
        "native_backend_calls",
        "recovery_ms",
    ):
        if vals[field] == 0:
            raise InvalidEvidence(
                f"{scope}/{mode}: missing nonzero observation of {field}"
            )
    vals["throughput_rps"] = vals["completed"] / vals["elapsed_seconds"]
    vals["cpu_per_request_s"] = vals["cpu_seconds"] / vals["completed"]
    vals["communication_per_request_bytes"] = (
        vals["communication_bytes"] / vals["completed"]
    )
    vals["fsync_per_request"] = vals["fsync_count"] / vals["completed"]
    vals["lock_wait_per_request_ms"] = vals["lock_wait_ms"] / vals["completed"]
    vals["failure_rate"] = vals["failed_requests"] / vals["attempted"]
    vals["native_batch_requests_per_call"] = (
        vals["native_batch_requests"] / vals["native_backend_calls"]
        if vals["native_backend_calls"]
        else 0.0
    )
    return vals


def exact_per_request_count_regressed(
    candidate: dict[str, Any], baseline: dict[str, Any], field: str
) -> bool:
    """Compare count/request ratios with exact integers, even beyond 2**53."""
    return (
        candidate[field] * baseline["completed"]
        > baseline[field] * candidate["completed"]
    )


def analyze(packet: dict[str, Any], max_p99_regression: float = 0.0) -> dict[str, Any]:
    if packet.get("schema") != "hepta.cell-split.performance.v1":
        raise InvalidEvidence("unsupported schema")
    if not isinstance(packet.get("source_sha"), str) or not re.fullmatch(
        r"[0-9a-f]{40}", packet["source_sha"]
    ):
        raise InvalidEvidence("missing exact 40-character source SHA")
    for field in ("hardware_id", "model_digest", "workload_digest"):
        if not isinstance(packet.get(field), str) or not packet[field]:
            raise InvalidEvidence(f"missing {field}")
    if not 0 <= max_p99_regression < 1:
        raise InvalidEvidence("p99 regression limit must be in [0,1)")
    raw = packet.get("runs")
    if not isinstance(raw, list) or len(raw) != len(SCOPES) * len(MODES):
        raise InvalidEvidence(
            "requires exactly four modes at each of four scope counts"
        )

    measurements: dict[tuple[int, str], dict[str, Any]] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise InvalidEvidence("each run must be an object")
        scope = entry.get("scopes")
        mode = entry.get("mode")
        if type(scope) is not int or scope not in SCOPES or mode not in MODES:
            raise InvalidEvidence("invalid mode or scope")
        key = (scope, mode)
        if key in measurements:
            raise InvalidEvidence(f"duplicate run {key}")
        trace = entry.get(TRACE_FIELD)
        if not isinstance(trace, str) or not re.fullmatch(r"[0-9a-f]{64}", trace):
            raise InvalidEvidence(
                f"{scope}/{mode}: missing canonical attempted request trace SHA-256"
            )
        vals = validate_run_numbers(entry, scope, mode)
        vals[TRACE_FIELD] = trace
        measurements[key] = vals
    if len(measurements) != 16:
        raise InvalidEvidence("missing mode/scope combination")
    # Equal request counts alone do not demonstrate a frozen workload. The
    # target-host runner must report the digest of the actual ordered input
    # request identities; the independent observer must separately attest it.
    if len({row[TRACE_FIELD] for row in measurements.values()}) != 1:
        raise InvalidEvidence("all sixteen runs must use the same frozen request trace")
    if len({row["attempted"] for row in measurements.values()}) != 1:
        raise InvalidEvidence(
            "all sixteen runs must attempt the same frozen workload size"
        )

    comparisons = []
    violations = []
    for scope in SCOPES:
        baseline = measurements[(scope, "no_split")]
        logical = measurements[(scope, "logical_split")]
        optimized = measurements[(scope, "optimized_logical_split")]
        physical = measurements[(scope, "physical_split")]
        # All four modes must attempt the same frozen workload. Otherwise
        # performance gains could be manufactured by dropping difficult work.
        if (
            len(
                {
                    baseline["attempted"],
                    logical["attempted"],
                    optimized["attempted"],
                    physical["attempted"],
                }
            )
            != 1
        ):
            raise InvalidEvidence(f"{scope}: modes attempted different request counts")
        comparisons.append(
            {
                "scopes": scope,
                "no_split": baseline,
                "logical_split": logical,
                "optimized_logical_split": optimized,
                "physical_split": physical,
                "optimized_throughput_ratio": (
                    optimized["throughput_rps"] / logical["throughput_rps"]
                ),
                "physical_throughput_ratio": (
                    physical["throughput_rps"] / baseline["throughput_rps"]
                ),
            }
        )
        # Tighten against the logical-split control, not a different workload.
        if optimized["throughput_rps"] < logical["throughput_rps"]:
            violations.append(f"{scope}: optimized throughput below logical split")
        for percentile in ("p50_ms", "p95_ms", "p99_ms"):
            if optimized[percentile] > logical[percentile] * (1 + max_p99_regression):
                violations.append(
                    f"{scope}: optimized {percentile.removesuffix('_ms')} regressed"
                )
        for key in (
            "cpu_per_request_s",
            "lock_wait_per_request_ms",
            "rss_peak_bytes",
            "recovery_ms",
        ):
            if optimized[key] > logical[key]:
                violations.append(f"{scope}: optimized {key} regressed")
        for field, metric in (
            ("communication_bytes", "communication_per_request_bytes"),
            ("fsync_count", "fsync_per_request"),
        ):
            if exact_per_request_count_regressed(optimized, logical, field):
                violations.append(f"{scope}: optimized {metric} regressed")
        if optimized["failure_rate"] > logical["failure_rate"]:
            violations.append(f"{scope}: optimized failure rate regressed")
        if optimized["negative_transfer_rate"] > logical["negative_transfer_rate"]:
            violations.append(f"{scope}: optimized negative transfer regressed")

        # Physical split pays an additional IPC / placement / recovery tax.
        # It must independently beat the no-change baseline instead of
        # inheriting the optimized-logical pass result.
        if physical["throughput_rps"] < baseline["throughput_rps"]:
            violations.append(f"{scope}: physical throughput below no-split")
        for percentile in ("p50_ms", "p95_ms", "p99_ms"):
            if physical[percentile] > baseline[percentile] * (1 + max_p99_regression):
                violations.append(
                    f"{scope}: physical {percentile.removesuffix('_ms')} regressed"
                )
        for key in (
            "cpu_per_request_s",
            "lock_wait_per_request_ms",
            "rss_peak_bytes",
            "recovery_ms",
        ):
            if physical[key] > baseline[key]:
                violations.append(f"{scope}: physical {key} regressed")
        for field, metric in (
            ("communication_bytes", "communication_per_request_bytes"),
            ("fsync_count", "fsync_per_request"),
        ):
            if exact_per_request_count_regressed(physical, baseline, field):
                violations.append(f"{scope}: physical {metric} regressed")
        if physical["failure_rate"] > baseline["failure_rate"]:
            violations.append(f"{scope}: physical failure rate regressed")
        if physical["negative_transfer_rate"] > baseline["negative_transfer_rate"]:
            violations.append(f"{scope}: physical negative transfer regressed")

    return {
        "schema": "hepta.cell-split.performance.comparison.v1",
        "source_sha": packet["source_sha"],
        "hardware_id": packet["hardware_id"],
        "workload_digest": packet["workload_digest"],
        "model_digest": packet["model_digest"],
        TRACE_FIELD: next(iter(measurements.values()))[TRACE_FIELD],
        "comparative_gate_passed": not violations,
        "violations": violations,
        "comparisons": comparisons,
        # Signatures, target-host origin and future-window receipts must be
        # verified by an independently controlled production acceptance owner.
        "production_evidence_verified": False,
        "production_activation_authorized": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-p99-regression", type=float, default=0.0)
    args = parser.parse_args()
    try:
        packet = strict_json_loads(args.input.read_text(encoding="utf-8"))
        result = analyze(packet, args.max_p99_regression)
    except (InvalidEvidence, ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    output = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    return 0 if result["comparative_gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
