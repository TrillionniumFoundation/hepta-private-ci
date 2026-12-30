#!/usr/bin/env python3
"""Reviewed finite whole-curve bound menu; no native model, jet, or training calls."""
from __future__ import annotations
import argparse
from fractions import Fraction as F
import json
import pathlib
import sys
from bound_io import Rows, encoded, frozen_cases, sha, sources
from curve_envelope import bound_native_curve, quadratic_tube
from kernel_certificate import intended_rational_spec, pinned_field_real_lift

RADIUS = F(1, 16)
COMMON = ["zero", "parameter_dense", "input_dense", "joint_curved", "pure_acceleration"]


def directions(name, ticks):
    p1, p2 = [F(0)] * 166, [F(0)] * 166
    x1, x2 = [[F(0)] * 5 for _ in range(ticks)], [[F(0)] * 5 for _ in range(ticks)]
    if name in ("parameter_dense", "joint_curved"):
        p1 = [F(17 * j % 23 - 11, 512) for j in range(166)]
    if name in ("input_dense", "joint_curved"):
        x1 = [[F((7 * t + 3 * j) % 17 - 8, 512) for j in range(5)] for t in range(ticks)]
    if name in ("joint_curved", "pure_acceleration"):
        p2 = [F(13 * j % 19 - 9, 2048) for j in range(166)]
        x2 = [[F((11 * t + 5 * j) % 13 - 6, 2048) for j in range(5)] for t in range(ticks)]
    if name.startswith("parameter_") and name != "parameter_dense":
        p1[int(name.rsplit("_", 1)[1])] = F(1, 16)
    return p1, p2, x1, x2


def inputs_for_curve(p, x, name):
    p1, p2, x1, x2 = directions(name, len(x))
    pb = [quadratic_tube(p[j], p1[j], p2[j], RADIUS) for j in range(166)]
    xb = [[quadratic_tube(x[t][j], x1[t][j], x2[t][j], RADIUS)
           for j in range(5)] for t in range(len(x))]
    if any(v[0] > 65536 for v in pb) or any(v[0] > 4096 for row in xb for v in row):
        raise ValueError("whole quadratic tube leaves the fixed point-jet menu domain")
    if any(p[j] - RADIUS * abs(p1[j]) - RADIUS ** 2 * abs(p2[j]) / 2 < -600
           for j in range(28, 44)):
        raise ValueError("whole quadratic raw-gain lower bound failed")
    return pb, xb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-reviewed-bound-menu", action="store_true")
    parser.add_argument("--source-root", required=True, type=pathlib.Path)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--source-manifest-bytes", required=True, type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--intended-real-spec", action="store_true")
    mode.add_argument("--frozen-fields", type=pathlib.Path)
    parser.add_argument("--frozen-fields-sha256")
    parser.add_argument("--frozen-fields-bytes", type=int)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    if not args.execute_reviewed_bound_menu:
        parser.error("source-only staging must not invoke this entry point")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    rows, work, failed = Rows(output), {}, []
    completed, attempted, kernel, source_count = 0, 0, None, 0
    try:
        source = sources(args.source_root, args.source_manifest_sha256, args.source_manifest_bytes)
        source_count = len(source)
        cases, header = frozen_cases(source)
        if args.intended_real_spec:
            if args.frozen_fields_sha256 is not None or args.frozen_fields_bytes is not None:
                raise ValueError("frozen-field pins supplied with real-spec mode")
            kernel = intended_rational_spec()
        else:
            if args.frozen_fields_sha256 is None or args.frozen_fields_bytes is None:
                raise ValueError("Root-collected external field pin is mandatory")
            raw = args.frozen_fields.read_bytes()
            if sha(raw) != args.frozen_fields_sha256 or len(raw) != args.frozen_fields_bytes:
                raise ValueError("frozen-field external identity mismatch")
            kernel = pinned_field_real_lift(json.loads(raw), header)
        for base, p, x in cases:
            names = COMMON + (["parameter_%03d" % j for j in range(166)]
                              if base == "trained_raw_0" else [])
            for name in names:
                attempted += 1
                row = {"base": base, "curve": name, "ticks": len(x), "radius": RADIUS,
                       "derivative_contract": "whole explicit quadratic curve; not operator Hessian",
                       "kernel_kind": kernel.kind}
                try:
                    pb, xb = inputs_for_curve(p, x, name)
                    result = bound_native_curve(kernel, pb, xb, max_bits=16384, work=work)
                    retained = {key: result[key] for key in [
                        "final_l1_bounds", "full_trace_l1_bounds",
                        "optional_cross_entropy_second_bound", "tick_propagations",
                        "maximum_inspected_rational_bits", "kernel_kind"]}
                    row.update({"status": "REAL_GRAPH_DIRECTIONAL_ENVELOPE", "bounds": retained,
                                "retained_contract": "seven aggregate rational bounds; intermediate envelope nodes not retained"})
                    completed += 1
                except Exception as error:
                    row.update({"status": "BOUND_FAILED_OR_UNQUALIFIED",
                                "error_type": type(error).__name__, "error": str(error)})
                    failed.append(base + "/" + name)
                rows.append(row)
        if attempted != 196 or completed != 196:
            failed.append("fixed_menu_not_complete")
        if not failed and work.get("tick_iterations_completed") != 15040:
            failed.append("fixed_tick_count_mismatch")
    except Exception as error:
        failed.append("entry_or_transport")
        rows.append({"status": "BOUND_ENTRY_FAILED", "error_type": type(error).__name__,
                     "error": str(error)})
    rows.flush()
    summary = {
        "schema": "hepta.qvi.whole-curve-bound-result.v1",
        "status": "CONDITIONAL_REAL_GRAPH_ENVELOPES_COMPLETE" if not failed else "BOUND_FAILED_OR_INCOMPLETE",
        "attempted_curves": attempted, "completed_curves": completed, "failed": failed,
        "actual_rational_work": work, "expected_curves": 196, "expected_ticks_if_complete": 15040,
        "kernel_kind": kernel.kind if kernel else None, "source_members_checked": source_count,
        "source_manifest_sha256": args.source_manifest_sha256,
        "source_manifest_bytes": args.source_manifest_bytes,
        "field_snapshot_sha256": args.frozen_fields_sha256,
        "field_snapshot_bytes": args.frozen_fields_bytes,
        "bound_rows": {"logical_bytes": rows.position, "parts": rows.parts, "part_limit_bytes": 2097152},
        "max_inspected_rational_bits_limit": 16384,
        "max_complete_row_bytes": 65536,
        "fixed_success_rows_upper_bytes": 12845056,
        "native_forward_calls": 0, "jvp_or_second_jet_calls": 0, "point_jet_inputs": 0,
        "new_training_steps": 0, "new_labels": 0, "sampling_calls": 0,
        "transcendental_function_calls": 0, "matrix_inverse_or_root_solver_calls": 0,
        "provider_calls": 0, "ordinary_ref_writes": 0,
        "floating_accuracy_certified": False, "full_encoder_chain_certified": False,
        "joint_output_law_certified": False, "global_NDU_or_S23_improvement_certified": False,
        "runtime_release_status": "not_observed_by_bound_candidate",
        "scope": "exact-rational upper-bound propagation on a declared real graph, not a native floating run",
    }
    raw = (json.dumps(encoded(summary), indent=2, sort_keys=True) + "\n").encode()
    (output / "BOUND_SUMMARY.json").write_bytes(raw)
    print(json.dumps({"status": summary["status"], "attempted_curves": attempted,
                      "completed_curves": completed, "failed": len(failed),
                      "summary_bytes": len(raw), "summary_sha256": sha(raw)}))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
