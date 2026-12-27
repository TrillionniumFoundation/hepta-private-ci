#!/usr/bin/env python3
"""Exact raw replay without importing the generator. Same author, separate process."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys
import time

def load(p):
    return json.loads(p.read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def vector(v):
    return [Q(x) for x in v]
def matrix(a):
    return [vector(row) for row in a]
def magnitude(x,w):
    return max(abs(x[i])/w[i] for i in range(len(w)))
def difference(x,y):
    return [a-b for a,b in zip(x,y)]
def evaluate(a,b,x):
    return [sum(a[i][j]*x[j] for j in range(len(x)))+b[i] for i in range(len(x))]
def qstr(x):
    return str(x.numerator)+"/"+str(x.denominator)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args()
    root=Path(args.results).resolve()
    target=Path(args.output).resolve()
    started=datetime.now(timezone.utc).isoformat()
    clock=time.perf_counter_ns()
    failures=[]
    count=0
    def check(ok,message):
        nonlocal count
        count+=1
        if not ok:
            failures.append(message)
    plan=load(root/"PLAN.json")
    summary=load(root/"SUMMARY.json")
    run=load(root/"RUN.json")
    inventory=load(root/"ARTIFACT_INVENTORY.json")
    check(plan["run_id"]==summary["run_id"]==run["run_id"]==inventory["run_id"],
          "run identity disagreement")
    for item in inventory["files"]:
        fp=root/item["path"]
        check(fp.stat().st_size==item["bytes"] and sha(fp)==item["sha256"],
              "inventory bytes/hash: "+item["path"])
    for name,item in plan["source_files"].items():
        fp=root.parent/name
        check(fp.stat().st_size==item["bytes"] and sha(fp)==item["sha256"],
              "source bytes/hash: "+name)
    observations=[]
    total_rows=0
    total_transitions=0
    for listed in summary["cases"]:
        raw=load(root/listed["path"])
        c=raw["specification"]
        name=c["id"]
        w=vector(c["weights"])
        amax=matrix(c["upper"])
        a=Q(c["alpha"]);delta=Q(c["delta"]);eps=Q(c["epsilon"])
        H,D=c["H"],c["D"]
        L=H+D
        B=(H+a*D)*delta+eps
        rad=B/(1-a)
        box=None if c["radius"] is None else Q(c["radius"])
        xs=[vector(s["state"]) for s in raw["states"]]
        points=[vector(m["fixed_point"]) for m in raw["maps"]]
        operators=[(matrix(m["matrix"]),vector(m["intercept"])) for m in raw["maps"]]
        tr=raw["transitions"]
        n=len(tr);d=len(w)
        total_rows+=len(xs);total_transitions+=n
        check(n==c["steps"] and len(xs)==len(points)==len(operators)==n+1,name+": row coverage")
        check(all(v>0 for v in w) and 0<=a<1 and H>=1 and D>=0,name+": scalar assumptions")
        check(all(v>=0 for row in amax for v in row),name+": nonnegative gain declaration")
        declared=max(sum(amax[i][j]*w[j] for j in range(d))/w[i] for i in range(d))
        check(declared==a,name+": declared weighted gain")
        assumptions=dict(fairness=True,read_delay=True,fixed_point_drift=True,
                         gain=True,map_fixed_point=True,map_invariance=True,
                         actual_domain=True,update_error=True,current_map=True)
        for t,(am,bm) in enumerate(operators):
            if evaluate(am,bm,points[t])!=points[t]:
                assumptions["map_fixed_point"]=False
            if any(abs(am[i][j])>amax[i][j] for i in range(d) for j in range(d)):
                assumptions["gain"]=False
            if box is not None:
                if any(abs(bm[i])+sum(abs(am[i][j])*box*w[j] for j in range(d))>box*w[i]
                       for i in range(d)):
                    assumptions["map_invariance"]=False
                if magnitude(xs[t],w)>box:
                    assumptions["actual_domain"]=False
            if t<n and magnitude(difference(points[t+1],points[t]),w)>delta:
                assumptions["fixed_point_drift"]=False
        for k,step in enumerate(tr):
            check(step["k"]==k,name+": transition index "+str(k))
            if step["map_index"]!=k:
                assumptions["current_map"]=False
            am,bm=operators[step["map_index"]]
            noise=vector(step["update_error"])
            if magnitude(noise,w)>eps:
                assumptions["update_error"]=False
            expected=xs[k][:]
            for i in step["updated"]:
                times=step["read_indices"][str(i)]
                check(len(times)==d and all(0<=s<=k for s in times),
                      name+": readable history "+str(k))
                if any(k-s>D for s in times):
                    assumptions["read_delay"]=False
                vals=[xs[times[j]][j] for j in range(d)]
                expected[i]=sum(am[i][j]*vals[j] for j in range(d))+bm[i]+noise[i]
            check(expected==xs[k+1],name+": asynchronous replay "+str(k))
        for start in range(n-H+1):
            seen=set(i for step in tr[start:start+H] for i in step["updated"])
            if seen!=set(range(d)):
                assumptions["fairness"]=False
        errors=[magnitude(difference(x,pt),w) for x,pt in zip(xs,points)]
        z=[max(Q(0),e-rad) for e in errors]
        M0=max(z[:L])
        check(raw["theorem"]["L"]==L and Q(raw["theorem"]["B"])==B
              and Q(raw["theorem"]["tracking_radius"])==rad,name+": theorem constants")
        check(Q(raw["theorem"]["initial_positive_excess_envelope"])==M0,name+": initial window")
        rec_ok=True
        for row,t in zip(raw["recurrence_checks"],range(L,n+1)):
            rhs=a*max(errors[t-L:t])+B
            holds=errors[t]<=rhs
            rec_ok=rec_ok and holds
            check(row["t"]==t and Q(row["lhs"])==errors[t] and Q(row["rhs"])==rhs
                  and Q(row["slack"])==rhs-errors[t] and row["holds"]==holds,
                  name+": recurrence arithmetic "+str(t))
        check(len(raw["recurrence_checks"])==n-L+1,name+": recurrence coverage")
        rolling_ok=True
        for row,t in zip(raw["rolling_envelope_checks"],range(L-1,n-L+1)):
            lhs=max(z[t+1:t+L+1])
            rhs=a*max(z[t-L+1:t+1])
            holds=lhs<=rhs
            rolling_ok=rolling_ok and holds
            check(row["t"]==t and row["next_t"]==t+L and Q(row["lhs"])==lhs
                  and Q(row["rhs"])==rhs and Q(row["slack"])==rhs-lhs
                  and row["holds"]==holds,name+": rolling arithmetic "+str(t))
        check(len(raw["rolling_envelope_checks"])==max(0,n-2*L+2),name+": rolling coverage")
        transient_ok=True
        for t,row in enumerate(raw["states"]):
            upper=rad+a**(t//L)*M0
            transient_ok=transient_ok and errors[t]<=upper
            check(row["t"]==t and vector(row["fixed_point"])==points[t]
                  and Q(row["tracking_error"])==errors[t]
                  and Q(row["positive_excess"])==z[t]
                  and Q(row["transient_rhs"])==upper,name+": state metrics "+str(t))
        names=[k for k,v in assumptions.items() if not v]
        check(names==listed["named_failed_assumptions"],name+": named assumption failures")
        check(all(assumptions.values())==raw["checks"]["assumptions_hold_on_recorded_horizon"],
              name+": hypothesis summary")
        check(rec_ok==raw["checks"]["recurrence_all_hold"]
              and rolling_ok==raw["checks"]["rolling_envelope_all_hold"]
              and transient_ok==raw["checks"]["transient_all_hold"],name+": envelope summaries")
        if c["valid"]:
            check(all(assumptions.values()) and rec_ok and rolling_ok and transient_ok,
                  name+": valid construction")
        else:
            check(c["expected_failed_assumption"] in names,name+": invalid construction retained")
        nu=raw["theorem"]["uniform_map_difference_nu"]
        if nu is not None:
            nu=Q(nu)
            for t in range(n):
                am0,b0=operators[t];am1,b1=operators[t+1]
                db=difference(b1,b0)
                da=[[am1[i][j]-am0[i][j] for j in range(d)] for i in range(d)]
                if box is None:
                    check(all(v==0 for row in da for v in row),name+": finite sup on R")
                    actual=magnitude(db,w)
                else:
                    actual=max((abs(db[i])+sum(abs(da[i][j])*box*w[j] for j in range(d)))/w[i]
                               for i in range(d))
                check(actual<=nu,name+": map drift "+str(t))
                check(magnitude(difference(points[t+1],points[t]),w)<=nu/(1-a),
                      name+": fixed-point bound "+str(t))
        if name=="static_delay_pointwise":
            check(errors[6]>a*errors[3] and rolling_ok,name+": nonpointwise counterexample")
        if name=="alternating_fixed_points":
            check(points[0]!=points[1] and xs[0]!=xs[1]
                  and all(xs[t]==xs[t+2] for t in range(n-1)),name+": exact alternating cycle")
        if name=="sharp_linear_drift":
            check(all(e==rad for e in errors),name+": sharp radius")
        if name=="counterexample_unfair":
            check(all(x[1]==1 for x in xs),name+": neglected coordinate")
        if name=="counterexample_unbounded_delay":
            check(all(x[0]==Q(1,2) for x in xs[1:]),name+": persistent stale read")
        if name=="counterexample_unbounded_drift":
            check(all(errors[t]==Q(4,3)*2**t+Q(2,3)/2**t for t in range(n+1)),
                  name+": divergent closed form")
        observations.append(dict(id=name,valid_theorem_case=c["valid"],
            tracked_state_rows=n+1,declared_radius=qstr(rad),failed_assumptions=names,
            recurrence_holds=rec_ok,window_envelope_holds=rolling_ok))
    check(total_rows==summary["total_state_rows"] and total_transitions==summary["total_transitions"],
          "complete global row counts")
    result=dict(schema="hepta.circuit.drifting-map.exact-replay.v1",
        producer_run_id=plan["run_id"],started_utc=started,
        finished_utc=datetime.now(timezone.utc).isoformat(),elapsed_ns=time.perf_counter_ns()-clock,
        process_argv=[sys.executable]+sys.argv,python=sys.version,
        author_independent=False,implementation="Generic stored-matrix and history replay; no generator import.",
        no_resampling=True,new_training=False,checks=count,failures=failures,
        all_checks_passed=not failures,state_rows=total_rows,transitions=total_transitions,
        source_sha256=sha(Path(__file__)),cases=observations)
    with target.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(all_checks_passed=not failures,checks=count,failures=failures,
                         transitions=total_transitions,state_rows=total_rows),sort_keys=True),flush=True)
    return 1 if failures else 0

if __name__=="__main__":
    sys.exit(main())
