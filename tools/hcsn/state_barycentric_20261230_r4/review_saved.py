"""Recheck only saved barycentric data; no financial, Gaussian or model evaluation."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
import uuid

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np

DEN=1<<48
def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def dy(v):return F.from_float(float(v))
def load(path):return json.loads(Path(path).read_text())
def same(a,b,message):
    if a!=b:raise AssertionError(message)
def bound_display(v):
    return {"exact":str(v),"float_display_only":float(v)}
def main(args):
    started=time.perf_counter()
    result={"schema":"hepta.hcsn.barycentric.saved-data-review.v1",
        "review_execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
        "scope":"Pure saved-array/integer/Fraction reconstruction. No kernel, finance, quadrature, ODE, sampling or optimization.",
        "new_scientific_evaluations":0,"new_gaussian_evaluations":0,
        "source_sha256":sha(__file__),"checks":{},"status":"started",
        "independent_verification_passed":False,"scientific_acceptance":False,
        "cases":{},"model_checks":{}}
    def done(name):result["checks"][name]=True
    try:
        d=Path(args.science_directory)
        x=load(d/"RESULTS.json")
        outer=load(args.outer_receipt)
        receipt=load(d/"EXECUTION_RECEIPT.json")
        result["science_execution_id"]=x["execution_id"]
        result["science_source_commit"]=x["source_commit"]
        result["input_identities"]={str(p):{"bytes":Path(p).stat().st_size,"sha256":sha(p)}
            for p in (d/"RESULTS.json",d/"TABLES_AND_TRAJECTORIES.npz",d/"EXACT_CHAINS.json",
                d/"REQUESTS.jsonl",d/"ARTIFACT_MANIFEST.json",d/"EXECUTION_RECEIPT.json",
                d/"BARYCENTRIC_RESULTS.zip",Path(args.outer_receipt),Path(args.outer_archive))}
        same(sha(d/"BARYCENTRIC_RESULTS.zip"),receipt["archive_sha256"],"Inner archive identity")
        same(sha(args.outer_archive),outer["archive_sha256"],"Outer archive identity")
        same(Path(args.outer_archive).stat().st_size,outer["archive_bytes"],"Outer archive bytes")
        for name,meta in load(d/"ARTIFACT_MANIFEST.json").items():
            p=d/name
            if p.parent!=d:raise AssertionError("Manifest traversal")
            same(p.stat().st_size,meta["bytes"],"Manifest bytes "+name)
            same(sha(p),meta["sha256"],"Manifest SHA "+name)
        done("all_raw_manifest_and_archive_identities")
        same(x["source_sha256"],x["source_sha256_after"],"Source changed during run")
        for name,digest in outer["wrapper"]["source_sha256"].items():
            same(sha(Path(args.source_directory)/name),digest,"Source bytes "+name)
        done("frozen_source_bytes")
        exact=load(d/"EXACT_CHAINS.json")
        with np.load(d/"TABLES_AND_TRAJECTORIES.npz",allow_pickle=False) as npz:
            arrays={k:npz[k] for k in npz.files}
        same(len(x["models"]),6,"Six models")
        same(len(x["cases"]),12,"Twelve cases")
        done("panel_shape")
        model_data={}
        for key,mr in x["models"].items():
            A,L,m,N=mr["A"],mr["L"],mr["dimension"],mr["N"]
            same(m,42 if mr["grid"]=="coarse" else 78,"Fixed dimension")
            counts=[[int(v) for v in row] for row in arrays[key+"__counts"]]
            reward=[int(v) for v in arrays[key+"__reward_counts"]]
            low,high=arrays[key+"__p_low"],arrays[key+"__p_high"]
            same(len(counts),m,"Matrix rows")
            for i,row in enumerate(counts):
                same(sum(row),DEN,"Exact row sum")
                if min(row)<0:raise AssertionError("Negative probability")
                if not(sum(map(dy,low[i]))<=1<=sum(map(dy,high[i]))):
                    raise AssertionError("Interval row mass")
                for j,n in enumerate(row):
                    same(dy(arrays[key+"__matrix"][i,j]),F(n,DEN),"Exact F64 dyadic matrix")
                    if j!=m-1:same(n,int(dy(low[i,j])*DEN),"Downward storage rule")
                same(dy(arrays[key+"__reward"][i]),F(reward[i],DEN),"Exact F64 reward")
                same(reward[i],row[A]+row[A+1] if i<A else 0,"Two hit reward columns")
            nodes=list(map(F,mr["activity_nodes"]))
            ai=nodes.index(F(17,20))
            for j in range(L):
                expected=[0]*m;expected[A+j+1 if j+1<L else ai]=DEN
                same(counts[A+j],expected,"Deterministic age return")
            expected=[0]*m;expected[-1]=DEN
            same(counts[-1],expected,"Absorbing tail")
            ep=max(2*sum((dy(high[i,j])-F(counts[i][j],DEN) for j in range(m-1)),F(0))
                   for i in range(m))
            er=max(sum((dy(high[i,j])-F(counts[i][j],DEN) for j in (A,A+1)),F(0))
                   for i in range(A))
            same(ep,F(mr["epsilon_p_fraction"]),"Full row coefficient bound")
            same(er,F(mr["epsilon_r_fraction"]),"Reward coefficient bound")
            tables={name:[[dy(v) for v in row] for row in arrays[key+"__bounds__"+name+"_upper"]]
                    for name in ("interior","boundary","age","total")}
            for n in range(N):
                for i in range(m):
                    if min(tables[z][n][i] for z in tables)<0:raise AssertionError("Negative defect")
                    if tables["total"][n][i]<sum((tables[z][n][i] for z in ("interior","boundary","age")),F(0)):
                        raise AssertionError("Defect addition rounding")
                    if n==0 or i>=A:
                        same(tables["total"][n][i],F(0),"Zero terminal/age defect")
            model_data[key]=(mr,counts,reward,nodes,ep,er,tables)
            result["model_checks"][key]={"dimension":m,"rows":m,"integer_denominator":DEN,
                "row_sums_exact":True,"two_hit_reward":True,"age_return_exact":True,
                "storage_bounds_exactly_reassembled":True,"terminal_zero_defect":True}
        done("positive_stochastic_matrices_rewards_and_storage_bounds")
        step_count=0
        all_cp=[]
        for case,c in x["cases"].items():
            key,initial=case.rsplit("_",1)
            mr,counts,reward,nodes,ep,er,tables=model_data[key]
            A,L,m,N=mr["A"],mr["L"],mr["dimension"],mr["N"]
            hs=exact[case]
            same(len(hs),N+1,"Exact history length")
            q0=[0]*m
            if initial=="fresh":q0[nodes.index(F(9,20))]=4
            else:
                q0[nodes.index(F(1,4))]=2;q0[nodes.index(F(5,4))]=1
                q0[A+int(F(1,10)/F(mr["dt"]))]=1
            same(list(map(int,hs[0]["numerators"])),q0,"Anchored initial atoms")
            same(int(hs[0]["denominator"]),4,"Initial denominator")
            history=[(list(map(int,h["numerators"])),int(h["denominator"]),F(h["count"])) for h in hs]
            for n in range(1,N+1):
                q,den,ct=history[n-1];qn,dn,cn=history[n]
                same(dn,den*DEN,"History denominator")
                expected=[sum(q[i]*counts[i][j] for i in range(m)) for j in range(m)]
                same(qn,expected,"Saved integer transition")
                same(sum(qn),dn,"Saved exact mass")
                same(cn,ct+F(sum(q[i]*reward[i] for i in range(m)),den*DEN),"Saved exact event count")
                tr=c["trace"][n-1]
                actualq=sum((abs(dy(v)-F(z,dn)) for v,z in zip(arrays[case+"__states"][n],qn)),F(0))
                actualc=abs(dy(arrays[case+"__counts"][n])-cn)
                same(actualq,F(tr["actual_state_l1_error"]["exact"]),"F64 state residual")
                same(actualc,F(tr["actual_count_error"]["exact"]),"F64 count residual")
                if actualq>F(tr["analytic_state_error_bound"]["exact"]) or actualc>F(tr["analytic_count_error_bound"]["exact"]):
                    raise AssertionError("Arithmetic residual exceeded saved analytic bound")
                same(F(tr["exact_count"]),cn,"Trace exact count")
                step_count+=1
            rc={"status":"completed","checkpoints":[]}
            result["cases"][case]=rc
            for cp in c["checkpoints"]:
                n=cp["n"]
                components={z:F(0) for z in ("interior","boundary","age")}
                weight=F(0)
                for j in range(n):
                    k=n-1-j
                    q,den,_=history[j]
                    for z in components:
                        components[z]+=sum((a*v for a,v in zip(q,tables[z][k])),F(0))/den
                    weight+=j*ep*max(tables["total"][k])
                for z,v in components.items():same(v,F(cp[z+"_bound"]["exact"]),"Accumulated "+z)
                same(weight,F(cp["visitation_weight_bound"]["exact"]),"Visitation perturbation")
                coefficient=n*er+F(n*(n-1),2)*ep
                same(coefficient,F(cp["matrix_reward_bound"]["exact"]),"Storage perturbation")
                point=dy(cp["floating_count"])
                arithmetic=abs(point-history[n][2])
                same(arithmetic,F(cp["actual_arithmetic_error"]["exact"]),"Checkpoint arithmetic")
                total=sum(components.values(),F(0))+weight+F(cp["tail_bound"]["exact"])+coefficient+arithmetic
                same(total,F(cp["split_bound"]["exact"]),"Exact split sum")
                same(total,F(cp["selected_bound"]["exact"]),"Selected split sum")
                lo,hi=map(F,cp["reference_interval"])
                if lo>hi:raise AssertionError("Reference order")
                upper=max(abs(point-lo),abs(point-hi))
                lower=max(F(0),lo-point,point-hi)
                same(upper,F(cp["reference_error_upper"]["exact"]),"Reference upper error")
                tol=F(cp["tolerance"])
                same(cp["reference_enclosed"],upper<=total,"Reference containment decision")
                same(cp["strict_bound_pass"],total<=tol,"Original tolerance decision")
                same(cp["accepted"],upper<=total and total<=tol,"Original acceptance decision")
                same(cp["total_nodal_defect_used"],False,"No total-defect fallback")
                item={"n":n,"time":cp["time"],"reference_error_lower":bound_display(lower),
                    "reference_error_upper":bound_display(upper),"split_bound":bound_display(total),
                    "tolerance":str(tol),"passed":cp["accepted"],"provably_error_exceeds_tolerance":lower>tol,
                    "signed_estimate_minus_reference_interval":[str(point-hi),str(point-lo)],
                    "component_floats":{z:float(v) for z,v in components.items()},
                    "tail_float":float(F(cp["tail_bound"]["exact"])),
                    "weight_float":float(weight),"storage_float":float(coefficient),"arithmetic_float":float(arithmetic)}
                rc["checkpoints"].append(item);all_cp.append((case,item))
            same(c["accepted"],all(p["passed"] for p in rc["checkpoints"]),"Case decision")
        result["exact_saved_steps_reconstructed"]=step_count
        same(step_count,432,"All saved steps")
        same(len(all_cp),36,"All checkpoints")
        done("all_saved_integer_chains_and_f64_residuals")
        done("all_checkpoint_split_components_reassembled")
        done("all_original_gate_decisions_reproduced")
        kinds,states=Counter(),Counter()
        seconds=defaultdict(float)
        event_count=0
        with (d/"REQUESTS.jsonl").open() as f:
            for line in f:
                e=json.loads(line)
                same(e["id"],event_count,"Contiguous request ledger")
                event_count+=1;kinds[e["kind"]]+=1;states[e["status"]]+=1
                seconds[e["kind"]]+=e.get("seconds",0.)
        same(dict(kinds),x["budget"]["counts"],"All request kind counts")
        for k,v in x["request_status_counts"].items():same(states[k],v,"Status count "+k)
        same(event_count,sum(x["budget"]["counts"].values()),"Request total")
        same(kinds["count_value"],39,"Reference count cap")
        same(kinds["gaussian"],37692,"Saved Gaussian count")
        result["request_ledger"]={"total":event_count,"kinds":dict(kinds),"states":dict(states),
            "seconds_by_kind":dict(seconds),"timing_note":"Nested kinds overlap; do not sum all timings."}
        done("complete_request_ledger")
        result["checkpoint_summary"]={"count":36,"passed":sum(p["passed"] for _,p in all_cp),
            "failed":sum(not p["passed"] for _,p in all_cp),
            "reference_contained":sum(F(p["reference_error_upper"]["exact"])<=F(p["split_bound"]["exact"]) for _,p in all_cp),
            "provable_actual_error_failures":[{"case":k,"time":p["time"],"lower":p["reference_error_lower"],
                                               "tolerance":p["tolerance"]} for k,p in all_cp if p["provably_error_exceeds_tolerance"]]}
        pairs=[]
        for key in ("mu0","mu1","mu2"):
            for initial in ("fresh","mixed"):
                for coarse,fine in zip(result["cases"][key+"_coarse_"+initial]["checkpoints"],
                                       result["cases"][key+"_fine_"+initial]["checkpoints"]):
                    pairs.append({"mu_index":key,"initial":initial,"time":coarse["time"],
                        "fine_error_strictly_smaller":F(fine["reference_error_upper"]["exact"])<F(coarse["reference_error_lower"]["exact"])})
        result["paired_grid_errors"]=pairs
        same(x["acceptance"],all(x["checks"].values()),"Scientific aggregate")
        same(receipt["science_acceptance"],x["acceptance"],"Receipt scientific identity")
        same(outer["wrapper"]["science_execution_id"],x["execution_id"],"Execution identity")
        same(outer["acceptance"],False,"Original failed outcome must remain")
        result["scientific_acceptance"]=x["acceptance"]
        done("original_failure_preserved")
        result.update(status="completed",independent_verification_passed=all(result["checks"].values()))
    except BaseException as error:
        result.update(status="failed",error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    result["review_seconds"]=time.perf_counter()-started
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("cases","input_identities","model_checks","request_ledger","paired_grid_errors")},
                     separators=(",",":"),allow_nan=False),flush=True)
    return 0 if result["independent_verification_passed"] else 2
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--science-directory",required=True)
    p.add_argument("--source-directory",required=True)
    p.add_argument("--outer-receipt",required=True)
    p.add_argument("--outer-archive",required=True)
    p.add_argument("--output",required=True)
    raise SystemExit(main(p.parse_args()))
