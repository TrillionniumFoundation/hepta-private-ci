#!/usr/bin/env python3
"""Author fixed unit-margin vectors with an independent exact decoding oracle.

This program has not been executed as part of the static Core delivery.
It creates inputs/expected values only; it never interprets or calls Core/HIA.
A subsequent run requires its own frozen invocation and resource receipt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

CASES = [
    ["zero_equal_01","00000000","00000000"],
    ["zero_equal_02","00000000","80000000"],
    ["zero_equal_03","80000000","00000000"],
    ["zero_equal_04","80000000","80000000"],
    ["zero_equal_05","3f800000","3f800000"],
    ["zero_equal_06","bf800000","bf800000"],
    ["zero_equal_07","7f7fffff","7f7fffff"],
    ["zero_equal_08","ff7fffff","ff7fffff"],
    ["exact_unit_01","3f800000","00000000"],
    ["exact_unit_02","3f800000","80000000"],
    ["exact_unit_03","00000000","bf800000"],
    ["exact_unit_04","80000000","bf800000"],
    ["exact_unit_05","40000000","3f800000"],
    ["exact_unit_06","bf800000","c0000000"],
    ["exact_unit_07","3f000000","bf000000"],
    ["exact_unit_08","bf000000","3f000000"],
    ["signed_tiny_01","3f800000","00000001"],
    ["signed_tiny_02","3f800000","80000001"],
    ["signed_tiny_03","00000001","bf800000"],
    ["signed_tiny_04","80000001","bf800000"],
    ["signed_tiny_05","3f7fffff","80000001"],
    ["signed_tiny_06","3f800001","00000001"],
    ["signed_tiny_07","80000001","bf800001"],
    ["signed_tiny_08","00000001","bf7fffff"],
    ["half_boundary_01","3effffff","bf000000"],
    ["half_boundary_02","3f000000","beffffff"],
    ["half_boundary_03","3f000001","bf000000"],
    ["half_boundary_04","3f000000","bf000001"],
    ["half_boundary_05","3effffff","bf000001"],
    ["half_boundary_06","3f000001","beffffff"],
    ["half_boundary_07","3effffff","beffffff"],
    ["half_boundary_08","3f000001","bf000001"],
    ["clip_boundary_01","4b000000","4affffff"],
    ["clip_boundary_02","4b000001","4b000000"],
    ["clip_boundary_03","4b000001","4affffff"],
    ["clip_boundary_04","4affffff","4b000001"],
    ["clip_boundary_05","caffffff","cb000000"],
    ["clip_boundary_06","cb000000","cb000001"],
    ["clip_boundary_07","caffffff","cb000001"],
    ["clip_boundary_08","cb000001","cb000000"],
    ["extreme_finite_01","7f7fffff","7f7ffffe"],
    ["extreme_finite_02","7f7ffffe","7f7fffff"],
    ["extreme_finite_03","ff7ffffe","ff7fffff"],
    ["extreme_finite_04","ff7fffff","ff7ffffe"],
    ["extreme_finite_05","7f7fffff","ff7fffff"],
    ["extreme_finite_06","ff7fffff","7f7fffff"],
    ["extreme_finite_07","7f7fffff","00000000"],
    ["extreme_finite_08","00000000","ff7fffff"],
    ["subnormal_01","00000001","00000000"],
    ["subnormal_02","00000000","00000001"],
    ["subnormal_03","007fffff","00000000"],
    ["subnormal_04","00800000","00000000"],
    ["subnormal_05","007fffff","807fffff"],
    ["subnormal_06","3f800000","007fffff"],
    ["subnormal_07","3f800000","80800000"],
    ["subnormal_08","807fffff","bf800000"],
    ["nonfinite_01","7f800000","00000000"],
    ["nonfinite_02","00000000","ff800000"],
    ["nonfinite_03","7fc00000","3f800000"],
    ["nonfinite_04","3f800000","ffc00000"],
    ["nonfinite_05","7f800001","ff7fffff"],
    ["nonfinite_06","7f7fffff","ff800001"],
    ["nonfinite_07","7fffffff","00000000"],
    ["nonfinite_08","00000000","ffffffff"],
    ["saturated_shift_01","3f800000","33000000"],
    ["saturated_shift_02","3f800000","b3000000"],
    ["saturated_shift_03","3f800000","337fffff"],
    ["saturated_shift_04","3f800000","b37fffff"],
    ["saturated_shift_05","3f800001","33800000"],
    ["saturated_shift_06","3f7fffff","b3800000"],
    ["saturated_shift_07","3f7fffff","b37fffff"],
    ["saturated_shift_08","33800000","bf7fffff"],
]

EXPORT = "unit_margin_f32_bits"
CORE_FILE_LIMIT = 65536
OUTPUT_FILE_LIMIT = 1048576


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_bounded(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input_size_cap")
    return data


def parse_raw(text):
    if type(text) is not str or re.fullmatch("[0-9a-f]{8}", text) is None:
        raise ValueError("noncanonical_raw_word")
    return int(text, 16)


def exact_units(raw):
    """Exact signed units of 2^-149; None iff exponent is 255.

    This uses only IEEE binary32 sign/exponent/fraction decoding.
    It does not use a key, clipped exponent, grid rounding, or Core helper.
    """
    if type(raw) is not int or not 0 <= raw < (1 << 32):
        raise ValueError("raw_outside_u32")
    exponent = (raw >> 23) & 255
    fraction = raw & ((1 << 23) - 1)
    if exponent == 255:
        return None
    if exponent == 0:
        units = fraction
    else:
        units = ((1 << 23) + fraction) << (exponent - 1)
    return -units if raw & (1 << 31) else units


def expected_unit_margin(left, right):
    left_units = exact_units(left)
    right_units = exact_units(right)
    if left_units is None or right_units is None:
        return 0
    return int(left_units - right_units >= (1 << 149))


def write_new(path, data):
    if len(data) > OUTPUT_FILE_LIMIT:
        raise ValueError("output_size_cap")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def perform(args, trace):
    if re.fullmatch("[0-9a-f]{64}", args.core_sha256) is None:
        raise ValueError("invalid_core_sha256")
    source_path = Path(__file__).resolve()
    source_before = read_bounded(source_path, OUTPUT_FILE_LIMIT)
    core_path = Path(args.core).resolve()
    core_before = read_bounded(core_path, CORE_FILE_LIMIT)
    trace["source_before"] = identity(source_before)
    trace["core_before"] = identity(core_before)
    if trace["core_before"]["sha256"] != args.core_sha256:
        raise ValueError("core_identity_mismatch")
    out_dir = Path(args.output)
    out_dir.mkdir(parents=False, exist_ok=False)
    trace["output_directory_created"] = True
    labels = set()
    cases = []
    histogram = {"0": 0, "1": 0}
    for label, left_hex, right_hex in CASES:
        trace["oracle_cases_attempted"] += 1
        if label in labels or type(label) is not str:
            raise ValueError("duplicate_or_invalid_label")
        labels.add(label)
        left = parse_raw(left_hex)
        right = parse_raw(right_hex)
        expected = expected_unit_margin(left, right)
        cases.append({"function": EXPORT, "arguments": [left, right],
                      "expected": {"status": "returned", "values": [expected]}})
        histogram[str(expected)] += 1
        trace["oracle_cases_completed"] += 1
    if len(cases) != 72:
        raise ValueError("fixed_roster_count")
    workload = {
        "schema": "hepta.hia.agent.workload.v1",
        "cases": cases,
        "warmup_iterations": 0,
        "repetitions": 1,
    }
    workload_bytes = canonical(workload)
    write_new(out_dir / "UNIT_MARGIN_WORKLOAD_72_V1.json", workload_bytes)
    trace["outputs_written"].append(
        {"name": "UNIT_MARGIN_WORKLOAD_72_V1.json", **identity(workload_bytes)})
    manifest = {
        "schema": "pft.hia-unit-margin.vector-authoring.v1",
        "export": EXPORT,
        "case_count": len(cases),
        "case_order": [row[0] for row in CASES],
        "expected_histogram": histogram,
        "oracle": "exact signed integer units 2^-149; threshold 2^149",
        "core_identity": identity(core_before),
        "author_source_identity": identity(source_before),
        "workload_identity": identity(workload_bytes),
        "core_interpretations": 0,
        "hia_calls": 0,
        "native_calls": 0,
        "tests_executed": 0,
        "qualification_claim": None,
    }
    manifest_bytes = canonical(manifest)
    write_new(out_dir / "VECTOR_AUTHORING_MANIFEST_V1.json", manifest_bytes)
    trace["outputs_written"].append(
        {"name": "VECTOR_AUTHORING_MANIFEST_V1.json", **identity(manifest_bytes)})
    source_after = read_bounded(source_path, OUTPUT_FILE_LIMIT)
    core_after = read_bounded(core_path, CORE_FILE_LIMIT)
    trace["source_after"] = identity(source_after)
    trace["core_after"] = identity(core_after)
    if source_after != source_before or core_after != core_before:
        raise ValueError("source_or_core_changed")
    trace["source_and_core_unchanged"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", required=True)
    parser.add_argument("--core-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    wall_start = time.perf_counter()
    usage_start = resource.getrusage(resource.RUSAGE_SELF)
    trace = {
        "schema": "pft.hia-unit-margin.vector-authoring-receipt.v1",
        "status": "started",
        "oracle_cases_attempted": 0,
        "oracle_cases_completed": 0,
        "outputs_written": [],
        "output_directory_created": False,
        "source_and_core_unchanged": False,
        "Core_interpretations": 0,
        "HIA_calls": 0,
        "native_calls": 0,
        "tests_executed": 0,
        "external_cost": None,
    }
    code = 0
    try:
        perform(args, trace)
        trace["status"] = "completed"
    except BaseException as exc:
        code = 1
        trace["status"] = "failed"
        trace["error_type"] = type(exc).__name__
        trace["error"] = str(exc)
    finally:
        usage_end = resource.getrusage(resource.RUSAGE_SELF)
        trace["resource_self"] = {
            "wall_seconds": time.perf_counter() - wall_start,
            "cpu_user_seconds": usage_end.ru_utime - usage_start.ru_utime,
            "cpu_system_seconds": usage_end.ru_stime - usage_start.ru_stime,
            "maxrss_native_units": usage_end.ru_maxrss,
            "maxrss_unit": "KiB on Linux; platform-defined elsewhere",
            "not_a_child_process_resource_enforcement": True,
        }
        sys.stdout.buffer.write(canonical(trace))
        sys.stdout.buffer.flush()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
