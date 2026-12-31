"""Exactly two predeclared TRAIN-only minimum-change reachability probes."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np
import scipy
from scipy.optimize import linprog

from .guard import certify, materialize, outward, score
from .lp import MARGIN_FLOOR, SOLVER_MARGIN_FACTOR, SOLVER_OPTIONS, STORED_L1_BUDGET


ARCHIVE_SHA256 = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
PROTECTION_GAMMA = .05
LP_CALL_ATTEMPTS = 0


def exact_dual_bound(signed_features, required, prior, rms, multipliers):
    """Construct an exact feasible dual lower bound in raw stored-feature units.

    min sum_j rms_j |delta_w_j| with A delta_w >= required-A w0
    has dual lambda>=0, |A.T lambda|<=rms. Nonnegative candidate
    multipliers are divided by a rigorously computed common scale.
    """
    f = Fraction.from_float
    a = [[f(float(v)) for v in row] for row in signed_features]
    mu = [f(float(v)) for v in required]
    weights = [f(float(prior[1, j])) - f(float(prior[0, j])) for j in range(24)]
    scales = [f(float(v)) for v in rms]
    unscaled = np.maximum(np.asarray(multipliers, dtype=np.float64), 0.)
    if unscaled.shape != (len(a),) or not np.isfinite(unscaled).all():
        raise ValueError("Finite multiplier per named constraint required")
    lam = [f(float(v)) for v in unscaled]
    projection = [sum(row[j] * value for row, value in zip(a, lam)) for j in range(24)]
    factor = max([Fraction(1)] + [abs(v) / s for v, s in zip(projection, scales)])
    normalized = [v / factor for v in lam]
    bound = sum(value * (target - sum(x * w for x, w in zip(row, weights)))
                for value, target, row in zip(normalized, mu, a))
    valid = (all(value >= 0 for value in normalized)
             and all(abs(v / factor) <= s for v, s in zip(projection, scales)))
    if not valid:
        raise AssertionError("Constructed dual inequalities did not hold exactly")
    return dict(
        unscaled_nonnegative_multipliers=unscaled.tolist(),
        normalization_exact=str(factor), lower_bound_exact=str(bound),
        lower_bound_rounded_down=outward(bound, -1),
        exact_dual_inequalities_verified=valid,
        required_margin_budget_four_infeasible_proved=bound > Fraction(4),
        proof_scope="Exact real dot products on these stored F64 feature rows, stored F32 prior and named F64 RMS metric. Not an unrounded-state or population impossibility theorem.")


def probe(representation, rows, prior):
    global LP_CALL_ATTEMPTS
    started = time.perf_counter()
    h = np.array([r["features"][representation] for r in rows], dtype=np.float64)
    y = np.array([r["label"] for r in rows])
    static = np.array([r["kind"] == "static" for r in rows])
    old_scores = score(prior, h)
    old_prediction = np.where(old_scores > 0, 1, -1)
    correct_static = static & (old_prediction == y)
    required_repairs = (int(static.sum()) + 19) // 20
    selected = np.zeros(len(rows), dtype=bool)
    selected_seeds, repaired_count = [], 0
    for seed in sorted({r["seed"] for r in rows if r["kind"] == "static"}):
        indices = [i for i, r in enumerate(rows) if r["kind"] == "static" and r["seed"] == seed]
        if len(indices) != 2 or {rows[i]["mirror"] for i in indices} != {-1, 1}:
            raise ValueError("Complete static mirror pairs required")
        errors = sum(int(old_prediction[i] != y[i]) for i in indices)
        if errors and repaired_count < required_repairs:
            selected[indices] = True
            selected_seeds.append(int(seed))
            repaired_count += errors
    if repaired_count < required_repairs:
        raise ValueError("Not enough old errors for the declared five-point repair probe")
    constrained = (~static) | correct_static | selected
    indices = np.flatnonzero(constrained)
    signs = np.where(selected[indices], y[indices], old_prediction[indices])
    required = np.where(selected[indices], MARGIN_FLOOR,
                        np.maximum(PROTECTION_GAMMA * abs(old_scores[indices]), MARGIN_FLOOR))
    rms = np.sqrt(np.maximum(np.mean(h * h, axis=0), 1e-12))
    x = h / rms
    beta0 = rms * (prior[1].astype(float) - prior[0].astype(float))
    signed_raw = signs[:, None] * h[indices]
    signed_x = signs[:, None] * x[indices]
    a = np.zeros((len(indices) + 48, 48))
    b = np.empty(len(a))
    a[:len(indices), :24] = -signed_x
    b[:len(indices)] = -SOLVER_MARGIN_FACTOR * required
    a[len(indices):len(indices)+24, :24] = np.eye(24)
    a[len(indices):len(indices)+24, 24:] = -np.eye(24)
    b[len(indices):len(indices)+24] = beta0
    a[len(indices)+24:, :24] = -np.eye(24)
    a[len(indices)+24:, 24:] = -np.eye(24)
    b[len(indices)+24:] = -beta0
    c = np.r_[np.zeros(24), np.ones(24)]
    roles = ["selected_static_truth" if selected[i] else
             ("dynamic_old_sign" if not static[i] else "correct_static_old_sign") for i in indices]
    plan = dict(representation=representation, selected_seeds=selected_seeds,
        minimum_old_errors_to_repair=required_repairs, selected_old_errors=repaired_count,
        guaranteed_static_gain_if_all_constraints_hold=repaired_count / int(static.sum()),
        selected_target_row_indices=np.flatnonzero(selected).tolist(),
        constraint_row_indices=indices.tolist(),
        constraint_row_ids=[int(rows[i]["row_id"]) for i in indices],
        constraint_roles=roles, constraint_signs=signs.tolist(),
        required_margins=required.tolist(), rms=rms.tolist(),
        dynamic_protected_rows=int((~static).sum()),
        previously_correct_static_rows=int(correct_static.sum()),
        wrong_unselected_static_rows=int(np.sum(static & ~correct_static & ~selected)),
        solver_margin_factor=SOLVER_MARGIN_FACTOR,
        protection_gamma=PROTECTION_GAMMA, norm_cap_in_solver=None,
        stored_budget_for_comparison=STORED_L1_BUDGET,
        lp_variables=48, lp_inequalities=len(a), lp_call_attempts=1)
    print(json.dumps(dict(event="probe_constraints_frozen", **plan), separators=(",",":")), flush=True)
    solving = time.perf_counter()
    LP_CALL_ATTEMPTS += 1
    result = linprog(c, A_ub=a, b_ub=b, bounds=[(None,None)]*24+[(0.,None)]*24,
                     method="highs-ds", options=SOLVER_OPTIONS)
    info = dict(**plan, solver_status=int(result.status), solver_success=bool(result.success),
        solver_message=str(result.message), simplex_iterations=int(result.nit),
        solver_seconds=time.perf_counter()-solving, solver_options=dict(SOLVER_OPTIONS),
        mathematical_infeasibility_from_solver_status_claimed=False)
    candidate = None
    if result.success and result.status == 0:
        beta = np.asarray(result.x[:24], dtype=np.float64)
        info.update(reported_minimum_buffered_lp_cost=float(result.fun),
            normalized_coefficients=beta.tolist(),
            normalized_absolute_update_epigraph=np.asarray(result.x[24:]).tolist(),
            maximum_buffered_lp_violation=max(0.,float(np.max(a@result.x-b))),
            exact_required_margin_dual=exact_dual_bound(
                signed_raw, required, prior, rms, -np.asarray(result.ineqlin.marginals[:len(indices)])))
        try:
            candidate = materialize(beta,rms)
            check = certify(candidate,prior,h[indices],signs,required,rms,STORED_L1_BUDGET)
            actual_prediction = np.where(score(candidate,h)>0,1,-1)
            info.update(stored_check=check,
                training_prior_static_accuracy=float(np.mean(old_prediction[static]==y[static])),
                training_static_accuracy=float(np.mean(actual_prediction[static]==y[static])),
                selected_target_errors=int(np.sum(actual_prediction[selected]!=y[selected])),
                lost_original_correct_static=int(np.sum(actual_prediction[correct_static]!=y[correct_static])),
                changed_dynamic_old_predictions=int(np.sum(actual_prediction[~static]!=old_prediction[~static])),
                stored_field_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())
        except ValueError as error:
            info["materialization_error"] = str(error)
    else:
        info["status_scope"] = "Floating solver status only; no mathematical infeasibility claim."
    info["total_seconds"] = time.perf_counter()-started
    return candidate,info


def main(archive_path, output_directory, source_commit):
    global LP_CALL_ATTEMPTS
    LP_CALL_ATTEMPTS = 0
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("A full published source/protocol commit is required")
    started=time.perf_counter()
    output=Path(output_directory)
    output.mkdir(parents=True,exist_ok=False)
    raw=Path(archive_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA256:
        raise ValueError("The fixed R2 archive is required")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        train=archive.read("results/TRAIN_EPISODES.jsonl.gz")
        old_fields=archive.read("results/FIELDS.npz")
    rows=[json.loads(line) for line in gzip.decompress(train).splitlines()]
    if len(rows)!=384 or any(r["split"]!="train" for r in rows):
        raise ValueError("Expected exactly the old training rows")
    here=Path(__file__).resolve().parent
    paths=("guard.py","lp.py","reachability.py","REACHABILITY_PROTOCOL_ZH.md")
    result=dict(schema="hepta.hcsn.task-margin-two-reachability-probes.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_commit=source_commit,source_sha256={p:hashlib.sha256((here/p).read_bytes()).hexdigest() for p in paths},
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        input_archive_sha256=ARCHIVE_SHA256,training_member_sha256=hashlib.sha256(train).hexdigest(),
        data_members_decoded=["results/TRAIN_EPISODES.jsonl.gz","results/FIELDS.npz"],
        decoded_calibration_or_heldout_members=False,new_episode_seeds_executed=0,
        original_r2_test_is_already_observed_design_context=True,
        core_forward_calls=0,probes={},status="running",
        scope="Two fixed training-only reachability probes. No candidate search, new model trajectories, held-out claims or production adoption.")
    fields={}
    def save():
        result["elapsed_seconds"]=time.perf_counter()-started
        (output/"RESULTS.json").write_text(json.dumps(result,indent=2,allow_nan=False)+chr(10))
    save()
    try:
        with np.load(io.BytesIO(old_fields),allow_pickle=False) as old:
            for representation in ("hcsn","ewma"):
                prior=np.array(old[representation+"_prior"],copy=True)
                fields[representation+"_prior"]=prior
                result["active_probe"]=representation
                save()
                field,info=probe(representation,rows,prior)
                result["probes"][representation]=info
                if field is not None:
                    fields[representation+"_probe"]=field
                save()
        result["status"]="completed"
        result["active_probe"]=None
    except Exception as error:
        result.update(status="failed",error=type(error).__name__+": "+str(error))
        raise
    finally:
        with (output/"FIELDS.npz").open("xb") as handle:
            np.savez(handle,**fields)
        result["field_archive_sha256"]=hashlib.sha256((output/"FIELDS.npz").read_bytes()).hexdigest()
        result["actual_lp_call_attempts"]=LP_CALL_ATTEMPTS
        save()
    print(json.dumps(result,separators=(",",":")),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--output-directory",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    main(args.archive,args.output_directory,args.source_commit)
