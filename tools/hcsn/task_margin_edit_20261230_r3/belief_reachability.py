"""Exactly two frozen TRAIN-only LP probes after adding one saved belief column."""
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

from .belief_guard import certify, materialize, outward, score

TRAIN_ARCHIVE_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
OLD_REACH_ARCHIVE_SHA = "e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680"
OLD_REACH_RESULT_SHA = "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
SOLVER_OPTIONS = dict(presolve=True,maxiter=10000,time_limit=10.,
    primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9,
    simplex_dual_edge_weight_strategy="steepest-devex")
BUDGET = 4.
MARGIN_BUFFER = 1.1
LP_CALLS = 0


def exact_dual_bound(signed_features, required, prior, rms, multipliers):
    """Construct an exact feasible dual lower bound in raw stored-feature units.

    min sum_j rms_j |delta_w_j| with A delta_w >= required-A w0
    has dual lambda>=0, |A.T lambda|<=rms. Nonnegative candidate
    multipliers are divided by a rigorously computed common scale.
    """
    f = Fraction.from_float
    a = [[f(float(v)) for v in row] for row in signed_features]
    mu = [f(float(v)) for v in required]
    weights = [f(float(prior[1, j])) - f(float(prior[0, j])) for j in range(25)]
    scales = [f(float(v)) for v in rms]
    unscaled = np.maximum(np.asarray(multipliers, dtype=np.float64), 0.)
    if unscaled.shape != (len(a),) or not np.isfinite(unscaled).all():
        raise ValueError("Finite multiplier per named constraint required")
    lam = [f(float(v)) for v in unscaled]
    projection = [sum(row[j] * value for row, value in zip(a, lam)) for j in range(25)]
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


def probe(name,rows,prior24,old_plan,belief,belief_rms):
    global LP_CALLS
    started=time.perf_counter()
    h24=np.asarray([r["features"][name] for r in rows],dtype=np.float64)
    old_rms=np.asarray(old_plan["rms"],dtype=np.float64)
    assert np.array_equal(old_rms,np.sqrt(np.maximum(np.mean(h24*h24,axis=0),1e-12)))
    h=np.column_stack((h24,belief))
    rms=np.r_[old_rms,belief_rms]
    prior=np.zeros((2,25),dtype="<f4")
    prior[:,:24]=prior24
    ids=np.asarray(old_plan["constraint_row_indices"],dtype=np.int64)
    signs=np.asarray(old_plan["constraint_signs"],dtype=np.int64)
    required=np.asarray(old_plan["required_margins"],dtype=np.float64)
    assert len(ids)==354 and prior[0,-1]==prior[1,-1]==0.
    belief_failures=int(np.sum(signs*belief[ids]<required))
    assert belief_failures==16
    x=h/rms
    beta0=rms*(prior[1].astype(float)-prior[0].astype(float))
    a=np.zeros((len(ids)+50,50))
    rhs=np.empty(len(a))
    a[:len(ids),:25]=-signs[:,None]*x[ids]
    rhs[:len(ids)]=-MARGIN_BUFFER*required
    a[len(ids):len(ids)+25,:25]=np.eye(25)
    a[len(ids):len(ids)+25,25:]=-np.eye(25)
    rhs[len(ids):len(ids)+25]=beta0
    a[len(ids)+25:,:25]=-np.eye(25)
    a[len(ids)+25:,25:]=-np.eye(25)
    rhs[len(ids)+25:]=-beta0
    objective=np.r_[np.zeros(25),np.ones(25)]
    info=dict(representation=name+"_plus_saved_belief",selected_seeds=old_plan["selected_seeds"],
        old_constraint_row_indices=old_plan["constraint_row_indices"],
        old_constraint_row_ids=old_plan["constraint_row_ids"],
        constraint_signs=old_plan["constraint_signs"],constraint_roles=old_plan["constraint_roles"],
        required_margins=old_plan["required_margins"],rms=rms.tolist(),
        selected_target_row_indices=old_plan["selected_target_row_indices"],
        old_rows_and_margins_unchanged=True,old_rms_unchanged=True,
        stored_belief_column_rms=belief_rms,belief_alone_failed_constraints=belief_failures,
        lp_variables=50,lp_inequalities=len(a),internal_norm_cap=None,
        margin_buffer=MARGIN_BUFFER,admission_budget=BUDGET,solver_options=SOLVER_OPTIONS,
        lp_call_attempts=1,mathematical_infeasibility_from_solver_status_claimed=False)
    LP_CALLS+=1
    solver_start=time.perf_counter()
    result=linprog(objective,A_ub=a,b_ub=rhs,
        bounds=[(None,None)]*25+[(0.,None)]*25,method="highs-ds",options=SOLVER_OPTIONS)
    info.update(solver_status=int(result.status),solver_success=bool(result.success),
        solver_message=str(result.message),simplex_iterations=int(result.nit),
        solver_seconds=time.perf_counter()-solver_start)
    candidate=None
    if result.success and result.status==0:
        beta=np.asarray(result.x[:25],dtype=np.float64)
        info.update(reported_minimum_buffered_lp_cost=float(result.fun),
            normalized_coefficients=beta.tolist(),absolute_update_epigraph=np.asarray(result.x[25:]).tolist(),
            maximum_buffered_lp_violation=max(0.,float(np.max(a@result.x-rhs))),
            exact_required_margin_dual=exact_dual_bound(signs[:,None]*h[ids],
                required,prior,rms,-np.asarray(result.ineqlin.marginals[:len(ids)])))
        try:
            candidate=materialize(beta,rms)
            check=certify(candidate,prior,h[ids],signs,required,rms,BUDGET)
            labels=np.asarray([r["label"] for r in rows])
            static=np.asarray([r["kind"]=="static" for r in rows])
            old_pred=np.where(score(prior,h)>0,1,-1)
            new_pred=np.where(score(candidate,h)>0,1,-1)
            correct_static=static&(old_pred==labels)
            targets=np.asarray(old_plan["selected_target_row_indices"])
            info.update(stored_check=check,
                static_accuracy_before=float(np.mean(old_pred[static]==labels[static])),
                static_accuracy_after=float(np.mean(new_pred[static]==labels[static])),
                selected_target_errors=int(np.sum(new_pred[targets]!=labels[targets])),
                lost_original_correct_static=int(np.sum(new_pred[correct_static]!=labels[correct_static])),
                changed_dynamic_old_predictions=int(np.sum(new_pred[~static]!=old_pred[~static])),
                stored_field_sha256=hashlib.sha256(candidate.tobytes()).hexdigest())
        except ValueError as error:
            info["materialization_error"]=str(error)
    else:
        info["status_scope"]="Floating solver status only; no mathematical infeasibility conclusion."
    info["total_seconds"]=time.perf_counter()-started
    return prior,candidate,info


