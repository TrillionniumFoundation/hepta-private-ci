"""Independent serialized-proof audit and zero-forward feature reuse."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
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
import execution_io as runio
import inputs as inp
import plan_math as pm


def word(value):
    return struct.pack("<d", float(value)).hex()


def exact_rows(lp, row_ids):
    result = []
    assert all(type(i) is int for i in row_ids)
    assert row_ids == sorted(set(row_ids))
    for row in row_ids:
        assert 0 <= row < 72405
        lo, hi = int(lp["pointers"][row]), int(lp["pointers"][row + 1])
        assert hi - lo == 49 and np.array_equal(lp["columns"][lo:hi], np.arange(49))
        result.append([F(float(v)) for v in lp["coefficients"][lo:hi]])
    return result


def verify_kernel(rows, weight_strings):
    weights = [F(value) for value in weight_strings]
    assert len(rows) == len(weights) == 50 and all(value > 0 for value in weights)
    assert sum(weights, F(0)) == 1
    totals = [sum((weights[i] * rows[i][j] for i in range(50)), F(0)) for j in range(49)]
    assert totals == [F(0)] * 49
    return weights


def main():
    root, base = map(Path, sys.argv[1:3])
    out = root / "execution_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    budget = runio.Budget(CPU0, CHILD0, WALL0, 180, 360)
    captured, records = {}, {}
    original_protocol = None
    status, error, summary = "REPRESENTATION_DIAGNOSTIC_INCOMPLETE", None, {}
    try:
        seal = inp.loads((root / "SOURCE_SEAL.json").read_bytes())
        assert seal["schema"] == "hepta.b49.representation-diagnostic.source-seal.v1"
        source = out / "source"
        source.mkdir(mode=0o700)
        for name, pin in seal["files"].items():
            assert Path(name).name == name
            raw = inp.pin(root / name, pin["sha256"], pin["bytes"])
            inp.write_bytes(source / name, raw)
            captured[name] = pin
        raw = (root / "SOURCE_SEAL.json").read_bytes()
        inp.write_bytes(source / "SOURCE_SEAL.json", raw)
        captured["SOURCE_SEAL.json"] = {"bytes": len(raw), "sha256": inp.sha(raw)}
        design = inp.loads((root / "PROTOCOL.design.json").read_bytes())
        paths = {}
        for key, pin in design["inputs"].items():
            path = base / pin["relative_path"]
            inp.pin(path, pin["sha256"], pin["bytes"])
            records[str(path)] = {"bytes": pin["bytes"], "sha256": pin["sha256"]}
            paths[key] = path
        original_protocol = inp.loads(paths["original_protocol"].read_bytes())
        runio.runtime_check(original_protocol)
        with np.load(paths["matrix"], allow_pickle=False) as z:
            lp = {k: z[k].copy() for k in z.files}
        with np.load(paths["baseline"], allow_pickle=False) as z:
            baseline = {k: z[k].copy() for k in z.files}
        threshold = inp.loads(paths["thresholds"].read_bytes())
        refined = inp.loads(paths["refined"].read_bytes())
        rows = exact_rows(lp, refined["support_rows"])
        weights = verify_kernel(rows, refined["weights_exact"])
        inner = ideal = F(0)
        for i, row in enumerate(refined["support_rows"]):
            rec = threshold["thresholds"][int(lp["threshold_index"][row])]
            assert rec["terminal"] == bool(lp["row_kind"][row])
            value = (-F(int(rec["lower_grid_integer"]), 2**192) if rec["terminal"] else
                     F(int(rec["upper_grid_integer"]), 2**192))
            inner += weights[i] * F(float(lp["rhs"][row]))
            ideal += weights[i] * value
        assert inner == F(refined["inner_total_exact"]) < 0
        assert ideal == F(refined["unbounded_ideal_outer_total_exact"]) < 0
        terminal = inp.loads(paths["terminal_kernel"].read_bytes())
        terminal_ids = terminal["original_action_rows"]
        rows = exact_rows(lp, terminal_ids)
        weights = verify_kernel(rows, terminal["weights_exact"])
        assert all(lp["row_kind"][row] == 1 for row in terminal_ids)
        category = {}
        centers = {4: [F(0)] * 49, 5: [F(0)] * 49}
        mass = {4: F(0), 5: F(0)}
        for i, row in enumerate(terminal_ids):
            state = int(lp["state_index"][row])
            target = int(baseline["targets"][state])
            old = int(baseline["old_actions"][state])
            direction = 1 if target == 4 else -1
            assert target in (4, 5)
            assert rows[i] == [direction * F(float(v)) for v in baseline["hidden"][state]]
            group = category.setdefault(str(target), {"support_rows": 0, "target_flips": 0})
            group["support_rows"] += 1
            group["target_flips"] += old != target
            mass[target] += weights[i]
            for j, value in enumerate(baseline["hidden"][state]):
                centers[target][j] += weights[i] * F(float(value))
        assert mass[4] == mass[5] == F(1, 2)
        assert centers[4] == centers[5]
        inp.write_json(out / "HIDDEN_CONVEX_INTERSECTION.private.json", {
            "terminal_action_rows": terminal_ids, "weights_exact": [str(v) for v in weights],
            "class_masses_exact": {str(k): str(v) for k, v in mass.items()},
            "normalized_common_center_exact": [str(2 * value) for value in centers[4]],
            "all_49_coordinates_exactly_equal": True})
        old_result = inp.loads(paths["old_single_result"].read_bytes())
        assert old_result["status"] == "EXACT_SELECTED_ROW_OUTER_EMPTY"
        assert old_result["selected_row"] == 11 and old_result["actual_requests"] == 2
        assert old_result["candidate"] is None
        with np.load(paths["common_hidden"], allow_pickle=False) as z:
            common = z["common_hidden"].copy()
        with np.load(paths["zero_readouts"], allow_pickle=False) as z:
            zero = {key: z[key].copy() for key in z.files}
        assert common.shape == (59256,) and np.isfinite(common).all()
        assert zero["heads"].shape == (59256, 4) and zero["scores"].shape == (59256, 6)
        spec = inp.loads(paths["hidden_spec"].read_bytes())
        assert spec["input_sha256"] == design["inputs"]["hidden_input"]["sha256"]
        hidden_output = paths["hidden_stdout"].open("rb")
        header = inp.loads(next(hidden_output))
        assert header["kind"] == "header"
        assert header["input_sha256"] == spec["input_sha256"]
        count = 0
        bank = np.empty(59256, dtype="<f8")
        with paths["hidden_input"].open("rb") as input_stream:
            for line in input_stream:
                if count % 1024 == 0:
                    budget.check()
                source_row = inp.loads(line)
                native_row = inp.loads(next(hidden_output))
                key = {"public_sha256": baseline["public_sha256"][count].decode(),
                       "state_sha256": baseline["state_sha256"][count].decode()}
                assert source_row["key"] == native_row["key"] == key
                assert source_row["kind"] == native_row["kind"] == "hidden"
                assert source_row["bank7_f64_le_hex"] == native_row["bank7_f64_le_hex"]
                assert native_row["common_hidden_f64_le_hex"] == word(common[count])
                bank[count] = struct.unpack("<d", bytes.fromhex(source_row["bank7_f64_le_hex"]))[0]
                count += 1
        footer = inp.loads(next(hidden_output))
        assert footer["kind"] == "complete" and count == 59256
        assert footer["status"] == "PARTIAL_CALCULATION_COMPLETE"
        assert footer["rows_returned"] == count and next(hidden_output, None) is None
        hidden_output.close()
        assert np.isfinite(bank).all() and np.all(bank >= 0)
        # Independently bind the archived readout arrays to original native stream words.
        count = 0
        with paths["readouts_stdout"].open("rb") as stream:
            header = inp.loads(next(stream))
            assert header["kind"] == "header" and header["operation"]["selected_row"] == 11
            for line in stream:
                value = inp.loads(line)
                if value["kind"] == "complete":
                    assert count == 59256 and value["rows_returned"] == count
                    assert value["status"] == "PARTIAL_CALCULATION_COMPLETE"
                    assert next(stream, None) is None
                    break
                if count % 1024 == 0:
                    budget.check()
                assert value["key"] == {"public_sha256": baseline["public_sha256"][count].decode(),
                                        "state_sha256": baseline["state_sha256"][count].decode()}
                assert value["selected_row"] == 11
                assert value["baseline_heads_f64_le_hex"] == baseline["heads"][count].tobytes().hex()
                assert value["baseline_scores_f64_le_hex"] == baseline["scores"][count].tobytes().hex()
                assert value["candidate_heads_beta_zero_f64_le_hex"] == zero["heads"][count].tobytes().hex()
                assert value["candidate_scores_beta_zero_f64_le_hex"] == zero["scores"][count].tobytes().hex()
                count += 1
        assert count == 59256
        terminal_states = np.flatnonzero((baseline["targets"] == 4) | (baseline["targets"] == 5))
        assert len(terminal_states) == 46107
        margins = [(1 if baseline["targets"][i] == 5 else -1) * F(float(common[i])) for i in terminal_states]
        min_margin = min(margins)
        wrong = sum(value < 0 for value in margins)
        ties = sum(value == 0 for value in margins)
        actual_wrong = sum(not zero["scores"][i, int(baseline["targets"][i])] > 0 for i in terminal_states)
        extra_residual = F(0)
        for k, row in enumerate(terminal_ids):
            extra_residual += weights[k] * int(lp["row_sign"][row]) * F(float(common[int(lp["state_index"][row])]))
        mismatch = {"continuation": 0, "terminal": 0}
        for i in range(59256):
            if i % 2048 == 0:
                budget.check()
            target = int(baseline["targets"][i])
            actual = pm.choose(zero["scores"][i], baseline["legal"][i])
            if actual != target:
                mismatch["terminal" if target in (4, 5) else "continuation"] += 1
        modified = baseline["hidden"].copy()
        modified[:, 11] = common
        groups = {}
        conflicting_groups = set()
        for i in range(59256):
            key = modified[i, :48].tobytes() + np.packbits(baseline["legal"][i], bitorder="little").tobytes()
            target = int(baseline["targets"][i])
            if key in groups and groups[key] != target:
                conflicting_groups.add(key)
            else:
                groups[key] = target
        summary = {"independent_serialized_refined_kernel_verified": True,
            "independent_refined_ideal_rhs_upward_f64": pm.directed(ideal, True),
            "independent_serialized_strict_terminal_kernel_verified": True,
            "terminal_support_categories": category, "class_mass_each_exact": "1/2",
            "hidden_class_convex_centers_equal_coordinates": 49,
            "old_single_row_result_preserved": old_result["status"], "reused_selected_row": 11,
            "reused_hidden_rows_bound_to_input_native_words_and_baseline_keys": 59256,
            "reused_readout_rows_bound_to_native_words_and_baseline_keys": 59256,
            "terminal_rows_exactly_checked": 46107, "common_feature_wrong_terminal_signs": wrong,
            "common_feature_terminal_sign_ties": ties,
            "common_feature_minimum_signed_margin_exact": str(min_margin),
            "common_feature_minimum_signed_margin_downward_f64": pm.directed(min_margin, False),
            "all_terminal_signs_representable_by_reused_feature": wrong == 0 and ties == 0,
            "archived_new_belief_nonpositive_target_terminal_scores": actual_wrong,
            "terminal_witness_extra_feature_residual_exact": str(extra_residual),
            "terminal_witness_extra_feature_residual_upward_f64": pm.directed(extra_residual, True),
            "original_terminal_witness_broken_by_extra_feature": extra_residual != 0,
            "archived_beta_zero_action_mismatches": mismatch,
            "modified_hidden_legal_groups": len(groups), "modified_hidden_conflicting_target_groups": len(conflicting_groups),
            "Q_action_map_feasibility_claimed": False, "new_policy_candidate_materialized": False,
            "raw_X83_is_not_claimed_to_be_a_normalized_posterior": True,
            "native_program_impossibility_certified": False}
        status = "COMPLETE_INDEPENDENT_PROOF_AND_REUSED_FEATURE_DIAGNOSTIC"
        budget.check()
    except BaseException as exception:
        error = repr(exception)
        status = "REPRESENTATION_DIAGNOSTIC_FAILED_OR_INCOMPLETE"
        inp.write_json(out / "ERROR.json", {"error": error, "traceback": traceback.format_exc()})
    finally:
        changes = runio.source_changes(root, out, captured)
        runtime_changes = [] if original_protocol is None else runio.runtime_changes(original_protocol)
        input_changes = runio.input_changes(records)
        resources = {"cpu_seconds": budget.cpu(), "wall_seconds": budget.wall()}
        resources["passed"] = resources["cpu_seconds"] <= 180 and resources["wall_seconds"] <= 360
        if changes or runtime_changes or input_changes:
            status = "REPRESENTATION_SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resources["passed"]:
            status = "REPRESENTATION_RESOURCE_BUDGET_FAILED"
        result = {"schema": "hepta.b49.representation-diagnostic.result.v1", "status": status,
            "error": error, "summary": summary, "solver_calls": 0, "model_calls": 0, "native_calls": 0,
            "owner_calls": 0, "new_worlds": 0, "source_changes": changes, "runtime_changes": runtime_changes,
            "input_changes": input_changes, "resource_gate": resources,
            "source_seal_sha256": runio.file_hash(root / "SOURCE_SEAL.json"), "production_adoption": False}
        inp.write_json(out / "RESULT.json", result)
        runio.final_manifest(out)
        print(json.dumps(result), flush=True)
    return 0 if error is None and resources["passed"] and not changes and not runtime_changes and not input_changes else 1


if __name__ == "__main__":
    sys.exit(main())
