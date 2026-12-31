"""One frozen HiGHS proposal per representation; consume saved TRAIN rows only."""
import os
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"
import resource
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS, (1006632960, 1006632960))

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import uuid

import numpy as np
import scipy
from scipy.optimize import linprog

from . import contract as C
from . import guard


def plain(value):
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return plain(value.item())
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, tuple):
        return [plain(v) for v in value]
    if isinstance(value, dict):
        return {k:plain(v) for k, v in value.items()}
    if isinstance(value, float) and not np.isfinite(value):
        return {"nonfinite_value":str(value)}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return {"unhandled_solver_value":repr(value)}


def run(training_archive, fit_archive, output_directory, source_commit):
    if (sys.flags.optimize or len(source_commit) != 40
            or any(c not in "0123456789abcdef" for c in source_commit)):
        raise ValueError("Assertions and a full frozen source commit are required")
    if np.__version__ != "2.3.5" or scipy.__version__ != "1.16.3" or sys.byteorder != "little" or platform.machine() not in ("x86_64", "AMD64"):
        raise ValueError("Frozen little-endian x86_64 NumPy 2.3.5 / SciPy 1.16.3 required")
    started = time.perf_counter()
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.hcsn.nonnegative-posterior-residual.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        source_commit=source_commit, source_sha256=C.fingerprint(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        versions=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        status="preparing", expected_lp_calls=2, lp_call_attempts=0,
        core_forward_calls=0, floating_filter_calls=0, integer_filter_calls=0,
        new_seeds=0, decoded_validation=False, rms_recomputed=False,
        candidate_searches=0, optimizer_policy="Exactly one highs-ds LP per representation.",
        stored_score_row_evaluations=0, probes={}, active_probe=None,
        resource_limits=dict(cpu_affinity_count=len(os.sched_getaffinity(0)),
            address_space_bytes=list(resource.getrlimit(resource.RLIMIT_AS))),
        task_adoption=False, unseen_task_retention_claimed=False)
    fields = {}
    def save_fields():
        stream = io.BytesIO()
        np.savez(stream, **fields)
        raw = stream.getvalue()
        pending = output/"FIELDS.npz.pending"
        pending.write_bytes(raw)
        pending.replace(output/"FIELDS.npz")
        report["field_archive_sha256"] = C.sha(raw)
    def save():
        report["elapsed_seconds"] = time.perf_counter()-started
        C.write_json(output/"RESULTS.json", report)
    save_fields()
    save()
    try:
        data = C.load_inputs(training_archive, fit_archive)
        report.update(input_archive_sha256=dict(training=C.TRAIN_SHA, fit=C.FIT_SHA),
            saved_q_archive_sha256=C.Q_ARCHIVE_SHA, saved_q_reference=data["reference_identity"],
            rows_loaded=384, declared_constraint_rows=354, status="running")
        save()
        for name in C.REPRESENTATIONS:
            problem = data["representations"][name]
            ids, signs, mu = problem["indices"], problem["signs"], problem["margins"]
            info = dict(phase="preparing", lp_call_attempts=0,
                old24_weight_sha256=C.sha(problem["prior"][:, :24].tobytes()),
                constraint_row_indices=ids.tolist(), constraint_row_ids=[data["rows"][i]["row_id"] for i in ids],
                constraint_signs=signs.tolist(), required_margins=mu.tolist(),
                constraint_roles=problem["roles"], target_indices=problem["target_indices"],
                rms=problem["rms"].tolist(), old_rows_margins_rms_preserved=True,
                lp_variables=12, lp_inequalities=354, nonnegative_bounds=True,
                buffered_margin_factor=C.BUFFER, admission_budget=C.BUDGET,
                budget_imposed_inside_solver=False, solver_options=C.SOLVER_OPTIONS,
                combined_accepted=False, exact_farkas=None, exact_dual=None)
            report["probes"][name] = info
            report["active_probe"] = name
            fields[name+"_prior"] = problem["prior"].copy()
            save_fields()
            save()
            try:
                d = data["joint"][ids, 0::2]-data["joint"][ids, 1::2]
                parent_scores = guard.score(problem["prior"], problem["design"][ids])
                report["stored_score_row_evaluations"] += len(ids)
                matrix = -signs[:, None]*d
                rhs = signs*parent_scores-C.BUFFER*mu
                costs = problem["rms"][24::2]+problem["rms"][25::2]
                info.update(lp_cost_coefficients=costs.tolist(), phase="solver_running", lp_call_attempts=1)
                report["lp_call_attempts"] += 1
                save()
                solver_start = time.perf_counter()
                try:
                    solved = linprog(costs, A_ub=matrix, b_ub=rhs,
                        bounds=[(0., None)]*12, method="highs-ds", options=C.SOLVER_OPTIONS)
                except Exception as error:
                    info.update(solver_seconds=time.perf_counter()-solver_start,
                        solver_exception=type(error).__name__+": "+str(error), phase="solver_exception")
                    save()
                    raise
                solver_elapsed = time.perf_counter()-solver_start
                info.update(solver_seconds=solver_elapsed,
                    solver_raw=plain(dict(solved)), phase="solver_returned")
                save()
                info.update(solver_seconds=solver_elapsed,
                    solver_status=int(solved.status), solver_success=bool(solved.success),
                    solver_message=str(solved.message), simplex_iterations=None if solved.nit is None else int(solved.nit),
                    solver_objective=plain(solved.fun), solver_coefficients=plain(solved.x),
                    solver_inequality_marginals=plain(getattr(solved.ineqlin, "marginals", None)),
                    solver_inequality_residual=plain(getattr(solved.ineqlin, "residual", None)),
                    solver_lower_marginals=plain(getattr(solved.lower, "marginals", None)),
                    solver_lower_residual=plain(getattr(solved.lower, "residual", None)),
                    phase="solver_returned")
                save()
                if solved.success and solved.status == 0:
                    try:
                        candidate = guard.materialize(problem["prior"], solved.x)
                    except ValueError as error:
                        info.update(materialization_rejection=str(error), phase="materialization_rejected")
                        save()
                        continue
                    fields[name+"_candidate"] = candidate
                    save_fields()
                    info.update(stored_field_sha256=C.sha(candidate.tobytes()), phase="candidate_saved")
                    save()
                    info["exact_dual"] = guard.dual_lower_bound(problem, data["joint"], info["solver_inequality_marginals"])
                    save()
                    report["stored_score_row_evaluations"] += len(ids)
                    info["stored_check"] = guard.certify(candidate, problem["prior"], problem["design"][ids],
                        signs, mu, problem["rms"], C.BUDGET, data["epsilon"])
                    info["combined_accepted"] = info["stored_check"]["combined_accepted"]
                    labels = np.asarray([row["label"] for row in data["rows"]])
                    old_scores = guard.score(problem["prior"], problem["design"])
                    new_scores = guard.score(candidate, problem["design"])
                    report["stored_score_row_evaluations"] += 2*len(labels)
                    old_pred, new_pred = np.where(old_scores>0, 1, -1), np.where(new_scores>0, 1, -1)
                    static = np.asarray([row["kind"] == "static" for row in data["rows"]])
                    targets = np.asarray(problem["target_indices"], dtype=int)
                    info["training_metrics"] = dict(
                        static_accuracy_before=float(np.mean(old_pred[static] == labels[static])),
                        static_accuracy_after=float(np.mean(new_pred[static] == labels[static])),
                        selected_target_errors=int(np.sum(new_pred[targets] != labels[targets])),
                        lost_original_correct_static=int(np.sum(static & (old_pred==labels) & (new_pred!=labels))),
                        changed_dynamic_old_predictions=int(np.sum((~static)&(new_pred!=old_pred))),
                        dynamic_old_wrong_predictions_preserved=int(np.sum((~static)&(old_pred!=labels)&(new_pred==old_pred))),
                        by_kind={kind:dict(n=int(np.sum(mask:=np.asarray([r["kind"]==kind for r in data["rows"]]))),
                            correct_before=int(np.sum((old_pred==labels)&mask)), correct_after=int(np.sum((new_pred==labels)&mask)),
                            repairs=int(np.sum((old_pred!=labels)&(new_pred==labels)&mask)),
                            regressions=int(np.sum((old_pred==labels)&(new_pred!=labels)&mask))) for kind in ("static", "markov", "forced")})
                    info["stored_scores"] = dict(parent=old_scores.tolist(), candidate=new_scores.tolist())
                    save()
                elif solved.status == 2:
                    info["exact_farkas"] = guard.one_row_farkas(problem, data["joint"])
                    info["infeasibility_scope"] = ("Elementary exact stored-row witness awaits independent checking."
                        if info["exact_farkas"] else "Floating solver status only; no mathematical infeasibility claim.")
                    save()
                else:
                    info["rejection_scope"] = "No candidate accepted from a non-successful solver status."
                    save()
                info["phase"] = "completed"
                save()
            except Exception as error:
                info.update(phase="processing_exception", processing_exception=type(error).__name__+": "+str(error))
                (output/(name+"_exception.log")).write_text(traceback.format_exc())
                save()
        report["source_unchanged"] = C.fingerprint() == report["source_sha256"]
        report["input_files_unchanged"] = C.sha(Path(training_archive).read_bytes()) == C.TRAIN_SHA and C.sha(Path(fit_archive).read_bytes()) == C.FIT_SHA
        report["active_probe"] = None
        report["status"] = "completed" if all("processing_exception" not in p for p in report["probes"].values()) else "completed_with_processing_errors"
        report["admitted_fields"] = [name for name, p in report["probes"].items() if p["combined_accepted"]]
        assert report["lp_call_attempts"] == 2
        assert report["source_unchanged"] and report["input_files_unchanged"]
    except Exception as error:
        report.update(status="failed", error=type(error).__name__+": "+str(error))
        (output/"main_exception.log").write_text(traceback.format_exc())
        raise
    finally:
        save_fields()
        save()
    print(json.dumps(dict(status=report["status"], execution_id=report["execution_id"],
        lp_call_attempts=report["lp_call_attempts"], admitted_fields=report.get("admitted_fields", [])), separators=(",", ":")))
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training-archive", "fit-archive", "output-directory", "source-commit"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.training_archive, args.fit_archive, args.output_directory, args.source_commit))
