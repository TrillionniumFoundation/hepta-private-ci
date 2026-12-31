"""Independently check the new 25-feature fields and duals; no solver imports."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
from pathlib import Path
import platform
import time
import uuid
import zipfile

import numpy as np

TRAIN_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
OLD_SHA = "e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680"


def frac(value):
    return Fraction.from_float(float(value))


def check(name,rows,old_plan,prior24,saved,fields):
    h24=np.asarray([r["features"][name] for r in rows],dtype=np.float64)
    belief=np.asarray([r["scores"]["unknown_bayes"] for r in rows],dtype=np.float64)
    h=np.column_stack((h24,belief))
    rms=np.r_[old_plan["rms"],np.sqrt(max(float(np.mean(belief*belief)),1e-12))]
    prior=np.zeros((2,25),dtype="<f4")
    prior[:,:24]=prior24
    assert np.array_equal(fields[name+"_prior"],prior)
    assert np.array_equal(saved["rms"],rms)
    assert saved["admission_budget"]==4 and saved["margin_buffer"]==1.1
    assert saved["old_constraint_row_indices"]==old_plan["constraint_row_indices"]
    assert saved["old_constraint_row_ids"]==old_plan["constraint_row_ids"]
    for key in ("constraint_signs","constraint_roles","required_margins","selected_target_row_indices"):
        assert saved[key]==old_plan[key]
    ids=old_plan["constraint_row_indices"]
    signs=old_plan["constraint_signs"]
    required=old_plan["required_margins"]
    assert len(ids)==354 and int(np.sum(np.asarray(signs)*belief[ids]<required))==16
    answer=dict(named_rows=354,old_rows_and_scales_preserved=True,belief_alone_failures=16)
    if not saved["solver_success"]:
        assert name+"_belief_probe" not in fields
        return dict(**answer,solver_status=saved["solver_status"],stored_candidate=False,
                    status_only_not_an_infeasibility_proof=True)
    witness=saved["exact_required_margin_dual"]
    factor=Fraction(witness["normalization_exact"])
    lam=[frac(v)/factor for v in witness["unscaled_nonnegative_multipliers"]]
    assert factor>=1 and len(lam)==354 and min(lam)>=0
    a=[[int(sign)*frac(x) for x in h[i]] for i,sign in zip(ids,signs)]
    s=[frac(x) for x in rms]
    w0=[frac(prior[1,j])-frac(prior[0,j]) for j in range(25)]
    projection=[sum(row[j]*v for row,v in zip(a,lam)) for j in range(25)]
    assert all(abs(v)<=scale for v,scale in zip(projection,s))
    bound=sum(v*(frac(mu)-sum(x*w for x,w in zip(row,w0))) for v,mu,row in zip(lam,required,a))
    assert bound==Fraction(witness["lower_bound_exact"])
    assert witness["required_margin_budget_four_infeasible_proved"]==(bound>4)
    answer.update(exact_dual_inequalities_pass=True,exact_dual_lower_bound=str(bound),
                  dual_lower_bound_float=float(bound),budget_four_infeasible_proved=bound>4)
    if name+"_belief_probe" not in fields:
        return dict(**answer,stored_candidate=False,materialization_error=saved.get("materialization_error"))
    field=fields[name+"_belief_probe"]
    assert field.dtype==np.dtype("<f4") and field.shape==(2,25)
    assert np.isfinite(field).all() and np.array_equal(field[0],-field[1])
    w=[frac(field[1,j])-frac(field[0,j]) for j in range(25)]
    norm=sum(s[j]*abs(w[j]-w0[j]) for j in range(25))
    value=h@field.astype(float).T
    scores=value[:,1]-value[:,0]
    unit=Fraction(1,2**53)
    gamma=53*unit/(1-53*unit)
    tiny=Fraction(104,2**1074)
    lower=[]
    enclosed=[]
    for i,sign,mu in zip(ids,signs,required):
        exact=sum(frac(h[i,j])*w[j] for j in range(25))
        magnitude=sum(abs(frac(h[i,j])*frac(field[k,j])) for j in range(25) for k in (0,1))
        error=gamma*magnitude+tiny
        lower.append(int(sign)*exact-error)
        enclosed.append(abs(frac(scores[i])-exact)<=error)
    margins_ok=all(lo>=frac(mu) for lo,mu in zip(lower,required)) and all(enclosed)
    budget_ok=norm<=4
    stored=saved["stored_check"]
    assert stored["exact_stored_margin_pass"]==margins_ok
    assert stored["stored_metric_budget_pass"]==budget_ok
    assert stored["accepted"]==(margins_ok and budget_ok)
    old_value=h@prior.astype(float).T
    old_labels=np.where(old_value[:,1]-old_value[:,0]>0,1,-1)
    new_labels=np.where(scores>0,1,-1)
    truth=np.asarray([r["label"] for r in rows])
    static=np.asarray([r["kind"]=="static" for r in rows])
    correct=static&(old_labels==truth)
    target=old_plan["selected_target_row_indices"]
    counts=dict(static_accuracy_before=float(np.mean(old_labels[static]==truth[static])),
        static_accuracy_after=float(np.mean(new_labels[static]==truth[static])),
        selected_target_errors=int(np.sum(new_labels[target]!=truth[target])),
        lost_original_correct_static=int(np.sum(new_labels[correct]!=truth[correct])),
        changed_dynamic_old_predictions=int(np.sum(new_labels[~static]!=old_labels[~static])))
    for key,v in counts.items(): assert saved[key]==v
    assert hashlib.sha256(field.tobytes()).hexdigest()==saved["stored_field_sha256"]
    return dict(**answer,stored_candidate=True,stored_cost_exact=str(norm),
        stored_cost_float=float(norm),stored_margin_pass=margins_ok,stored_budget_pass=budget_ok,
        accepted=margins_ok and budget_ok,readout_error_enclosure_pass=all(enclosed),**counts)


def main(training_archive,old_archive,result_path,fields_path,output_file):
    started=time.perf_counter()
    train_raw=Path(training_archive).read_bytes()
    old_raw=Path(old_archive).read_bytes()
    new_raw=Path(result_path).read_bytes()
    field_raw=Path(fields_path).read_bytes()
    assert hashlib.sha256(train_raw).hexdigest()==TRAIN_SHA
    assert hashlib.sha256(old_raw).hexdigest()==OLD_SHA
    result=json.loads(new_raw)
    assert result["status"]=="completed" and result["actual_lp_call_attempts"]==2
    assert result["core_forward_calls"]==result["new_seeds"]==result["bayes_filter_replays"]==0
    assert not result["decoded_calibration_or_heldout"]
    assert hashlib.sha256(field_raw).hexdigest()==result["field_archive_sha256"]
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==result["source_sha256"]["verify_belief_reachability.py"]
    with zipfile.ZipFile(io.BytesIO(train_raw)) as z:
        rows=[json.loads(line) for line in gzip.decompress(z.read("results/TRAIN_EPISODES.jsonl.gz")).splitlines()]
        priors=z.read("results/FIELDS.npz")
    with zipfile.ZipFile(io.BytesIO(old_raw)) as z: old=json.loads(z.read("results/RESULTS.json"))
    assert len(rows)==384 and all(r["split"]=="train" for r in rows)
    report=dict(schema="hepta.hcsn.saved-belief-reachability-independent-check.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_commit=result["source_commit"],science_execution_id=result["execution_id"],
        result_sha256=hashlib.sha256(new_raw).hexdigest(),
        field_archive_sha256=hashlib.sha256(field_raw).hexdigest(),
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(),numpy=np.__version__,
        lp_calls=0,core_forward_calls=0,new_seeds=0,bayes_filter_replays=0,checks={})
    with np.load(io.BytesIO(priors),allow_pickle=False) as base,np.load(io.BytesIO(field_raw),allow_pickle=False) as fields:
        for name in ("hcsn","ewma"):
            report["checks"][name]=check(name,rows,old["probes"][name],base[name+"_prior"],result["probes"][name],fields)
    report.update(all_applicable_checks_pass=True,elapsed_seconds=time.perf_counter()-started,
        scope="Fixed stored TRAIN rows and augmented model only; no held-out retention, no new LP, no HCSN-exclusive claim.")
    with Path(output_file).open("x") as handle: handle.write(json.dumps(report,indent=2,allow_nan=False)+chr(10))
    print(json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--training-archive",required=True)
    parser.add_argument("--old-reachability-archive",required=True)
    parser.add_argument("--result",required=True)
    parser.add_argument("--fields",required=True)
    parser.add_argument("--output-file",required=True)
    args=parser.parse_args()
    main(args.training_archive,args.old_reachability_archive,args.result,args.fields,args.output_file)
