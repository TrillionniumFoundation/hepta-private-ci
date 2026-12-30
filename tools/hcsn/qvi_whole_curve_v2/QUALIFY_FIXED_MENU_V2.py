#!/usr/bin/env python3
"""Execute four frozen whole-curve arms and preserve success and failure rows."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time
from bound_io import Rows, encoded, frozen_cases, sha, sources
from BOUND_FIXED_NATIVE_MENU import RADIUS, COMMON, directions, inputs_for_curve
from curve_envelope_v2 import bound_native_curve
from gain_envelopes import signed_softplus_bound
from independent_checks import run_checks
from kernel_certificate import intended_rational_spec, pinned_field_real_lift

EXACT_PIN = (1425099, "636981ea77e0f7d233c7e3011f82d5a93a1369b6549f81c88e1643289887a505")
FIELD_PIN = (5784, "8b59b936dec9aa510584f9aa5d267ae8233c1c865345f8016cde83bbee6ac209")
ARMS = ("intended_round96", "intended_signed96", "frozen_round96", "frozen_signed96")


def decode(value):
    if isinstance(value, dict) and set(value) == {"n_hex", "d_hex"}:
        return F(int(value["n_hex"], 16), int(value["d_hex"], 16))
    if isinstance(value, dict):
        return {k: decode(x) for k, x in value.items()}
    if isinstance(value, list):
        return [decode(x) for x in value]
    return value


def read_pinned(path, pin):
    raw = path.read_bytes()
    if (len(raw), sha(raw)) != pin:
        raise ValueError("external saved input identity: " + path.name)
    return raw


def seven(result):
    return list(result["final_l1_bounds"]) + list(result["full_trace_l1_bounds"]) + [result["optional_cross_entropy_second_bound"]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute-reviewed-bound-menu", action="store_true")
    p.add_argument("--source-root", required=True, type=Path)
    p.add_argument("--source-manifest-sha256", required=True)
    p.add_argument("--source-manifest-bytes", required=True, type=int)
    p.add_argument("--exact-v1-rows", required=True, type=Path)
    p.add_argument("--frozen-fields", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if not args.execute_reviewed_bound_menu:
        p.error("source-only staging must not invoke the fixed menu")
    args.output.mkdir(parents=True, exist_ok=False)
    rows, failure, work, statistics, compared = Rows(args.output), [], {}, {}, {}
    arithmetic, attempted, completed = None, 0, 0
    try:
        src = sources(args.source_root, args.source_manifest_sha256, args.source_manifest_bytes)
        cases, header = frozen_cases(src)
        raw = read_pinned(args.exact_v1_rows, EXACT_PIN)
        if not raw.endswith(b"\n"):
            raise ValueError("incomplete original exact row")
        exact = {}
        for line in raw.splitlines():
            row = decode(json.loads(line))
            key = (row["base"], row["curve"])
            if key in exact or row["status"] != "REAL_GRAPH_DIRECTIONAL_ENVELOPE" or row["radius"] != RADIUS:
                raise ValueError("original exact row key/status/radius")
            exact[key] = row
        if len(exact) != 196 or sum(x["ticks"] for x in exact.values()) != 15040:
            raise ValueError("original exact fixed menu incomplete")
        fields = json.loads(read_pinned(args.frozen_fields, FIELD_PIN))
        kernels = {"intended": intended_rational_spec(), "frozen": pinned_field_real_lift(fields, header)}
        arithmetic = run_checks()
        if arithmetic["failures"]:
            raise AssertionError("independent arithmetic qualification failed")
        for arm in ARMS:
            kernel = kernels[arm.split("_")[0]]
            signed, arm_work = "signed" in arm, {}
            start, ok, arm_checks = time.monotonic(), 0, 0
            for base, params, inputs in cases:
                names = COMMON + (["parameter_%03d" % j for j in range(166)] if base == "trained_raw_0" else [])
                for name in names:
                    attempted += 1
                    key = (base, name)
                    record = {"arm": arm, "base": base, "curve": name, "ticks": len(inputs),
                              "radius": RADIUS, "kernel_kind": kernel.kind}
                    try:
                        if key not in exact or exact[key]["ticks"] != len(inputs):
                            raise ValueError("saved exact case differs from frozen source")
                        pb, xb = inputs_for_curve(params, inputs, name)
                        gains = None
                        if signed:
                            p1, p2, _, _ = directions(name, len(inputs))
                            gains = [signed_softplus_bound(params[j], p1[j], p2[j], RADIUS) for j in range(28, 44)]
                        result = bound_native_curve(kernel, pb, xb, precision_bits=96,
                                                    max_bits=16384, work=arm_work, gain_bounds=gains)
                        current = seven(result)
                        checks = []
                        if arm == "intended_round96":
                            checks = [a >= b for a, b in zip(current, seven(exact[key]["bounds"]))]
                        if signed:
                            earlier = compared[(arm.replace("signed", "round"), key)]
                            checks = [a <= b for a, b in zip(current, earlier[0])]
                            checks += [a <= b for row, before in zip(result["logits"], earlier[1]) for a, b in zip(row, before)]
                        if name == "zero":
                            checks += [result["final_l1_bounds"][1] == 0, result["final_l1_bounds"][2] == 0]
                        if name.startswith("parameter_") and name != "parameter_dense" and int(name[-3:]) >= 76:
                            checks.append(result["final_l1_bounds"][2] == 0)
                        if not all(checks):
                            raise AssertionError("exact comparison or structural zero failed")
                        arm_checks += len(checks)
                        compared[(arm, key)] = (current, result["logits"])
                        retained = {k: result[k] for k in ("final_l1_bounds", "full_trace_l1_bounds",
                                    "optional_cross_entropy_second_bound", "logits", "tick_propagations",
                                    "maximum_inspected_rational_bits", "pre_round_maximum_inspected_bits",
                                    "outward_precision_bits", "outward_rounding_calls", "outward_rounding_changes")}
                        record.update(status="REAL_GRAPH_DIRECTIONAL_ENVELOPE_V2", bounds=retained,
                                      exact_comparison_checks=len(checks))
                        completed += 1
                        ok += 1
                    except Exception as error:
                        record.update(status="BOUND_FAILED_OR_UNQUALIFIED", error_type=type(error).__name__, error=str(error))
                        failure.append(arm + "/" + base + "/" + name)
                    rows.append(record)
            work[arm] = arm_work
            statistics[arm] = {"completed_curves": ok, "elapsed_seconds": time.monotonic() - start,
                               "exact_comparison_checks": arm_checks}
            if ok != 196 or arm_work.get("tick_iterations_completed") != 15040:
                failure.append(arm + "/fixed_menu_incomplete")
        if attempted != 784 or completed != 784:
            failure.append("four_arm_menu_incomplete")
    except Exception as error:
        failure.append("entry_or_qualification")
        rows.append({"status": "BOUND_ENTRY_FAILED", "error_type": type(error).__name__, "error": str(error)})
    rows.flush()
    summary = {"schema": "hepta.qvi.whole-curve-v2.result.v1",
               "status": "CONDITIONAL_FOUR_ARM_ENVELOPES_COMPLETE" if not failure else "BOUND_FAILED_OR_INCOMPLETE",
               "attempted_curves": attempted, "completed_curves": completed, "failed": failure,
               "actual_rational_work": work, "arm_statistics": statistics, "arithmetic_checks": arithmetic,
               "bound_rows": {"logical_bytes": rows.position, "parts": rows.parts, "part_limit_bytes": 2097152},
               "exact_v1_rows_pin": EXACT_PIN, "actual_field_snapshot_pin": FIELD_PIN,
               "max_rational_bits_limit": 16384, "precision_bits": 96,
               "expected_curves": 784, "expected_ticks": 60160, "native_forward_calls": 0,
               "point_jet_inputs": 0, "new_training_steps": 0, "new_field_captures": 0,
               "exact_v1_reruns": 0, "transcendental_calls": 0,
               "floating_error_bound": None, "global_NDU_improvement_claimed": False}
    raw = (json.dumps(encoded(summary), indent=2, sort_keys=True) + "\n").encode()
    (args.output / "BOUND_SUMMARY.json").write_bytes(raw)
    print(json.dumps({"status": summary["status"], "completed_curves": completed,
                      "failed": len(failure), "summary_bytes": len(raw), "summary_sha256": sha(raw)}))
    return 0 if not failure else 1


if __name__ == "__main__":
    sys.exit(main())

