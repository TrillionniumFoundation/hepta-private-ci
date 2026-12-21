"""One registered synthetic run; no real FIELD inputs or model imports."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def oracle(s,q,alpha,inner=80,outer=80):
    d = [math.sqrt(v) for v in q]
    sig = lambda x: 1/(1+math.exp(-x)) if x>=0 else math.exp(x)/(1+math.exp(x))
    sp = lambda x: max(x,0)+math.log1p(math.exp(-abs(x)))
    def at(lam):
        answer=[]
        for si,di in zip(s,d):
            lo,hi=0.0,lam*di
            for unused in range(inner):
                mid=lo+(hi-lo)/2
                if mid-lam*di*sig(si-di*mid)>0:
                    hi=mid
                else:
                    lo=mid
            answer.append(hi)
        return answer,math.fsum(sp(si-di*bi) for si,di,bi in zip(s,d,answer))
    hi=1.0
    for unused in range(65):
        if at(hi)[1]<=alpha:
            break
        hi*=2
    else:
        raise AssertionError("synthetic oracle bracket failed")
    lo=0.0
    for unused in range(outer):
        mid=lo+(hi-lo)/2
        if at(mid)[1]>alpha:
            lo=mid
        else:
            hi=mid
    b,loss=at(hi)
    return {"b":b,"loss":loss,"energy":math.fsum(x*x for x in b)/2,"lambda":hi}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    manifest_path=ROOT/"SOURCE_MANIFEST.json"
    assert sha(manifest_path)==args.manifest_sha256
    manifest=json.loads(manifest_path.read_text())
    for name,expected in manifest["source_sha256"].items():
        assert sha(ROOT/name)==expected,name
    protocol=json.loads((ROOT/"PROTOCOL.json").read_text())
    spec=importlib.util.spec_from_file_location("prepared_newton",ROOT/"safeguarded_newton.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    start=time.perf_counter()
    records=[]
    def record(name,check):
        try:
            details=check()
            records.append({"name":name,"passed":True,"details":details})
        except Exception as exc:
            records.append({"name":name,"passed":False,"exception":type(exc).__name__,"message":str(exc)})
    def zero():
        p=protocol["zero_case"]
        r=module.solve(p["s"],p["q"],p["alpha"])
        assert r["accepted"] and r["status"]=="zero_solution",r
        assert r["assessment"]["energy"]==0
        return r
    def analytic():
        p=protocol["analytic_case"]
        r=module.solve(p["s"],p["q"],3*math.log(2))
        assert r["accepted"],r
        delta=max(abs(a-b) for a,b in zip(r["scaled_coefficients_b"],p["expected_b"]))
        assert delta<=1e-9
        assert abs(r["assessment"]["multiplier"]-.5)<=1e-10
        assert abs(r["boundary_derivative"]+40/11)<=1e-10
        return {"solution":r,"max_coefficient_error":delta}
    def heterogeneous():
        p=protocol["heterogeneous_case"]
        r=module.solve(p["s"],p["q"],p["alpha"])
        ref=oracle(p["s"],p["q"],p["alpha"],p["oracle_inner"],p["oracle_outer"])
        assert r["accepted"],r
        relative=abs(r["assessment"]["energy"]-ref["energy"])/max(ref["energy"],1e-30)
        assert relative<=p["relative_energy_difference_max"],relative
        return {"solution":r,"independent_scalar_bisection":ref,"relative_energy_difference":relative,
                "max_coefficient_difference":max(abs(a-b) for a,b in zip(r["scaled_coefficients_b"],ref["b"]))}
    def rejection():
        p=protocol["budget_case"]
        r=module.solve(p["s"],p["q"],p["alpha"],max_doublings=p["max_doublings"])
        assert not r["accepted"] and r["failure"]=="lambda_bracket_limit",r
        invalid=[
            ([0],[1+1j],1,{}),
            ([math.nan],[1],1,{}),
            ([0],[0],1,{}),
            ([0],[1],1,{"max_outer":65}),
        ]
        rejected=[]
        for s,q,alpha,options in invalid:
            try:
                module.solve(s,q,alpha,**options)
            except ValueError:
                rejected.append(True)
            else:
                rejected.append(False)
        assert all(rejected)
        return {"budget_solution":r,"invalid_input_rejections":rejected}
    record("zero",zero)
    record("analytic_three_cell",analytic)
    record("heterogeneous_independent_oracle",heterogeneous)
    record("bounded_failure_and_input_rejection",rejection)
    all_pass=all(x["passed"] for x in records)
    out={"schema":"pft.safeguarded-newton-synthetic-results.v1","all_passed":all_pass,
         "manifest_sha256":sha(manifest_path),"source_sha256":manifest["source_sha256"],
         "records":records,"elapsed_seconds":time.perf_counter()-start,
         "real_33_input_solves":0,"model_calls":0,"new_panel_reads":0,
         "scientific_candidate_changed":False,
         "scope":"Only preregistered synthetic examples; no performance claim."}
    with (ROOT/"SYNTHETIC_RESULTS.json").open("x") as stream:
        json.dump(out,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
    print(json.dumps(out,sort_keys=True,allow_nan=False))
    raise SystemExit(0 if all_pass else 1)

if __name__=="__main__":
    main()
