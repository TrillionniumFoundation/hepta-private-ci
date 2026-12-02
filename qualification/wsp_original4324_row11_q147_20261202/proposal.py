"""One fixed row11/Q147 action-map endpoint using existing native feature words."""
from fractions import Fraction as F
from pathlib import Path
import io
import json
import os
import resource
import sys
import time
import traceback
import warnings

CPU0 = time.process_time()
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0 = time.monotonic()

import numpy as np
from scipy.optimize import linprog
import inputs as inp
import execution_io as runio
import plan_math as pm
import lp_program as lp
import parameter_gates as pg


def bind_cached_features(protocol, data, records, out):
    reused = {}
    for key, item in protocol["reuse"].items():
        reused[key] = inp.pin(item["path"], item["sha256"], item["bytes"])
        records[item["path"]] = item
    diagnosis = inp.loads(reused["representation_result"])
    assert diagnosis["status"] == "COMPLETE_INDEPENDENT_PROOF_AND_REUSED_FEATURE_DIAGNOSTIC"
    assert diagnosis["summary"]["all_terminal_signs_representable_by_reused_feature"]
    assert diagnosis["summary"]["reused_selected_row"] == 11
    assert not diagnosis["source_changes"] and not diagnosis["runtime_changes"] and not diagnosis["input_changes"]
    with np.load(io.BytesIO(reused["baseline_archive"]), allow_pickle=False) as z:
        for name in ("hidden", "heads", "scores", "legal", "old_actions", "targets"):
            assert z[name].shape == data[name].shape and z[name].tobytes() == data[name].tobytes()
        for name in ("public_sha256", "state_sha256"):
            actual = np.asarray([key[name] for key in data["keys"]], dtype="S64")
            assert z[name].tobytes() == actual.tobytes()
    with np.load(io.BytesIO(reused["common_hidden"]), allow_pickle=False) as z:
        common = z["common_hidden"].copy()
    with np.load(io.BytesIO(reused["zero_readouts"]), allow_pickle=False) as z:
        heads, scores = z["heads"].copy(), z["scores"].copy()
    assert common.shape == (59256,) and np.isfinite(common).all() and np.all(np.abs(common) <= 1)
    assert heads.shape == (59256, 4) and scores.shape == (59256, 6)
    assert np.isfinite(heads).all() and np.isfinite(scores).all()
    for i, target in enumerate(data["targets"]):
        target = int(target)
        if target in (4, 5):
            assert data["legal"][i, target]
            assert (1 if target == 5 else -1) * F(float(common[i])) > 0
            assert scores[i, target] > 0 and scores[i, target] > scores[i, 9-target]
    phi = data["hidden"].copy()
    phi[:, 11] = common
    assert np.all(phi[:, 48] == 1) and np.all(np.abs(phi) <= 1)
    data["candidate_hidden"] = phi
    data["candidate_belief_head"] = heads[:, 3].copy()
    data["candidate_belief_scores"] = scores[:, 4:6].copy()
    report = {"reused_hidden_rows": 59256, "reused_readout_rows": 59256,
        "baseline_words_and_keys_match_reused_diagnostic_exactly": True,
        "selected_row": 11, "new_partial_model_calls": 0, "new_tanh_or_sigmoid_calls": 0,
        "cached_source_pins": {key: {"bytes": item["bytes"], "sha256": item["sha256"]} for key, item in protocol["reuse"].items()}}
    inp.write_json(out / "CACHED_REPRESENTATION_BINDING.json", report)
    return report


