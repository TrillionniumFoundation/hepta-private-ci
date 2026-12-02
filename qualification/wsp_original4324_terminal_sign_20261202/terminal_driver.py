"""One distinct terminal-sign margin LP, followed only by exact witness checks."""
from fractions import Fraction as F
from pathlib import Path
import json
import math
import os
import resource
import struct
import sys
import time
import traceback
import warnings

CPU0 = time.process_time()
CHILD0 = resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0 = time.monotonic()

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
import execution_io as runio
import inputs as inp
import plan_math as pm
import support_math as sm


def save(path, **arrays):
    with path.open("xb") as handle:
        np.savez_compressed(handle, **arrays)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    root, original = map(Path, sys.argv[1:3])
    out = root / "execution_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    budget = runio.Budget(CPU0, CHILD0, WALL0, 180, 360)
    captured, records = {}, {}
    original_protocol = None
    status, error = "TERMINAL_SIGN_STUDY_INCOMPLETE", None
    solver_calls = 0
    solver_report = endpoint_report = kernel_report = None
    separation = contradiction = False
    try:
        seal = inp.loads((root / "SOURCE_SEAL.json").read_bytes())
        assert seal["schema"] == "hepta.b49.terminal-sign.source-seal.v1"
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
        paths = {}
        for key, pin in design["inputs"].items():
            path = original / pin["relative_path"]
            inp.pin(path, pin["sha256"], pin["bytes"])
            records[str(path)] = {"path": str(path), "bytes": pin["bytes"], "sha256": pin["sha256"]}
            paths[key] = path
        original_protocol = inp.loads(paths["original_protocol"].read_bytes())
        runio.runtime_check(original_protocol)
        with np.load(paths["matrix"], allow_pickle=False) as z:
            lp = {key: z[key].copy() for key in z.files}
        with np.load(paths["baseline"], allow_pickle=False) as z:
            baseline = {key: z[key].copy() for key in z.files}
        source_rows = np.flatnonzero(lp["row_kind"] == 1).astype("<i4")
        assert len(source_rows) == 46107
        states = lp["state_index"][source_rows]
        directions = lp["row_sign"][source_rows]
        targets = baseline["targets"][states]
        assert np.all((targets == 4) | (targets == 5))
        assert np.array_equal(directions, np.where(targets == 5, -1, 1))
        assert np.array_equal(np.sort(states), np.flatnonzero((baseline["targets"] == 4) | (baseline["targets"] == 5)))
        coefficients = (baseline["hidden"][states] * directions[:, None]).astype("<f8")
        assert coefficients.shape == (46107, 49) and np.isfinite(coefficients).all()
        for i, row in enumerate(source_rows):
            if i % 1024 == 0:
                budget.check()
            lo, hi = int(lp["pointers"][row]), int(lp["pointers"][row + 1])
            assert np.array_equal(lp["columns"][lo:hi], np.arange(49))
            assert coefficients[i].tobytes() == lp["coefficients"][lo:hi].tobytes()
        supplied = np.c_[coefficients, np.ones(len(source_rows), dtype="<f8")]
        objective = np.r_[np.zeros(49), -1.]
        bounds = [(-1., 1.)] * 49 + [(0., 1.)]
        rhs = np.zeros(len(source_rows), dtype="<f8")
        save(out / "MARGIN_LP_SUPPLIED.private.npz", coefficients=supplied, rhs=rhs,
             objective=objective, lower=np.r_[np.full(49, -1.), 0.], upper=np.ones(50),
             original_action_rows=source_rows, state_index=states)
        matrix = csr_matrix(supplied)
        inp.write_json(out / "CONSTRUCTION.json", {"terminal_rows": len(source_rows), "variables": 50,
            "original_state_count": 59256, "coefficient_bytes_match_original": True,
            "stored_coefficients": int(matrix.nnz), "zero_margin_feasible_by_construction": True,
            "new_model_calls": 0, "policy_candidate_exported": False})
        inp.write_json(out / "SOLVER_REQUESTED.json", {"ordinal_in_scope": 1,
            "prior_scientific_solver_calls": 2, "original_requests_replayed": False,
            "supplied_sha256": runio.file_hash(out / "MARGIN_LP_SUPPLIED.private.npz"),
            "method": design["solver"]["method"], "options": design["solver"]["options"],
            "completion_claimed": False})
        budget.check()
        solver_calls = 1
        before_cpu, before_wall = budget.cpu(), budget.wall()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            answer = linprog(objective, A_ub=matrix, b_ub=rhs, bounds=bounds,
                             method=design["solver"]["method"], options=design["solver"]["options"])
        solver_report = {"status": int(answer.status), "success": bool(answer.success),
            "message": str(answer.message), "nit": int(answer.nit),
            "objective": None if answer.fun is None else float(answer.fun),
            "cpu_seconds": budget.cpu() - before_cpu, "wall_seconds": budget.wall() - before_wall,
            "warnings": [str(w.message) for w in caught], "numerical_status_is_not_a_certificate": True}
        returned = {}
        for name in ("x", "slack", "con"):
            value = getattr(answer, name, None)
            if value is not None:
                returned[name] = np.asarray(value, dtype="<f8")
        for group in ("eqlin", "ineqlin", "lower", "upper"):
            values = getattr(answer, group, None)
            if values is not None:
                for name in ("residual", "marginals"):
                    if values.get(name) is not None:
                        returned[group + "_" + name] = np.asarray(values[name], dtype="<f8")
        save(out / "SOLVER_RETURNED.private.npz", **returned)
        inp.write_json(out / "SOLVER_RESULT.json", solver_report)
        budget.check()
        if answer.x is not None and np.shape(answer.x) == (50,) and np.isfinite(answer.x).all():
            endpoint = np.asarray(answer.x[:49], dtype="<f8")
            ratios = pm.ratios(endpoint)
            margin = None
            nonpositive = 0
            worst_row = None
            digest_parts = []
            for i, row in enumerate(coefficients):
                if i % 256 == 0:
                    budget.check()
                signed = -pm.dyadic_dot(row, ratios)
                nonpositive += signed <= 0
                if margin is None or signed < margin:
                    margin, worst_row = signed, i
                digest_parts.append(str(signed) + "\n")
            separation = nonpositive == 0
            endpoint_report = {"rows_exactly_checked": len(coefficients), "nonpositive_signed_margins": nonpositive,
                "minimum_signed_margin_exact": str(margin), "minimum_signed_margin_downward_f64": pm.directed(margin, False),
                "minimum_signed_margin_upward_f64": pm.directed(margin, True),
                "normalization_box_violations": sum(not -1 <= F(float(v)) <= 1 for v in endpoint),
                "exact_strict_sign_separator": separation, "policy_candidate_exported": False}
            save(out / "SYMBOLIC_SEPARATOR.private.npz", weights=endpoint)
            inp.write_json(out / "ENDPOINT_AUDIT.private.json", dict(endpoint_report,
                worst_original_action_row=int(source_rows[worst_row]), ordered_exact_margin_sha256=inp.sha("".join(digest_parts).encode())))
        marginals = returned.get("ineqlin_marginals")
        if marginals is not None and marginals.shape == (len(coefficients),) and np.isfinite(marginals).all():
            multipliers = -marginals
            positive = np.flatnonzero(multipliers > 0)
            negatives = [{"row": int(i), "original_lambda_word": struct.pack("<d", float(multipliers[i])).hex()}
                         for i in np.flatnonzero(multipliers < 0)]
            private = {"positive_support_rows": positive.tolist(), "negative_entries_preserved": negatives,
                       "full_original_marginals_preserved": True, "construction_only_projection": True}
            if len(positive) <= 128:
                exact_rows = [[F(float(v)) for v in coefficients[i]] for i in positive]
                seeds = [F(float(multipliers[i])) for i in positive]
                kernel_report, weights = sm.normalized_kernel(exact_rows, seeds, budget.check)
                contradiction = sm.strict_terminal_witness(exact_rows, weights)
                private.update({"construction": kernel_report,
                    "weights_exact": None if weights is None else [str(value) for value in weights],
                    "original_action_rows": [int(source_rows[i]) for i in positive],
                    "exact_strict_sign_contradiction": contradiction})
            else:
                kernel_report = {"status": "RETURNED_SUPPORT_EXCEEDS_FROZEN_EXACT_REFINEMENT_CAP",
                                 "positive_rows": len(positive), "maximum": 128}
                private["construction"] = kernel_report
            inp.write_json(out / "STRICT_SIGN_KERNEL.private.json", private)
            kernel_report = dict(kernel_report, projected_negative_entries=len(negatives),
                                 exact_strict_sign_contradiction=contradiction)
        assert not (separation and contradiction), "incompatible exact witnesses"
        status = ("EXACT_STRICT_TERMINAL_SIGN_SEPARABLE" if separation else
                  "EXACT_STRICT_TERMINAL_SIGN_INSEPARABLE" if contradiction else
                  "TERMINAL_SIGN_NUMERICAL_RESULT_UNPROVEN")
        budget.check()
    except BaseException as exception:
        error = repr(exception)
        status = "TERMINAL_SIGN_STUDY_FAILED_OR_INCOMPLETE"
        inp.write_json(out / "ERROR.json", {"error": error, "traceback": traceback.format_exc()})
    finally:
        source_changes = runio.source_changes(root, out, captured)
        runtime_changes = [] if original_protocol is None else runio.runtime_changes(original_protocol)
        input_changes = runio.input_changes(records)
        resources = {"cpu_seconds": budget.cpu(), "wall_seconds": budget.wall()}
        resources["passed"] = resources["cpu_seconds"] <= 180 and resources["wall_seconds"] <= 360
        if source_changes or runtime_changes or input_changes:
            status = "TERMINAL_SIGN_SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resources["passed"]:
            status = "TERMINAL_SIGN_RESOURCE_BUDGET_FAILED"
        result = {"schema": "hepta.b49.terminal-sign.result.v1", "status": status, "error": error,
            "additional_solver_calls": solver_calls, "prior_scientific_solver_calls": 2,
            "solver": solver_report, "endpoint_exact_audit": endpoint_report, "kernel_exact_audit": kernel_report,
            "exact_strict_terminal_sign_separable": separation, "exact_strict_terminal_sign_inseparable": contradiction,
            "model_calls": 0, "native_calls": 0, "owner_calls": 0, "new_worlds": 0,
            "source_changes": source_changes, "runtime_changes": runtime_changes, "input_changes": input_changes,
            "resource_gate": resources, "source_seal_sha256": runio.file_hash(root / "SOURCE_SEAL.json"),
            "native_program_impossibility_certified": False, "policy_candidate_exported": False,
            "production_adoption": False, "NDU": "Unpriced"}
        inp.write_json(out / "RESULT.json", result)
        runio.final_manifest(out)
        print(json.dumps(result), flush=True)
    return 0 if error is None and resources["passed"] and not source_changes and not runtime_changes and not input_changes else 1


if __name__ == "__main__":
    sys.exit(main())
