#!/usr/bin/env python3
"""Saved rational audit only. Does not import scientific modules or rerun jets."""
import argparse, hashlib, json, os, platform, resource, time, traceback, uuid
from fractions import Fraction as F
from pathlib import Path

RAW_SHA="9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f"
INPUT_SHA="4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"
EXECUTION="726c6f67-5ffc-472a-bd9b-a667a6d8548b"
INPUT_EXECUTION="e1e31f18-0265-4134-aec4-204203ba2d3a"
CHANNELS=("fresh","mixed")
GATE,STEP,RADIUS=F(1,50),F(3,320),F(3,640)

def pair(v):
    a,b=map(F,v)
    if a>b: raise ValueError("Reversed saved interval")
    return a,b

def rational(v):
    return {"numerator":str(v.numerator),"denominator":str(v.denominator)}

def tree_leaves(row):
    nodes,roots=row["nodes"],row["roots"]
    breaks=[F(0),F(1,4),F(1,2)]+[F(2**i) for i in range(13)]
    stack=[(roots[k],None,breaks[k],breaks[k+1]) for k in reversed(range(15))]
    seen,leaves=set(),[]
    while stack:
        i,parent,l,r=stack.pop();n=nodes[i]
        assert i not in seen and n["id"]==i and n["parent"]==parent
        seen.add(i)
        assert n["status"]=="completed" and "pending_children" not in n
        assert F(n["left"])==l and F(n["right"])==r and l<r
        for ch in CHANNELS:
            e=n["evidence"][ch]
            re=max(map(abs,pair(e["Z_ss_on_cell"]["real"])))
            im=max(map(abs,pair(e["Z_ss_on_cell"]["imag"])))
            assert F(e["M2_upper"])>=0 and F(e["M2_upper"])**2>=re*re+im*im
        kids=n["children"];assert len(kids) in (0,2)
        if kids:
            mid=(l+r)/2;stack += [(kids[1],i,mid,r),(kids[0],i,l,mid)]
        else: leaves.append(i)
    assert len(seen)==len(nodes)
    assert F(nodes[leaves[0]]["left"])==0 and F(nodes[leaves[-1]]["right"])==4096
    assert all(F(nodes[a]["right"])==F(nodes[b]["left"]) for a,b in zip(leaves,leaves[1:]))
    return leaves

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--wrapper",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args();start=time.monotonic()
    out={"schema":"hepta.hcsn.r8-saved-rational-review.v1","execution_id":str(uuid.uuid4()),
         "scope":"Original hashes and tree coverage, saved M2/S, rational cell sums and gates, budget/resource receipts; no new transform, trigonometric, ODE or financial evaluation",
         "source_science_execution_id":EXECUTION,"new_transform_jets":0,"new_scientific_model_calls":0,
         "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"checks":{},"channels":[],
         "runtime":{"python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),
                    "as":list(resource.getrlimit(resource.RLIMIT_AS)),"cpu":list(resource.getrlimit(resource.RLIMIT_CPU))},
         "status":"started"}
    def check(k,v):
        out["checks"][k]=bool(v)
        if not v: raise AssertionError(k)
    try:
        raw_path=a.root/"run/science/RESULTS.json";prior_path=a.root/"input/R7R2_RESULTS.json"
        raw,prior=raw_path.read_bytes(),prior_path.read_bytes()
        pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (raw_path,prior_path,a.wrapper,Path(__file__))}
        r,old,w=json.loads(raw),json.loads(prior),json.loads(a.wrapper.read_bytes())
        check("raw_identity",hashlib.sha256(raw).hexdigest()==RAW_SHA and len(raw)==1365978)
        check("full_input_identity",hashlib.sha256(prior).hexdigest()==INPUT_SHA and len(prior)==7788518)
        check("execution_identity",r["execution_id"]==EXECUTION and old["execution_id"]==INPUT_EXECUTION)
        check("complete_384_cells_768_channels",r["completed_time_cells"]==384 and r["completed_channel_centers"]==768)
        check("fixed_parameters",r["frozen_parameters"]=={"q":"1/2","omega":"4096","T":"6/5","time_cells":128,"time_step":"3/320","gate":"1/50","precision":48})
        check("six_primitive_gates",len(r["primitive_checks"])==6 and all(r["primitive_checks"].values()))
        check("all_original_nodes_admitted",r["input"]["source_rows"]==6 and r["input"]["source_nodes"]==1252 and r["input"]["all_source_rows_complete"] is True)
        check("zero_new_core_calls",all(r[k]==0 for k in ("new_transform_jets","new_ode_solves","new_financial_calls","new_gaussian_reference_calls","new_trajectory_simulations","new_ctmc_grid_trajectories","parameter_fields_written")))
        check("all_attempts_complete_within_caps",all(v["started"]==v["completed"] and v["failed"]==0 and v["started"]<=r["budget"]["limits"][k] for k,v in r["budget"]["attempts"].items()) and not r["budget"]["failures"])
        check("science_time_cap",0<=r["science_seconds"]<=180)
        check("worker_reaped",w["owned_worker_reaped"] is True and w["worker_creation_unknown"] is False and w["worker_returncode"]==2)
        check("actual_worker_resources",w["worker_handshake"]["affinity"]==[0] and w["parent_limits"]["affinity"]==[0] and w["worker_handshake"]["as"]==[402653184]*2 and w["worker_handshake"]["pdeathsig"]==9)
        check("source_input_postflight_archive",w["input_and_source_postflight"] is True and w["source_and_manifest_final"] is True and w["archive_complete"] is True and not w["postflight_failures"])
        for f in r["sources"]["files"]:
            p=a.root/"source"/f["path"]
            check("source_"+f["path"],p.stat().st_size==f["bytes"] and hashlib.sha256(p.read_bytes()).hexdigest()==f["sha256"])
        oldrows={x["name"]:x for x in old["rows"]}
        leaves={name:tree_leaves(x) for name,x in oldrows.items()}
        check("1252_nodes_independently_checked",sum(len(x["nodes"]) for x in oldrows.values())==1252 and len(oldrows)==6)
        check("fixed_three_rows",[x["name"] for x in r["rows"]]==["mu0_coarse","mu1_coarse","mu2_coarse"])
        gates=[]
        for row in r["rows"]:
            name=row["name"];source=oldrows[name];ids=leaves[name]
            check(name+"_leaf_selection",row["selected_leaf_ids"]==ids and row["leaf_count"]==len(ids))
            check(name+"_full_time_coverage",len(row["cells"])==128 and all(c["index"]==j and F(c["left"])==j*STEP and F(c["right"])==(j+1)*STEP and F(c["center"])==(j+F(1,2))*STEP for j,c in enumerate(row["cells"])))
            check(name+"_cell_completion",all(c["status"]=="completed" and c["completed_frequency_cells"]==len(ids) for c in row["cells"]))
            for ch in CHANNELS:
                prefix=name+"_"+ch;rec={"configuration":name,"channel":ch,"status":"started"}
                out["channels"].append(rec);pr=row["preparation"][ch]
                s=sum((F(source["nodes"][i]["evidence"][ch]["M2_upper"])*((F(source["nodes"][i]["right"])-F(source["nodes"][i]["left"]))/2)**3/3 for i in ids),F(0))
                rec["frequency_S_exact_fraction"]=rational(s)
                lo,hi=pair(pr["frequency_taylor_S"])
                check(prefix+"_S_exact_sum",lo<=s<=hi)
                kl,kh=pair(pr["low_frequency_time_derivative_K"]);tl,th=pair(pr["time_cover_upper_interval"])
                check(prefix+"_time_cover",tl<=kl*RADIUS and th>=kh*RADIUS and F(pr["time_cover_radius"])==RADIUS)
                check(prefix+"_original_tail_escape",pair(pr["high_frequency_integral"])==pair(source["tail"]["high_frequency_integrals"][ch]) and pair(pr["upper_escape"])==pair(source["tail"]["upper_escape"]))
                check(prefix+"_center_absolute",all(F(c["channels"][ch]["center_absolute_upper"])==max(-pair(c["channels"][ch]["signed_center_interval"])[0],pair(c["channels"][ch]["signed_center_interval"])[1]) for c in row["cells"]))
                check(prefix+"_channel_completion",all(c["channels"][ch]["status"]=="completed" for c in row["cells"]))
                gaps=[]
                for c in row["cells"]:
                    x=c["channels"][ch]
                    total=F(x["center_absolute_upper"])+pair(x["frequency_remainder_interval"])[1]+th+pair(pr["high_tail_and_escape"])[1]
                    gaps.append(F(x["uniform_cell_total_upper"])-total)
                check(prefix+"_outward_sums",min(gaps)>=0 and max(gaps)<F(1,10**43))
                check(prefix+"_cell_gates",all(c["channels"][ch]["cell_gate"]==(F(c["channels"][ch]["uniform_cell_total_upper"])<=GATE) for c in row["cells"]))
                worst=max(row["cells"],key=lambda c:F(c["channels"][ch]["uniform_cell_total_upper"]))
                cm=max(row["cells"],key=lambda c:F(c["channels"][ch]["center_absolute_upper"]))
                total=F(worst["channels"][ch]["uniform_cell_total_upper"])
                check(prefix+"_maximum_gate",F(row["maximum_total_upper"][ch])==total and row["channel_gates"][ch]==(total<=GATE))
                gates.append(row["channel_gates"][ch]);x=worst["channels"][ch]
                no_time=F(x["center_absolute_upper"])+pair(x["frequency_remainder_interval"])[0]+pair(pr["high_tail_and_escape"])[0]
                rec.update(status="completed",worst_cell_index=worst["index"],worst_cell_center=worst["center"],
                           worst_cell_original=x,maximum_center_absolute_upper=cm["channels"][ch]["center_absolute_upper"],
                           S=pr["frequency_taylor_S"],time_cover=pr["time_cover_upper_interval"],
                           tail_integral=pr["high_frequency_integral"],exit=pr["upper_escape"],tail_and_exit=pr["high_tail_and_escape"],
                           floor_of_declared_bound_without_time=rational(no_time),
                           declared_bound_still_rejects_with_time_zero=no_time>GATE,
                           center_plus_time_alone_exceeds_gate=F(x["center_absolute_upper"])+tl>GATE,
                           total_rounding_excess_max=rational(max(gaps)),accepted=row["channel_gates"][ch])
        check("frequency_phase_counts",r["budget"]["attempts"]["frequency_cell"]["completed"]==128*sum(x["leaf_count"] for x in r["rows"])==34048 and r["budget"]["attempts"]["phase"]["completed"]==68096)
        check("rejection_matches_six_gates",all(v is False for v in gates) and r["acceptance"] is False and r["status"]=="signed_bound_rejected" and w["accepted"] is False)
        check("inputs_unchanged",all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==sha for p,sha in pins.items()))
        out.update(status="completed",acceptance=True)
    except Exception as e:
        out.update(status="failed",acceptance=False,error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
    finally:
        out["seconds"]=time.monotonic()-start;out["check_count"]=len(out["checks"]);out["passed_check_count"]=sum(out["checks"].values())
        out["peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({k:out[k] for k in ("execution_id","status","acceptance","check_count","passed_check_count","seconds")}))
    return 0 if out["acceptance"] else 2

if __name__=="__main__": raise SystemExit(main())

