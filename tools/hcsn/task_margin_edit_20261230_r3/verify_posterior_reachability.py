"""Independent stored-row and exact joint-probability checks; no LP imports."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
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


def directed(value, direction):
    rounded = float(value)
    if (direction < 0 and frac(rounded) > value) or (direction > 0 and frac(rounded) < value):
        rounded = math.nextafter(rounded, -math.inf if direction < 0 else math.inf)
    return rounded


def exact_reference(histories, joint, counters):
    """Unnormalized integer masses; one common binary denominator per step."""
    started = time.perf_counter()
    pairs = [(frac(p), frac(h)) for p in (.6, .75, .9) for h in (0., .02, .1, .3)]
    dp, dh = max(p.denominator for p,h in pairs), max(h.denominator for p,h in pairs)
    coefficients = [(int(p*dp), int(h*dh)) for p,h in pairs]
    errors, maximum, max_bits = [], Fraction(0), 0
    for i, history in enumerate(histories):
        if time.perf_counter()-started > 120.:
            raise TimeoutError("Exact-reference 120 second budget exceeded; no extension allowed")
        masses = [(1, 1)]*12  # uniform joint prior; its common 1/24 cancels
        for symbol in history:
            updated = []
            for (plus,minus),(p,h) in zip(masses, coefficients):
                a, b = (dh-h)*plus+h*minus, h*plus+(dh-h)*minus
                updated.append((p*a, (dp-p)*b) if symbol == "+" else ((dp-p)*a, p*b))
            masses = updated
            counters["reference_event_updates"] += 1
            counters["reference_hypothesis_updates"] += 12
        flat = [value for pair in masses for value in pair]
        total = sum(flat)
        assert min(flat) > 0 and total > 0
        max_bits = max(max_bits, total.bit_length())
        row_error = [abs(frac(value)-Fraction(mass,total)) for value,mass in zip(joint[i],flat)]
        errors.append(row_error)
        maximum = max(maximum, max(row_error))
        counters["reference_histories_completed"] += 1
    assert max_bits <= 7115  # 64 transitions, fixed 53/58-bit parameter denominators
    return errors, dict(maximum_q_error_exact=str(maximum), maximum_q_error_upper=directed(maximum,1),
        compatible_with_exact_model_at_1e_12=maximum <= frac(1e-12),
        common_parameter_denominators=[str(dp),str(dh)], maximum_mass_sum_bit_length=max_bits,
        parameter_convention="Exact binary rational values of the frozen F64 p/h; exact complements, uniform joint prior. This is the ideal probability model, not bitwise log arithmetic.",
        reference_seconds=time.perf_counter()-started)


def check(name,rows,old_plan,prior24,saved,fields,joint,reference_errors):
    h24=np.asarray([r["features"][name] for r in rows],dtype=np.float64)
    belief=np.asarray([r["scores"]["unknown_bayes"] for r in rows],dtype=np.float64)
    h=np.column_stack((h24,joint))
    rms=np.r_[old_plan["rms"],np.sqrt(np.maximum(np.mean(joint*joint,axis=0),1e-12))]
    prior=np.zeros((2,48),dtype="<f4")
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
        assert name+"_posterior_probe" not in fields
        return dict(**answer,solver_status=saved["solver_status"],stored_candidate=False,
                    status_only_not_an_infeasibility_proof=True)
    witness=saved["exact_required_margin_dual"]
    factor=Fraction(witness["normalization_exact"])
    lam=[frac(v)/factor for v in witness["unscaled_nonnegative_multipliers"]]
    assert factor>=1 and len(lam)==354 and min(lam)>=0
    a=[[int(sign)*frac(x) for x in h[i]] for i,sign in zip(ids,signs)]
    s=[frac(x) for x in rms]
    w0=[frac(prior[1,j])-frac(prior[0,j]) for j in range(48)]
    projection=[sum(row[j]*v for row,v in zip(a,lam)) for j in range(48)]
    assert all(abs(v)<=scale for v,scale in zip(projection,s))
    bound=sum(v*(frac(mu)-sum(x*w for x,w in zip(row,w0))) for v,mu,row in zip(lam,required,a))
    assert bound==Fraction(witness["lower_bound_exact"])
    assert witness["required_margin_budget_four_infeasible_proved"]==(bound>4)
    answer.update(exact_dual_inequalities_pass=True,exact_dual_lower_bound=str(bound),
                  dual_lower_bound_float=float(bound),budget_four_infeasible_proved=bound>4)
    if name+"_posterior_probe" not in fields:
        return dict(**answer,stored_candidate=False,materialization_error=saved.get("materialization_error"))
    field=fields[name+"_posterior_probe"]
    assert field.dtype==np.dtype("<f4") and field.shape==(2,48)
    assert np.isfinite(field).all() and np.array_equal(field[0],-field[1])
    w=[frac(field[1,j])-frac(field[0,j]) for j in range(48)]
    norm=sum(s[j]*abs(w[j]-w0[j]) for j in range(48))
    value=h@field.astype(float).T
    scores=value[:,1]-value[:,0]
    unit=Fraction(1,2**53)
    gamma=99*unit/(1-99*unit)
    tiny=Fraction(196,2**1074)
    lower=[]
    ideal_lower=[]
    posterior_bounds=[]
    enclosed=[]
    for i,sign,mu in zip(ids,signs,required):
        exact=sum(frac(h[i,j])*w[j] for j in range(48))
        magnitude=sum(abs(frac(h[i,j])*frac(field[k,j])) for j in range(48) for k in (0,1))
        error=gamma*magnitude+tiny
        lower.append(int(sign)*exact-error)
        posterior_error=sum(abs(w[24+j])*reference_errors[i][j] for j in range(24))
        posterior_bounds.append(posterior_error)
        ideal_lower.append(lower[-1]-posterior_error)
        enclosed.append(abs(frac(scores[i])-exact)<=error)
    margins_ok=all(lo>=frac(mu) for lo,mu in zip(lower,required)) and all(enclosed)
    budget_ok=norm<=4
    ideal_ok=all(lo>=frac(mu) for lo,mu in zip(ideal_lower,required)) and all(enclosed)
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
        accepted=margins_ok and budget_ok,readout_error_enclosure_pass=all(enclosed),
        ideal_posterior_model_margin_pass=ideal_ok,
        ideal_posterior_model_claim_accepted=ideal_ok and margins_ok and budget_ok,
        minimum_ideal_margin_excess_lower=directed(min(lo-frac(mu) for lo,mu in zip(ideal_lower,required)),-1),
        maximum_ideal_q_output_error_upper=directed(max(posterior_bounds),1),
        ideal_model_scope="Only new q columns are compared with the exact declared posterior; old H columns remain fixed stored rows.",**counts)



def main(training_archive, old_archive, result_path, fields_path, posterior_path, output_file):
    started=time.perf_counter()
    train_raw,old_raw=Path(training_archive).read_bytes(),Path(old_archive).read_bytes()
    new_raw,field_raw=Path(result_path).read_bytes(),Path(fields_path).read_bytes()
    posterior_raw=Path(posterior_path).read_bytes()
    assert hashlib.sha256(train_raw).hexdigest()==TRAIN_SHA
    assert hashlib.sha256(old_raw).hexdigest()==OLD_SHA
    result=json.loads(new_raw)
    assert result["status"]=="completed" and result["actual_lp_call_attempts"]==2
    assert result["core_forward_calls"]==result["new_seeds"]==0
    assert not result["decoded_calibration_or_heldout"] and result["shared_replays"]==1
    assert result["float_bank_counters"]==dict(episodes_started=384,bank_update_attempts=24576,
        bank_updates_completed=24576,hypothesis_updates_completed=294912)
    assert hashlib.sha256(field_raw).hexdigest()==result["field_archive_sha256"]
    assert hashlib.sha256(posterior_raw).hexdigest()==result["posterior_archive_sha256"]
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest()==result["source_sha256"]["verify_posterior_reachability.py"]
    with zipfile.ZipFile(io.BytesIO(train_raw)) as z:
        train=z.read("results/TRAIN_EPISODES.jsonl.gz")
        rows=[json.loads(line) for line in gzip.decompress(train).splitlines()]
        priors=z.read("results/FIELDS.npz")
    with zipfile.ZipFile(io.BytesIO(old_raw)) as z: old=json.loads(z.read("results/RESULTS.json"))
    assert len(rows)==384 and all(r["split"]=="train" for r in rows)
    assert hashlib.sha256(train).hexdigest()==result["training_member_sha256"]
    histories=[r["observations"] for r in rows]
    assert all(len(x)==64 and not set(x)-{"+","-"} for x in histories)
    assert hashlib.sha256("\n".join(histories).encode("ascii")).hexdigest()==result["observation_strings_sha256"]
    counters=dict(reference_event_updates=0,reference_hypothesis_updates=0,reference_histories_completed=0)
    report=dict(schema="hepta.hcsn.joint-posterior-independent-check.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_commit=result["source_commit"],science_execution_id=result["execution_id"],
        result_sha256=hashlib.sha256(new_raw).hexdigest(),field_archive_sha256=hashlib.sha256(field_raw).hexdigest(),
        posterior_archive_sha256=hashlib.sha256(posterior_raw).hexdigest(),
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        python=platform.python_version(),numpy=np.__version__,lp_calls=0,core_forward_calls=0,
        new_seeds=0,floating_bank_replays=0,exact_reference_passes=1,reference_counters=counters,
        status="running",all_applicable_checks_pass=False,checks={})
    destination=Path(output_file)
    with destination.open("x") as handle: handle.write(json.dumps(report,indent=2)+"\n")
    try:
        with np.load(io.BytesIO(posterior_raw),allow_pickle=False) as data:
            joint=np.array(data["joint"],copy=True)
            assert joint.shape==(384,24) and joint.dtype==np.dtype("<f8")
            assert np.isfinite(joint).all() and np.all(joint>0) and np.max(joint)<=1
            assert max(abs(joint.sum(axis=1)-1))<=1e-12
            assert data["log_odds"].shape==data["log_weights"].shape==(384,12)
            assert all(np.isfinite(data[key]).all() for key in data.files)
            for i in range(384):
                odds,lw=data["log_odds"][i],data["log_weights"][i]
                mass=np.exp(lw); mass=mass/mass.sum()
                q=np.stack((mass*np.exp(-np.logaddexp(0.,-odds)),
                            mass*np.exp(-np.logaddexp(0.,odds))),axis=1).reshape(24)
                assert np.array_equal(q,joint[i])
                assert float(mass@np.tanh(odds/2))==data["legacy_scores"][i]
            difference=float(np.max(abs(data["legacy_scores"]-np.array([r["scores"]["unknown_bayes"] for r in rows]))))
            assert difference==result["maximum_archived_b_difference"] and difference<=1e-12
        reference_errors,reference=exact_reference(histories,joint,counters)
        report["exact_reference"]=reference
        if not reference["compatible_with_exact_model_at_1e_12"]:
            raise ValueError("Stored joint posterior exceeds frozen exact-reference tolerance")
        assert counters==dict(reference_event_updates=24576,reference_hypothesis_updates=294912,
                              reference_histories_completed=384)
        with np.load(io.BytesIO(priors),allow_pickle=False) as base,np.load(io.BytesIO(field_raw),allow_pickle=False) as fields:
            for name in ("hcsn","ewma"):
                report["checks"][name]=check(name,rows,old["probes"][name],base[name+"_prior"],
                                             result["probes"][name],fields,joint,reference_errors)
        report.update(status="completed",all_applicable_checks_pass=True,
            scope="Stored-row duals and F32 acceptance are primary. Ideal-q margins keep old H fixed and bound only the new posterior columns. No full-chain or unseen-task theorem.")
    except Exception as error:
        report.update(status="failed",error=type(error).__name__+": "+str(error))
        raise
    finally:
        report["elapsed_seconds"]=time.perf_counter()-started
        destination.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
        print(json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("training-archive","old-reachability-archive","result","fields","posterior","output-file"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    main(args.training_archive,args.old_reachability_archive,args.result,args.fields,args.posterior,args.output_file)
