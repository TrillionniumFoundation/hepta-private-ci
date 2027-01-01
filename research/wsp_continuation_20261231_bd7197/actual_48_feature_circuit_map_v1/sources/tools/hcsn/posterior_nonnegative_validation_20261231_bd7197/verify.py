"""Independent stored-row arithmetic, declared posterior and fixed-sample statistics."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
from itertools import combinations_with_replacement
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import uuid

if __name__=="__main__":
    if sys.flags.optimize:
        raise RuntimeError("The frozen consumer requires assertions enabled")
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(1006632960,1006632960))

import numpy as np

from . import contract as C
from . import admission as A

F = Fraction.from_float
TRIPLES = tuple(combinations_with_replacement(range(4),3))
U = Fraction(1,2**53)
GAMMA = 99*U/(1-99*U)
TINY = Fraction(196,2**1074)


def outward(value,direction):
    result=float(value)
    if direction<0 and F(result)>value:
        result=math.nextafter(result,-math.inf)
    if direction>0 and F(result)<value:
        result=math.nextafter(result,math.inf)
    return result


def exact_joint(observations,counters):
    dp,dh = 2**53,2**58
    parameters=[(int(F(p)*dp),int(F(h)*dh)) for p in (.6,.75,.9) for h in (0.,.02,.1,.3)]
    mass=[(1,1)]*12
    for observation in observations:
        counters["reference_event_updates"]+=1
        updated=[]
        for (a,b),(p,h) in zip(mass,parameters):
            plus=(dh-h)*a+h*b
            minus=h*a+(dh-h)*b
            updated.append((p*plus,(dp-p)*minus) if observation=="+" else ((dp-p)*plus,p*minus))
            counters["reference_hypothesis_updates"]+=1
        mass=updated
    total=sum(a+b for a,b in mass)
    assert total.bit_length()<=111*len(observations)+11
    counters["reference_histories_completed"]+=1
    counters["maximum_mass_sum_bit_length"]=max(counters["maximum_mass_sum_bit_length"],total.bit_length())
    return [Fraction(v,total) for pair in mass for v in pair]


def reconstruct(spec,seed,mirror):
    _,_,length,reliability,hazard,switches=spec
    rng=np.random.Generator(np.random.PCG64(seed))
    flips=rng.random(length)
    correct=rng.random(length)
    distractors=rng.uniform(-1.,1.,(length,31))
    latent=mirror
    truth,observations=[],[]
    for i in range(length):
        if i in switches or (i>0 and flips[i]<hazard):
            latent=-latent
        truth.append(latent)
        observations.append(latent if correct[i]<reliability else -latent)
    inputs=np.column_stack((np.asarray(observations,dtype=np.float64),distractors))
    return inputs,truth


def features(u):
    return np.array(list(u)+[float(u[i])*float(u[j])*float(u[k]) for i,j,k in TRIPLES])


def stored_readout(field,h,observed):
    row=[F(float(v)) for v in h]
    weights=[F(float(field[1,j]))-F(float(field[0,j])) for j in range(48)]
    exact=sum(x*w for x,w in zip(row,weights))
    scale=sum(abs(x)*(abs(F(float(field[0,j])))+abs(F(float(field[1,j])))) for j,x in enumerate(row))
    bound=GAMMA*scale+TINY
    assert abs(F(float(observed))-exact)<=bound
    return exact,weights,bound


def known_process_reference(observations,spec):
    # Independent observation-only replay of the fixed process-parameter diagnostic.
    _,_,_,reliability,hazard,switches=spec
    evidence=math.log(reliability/(1-reliability))
    if hazard==0:
        count=0
        for index,observation in enumerate(observations):
            if index in switches:
                count=-count
            count += 1 if observation=="+" else -1
        return math.tanh(.5*evidence*count)
    odds=0.
    for index,observation in enumerate(observations):
        if index:
            odds=2*math.atanh((1-2*hazard)*math.tanh(odds/2))
        if index in switches:
            odds=-odds
        odds+=(1. if observation=="+" else -1.)*evidence
    return math.tanh(odds/2)


def verify(directory,output_file):
    directory=Path(directory)
    started=time.perf_counter()
    if np.__version__!="2.3.5" or sys.byteorder!="little" or platform.machine() not in ("x86_64","AMD64"):
        raise ValueError("Frozen NumPy 2.3.5 x86_64 checker required")
    raw_result=(directory/"RESULTS.json").read_bytes()
    result=json.loads(raw_result)
    fields_path=directory/"inputs/ADMISSION.json"
    admission_identity=A.load_admission(fields_path)[2]
    assert result["admission_identity"]==admission_identity
    assert result["historical_base_commit"]==A.BASE_COMMIT and result["new_source_git_commit"] is None
    assert result["source_identity"]==A.verify_source_freeze(result["source_freeze_sha256"],fields_path)
    assert (directory/"SOURCE_FREEZE.json").read_bytes()==(A.HERE/"SOURCE_FREEZE.json").read_bytes()
    schedules=C.load_schedule()
    assert result["seed_namespace"]==C.SEED_NAMESPACE and result["method_roles"]==C.method_roles()
    assert result["status"]=="completed" and result["completed_episodes"]==1536
    assert result["lp_calls"]==result["optimizer_calls"]==result["calibration_calls"]==result["new_candidate_materializations"]==0
    assert result["seed_pairs_started"]==768 and result["inputs_generated"]==result["input_generation_attempts"]==1536
    assert result["cold_stage_pending"] and result["cold_replay_new_seed_pairs"]==0
    assert not result["field_selection"] and result["source_unchanged"] and result["field_unchanged"] and result["freeze_unchanged"]
    assert result["source_sha256"]==C.fingerprint()
    cold=json.loads((directory/"COLD_RESULT.json").read_text())
    expected_cold=json.loads((directory/"COLD_EXPECTED.json").read_text())
    assert cold["prediction"]==expected_cold
    assert cold["source_unchanged"] and cold["source_sha256"]==result["source_sha256"]
    assert cold["admission_identity"]==admission_identity and cold["source_identity"]==result["source_identity"]
    assert set(cold["prediction"]["scores"])==C.cold_score_names()
    assert cold["ledger"]["core_calls_completed"]==cold["ledger"]["core_call_attempts"]==130
    assert cold["ledger"]["bayes_updates_completed"]==cold["ledger"]["bayes_update_attempts"]==64
    assert result["ledger"]["core_calls_completed"]+cold["ledger"]["core_calls_completed"]==252034
    assert result["ledger"]["bayes_updates_completed"]+cold["ledger"]["bayes_updates_completed"]==122944
    assert result["ledger"]["hypothesis_updates_completed"]+cold["ledger"]["hypothesis_updates_completed"]==1475328
    fields=C.load_fields(fields_path)
    assert set(fields)==set(A.ARRAYS)
    with gzip.open(directory/"EPISODES.jsonl.gz","rb") as stream:
        rows=[json.loads(line) for line in stream]
    assert len(rows)==1536
    counters=dict(reference_event_updates=0,reference_hypothesis_updates=0,
                  reference_histories_completed=0,maximum_mass_sum_bit_length=0,deterministic_generator_replays=0)
    report=dict(schema="hepta.hcsn.posterior-nonnegative-validation-independent.bd7197.v1",status="running",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        source_identity=result["source_identity"],science_execution_id=result["execution_id"],
        source_freeze_sha256=result["source_freeze_sha256"],
        result_sha256=hashlib.sha256(raw_result).hexdigest(),admission_identity=admission_identity,
        python=platform.python_version(),numpy=np.__version__,lp_calls=0,core_calls=0,
        new_independent_seeds=0,reference_counters=counters,mechanical_checks_pass=False,
        total_core_calls_verified=252034,total_float_bank_updates_verified=122944,total_float_hypothesis_updates_verified=1475328,
        ideal_q_decision_ambiguous={r:0 for r in ("hcsn","ewma")},exact_bank_vs_float_decision_changes=0)
    C.write_json(output_file,report)
    maximum_q_error=Fraction(0)
    maximum_readout_error=Fraction(0)
    summaries={}
    try:
        for g,spec in enumerate(C.SCENARIOS):
            group=rows[2*C.PAIRS*g:2*C.PAIRS*(g+1)]
            for j,row in enumerate(group):
                if time.perf_counter()-started>120:
                    raise TimeoutError("Frozen whole-checker budget exhausted")
                if "HCSN_OUTER_DEADLINE_MONOTONIC" in os.environ and time.monotonic()>=float(os.environ["HCSN_OUTER_DEADLINE_MONOTONIC"]):
                    raise TimeoutError("Whole payload deadline exhausted during checker")
                pair,mirror=j//2,(1 if j%2==0 else -1)
                seed=schedules[g][pair]
                assert (row["scenario"],row["scenario_index"],row["pair"],row["seed"],row["mirror"],row["row_id"])==(
                    spec[0],g,pair,seed,mirror,2*seed+int(mirror==-1))
                inputs,truth=reconstruct(spec,seed,mirror)
                counters["deterministic_generator_replays"]+=1
                digest=lambda a:hashlib.sha256(np.asarray(a,dtype="<f8").tobytes()).hexdigest()
                assert digest(inputs)==row["observation_input_f64le_sha256"]
                assert digest(inputs[:,1:])==row["distractor_f64le_sha256"]
                observations="".join("+" if x>0 else "-" for x in inputs[:,0])
                assert row["observations"]==observations
                assert row["latent_evaluation_path"]=="".join("+" if x>0 else "-" for x in truth)
                assert row["label"]==truth[-1] and row["core_calls"]==2*(spec[2]+1)+2
                assert type(row["row_id"]) is int and row["row_id"]>=0
                assert set(row["scores"])==set(C.method_roles())
                assert all(math.isfinite(value) for value in row["scores"].values())
                assert row["scores"]["known_process_bayes"]==known_process_reference(observations,spec)
                assert row["scores"]["last"]==(1. if observations[-1]=="+" else -1.)
                assert row["scores"]["majority"]==sum(1 if v=="+" else -1 for v in observations)
                assert row["scores"]["uniform"]==0.
                assert row["scores"]["hcsn_equal"]==(row["scores"]["hcsn_fast"]+row["scores"]["hcsn_slow"])/3
                if g==j==0:
                    assert cold["input_sha256"]==row["observation_input_f64le_sha256"]
                q=np.asarray(row["joint"],dtype=np.float64)
                assert q.shape==(24,) and np.isfinite(q).all() and np.all(q>0) and abs(q.sum()-1)<=1e-12
                reference=exact_joint(observations,counters)
                errors=[abs(F(float(v))-v0) for v,v0 in zip(q,reference)]
                maximum_q_error=max(maximum_q_error,*errors)
                b_exact=sum(reference[::2])-sum(reference[1::2])
                report["exact_bank_vs_float_decision_changes"]+=int(
                    (b_exact>0)!=(row["scores"]["unknown_bayes"]>0))
                assert abs(float(q[::2].sum()-q[1::2].sum())-row["scores"]["unknown_bayes"])<=1e-12
                for r in ("hcsn","ewma"):
                    h=np.asarray(row["features"][r],dtype=np.float64)
                    assert h.shape==(24,) and np.isfinite(h).all() and np.max(abs(h[:4]))<=1+2e-12
                    assert np.array_equal(h,features(h[:4]))
                    if r=="ewma":
                        assert row["scores"]["ewma_fast"]==h[0] and row["scores"]["ewma_slow"]==h[2]
                    for mode,positions in (("erase_fast",(0,1)),("erase_slow",(2,3)),("erase_both",(0,1,2,3))):
                        u=h[:4].copy()
                        u[list(positions)]=0.
                        assert np.array_equal(np.asarray(row["ablations"][r][mode]),features(u))
                    designs={C.PARENTS[r]:(fields[C.PARENTS[r]],np.r_[h,q]),
                             C.PRIMARY[r]:(fields[C.PRIMARY[r]],np.r_[h,q]),
                             C.CONTROLS[r]:(fields[C.CONTROLS[r]],np.r_[h,q])}
                    designs.update({C.PRIMARY[r]+"_"+m:(fields[C.PRIMARY[r]],np.r_[row["ablations"][r][m],q])
                                    for m in ("erase_fast","erase_slow","erase_both")})
                    designs[C.PRIMARY[r]+"_reset_belief"]=(fields[C.PRIMARY[r]],np.r_[h,np.full(24,1/24)])
                    designs[C.PRIMARY[r]+"_erase_both_reset_belief"]=(fields[C.PRIMARY[r]],np.r_[np.zeros(24),np.full(24,1/24)])
                    for name,(field,design) in designs.items():
                        exact,weights,bound=stored_readout(field,design,row["scores"][name])
                        maximum_readout_error=max(maximum_readout_error,bound)
                        if name==C.PRIMARY[r]:
                            e=sum(abs(w)*err for w,err in zip(weights[24:],errors))
                            stable=(exact-e>0) if row["scores"][name]>0 else (exact+e<=0)
                            report["ideal_q_decision_ambiguous"][r]+=int(not stable)
                    assert (row["scores"][C.PARENTS[r]]>0)==(row["scores"][r+"_fast"]>0)
            labels=np.asarray([r["label"] for r in group])
            actual=result["summaries"][spec[0]]
            predictions={m:np.asarray([r["scores"][m]>0 for r in group])*2-1 for m in actual["methods"]}
            correct={m:predictions[m]==labels for m in predictions}
            for m,values in actual["methods"].items():
                assert values==dict(correct=int(correct[m].sum()),accuracy=float(correct[m].mean()),
                                    zero_scores=sum(row["scores"][m]==0 for row in group))
            for r in ("hcsn","ewma"):
                assert float(correct[C.PRIMARY[r]+"_erase_both_reset_belief"].mean())==.5
            indices=np.random.Generator(np.random.PCG64(C.BOOTSTRAP_BASE+g)).integers(C.PAIRS,size=(C.BOOTSTRAPS,C.PAIRS))
            assert set(actual["comparisons"])=={a+"__vs__"+b for a,b in C.comparisons(sorted(correct))}
            for key,values in actual["comparisons"].items():
                a,b=key.split("__vs__")
                delta=(correct[a].astype(float)-correct[b].astype(float)).reshape(C.PAIRS,2).mean(axis=1)
                mean=float(delta.mean())
                assert np.array_equal(delta,values["paired_accuracy_change"])
                assert mean==values["mean_accuracy_change"]
                assert values["repairs"]==int(np.sum(~correct[b]&correct[a]))
                assert values["regressions"]==int(np.sum(correct[b]&~correct[a]))
                assert values["both_correct"]==int(np.sum(correct[b]&correct[a]))
                assert values["both_wrong"]==int(np.sum(~correct[b]&~correct[a]))
                assert np.array_equal(np.quantile(delta[indices].mean(axis=1),(.025,.975),method="linear"),values["descriptive_bootstrap_95"])
                radius=math.sqrt(2*math.log(40)/C.PAIRS)
                assert values["pointwise_hoeffding_95"]==[max(-1.,mean-radius),min(1.,mean+radius)]
                sim=math.sqrt(2*math.log(480)/C.PAIRS)
                expected=[max(-1.,mean-sim),min(1.,mean+sim)] if (a,b) in [(C.PRIMARY[r],C.PARENTS[r]) for r in C.PRIMARY] else None
                assert values["simultaneous_primary_12_hoeffding_95"]==expected
            b=np.asarray([r["scores"]["unknown_bayes"] for r in group])
            for r in C.PRIMARY:
                assert actual["bank_model_disagreement_penalty"][C.PRIMARY[r]]==float(
                    np.mean(abs(b)*(predictions[C.PRIMARY[r]]!=predictions["unknown_bayes"])))
            summaries[spec[0]]={r:actual["comparisons"][C.PRIMARY[r]+"__vs__"+C.PARENTS[r]]["mean_accuracy_change"] for r in C.PRIMARY}
            C.write_json(output_file,report)
        compatible=maximum_q_error<=F(1e-12)
        assert counters["reference_event_updates"]==122880
        assert counters["reference_hypothesis_updates"]==1474560
        for r in C.PRIMARY:
            changes={name:values[r] for name,values in summaries.items()}
            gates={}
            for name,value in changes.items():
                comparison=result["summaries"][name]["comparisons"][C.PRIMARY[r]+"__vs__"+C.PARENTS[r]]
                difference=comparison["repairs"]-comparison["regressions"]
                required=13 if name in ("static_iid","static_long_shift") else -5
                gates[name]=difference>=required
                assert value==difference/(2*C.PAIRS)
                assert gates[name]==(value>=(.05 if required==13 else -.02))
            claim=result["task_admission"][r]
            assert claim["changes"]==changes and claim["gates"]==gates
            assert claim["finite_panel_budget_pass"]==all(gates.values())
            assert claim["equal_family_weighted_change"]==sum(changes.values())/6
            assert not claim["deployment_adopted"] and not claim["population_noninferiority_claimed"]
        assert C.fingerprint()==result["source_sha256"]
        assert A.load_admission(fields_path)[2]==admission_identity
        assert A.verify_source_freeze(result["source_freeze_sha256"],fields_path)==result["source_identity"]
        report.update(status="completed",mechanical_checks_pass=True,
            q_reference_tolerance_pass=compatible,
            field_qualification={r:dict(finite_panel_budget_pass=result["task_admission"][r]["finite_panel_budget_pass"],
                ideal_q_decision_stability_pass=report["ideal_q_decision_ambiguous"][r]==0,
                combined_finite_panel_and_numeric_pass=bool(compatible and report["ideal_q_decision_ambiguous"][r]==0
                    and result["task_admission"][r]["finite_panel_budget_pass"])) for r in C.PRIMARY})
    except Exception as error:
        report.update(status="failed",error=type(error).__name__+": "+str(error))
        raise
    finally:
        report["maximum_q_error_upper"]=outward(maximum_q_error,1)
        report["maximum_q_error_exact_hex"]=dict(numerator=hex(maximum_q_error.numerator),denominator=hex(maximum_q_error.denominator))
        report["maximum_readout_error_upper"]=outward(maximum_readout_error,1)
        report["elapsed_seconds"]=time.perf_counter()-started
        report["scope"]="Fixed new observations within six known generator scenarios. Actual old24 features are stored data for arithmetic checking; exact-q stability applies to the two fixed new candidates. No full-core interval enclosure, population noninferiority, HCSN-exclusive advantage or production adoption."
        C.write_json(output_file,report)
        print(json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--directory",required=True)
    parser.add_argument("--output-file",required=True)
    args=parser.parse_args()
    verify(args.directory,args.output_file)