def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "proposal_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    protocol = inp.loads((root / "PROTOCOL.json").read_bytes())
    budget = runio.Budget(CPU0, CHILD0, WALL0, 180, 360)
    captured, records = {}, {}
    phase, status = "source_and_runtime_admission", "PROPOSAL_INCOMPLETE"
    error = candidate = parameter = residuals = solver_summary = construction = cache = None
    solver_calls = 0
    try:
        seal, captured = runio.source_capture(root, out)
        runio.runtime_check(protocol)
        inp.write_json(out / "INTENT.json", {"source_commit": seal["git_commit"], "maximum_solver_calls": 1,
            "prior_scientific_solver_calls": 3, "maximum_candidates": 1, "model_calls": 0, "owner_calls": 0,
            "new_worlds": 0, "fresh512": False, "final1024": False,
            "clipping_nudge_rescaling_alternate_row_or_second_solve": False})
        phase = "authenticate_original131_targets_and_cached_representation"
        data = inp.load_inputs(protocol, out, budget.check)
        records = data["input_records"]
        cache = bind_cached_features(protocol, data, records, out)
        original_q = data["original_words"][pg.INDICES].copy()
        radius, square, fixed_square, q_square = pg.radius(data["checkpoint"])
        inp.write_json(out / "DECLARED_SOURCE_RADIUS.json", {"radius_word": pm.words([radius]), "radius": radius,
            "source_only_square_exact": str(square), "fixed_body_B_square_exact": str(fixed_square),
            "Q_box_square_exact": str(q_square), "before_optimizer": True})
        inp.write_json(out / "INPUT_LINEAGE.private.json", records)
        inp.write_json(out / "WORLD_LINEAGE.private.json", data["worlds"])
        lp.save_arrays(out / "BASELINE_ACTION_DATA.private.npz", hidden=data["hidden"], heads=data["heads"],
            scores=data["scores"], legal=data["legal"], old_actions=data["old_actions"], targets=data["targets"],
            candidate_hidden=data["candidate_hidden"], candidate_belief_head=data["candidate_belief_head"],
            candidate_belief_scores=data["candidate_belief_scores"],
            public_sha256=np.asarray([x["public_sha256"] for x in data["keys"]], dtype="S64"),
            state_sha256=np.asarray([x["state_sha256"] for x in data["keys"]], dtype="S64"))
        phase = "construct_complete_Q_action_LP"
        matrix, rhs, objective, bounds, state, kind, head_a, head_b, construction = lp.construct(data, original_q, out, budget.check)
        assert construction["rows"] <= protocol["design"]["budgets"]["max_rows"]
        assert construction["stored_coefficients"] <= protocol["design"]["budgets"]["max_coefficients"]
        budget.check()
        options = protocol["solver"]["options"]
        assert protocol["solver"]["calls"] == 1 and protocol["solver"]["method"] == "highs-ds"
        inp.write_json(out / "SOLVER_REQUESTED.json", {"ordinal": 1, "method": "highs-ds", "options": options,
            "supplied_matrix_sha256": runio.file_hash(out / "LP_SUPPLIED.private.npz"),
            "cpu_before": budget.cpu(), "wall_before": budget.wall(), "completion_claimed": False})
        phase = "one_linprog_call"
        solver_calls = 1
        before_cpu, before_wall = budget.cpu(), budget.wall()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            answer = linprog(objective, A_ub=matrix, b_ub=rhs, bounds=bounds, method="highs-ds", options=options)
        solver_summary = {"status": int(answer.status), "success": bool(answer.success), "message": str(answer.message),
            "nit": int(answer.nit), "objective": None if answer.fun is None else float(answer.fun),
            "warnings": [str(w.message) for w in caught], "cpu_seconds": budget.cpu()-before_cpu,
            "wall_seconds": budget.wall()-before_wall, "numerical_status_is_not_exact_certificate": True}
        returned = {}
        for name in ("x", "slack", "con"):
            value = getattr(answer, name, None)
            if value is not None:
                returned[name] = np.asarray(value, dtype="<f8")
        for group in ("ineqlin", "eqlin", "lower", "upper"):
            values = getattr(answer, group, None)
            if values is not None:
                for name in ("residual", "marginals"):
                    value = values.get(name)
                    if value is not None:
                        returned[group+"_"+name] = np.asarray(value, dtype="<f8")
        lp.save_arrays(out / "SOLVER_RETURNED.private.npz", **returned)
        inp.write_json(out / "SOLVER_RESULT.json", solver_summary)
        with np.load(out / "LP_SUPPLIED.private.npz", allow_pickle=False) as supplied:
            for name, actual in (("coefficients", matrix.data), ("columns", matrix.indices), ("pointers", matrix.indptr),
                ("rhs", rhs), ("objective", objective), ("state_index", state), ("row_kind", kind), ("head_a", head_a), ("head_b", head_b)):
                assert supplied[name].tobytes() == actual.tobytes(), "supplied LP arrays changed"
        budget.check()
        if answer.x is None:
            status = "NUMERICAL_NO_ENDPOINT_UNPROVEN"
        else:
            x = np.asarray(answer.x, dtype="<f8")
            if x.shape != (294,) or not np.isfinite(x).all() or not np.all(np.abs(x[:147]) <= 8):
                status = "ONE_ENDPOINT_FAILED_FINITE_OR_BOX_GATE"
            else:
                phase = "exact_endpoint_residuals_and_serialization"
                residuals = lp.exact_residuals(data, x, rhs, state, kind, head_a, head_b, original_q, out, budget.check)
                parameter, candidate = pg.materialize(data, x[:147], out)
                assert parameter["radius_word"] == pm.words([radius])
                status = "ONE_CANDIDATE_READY_FOR_FULL_NATIVE_QUALIFICATION"
        budget.check()
    except BaseException as exception:
        error = repr(exception)
        status = "PROPOSAL_INCOMPLETE"
        inp.write_json(out / "ERROR.json", {"phase": phase, "error": error, "traceback": traceback.format_exc()})
    finally:
        changes, runtime_changes, input_changes, resources = runio.final_checks(root, out, captured, protocol, records, budget)
        if changes or runtime_changes or input_changes:
            status = "SOURCE_RUNTIME_OR_INPUT_CHANGED"
        elif not resources["passed"]:
            status = "PROPOSAL_RESOURCE_BUDGET_FAILED"
        result = {"schema": "hepta.original4324.row11-q147.proposal-result.v1", "status": status,
            "phase": phase, "error": error, "solver_calls": solver_calls, "actual_requests": 0,
            "model_calls": 0, "owner_calls": 0, "new_worlds": 0, "candidate": candidate,
            "construction": construction, "solver": solver_summary, "exact_residuals": residuals,
            "parameter_gates": parameter, "cached_representation": cache,
            "source_changes": changes, "runtime_changes": runtime_changes, "input_changes": input_changes,
            "resource_gate": resources, "process_cleanup_unresolved": budget.cleanup_unresolved,
            "source_seal_sha256": runio.file_hash(root / "SOURCE_SEAL.json"), "NDU_status": "Unpriced",
            "numerical_infeasibility_is_not_a_Farkas_certificate": True}
        inp.write_json(out / "RESULT.json", result)
        runio.final_manifest(out)
        print(json.dumps({"status": status, "solver_calls": solver_calls, "model_calls": 0,
            "candidate": candidate is not None, "error": error, "cpu_seconds": resources["cpu_seconds"],
            "wall_seconds": resources["wall_seconds"]}), flush=True)
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