def main(training_archive,old_reachability_archive,output_directory,source_commit):
    global LP_CALLS
    LP_CALLS=0
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("A full published source/protocol commit is required")
    started=time.perf_counter()
    output=Path(output_directory)
    output.mkdir(parents=True,exist_ok=False)
    train_raw=Path(training_archive).read_bytes()
    old_raw=Path(old_reachability_archive).read_bytes()
    assert hashlib.sha256(train_raw).hexdigest()==TRAIN_ARCHIVE_SHA
    assert hashlib.sha256(old_raw).hexdigest()==OLD_REACH_ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(train_raw)) as z:
        train=z.read("results/TRAIN_EPISODES.jsonl.gz")
        priors=z.read("results/FIELDS.npz")
    with zipfile.ZipFile(io.BytesIO(old_raw)) as z:
        old_result_raw=z.read("results/RESULTS.json")
        old_fields=z.read("results/FIELDS.npz")
    assert hashlib.sha256(old_result_raw).hexdigest()==OLD_REACH_RESULT_SHA
    old=json.loads(old_result_raw)
    assert hashlib.sha256(old_fields).hexdigest()==old["field_archive_sha256"]
    rows=[json.loads(line) for line in gzip.decompress(train).splitlines()]
    assert len(rows)==384 and all(r["split"]=="train" for r in rows)
    belief=np.asarray([r["scores"]["unknown_bayes"] for r in rows],dtype=np.float64)
    belief_rms=float(np.sqrt(max(float(np.mean(belief*belief)),1e-12)))
    here=Path(__file__).resolve().parent
    names=("belief_guard.py","belief_reachability.py","verify_belief_reachability.py",
           "BELIEF_REACHABILITY_PROTOCOL_ZH.md")
    result=dict(schema="hepta.hcsn.saved-belief-two-reachability-probes.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        source_commit=source_commit,source_sha256={p:hashlib.sha256((here/p).read_bytes()).hexdigest() for p in names},
        input_archive_sha256=TRAIN_ARCHIVE_SHA,old_reachability_archive_sha256=OLD_REACH_ARCHIVE_SHA,
        old_reachability_result_sha256=OLD_REACH_RESULT_SHA,training_member_sha256=hashlib.sha256(train).hexdigest(),
        core_forward_calls=0,new_seeds=0,bayes_filter_replays=0,
        decoded_calibration_or_heldout=False,old_test_is_observed_design_context=True,
        additional_column="Previously saved unknown_bayes latent score, same for both representations.",
        inference_state_accounting="Existing 12-hypothesis bank needs 24 prediction floats, 23 continuous degrees of freedom, plus event/log bookkeeping; not one added internal scalar.",
        original_rog_diagnostic_recovered_commit="50cd7c788414bc98cd4175070df32e639faa61ae",
        status="running",probes={},
        scope="Fixed TRAIN repair reachability in a new 25-feature model. No unseen-task or HCSN-exclusive advantage claim.")
    fields={}
    def save():
        result["elapsed_seconds"]=time.perf_counter()-started
        (output/"RESULTS.json").write_text(json.dumps(result,indent=2,allow_nan=False)+chr(10))
    save()
    try:
        with np.load(io.BytesIO(priors),allow_pickle=False) as base,np.load(io.BytesIO(old_fields),allow_pickle=False) as previous:
            for name in ("hcsn","ewma"):
                prior24=np.array(base[name+"_prior"],copy=True)
                assert np.array_equal(prior24,previous[name+"_prior"])
                result["active_probe"]=name
                save()
                prior,candidate,info=probe(name,rows,prior24,old["probes"][name],belief,belief_rms)
                fields[name+"_prior"]=prior
                if candidate is not None: fields[name+"_belief_probe"]=candidate
                result["probes"][name]=info
                save()
        result.update(status="completed",active_probe=None)
    except Exception as error:
        result.update(status="failed",error=type(error).__name__+": "+str(error))
        raise
    finally:
        with (output/"FIELDS.npz").open("xb") as handle: np.savez(handle,**fields)
        result["field_archive_sha256"]=hashlib.sha256((output/"FIELDS.npz").read_bytes()).hexdigest()
        result["actual_lp_call_attempts"]=LP_CALLS
        save()
    print(json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--training-archive",required=True)
    parser.add_argument("--old-reachability-archive",required=True)
    parser.add_argument("--output-directory",required=True)
    parser.add_argument("--source-commit",required=True)
    args=parser.parse_args()
    main(args.training_archive,args.old_reachability_archive,args.output_directory,args.source_commit)
