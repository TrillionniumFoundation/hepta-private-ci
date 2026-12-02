"""Classify and exactly refine already completed certificate support, zero forwards."""
from fractions import Fraction as F
from pathlib import Path
import json
import os
import resource
import struct
import sys
import time
import traceback

CPU0 = time.process_time()
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0 = time.monotonic()

import numpy as np
import certificate_math as cm
import execution_io as runio
import inputs as inp
import support_math as sm


def main():
    root, original, certificate_root = map(Path, sys.argv[1:4])
    out = root / "execution_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    budget = runio.Budget(CPU0, CHILD0, WALL0, 180, 360)
    captured, records = {}, {}
    original_protocol = None
    status, error, summary = "SUPPORT_DIAGNOSTIC_INCOMPLETE", None, {}
    try:
        seal = inp.loads((root / "SOURCE_SEAL.json").read_bytes())
        assert seal["schema"] == "hepta.b49.exact-support.source-seal.v1"
        destination = out / "source"
        destination.mkdir(mode=0o700)
        for name, pin in seal["files"].items():
            assert Path(name).name == name
            raw = inp.pin(root / name, pin["sha256"], pin["bytes"])
            inp.write_bytes(destination / name, raw)
            captured[name] = pin
        raw = (root / "SOURCE_SEAL.json").read_bytes()
        inp.write_bytes(destination / "SOURCE_SEAL.json", raw)
        captured["SOURCE_SEAL.json"] = {"bytes": len(raw), "sha256": inp.sha(raw)}
        design = inp.loads((root / "PROTOCOL.design.json").read_bytes())
        data = {}
        for key, pin in design["inputs"].items():
            base = original if pin["scope"] == "original" else certificate_root
            path = base / pin["relative_path"]
            raw = inp.pin(path, pin["sha256"], pin["bytes"])
            records[str(path)] = {"path": str(path), "bytes": pin["bytes"], "sha256": pin["sha256"]}
            data[key] = path
        original_protocol = inp.loads(data["original_protocol"].read_bytes())
        runio.runtime_check(original_protocol)
        certificate = inp.loads(data["certificate"].read_bytes())
        certificate_result = inp.loads(data["certificate_result"].read_bytes())
        assert certificate_result["status"] == "EXACT_FARKAS_INNER_AND_RELAXED_MATHEMATICAL_OUTER"
        assert certificate_result["additional_solver_calls"] == 1
        with np.load(data["matrix"], allow_pickle=False) as z:
            lp = {key: z[key].copy() for key in z.files}
        with np.load(data["baseline"], allow_pickle=False) as z:
            baseline = {key: z[key].copy() for key in z.files}
        with np.load(data["outer"], allow_pickle=False) as z:
            outer = z["rhs"].copy()
        enclosures = inp.loads(data["thresholds"].read_bytes())
        assert outer.tobytes() == np.asarray(cm.outer_rhs(lp, enclosures, 72405), dtype="<f8").tobytes()
        original_proof = cm.verify(lp, outer, certificate, budget.check)
        assert original_proof["inner_exact_farkas"] and original_proof["relaxed_mathematical_outer_exact_farkas"]
        support = certificate["action_support"]
        assert len(support) == 50
        rows, seeds, private_rows = [], [], []
        rhs_inner, rhs_outer, rhs_ideal, terminal_indices = [], [], [], []
        categories = {}
        error_bound = F(struct.unpack("<d", bytes.fromhex(enclosures["affine_error_upward_word"]))[0])
        relaxed_sign_sum = F(certificate["box_correction_exact"])
        for k, item in enumerate(support):
            budget.check()
            row = item["row"]
            state = int(lp["state_index"][row])
            kind, direction = int(lp["row_kind"][row]), int(lp["row_sign"][row])
            old, target = int(baseline["old_actions"][state]), int(baseline["targets"][state])
            assert kind in (0, 1) and direction in (-1, 1)
            assert (target in (4, 5)) == bool(kind)
            assert (target == old and old in (1, 2, 3)) if kind == 0 else old in (4, 5)
            if kind == 1:
                assert direction == (-1 if target == 5 else 1)
                terminal_indices.append(k)
            coefficients = [F(0)] * 49
            lo, hi = int(lp["pointers"][row]), int(lp["pointers"][row + 1])
            assert hi - lo == 49
            for p in range(lo, hi):
                coefficients[int(lp["columns"][p])] += F(float(lp["coefficients"][p]))
            assert coefficients == [direction * F(float(v)) for v in baseline["hidden"][state]]
            multiplier = F(item["multiplier_exact"])
            threshold = enclosures["thresholds"][int(lp["threshold_index"][row])]
            assert threshold["terminal"] == bool(kind)
            ideal = (-F(int(threshold["lower_grid_integer"]), 2**192) if kind else
                     F(int(threshold["upper_grid_integer"]), 2**192))
            inner_value, outer_value = F(float(lp["rhs"][row])), F(float(outer[row]))
            rows.append(coefficients)
            seeds.append(multiplier)
            rhs_inner.append(inner_value)
            rhs_outer.append(outer_value)
            rhs_ideal.append(ideal)
            category = ("terminal_" + str(target)) if kind else ("continuation_plus" if direction == 1 else "continuation_minus")
            group = categories.setdefault(category, {"rows": 0, "flipped_targets": 0,
                "multiplier_sum": F(0), "inner_contribution": F(0), "outer_contribution": F(0)})
            group["rows"] += 1
            group["flipped_targets"] += old != target
            group["multiplier_sum"] += multiplier
            group["inner_contribution"] += multiplier * inner_value
            group["outer_contribution"] += multiplier * outer_value
            relaxed_sign_sum += multiplier * (error_bound if kind else outer_value)
            private_rows.append({"support_ordinal": k, "row": row, "state_index": state,
                "row_kind": kind, "row_sign": direction, "old_action": old, "target_action": target,
                "category": category, "q_word": threshold["q_word"], "original_multiplier_exact": str(multiplier)})
        inp.write_json(out / "SUPPORT_CLASSIFICATION.private.json", private_rows)
        safe_categories = {}
        for category, values in categories.items():
            safe_categories[category] = {key: (str(value) if isinstance(value, F) else value) for key, value in values.items()}
            safe_categories[category]["multiplier_sum_f64"] = float(values["multiplier_sum"])
            safe_categories[category]["outer_contribution_upward_f64"] = cm.upward(values["outer_contribution"])
        kernel_report, weights = sm.normalized_kernel(rows, seeds, budget.check)
        refined = {"construction": kernel_report, "weights_exact": None if weights is None else [str(v) for v in weights],
                   "support_rows": [item["row"] for item in support], "box_multipliers_required": None}
        kernel_safe = dict(kernel_report)
        if weights is not None and all(value >= 0 for value in weights):
            refined["box_multipliers_required"] = 0
            kernel_safe["box_multipliers_required"] = 0
            for name, rhs in (("inner", rhs_inner), ("box8_relaxed_outer", rhs_outer), ("unbounded_ideal_outer", rhs_ideal)):
                total = sm.weighted_sum(weights, rhs)
                refined[name + "_total_exact"] = str(total)
                kernel_safe[name + "_rhs_upward_f64"] = cm.upward(total)
                kernel_safe[name + "_exact_contradiction"] = total < 0
            ideal_sum = sm.weighted_sum(weights, rhs_ideal)
            if ideal_sum < 0:
                u = F(1, 2**53)
                gamma = 100 * u / (1 - 100 * u)
                delta = F(100, 2**1075) / (1 - 100 * u)
                norm_lower = (-ideal_sum - delta) / gamma
                refined["conditional_rounded_affine_L1_lower_exact"] = str(norm_lower)
                lower_float = -cm.upward(-norm_lower)
                kernel_safe["conditional_rounded_affine_L1_lower_downward_f64"] = lower_float
                kernel_safe["conditional_norm_scope"] = "Finite no-overflow RN/gradual affine fold plus mathematical sigmoid and mathematical score comparisons; no native libm theorem."
        inp.write_json(out / "REFINED_KERNEL.private.json", refined)
        terminal_rows = [rows[i] for i in terminal_indices]
        terminal_seeds = [seeds[i] for i in terminal_indices]
        terminal_report, terminal_weights = sm.normalized_kernel(terminal_rows, terminal_seeds, budget.check)
        terminal_proof = sm.strict_terminal_witness(terminal_rows, terminal_weights)
        inp.write_json(out / "TERMINAL_KERNEL.private.json", {"construction": terminal_report,
            "support_rows": [support[i]["row"] for i in terminal_indices],
            "weights_exact": None if terminal_weights is None else [str(v) for v in terminal_weights],
            "strict_ideal_terminal_sign_contradiction": terminal_proof,
            "no_claim_from_failure": True})
        summary = {"support_rows": len(rows), "support_categories": safe_categories,
            "original_box_correction_upward_f64": cm.upward(F(certificate["box_correction_exact"])),
            "original_witness_terminal_thresholds_zeroed_rhs_exact": str(relaxed_sign_sum),
            "original_witness_terminal_thresholds_zeroed_rhs_upward_f64": cm.upward(relaxed_sign_sum),
            "original_witness_terminal_thresholds_zeroed_exact_contradiction": relaxed_sign_sum < 0,
            "refined_kernel": kernel_safe, "terminal_subset_kernel": terminal_report,
            "strict_ideal_terminal_sign_contradiction": terminal_proof,
            "failed_constructions_do_not_establish_feasibility": True,
            "native_program_impossibility_certified": False,
            "scope": "Fixed frozen hidden features and specified target action map; confidence statements additionally fix the original Q scores."}
        status = "COMPLETE_EXACT_SUPPORT_DIAGNOSTIC"
        budget.check()
    except BaseException as exception:
        error = repr(exception)
        status = "SUPPORT_DIAGNOSTIC_FAILED_OR_INCOMPLETE"
        inp.write_json(out / "ERROR.json", {"error": error, "traceback": traceback.format_exc()})
    finally:
        source_changes = runio.source_changes(root, out, captured)
        runtime_changes = [] if original_protocol is None else runio.runtime_changes(original_protocol)
        input_changes = runio.input_changes(records)
        resources = {"cpu_seconds": budget.cpu(), "wall_seconds": budget.wall()}
        resources["passed"] = resources["cpu_seconds"] <= 180 and resources["wall_seconds"] <= 360
        if source_changes or runtime_changes or input_changes:
            status = "SUPPORT_SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resources["passed"]:
            status = "SUPPORT_RESOURCE_BUDGET_FAILED"
        result = {"schema": "hepta.b49.exact-support.result.v1", "status": status, "error": error,
            "summary": summary, "solver_calls": 0, "model_calls": 0, "native_calls": 0, "owner_calls": 0,
            "new_worlds": 0, "source_changes": source_changes, "runtime_changes": runtime_changes,
            "input_changes": input_changes, "resource_gate": resources,
            "source_seal_sha256": runio.file_hash(root / "SOURCE_SEAL.json"), "production_adoption": False}
        inp.write_json(out / "RESULT.json", result)
        runio.final_manifest(out)
        print(json.dumps(result), flush=True)
    return 0 if error is None and resources["passed"] and not source_changes and not runtime_changes and not input_changes else 1


if __name__ == "__main__":
    sys.exit(main())
