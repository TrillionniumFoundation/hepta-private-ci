"""One read-only replay of a terminal dense cache run; no fit or model call."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from arithmetic import metrics, probability


def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1048576),b""):h.update(block)
    return h.hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--family",required=True)
    ap.add_argument("--parent",required=True)
    ap.add_argument("--output",required=True)
    a=ap.parse_args()
    start,cpu=time.perf_counter(),time.process_time()
    family=Path(a.family);run=family/"theory/real_dense_v1/run_v1"
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=False)
    checks=[];report={"completed":False,"all_record_checks_passed":False,
        "model_calls":0,"optimization_calls":0,"new_corpus_reads":0,
        "original_scalar_multiplier_bits_independently_verified":False,
        "scope":"floating arithmetic consistency of saved candidates; not interval proof"}
    def check(name,ok,observed=None):
        checks.append({"name":name,"passed":bool(ok),"observed":observed})
        if not ok:raise AssertionError(name)
    try:
        paths={"result":run/"RESULTS.json","candidates":run/"CANDIDATES.npz",
               "parent":Path(a.parent),"field":family/"cloud_fit_v1/run_v1/FIELD.npz"}
        hashes={k:sha(p) for k,p in paths.items()}
        expected={"result":"f905a194c48b4695737f08a0361b55caa02833f93e6350a3f9c11e101701afc2",
                  "candidates":"e6d46c38ec0a88f7f6240236b22f835b1ca46bf47fb6c852d24160758e4e2429",
                  "parent":"4095e7464e7def4124941ec1febfac5b5a6d2fa3359082e801671ce1b6681a98",
                  "field":"14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"}
        check("four input hashes",hashes==expected)
        result=json.loads(paths["result"].read_text())
        with np.load(paths["parent"],allow_pickle=False) as x:
            z,y,hidden=x["teacher_logits"],x["teacher_labels"],x["teacher_hidden"]
        with np.load(paths["field"],allow_pickle=False) as x:
            q=x["norms2"]
            check("field hidden/label binding",np.array_equal(hidden,x["centers"]) and np.array_equal(y,x["labels"]))
        with np.load(paths["candidates"],allow_pickle=False) as x:
            candidates={k:x[k] for k in x.files}
        check("full vocabulary shape",z.shape==(33,50304) and z.dtype==np.float32)
        check("finite positive q",q.shape==(33,) and np.isfinite(q).all() and (q>0).all())
        for k,v in candidates.items():
            r=result["candidate_artifact"]["arrays"][k]
            check("candidate array:"+k,list(v.shape)==r["shape"] and str(v.dtype)==r["dtype"]
                  and hashlib.sha256(v.tobytes(order="C")).hexdigest()==r["sha256"])
        check("candidate archive binding",hashes["candidates"]==result["candidate_artifact"]["file_sha256"])
        protocol_path=family/"theory/real_dense_v1/PROTOCOL.json"
        check("bound protocol",sha(protocol_path)==result["source_before"]["PROTOCOL.json"]
              =="235938fd81757afff16f870592d85c7414e0d4583a4a21b33b6ee2ce35fe3320")
        alpha=float(json.loads(protocol_path.read_text())["alpha"])
        rows=np.arange(33)
        ideal=np.zeros(z.shape,dtype=np.float64)
        ideal[rows,y]=candidates["scalar_ideal_amplitudes"]
        ideal_metrics=probability(z.astype(np.float64)+ideal,y)
        reconstructed=candidates["scalar_ideal_amplitudes"]/(q*(-ideal_metrics["gradient"][rows,y]))
        trace_lambda=float(result["dense_solver"]["trace"][0]["lambda"])
        lo,hi=float(reconstructed.min()),float(reconstructed.max())
        padding=64*float(np.spacing(max(abs(lo),abs(hi))))
        check("trace first multiplier agrees with per-cell reconstruction",
              lo-padding<=trace_lambda<=hi+padding)
        report["scalar_multiplier_diagnostic"]={
            "trace_first_lambda_used_for_replay":trace_lambda,"reconstructed_min":lo,
            "reconstructed_max":hi,"floating_padding":padding,
            "source_branch_not_independently_persisted":True,
            "not_a_rigorous_enclosure_of_unrecorded_original_bits":True}
        scalar=np.zeros_like(ideal);scalar[rows,y]=candidates["scalar_stored_amplitudes"]
        amp=candidates["scalar_stored_amplitudes"]
        gauge=np.broadcast_to(-amp[:,None]/50304,z.shape).copy();gauge[rows,y]+=amp
        definitions={"scalar":(scalar,trace_lambda,"scalar",amp),
                     "gauge":(gauge,(1-1/50304)*trace_lambda,"gauge",amp),
                     "dense_mixed":(candidates["dense_mixed"],result["dense_lambda"],"dense",None),
                     "dense":(candidates["dense_stored"],result["dense_lambda"],"dense",None)}
        arms={}
        scalar_fields=("energy","floating_domain_lower","floating_full_dense_lower","floating_gap",
                       "floating_relative_gap","stationarity","representation_energy_error",
                       "f64_loss","f32_loss","f64_path","f32_path","max_row_sum","max_oscillation")
        for name,(v,lam,domain,amplitudes) in definitions.items():
            got=metrics(z,q,y,v,lam,alpha,domain,amplitudes);old=result["arms"][name]
            differences={}
            for k in scalar_fields:
                delta=abs(got[k]-old[k]);differences[k]=delta
                check(name+":"+k,delta<=5e-10+5e-9*abs(old[k]),delta)
            for k in ("f64_per_step_loss","f32_per_step_loss"):
                check(name+":"+k,np.allclose(got[k],old[k],rtol=5e-9,atol=5e-10))
            for k in ("f64_top1","f32_top1","checks","all_checks"):
                check(name+":"+k,got[k]==old[k])
            got["differences_from_record"]=differences
            arms[name]=got
        report["arms"]=arms
        min_station={}
        for name,factor in (("scalar",1.),("gauge",1-1/50304)):
            v=definitions[name][0]
            grad=probability(z.astype(np.float64)+v,y)["gradient"][rows,y]
            w=amp*np.sqrt(factor/q)
            left=w+(lo-padding)*factor*np.sqrt(q/factor)*grad
            right=w+(hi+padding)*factor*np.sqrt(q/factor)*grad
            row_min=np.where(left*right<=0,0,np.minimum(abs(left),abs(right)))
            min_station[name]=float(row_min.max())
            check(name+":stationarity fails across diagnostic reconstruction range",
                  min_station[name]>1e-7,min_station[name])
        report["floating_stationarity_min_over_reconstruction_range"]=min_station
        budget=result["budget"]
        check("76 recorded complete evaluations",sum(budget["phase_evaluations"].values())==budget["complete_evaluations"]==76)
        check("budget at most512",budget["complete_evaluations"]<=512)
        check("trial count identity",budget["phase_evaluations"]["dense_trial"]==budget["trial_proposals"])
        check("one scalar and one dense",result["comparisons"]["same_profile_scalar_solve_count"]==1
              and result["comparisons"]["dense_solve_count"]==1)
        primary_success=arms["scalar"]["all_checks"] and arms["dense"]["all_checks"]
        check("primary scientific failure reproduced",primary_success==result["scientific_success"]==False)
        check("mixed arm not substituted",arms["dense_mixed"]["all_checks"] and not arms["dense"]["all_checks"])
        check("complete original result",result["complete"] is True)
        after={k:sha(p) for k,p in paths.items()}
        check("read-only input identities",hashes==after)
        report.update(completed=True,all_record_checks_passed=True,input_before=hashes,
                      input_after=after,scientific_success_reproduced=primary_success,
                      recorded_budget=budget,independent_full_probability_recomputations=11)
    except BaseException as exc:
        report["failure"]={"type":type(exc).__name__,"message":str(exc).replace(str(family),"<family>").replace(a.parent,"<parent>")}
    report.update(checks=checks,checks_total=len(checks),checks_passed=sum(x["passed"] for x in checks),
                  wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
    with out.open("x") as f:json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps({k:report.get(k) for k in ("completed","all_record_checks_passed","checks_passed","checks_total","wall_seconds")}))
    return 0 if report["all_record_checks_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
