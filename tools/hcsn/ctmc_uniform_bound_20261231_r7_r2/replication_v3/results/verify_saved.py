"""Read-only exact-rational audit of the preserved independent v3 result.
No scientific source is imported. No transform/Gaussian/ODE evaluation occurs.
"""
import os, resource, time
START = time.monotonic()
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
import argparse, hashlib, json, platform, traceback
from fractions import Fraction as F
from pathlib import Path

EXPECTED_RAW = "4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"
EXPECTED_UUID = "e1e31f18-0265-4134-aec4-204203ba2d3a"
SOURCE_PINS = {
    "arithmetic.py": "a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149",
    "model.py": "43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5",
    "qualify.py": "bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8",
}
CHANNELS = ("fresh", "mixed")
def require(v, text):
    if not v:
        raise AssertionError(text)
def pair(v):
    require(isinstance(v,list) and len(v)==2, "pair shape")
    a,b=map(F,v);require(a<=b,"pair order");return a,b
def rectangle_norm_bounds(v):
    r=pair(v["real"]);i=pair(v["imag"])
    lo=lambda x:F(0) if x[0]<=0<=x[1] else min(abs(t) for t in x)
    hi=lambda x:max(abs(t) for t in x)
    return lo(r)**2+lo(i)**2,hi(r)**2+hi(i)**2

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--raw",required=True);ap.add_argument("--output",required=True)
    args=ap.parse_args()
    report={"schema":"hepta.hcsn.ctmc-v3-saved-rational-review.v1",
            "status":"started","accepted":False,"new_scientific_calls":0,
            "new_transform_jets":0,"new_gaussian_calls":0,"new_ode_calls":0,
            "scope":"Saved exact decimal/fraction arithmetic and complete-tree audit; analytic kernels are not re-evaluated.",
            "checks":{},"rows":[],"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "runtime":{"python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),
                       "as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU))}}
    def check(k, condition):
        report["checks"][k]=bool(condition);require(condition,k)
    try:
        raw=Path(args.raw).read_bytes()
        check("raw_bytes_and_sha256",len(raw)==7788518 and hashlib.sha256(raw).hexdigest()==EXPECTED_RAW)
        obj=json.loads(raw);check("distinct_execution_identity",obj["execution_id"]==EXPECTED_UUID)
        check("actual_terminal_rejection_preserved",obj["acceptance"] is False and obj["status"]=="bound_method_rejected")
        frozen=obj["frozen_parameters"]
        check("frozen_physics_and_transform",all(frozen[k]==v for k,v in
              {"D":"8/25","reset":"17/20","refractory":"1/5","upper":"4","Tmax":"6/5",
               "q":"1/2","omega":"4096","upper_escape_q":"8"}.items()))
        check("no_new_reference_or_trajectory_calls",all(obj[k]==0 for k in
              ("new_gaussian_reference_calls","new_financial_calls","new_trajectory_simulations","new_ctmc_grid_trajectories")))
        filepins=obj["sources"]["files"]
        if isinstance(filepins,list):
            got={Path(x["path"]).name:x["sha256"] for x in filepins}
        else:
            got={Path(k).name:(v["sha256"] if isinstance(v,dict) else v) for k,v in filepins.items()}
        check("frozen_scientific_source_pins",all(got.get(k)==v for k,v in SOURCE_PINS.items()))
        check("primitive_gates_and_budget_elapsed",all(obj["primitive_checks"].values()) and 0<=obj["science_seconds"]<=180 and not obj["budget"]["failures"])
        attempts=obj["budget"]["attempts"]
        check("all_attempts_complete_within_caps",all(v["started"]==v["completed"] and v["failed"]==0 and v["started"]<=obj["budget"]["limits"][k] for k,v in attempts.items()))
        require(len(obj["rows"])==6,"six configurations")
        total_nodes=total_internal=total_leaves=qualified=obstructed=0
        breaks=list(map(F,frozen["base_breakpoints"]))
        for index,row in enumerate(obj["rows"]):
            rr={"name":row["name"],"status":"started","checks":{}}
            report["rows"].append(rr)
            def rc(k,condition):
                rr["checks"][k]=bool(condition);require(condition,row["name"]+": "+k)
            mu=("-1/5","0","1/5")[index//2];grid=("coarse","fine")[index%2]
            rc("fixed_row_identity",row["name"]==f"mu{index//2}_{grid}" and row["mu"]==mu and row["grid"]==grid and row["delta"]==("1/8" if grid=="coarse" else "1/16") and row["gate"]==("1/50" if grid=="coarse" else "1/100"))
            nodes=row["nodes"];roots=row["roots"];N=len(nodes)
            rc("all_nodes_completed_and_indexed",all(n["id"]==j and n["status"]=="completed" and "pending_children" not in n for j,n in enumerate(nodes)))
            rc("original_root_partition",roots==list(range(15)) and all(nodes[k]["parent"] is None and F(nodes[k]["left"])==breaks[k] and F(nodes[k]["right"])==breaks[k+1] for k in roots))
            seen=set();leaves=[];internal=0
            stack=list(reversed(roots))
            while stack:
                k=stack.pop();require(k not in seen,"duplicate or cyclic node");seen.add(k)
                nd=nodes[k];l,r=F(nd["left"]),F(nd["right"]);require(l<r,"positive frequency cell")
                children=nd["children"]
                if children:
                    require(len(children)==2,"binary split");a,b=(nodes[c] for c in children)
                    require(all(c>k for c in children),"forward node ownership")
                    require(a["parent"]==k and b["parent"]==k,"parent relation")
                    require(F(a["left"])==l and F(a["right"])==(l+r)/2 and F(b["left"])==(l+r)/2 and F(b["right"])==r,"exact dyadic split")
                    internal+=1;stack.extend(reversed(children))
                else:leaves.append((l,r))
                h=(r-l)/2
                for ch in CHANNELS:
                    ev=nd["evidence"][ch];n0=pair(ev["abs_Z0"]);n1=pair(ev["abs_Z1"]);m2=F(ev["M2_upper"])
                    require(n0[0]>=0 and n1[0]>=0 and m2>=0,"nonnegative norms")
                    for rec,norm in (("Z_at_center",n0),("Z_s_at_center",n1)):
                        nlo,nhi=rectangle_norm_bounds(ev[rec])
                        require(norm[0]**2<=nlo and norm[1]**2>=nhi,"rectangle norm enclosure")
                    require(m2**2>=rectangle_norm_bounds(ev["Z_ss_on_cell"])[1],"whole-cell M2")
                    lo,hi=pair(nd["local"][ch]);require(lo>=0,"nonnegative integral lower")
                    low=max(F(0),2*h*n0[0]-h*h*n1[1]-m2*h**3/3)
                    term=m2*h**3/3
                    require(lo<=low and hi>=term and ((hi-term)/(2*h))**2>=n0[1]**2+h*h*n1[1]**2/3,"Taylor absolute-integral enclosure")
                    ag=pair(nd["aggregate_integral"][ch])
                    if not children:
                        require(ag==pair(nd["local"][ch]),"leaf aggregate identity")
                    else:
                        aa=pair(a["aggregate_integral"][ch]);bb=pair(b["aggregate_integral"][ch])
                        lower=max(lo,aa[0]+bb[0]);upper=min(hi,aa[1]+bb[1])
                        require(lower<=upper and ag[0]<=lower and ag[1]>=upper,"aggregate contains exact intersection")
                        require(ag[0]>=lo and ag[1]<=hi,"aggregate within local bound")
            rc("tree_coverage_and_parentage",len(seen)==N)
            leaves.sort()
            rc("leaves_cover_entire_closed_frequency_window",leaves[0][0]==0 and leaves[-1][1]==4096 and all(a[1]==b[0] for a,b in zip(leaves,leaves[1:])))
            rc("all_saved_norm_taylor_and_aggregate_enclosures",True)
            latest=row["latest"];rc("final_iteration_identity",latest==row["iterations"][-1])
            factor=pair(row["inverse_factor"]);require(factor[0]>0,"inverse factor")
            gate=F(row["gate"]);out={}
            for ch in CHANNELS:
                lo,hi=pair(latest["integrals"][ch])
                sums=[sum((pair(nodes[k]["aggregate_integral"][ch])[j] for k in roots),F(0)) for j in (0,1)]
                require(lo<=sums[0] and hi>=sums[1],"root summation outer")
                high=pair(row["tail"]["high_frequency_integrals"][ch]);esc=pair(row["tail"]["upper_escape"])
                bd=latest["bounds"][ch];up=F(bd["space_error_upper"]);low=F(bd["absolute_transform_majorant_lower"])
                require(high[0]>=0 and esc[0]>=0,"nonnegative tail")
                require(up>=factor[1]*(hi+high[1])+esc[1],"complete upper bound arithmetic")
                require(low<=factor[0]*lo,"majorant lower arithmetic")
                require(F(bd["high_frequency_upper"])>=factor[1]*high[1] and F(bd["upper_escape_upper"])==esc[1],"tail decomposition")
                if grid=="fine":
                    require(up<=gate and latest["states"][ch]=="qualified","fine original gate");qualified+=1
                else:
                    require(low>gate and latest["states"][ch]=="fixed_majorant_obstruction","coarse majorant obstruction");obstructed+=1
                out[ch]={"space_error_upper":bd["space_error_upper"],"majorant_lower":bd["absolute_transform_majorant_lower"],"gate":str(gate),"state":latest["states"][ch]}
            rc("root_sum_tail_and_original_channel_gates",True)
            rc("row_terminal_consistent",row["acceptance"] is (grid=="fine") and row["status"]==("completed" if grid=="fine" else "bound_method_rejected"))
            rr.update(status="completed",nodes=N,internal_nodes=internal,leaves=len(leaves),channels=out)
            total_nodes+=N;total_internal+=internal;total_leaves+=len(leaves)
        check("panel_jet_split_accounting",total_nodes==1252==attempts["panel"]["completed"] and total_internal==581==attempts["split"]["completed"] and attempts["jet"]["completed"]==2*total_nodes and total_nodes==90+2*total_internal and total_leaves==90+total_internal)
        check("six_fine_and_six_coarse_method_outcomes",qualified==6 and obstructed==6)
        report["totals"]={"nodes":total_nodes,"splits":total_internal,"leaves":total_leaves,"fine_qualified":qualified,"coarse_majorant_obstruction":obstructed}
        report["status"]="completed";report["accepted"]=True
    except BaseException as exc:
        report["status"]="review_failed";report["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        report["elapsed_seconds"]=time.monotonic()-START;report["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        Path(args.output).write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report))
    return 0 if report["accepted"] else 2
if __name__=="__main__":
    raise SystemExit(main())

