"""Read-only independent analysis of one complete frozen Direct 18-run artifact."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import random
import statistics
import zipfile
import numpy as np

ARMS=("RLS_A","DIRECT_A","FLOAT_RESOLVE")
WIDTHS=(8,256)
FAST_SHA="aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"
DIRECT_SHA="ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(ok,message):
    if not ok: raise ValueError(message)

def load_arrays(raw):
    with np.load(io.BytesIO(raw),allow_pickle=False) as a:
        return {k:a[k].copy() for k in a.files}

def compare(a,b):
    require(a.shape==b.shape,"array shape differs")
    require(a.dtype==b.dtype,"array dtype differs")
    return int(np.count_nonzero(a!=b))

def analyze(args):
    root=Path(__file__).resolve().parent
    fast=args.fast
    if fast is None:
        fast=next((p for p in (root.parent/"fast",root.parent/"r17_fast") if p.exists()),None)
    require(fast is not None,"fast package missing")
    fb=(fast/"FROZEN_IMPLEMENTATION.json").read_bytes()
    require(sha(fb)==FAST_SHA,"fast manifest changed")
    fm=json.loads(fb)
    db=(root/"FROZEN_DIRECT.json").read_bytes()
    require(sha(db)==DIRECT_SHA,"Direct manifest changed")
    dm=json.loads(db)
    direct_sources={}
    for key,expected in dm["files"].items():
        if key.startswith("direct/"):
            name=key[len("direct/"):]
            require(sha((root/name).read_bytes())==expected,"Direct source changed: "+name)
            direct_sources[name]=expected
    references={}
    for width in WIDTHS:
        name=f"expected/predictions-{width}-q24_exact.npz"
        reference=fast/name
        if not reference.exists():
            reference=(fast.parent.parent/"decentralized-cell-learning-r16-20261213"
                       /"residual"/"results"/Path(name).name)
        raw=reference.read_bytes()
        require(sha(raw)==fm["files"][name],"reference bytes differ")
        references[width]=load_arrays(raw)
    raw=args.artifact.read_bytes()
    require(sha(raw)==args.sha256,"whole result ZIP SHA mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        require(len(names)==len(set(names)),"duplicate ZIP member")
        require(all(Path(n).name==n for n in names),"unexpected nested ZIP member")
        blobs={n:z.read(n) for n in names}
    manifest=json.loads(blobs["collected_manifest.json"])
    listed=manifest["files"]
    require(set(blobs)=={v["path"] for v in listed}|{"collected_manifest.json"},
            "collected file inventory differs")
    for v in listed:
        b=blobs[v["path"]]
        require(len(b)==v["bytes"] and sha(b)==v["sha256"],"collected member mismatch")
    d=json.loads(blobs["results.json"])
    require(d["completed_mode"]=="full" and len(d["runs"])==18,"incomplete 18-run result")
    md=d["metadata"]
    require(md["source_sha256"]==direct_sources,"runtime source identities differ")
    require(md["fast_manifest_sha256"]==FAST_SHA,"runtime fast manifest differs")
    require(md["dataset_sha256"]==fm["files"]["inputs/cases.npz"],"dataset differs")
    require(md["random_order_seed"]==17018 and md["repeats"]==3
            and md["widths"]==list(WIDTHS),"protocol dimensions/order differ")
    expected_order=[]
    rng=random.Random(17018)
    for w in WIDTHS:
        for r in range(3):
            arms=list(ARMS); rng.shuffle(arms)
            expected_order.extend((w,r,a) for a in arms)
    require([(r["width"],r["repeat"],r["arm"]) for r in d["runs"]]==expected_order,
            "randomized run order differs")
    unit=json.loads(blobs["unit_results.json"])
    require(unit["compared"]==2996 and unit["false_certificates"]==0
            and unit["accepted"]==2806 and unit["refused"]==190,
            "independent Fraction result differs")
    run_records=[]; total_arrays=0; total_elements=0; rebuilds=0
    grouped={}
    for r in d["runs"]:
        w,arm,repeat=r["width"],r["arm"],r["repeat"]
        identity=f"w{w}-{arm}-r{repeat}"
        require(r["identity"]==identity,"run identity differs")
        data=blobs[identity+".npz"]
        require(sha(data)==r["archive_sha256"],"run NPZ SHA differs")
        a=load_arrays(data)
        expected_keys={"predictions"} if arm=="FLOAT_RESOLVE" else {"predictions","proposals","statuses"}
        require(set(a)==expected_keys,"unexpected archive arrays")
        require(sum(r["phase_cpu_ns"])==r["cpu_ns"],"phase costs do not sum")
        require(r["cpu_ns"]>0 and r["wall_ns"]>0,"nonpositive clock")
        differences={}
        for key,value in a.items():
            refkey="float_resolve" if arm=="FLOAT_RESOLVE" else key
            differences[key]=compare(value,references[w][refkey])
            total_arrays+=1;total_elements+=value.size
            report_key={"predictions":"prediction_sha256","proposals":"proposal_sha256","statuses":"status_sha256"}[key]
            require(sha(value.tobytes())==r[report_key],"reported array digest differs")
        diagnostic={}
        if arm=="FLOAT_RESOLVE":
            diagnostic["float_historical_disagreements"]=differences["predictions"]
            require(diagnostic==r["diagnostic"],"float diagnostic differs")
        else:
            require(r["rebuild_checks"]==88,"state rebuild count differs")
            rebuilds+=r["rebuild_checks"]
            costs=r["cost_ns"];other=r["measured_other_cpu_ns"]
            require(all(v>=0 for v in costs.values()) and other>=0,"negative cost")
            require(sum(costs.values())+other==r["cpu_ns"],"online cost closure failed")
            p=a["predictions"];accepted=p>=0
            old=references[w]["predictions"];old_accepted=old>=0
            require(np.array_equal(accepted,a["statuses"]!=0),"status/acceptance disagreement")
            require(np.all(p[~accepted]==-1),"unexpected refusal sentinel")
            diagnostic={
                "accepted_rows":int(accepted.sum()),"abstained_rows":int((~accepted).sum()),
                "abstention_ids":[np.flatnonzero(~accepted[phase]).tolist() for phase in (0,1)],
                "jointly_accepted_action_disagreements":int(np.count_nonzero(accepted&old_accepted&(p!=old))),
                "additional_accepted_rows":int(np.count_nonzero(accepted&~old_accepted)),
                "lost_accepted_rows":int(np.count_nonzero(~accepted&old_accepted)),
                "changed_proposals":differences["proposals"],
                "changed_statuses":differences["statuses"],
                "certified_vs_float_diagnostic":int(np.count_nonzero(accepted&(p!=references[w]["float_resolve"])))}
            if arm=="RLS_A":
                diagnostic["control_array_differences"]=differences
                require(not any(differences.values()),"RLS_A changed the frozen outputs")
            require(diagnostic==r["diagnostic"],"guard diagnostic differs")
            require(diagnostic["jointly_accepted_action_disagreements"]==0,"contradictory exact actions")
            for phase,c in enumerate(r["counts"]):
                require(c["decisions"]==p.shape[1],"phase query count differs")
                require(c["unresolved"]==int((~accepted[phase]).sum()),"refusal count differs")
                require(c["zero_rhs"]==int(np.count_nonzero(a["statuses"][phase]==2)),"zero RHS count differs")
            if arm=="DIRECT_A":
                require(r["candidate_solve_calls"]=={8:3943,256:169}[w],"refresh count differs")
                require(r["branch_counts"]["q24_witnesses"]==r["candidate_solve_calls"],"witness count differs")
                require(all(c["fallback_calls"]==0 and c["fallback_rows"]==0 for c in r["counts"]),"Direct fallback changed")
                require(all(costs[k]==0 for k in ("fallback_solve_ns","fallback_witness_ns","fallback_decision_ns")),"Direct fallback cost changed")
            require(r["branch_counts"].get("conditional_blas_products",0)==0,"conditional BLAS entered")
        entry={"identity":identity,"width":w,"arm":arm,"repeat":repeat,
               "cpu_ns":r["cpu_ns"],"wall_ns":r["wall_ns"],
               "array_differences_from_frozen":differences,"diagnostic":diagnostic,
               "cost_ns":r.get("cost_ns"),"measured_other_cpu_ns":r.get("measured_other_cpu_ns"),
               "candidate_solve_calls":r.get("candidate_solve_calls"),
               "archive_sha256":sha(data)}
        run_records.append(entry);grouped[(w,arm,repeat)]=(r,a)
    summaries={}
    for w in WIDTHS:
        by_arm={}
        for arm in ARMS:
            rows=[grouped[(w,arm,k)][0] for k in range(3)]
            cpu=[r["cpu_ns"] for r in rows]; wall=[r["wall_ns"] for r in rows]
            median=statistics.median(cpu)
            representative=next(r for r in rows if r["cpu_ns"]==median)
            by_arm[arm]={"cpu_ns_by_repeat":cpu,"wall_ns_by_repeat":wall,
                         "cpu_median_ns":median,"cpu_min_ns":min(cpu),"cpu_max_ns":max(cpu),
                         "wall_median_ns":statistics.median(wall),
                         "representative_median_run":representative["identity"],
                         "representative_cost_ns":representative.get("cost_ns"),
                         "representative_other_ns":representative.get("measured_other_cpu_ns")}
        med={a:by_arm[a]["cpu_median_ns"] for a in ARMS}
        require(med==d["summary"][str(w)]["cpu_median_ns"],"reported medians differ")
        pairs=[]
        for k in range(3):
            cpu={a:grouped[(w,a,k)][0]["cpu_ns"] for a in ARMS}
            pairs.append({"repeat":k,"rls_over_direct":cpu["RLS_A"]/cpu["DIRECT_A"],
                          "direct_over_float":cpu["DIRECT_A"]/cpu["FLOAT_RESOLVE"]})
            pa=grouped[(w,"RLS_A",k)][1]["predictions"]
            pb=grouped[(w,"DIRECT_A",k)][1]["predictions"]
            require(not np.any((pa>=0)&(pb>=0)&(pa!=pb)),"paired exact methods disagree")
        ratios=[p["rls_over_direct"] for p in pairs]
        summaries[str(w)]={"arms":by_arm,"median_rls_over_direct":med["RLS_A"]/med["DIRECT_A"],
                          "median_direct_over_float":med["DIRECT_A"]/med["FLOAT_RESOLVE"],
                          "median_rls_over_float":med["RLS_A"]/med["FLOAT_RESOLVE"],
                          "paired_repeats":pairs,"paired_rls_over_direct_range":[min(ratios),max(ratios)],
                          "all_paired_runs_direct_faster":min(ratios)>1,
                          "all_paired_runs_direct_slower":max(ratios)<1,
                          "median_direct_speedup":med["RLS_A"]/med["DIRECT_A"],
                          "observed_coverage_matches_frozen":all(
                              not any(x["array_differences_from_frozen"].values())
                              for x in run_records if x["width"]==w and x["arm"]=="DIRECT_A")}
    execution=json.loads(args.execution.read_text()) if args.execution else None
    if execution:
        require(execution["artifact_sha256"]==args.sha256 and execution["complete"]
                and execution["experiment_exit_code"]==0 and execution["timing_runs"]==18,
                "outer execution receipt differs")
    result={"schema":"hepta.r17.direct.independent-analysis.v1",
            "environment_label":args.environment,"artifact_sha256":args.sha256,
            "artifact_bytes":len(raw),"results_sha256":sha(blobs["results.json"]),
            "members_verified":len(listed),"runs_verified":18,
            "arrays_compared":total_arrays,"array_elements_compared":total_elements,
            "state_rebuilds_reported":rebuilds,"metadata":md,"summary":summaries,
            "runs":run_records,"unit":unit,"outer_execution":execution,
            "entrypoint_cpu_ns":d["entrypoint_cpu_ns"],"entrypoint_wall_ns":d["entrypoint_wall_ns"],
            "sum_online_run_cpu_ns":sum(r["cpu_ns"] for r in d["runs"]),
            "entrypoint_cpu_outside_online_run_boundaries_ns":d["entrypoint_cpu_ns"]-sum(r["cpu_ns"] for r in d["runs"]),
            "all_18_runs_retained":True,"cross_host_time_ratios_computed":False,
            "floating_argmax_is_truth":False,
            "scope":"known development panel; one environment per analysis; no new full replay"}
    out=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(out)
    print(json.dumps({"analysis_sha256":sha(out),"arrays":total_arrays,"elements":total_elements,
                      "summaries":{w:{k:v for k,v in s.items() if k!="arms"} for w,s in summaries.items()}},sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--artifact",type=Path,required=True)
    p.add_argument("--sha256",required=True)
    p.add_argument("--environment",required=True)
    p.add_argument("--execution",type=Path)
    p.add_argument("--fast",type=Path)
    p.add_argument("--output",type=Path,required=True)
    analyze(p.parse_args())

