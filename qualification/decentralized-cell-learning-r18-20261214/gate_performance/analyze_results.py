"""Independent complete-byte and paired-statistic verification of R18 cloud performance."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import statistics
import zipfile
import numpy as np

HERE=Path(__file__).resolve().parent
PERFORMANCE_SHA="6191bf3a27568a94ec7da9b2b26ad4b777b830fd1bec97acfa4ebd73a5ff5b63"
GATE_SHA="8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3"
PACK_SHA="cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4"
ENTRY_SHA="bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de"
EXPECTED={8:"856a9e5c6f91a1ec0c89952e2c625797d7ee9e07100339953adfb2c294ea665b",
          256:"abac97444a1205ddb60cf832e3af9fa720c06c1ad323e5eb4b5f30f200d99958"}
METRICS=("boundary_cpu_ns","boundary_wall_ns","cpu_ns","wall_ns")

def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--execution",type=Path,required=True)
    parser.add_argument("--transport",type=Path,required=True)
    parser.add_argument("--expected",type=Path,default=HERE.parent/"r17_fast/expected")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    execution=json.loads(args.execution.read_bytes());transport=json.loads(args.transport.read_bytes())
    raw=args.archive.read_bytes()
    require(execution["complete"] is True and execution["experiment_exit_code"]==0
            and execution["timing_runs"]==12,"incomplete actual experiment")
    require(execution["artifact_sha256"]==sha(raw) and execution["artifact_bytes"]==len(raw),"whole archive identity")
    require(execution["pack_sha256"]==PACK_SHA and execution["performance_manifest_sha256"]==PERFORMANCE_SHA
            and execution["qualified_gate_manifest_sha256"]==GATE_SHA,"execution source binding")
    require(transport["pack_sha256"]==PACK_SHA and transport["verified_before_execution"] is True,
            "original input reconstruction")
    require(sha((HERE/"FROZEN_PERFORMANCE.json").read_bytes())==PERFORMANCE_SHA,"local performance manifest")
    frozen=json.loads((HERE/"FROZEN_PERFORMANCE.json").read_bytes())["files"]
    for name,expected in frozen.items():require(sha((HERE/name).read_bytes())==expected,"frozen performance source")
    order=json.loads((HERE/"ORDER.json").read_bytes())["runs"]
    old={}
    for width,digest in EXPECTED.items():
        b=(args.expected/("predictions-"+str(width)+"-q24_exact.npz")).read_bytes()
        require(sha(b)==digest,"historical archive identity")
        with np.load(io.BytesIO(b),allow_pickle=False) as z:
            old[width]={name:z[name].copy() for name in ("predictions","proposals","statuses")}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names=archive.namelist()
        require(len(names)==len(set(names)),"duplicate output members")
        require(sum(x.file_size for x in archive.infolist())<=8000000,"output size limit")
        for name in names:
            p=Path(name);require(not p.is_absolute() and ".." not in p.parts,"output path")
        collected=json.loads(archive.read("collected_manifest.json"))["files"]
        declared={x["path"]:x for x in collected}
        require(len(declared)==len(collected),"duplicate manifest rows")
        require(set(names)==set(declared)|{"collected_manifest.json"},"undeclared/missing output")
        for name,record in declared.items():
            b=archive.read(name);require(len(b)==record["bytes"] and sha(b)==record["sha256"],"member identity")
        result=json.loads(archive.read("results.json"))
        require(result["complete"] is True and len(result["runs"])==12,"incomplete report")
        meta=result["metadata"]
        require(meta["performance_manifest_sha256"]==PERFORMANCE_SHA and meta["gate_source_manifest_sha256"]==GATE_SHA,
                "reported source binding")
        require(meta["source_sha256"]==frozen and meta["order"]==order,"reported order/source set")
        require(meta["shadow_enabled"] is False and meta["sparse_enabled"] is False and meta["one_process"] is True,
                "undeclared algorithm/host")
        require(all(pool.get("num_threads")==1 for pool in (meta["threadpools"] or [])),"thread policy")
        require([r["identity"] for r in result["runs"]]==[r["identity"] for r in order],"run order changed")
        arrays_checked=elements=0;summaries=[]
        for wanted,row in zip(order,result["runs"]):
            for key in ("identity","width","repeat","arm"):require(row[key]==wanted[key],"run identity")
            width,identity=row["width"],row["identity"]
            b=archive.read(identity+".npz");require(sha(b)==row["archive_sha256"],"run archive binding")
            with np.load(io.BytesIO(b),allow_pickle=False) as z:
                require(set(z.files)=={"predictions","proposals","statuses"},"run array set")
                for name in z.files:
                    a=z[name];e=old[width][name];record=row["arrays"][name]
                    require(a.dtype==e.dtype and a.shape==e.shape and np.array_equal(a,e),"actual array change")
                    require(record=={"shape":list(a.shape),"dtype":str(a.dtype),"elements":a.size,"sha256":sha(a.tobytes())},
                            "array metadata")
                    require(row["differences"][name]==0,"reported disagreement")
                    arrays_checked+=1;elements+=a.size
                p=z["predictions"];accepted=p>=0
                require(int(accepted.sum())==row["accepted_rows"] and int((~accepted).sum())==row["refused_rows"],
                        "decision counts")
                require(row["refusal_ids"]==[np.flatnonzero(~accepted[k]).tolist() for k in (0,1)],"refusal IDs")
                require(row["status_counts"]=={str(int(k)):int(v) for k,v in zip(*np.unique(z["statuses"],return_counts=True))},
                        "status counts")
            require(sum(row["cost_ns"].values())+row["measured_other_cpu_ns"]==row["cpu_ns"],"online cost sum")
            require(sum(row["phase_cpu_ns"])==row["cpu_ns"],"online phases")
            for suffix in ("cpu","wall"):
                phases=row["boundary_"+suffix+"_phases"]
                require(sum(phases.values())==row["boundary_"+suffix+"_ns"],"boundary phase sum")
                require(phases["driver_total_ns"]-row["cpu_ns" if suffix=="cpu" else "wall_ns"]
                        ==row["driver_outside_online_"+suffix+"_ns"]>=0,"nested driver boundary")
            counts=row["gate_counts"]
            require(counts.get("shadow_calls",0)==counts.get("shadow_decisions",0)==0
                    and row["shadow_enabled"] is False and row["sparse_enabled"] is False,"shadow/sparse contamination")
            if row["arm"]=="DIRECT_A":
                require(not counts and not row["gate_detail_cpu_ns"],"new gate reached original arm")
            else:
                require(counts["coarse_accepted_rows"]+counts["frozen_fallback_rows"]==counts["coarse_examined_rows"],
                        "gate partition")
                require(counts["norm_cache_builds"]+counts["zero_rhs_witnesses"]==counts["wrapped_witnesses"],
                        "cache partition")
            summaries.append({"identity":identity,"width":width,"repeat":row["repeat"],"arm":row["arm"],
                              "refused_rows":row["refused_rows"],"metrics":{m:row[m] for m in METRICS},
                              "boundary_cpu_phases":row["boundary_cpu_phases"],"online_cost_ns":row["cost_ns"],
                              "online_other_ns":row["measured_other_cpu_ns"],"gate_counts":counts,
                              "gate_detail_cpu_ns":row["gate_detail_cpu_ns"]})
    recomputed={}
    for width in (8,256):
        paired=[]
        for repeat in range(3):
            pair={r["arm"]:r for r in result["runs"] if r["width"]==width and r["repeat"]==repeat}
            a,b=pair["DIRECT_A"],pair["TIERED_GATE"]
            paired.append({"repeat":repeat,"identities":[a["identity"],b["identity"]],
                           "direct_over_gate":{m:a[m]/b[m] for m in METRICS}})
        metrics={}
        for metric in METRICS:
            samples={arm:[r[metric] for r in result["runs"] if r["width"]==width and r["arm"]==arm]
                     for arm in ("DIRECT_A","TIERED_GATE")}
            arms={a:{"samples_ns":v,"median_ns":statistics.median(v),"min_ns":min(v),"max_ns":max(v)} for a,v in samples.items()}
            ratios=[r["direct_over_gate"][metric] for r in paired]
            metrics[metric]={"arms":arms,"ratio_of_arm_medians":arms["DIRECT_A"]["median_ns"]/arms["TIERED_GATE"]["median_ns"],
                "median_paired_ratio":statistics.median(ratios),"paired_ratio_min":min(ratios),
                "paired_ratio_max":max(ratios),"all_three_pairs_improve":all(x>1 for x in ratios)}
        recomputed[str(width)]={"paired_runs":paired,"metrics":metrics}
    require(recomputed==result["summary"],"paired statistics do not reproduce exactly")
    for suffix in ("cpu","wall"):
        total=sum(r["boundary_"+suffix+"_ns"] for r in result["runs"])
        require(result["boundary_"+suffix+"_ns_sum"]==total,"run boundary total")
        require(result["entry_outside_run_boundaries_"+suffix+"_ns"]+total
                ==result["entry_"+suffix+"_ns_before_final_write"],"entry remainder")
    output={"schema":"r18-gate-independent-performance-analysis-v1","source_manifest_sha256":PERFORMANCE_SHA,
            "pack_sha256":PACK_SHA,"preserved_original_entry_sha256":ENTRY_SHA,
            "input_archive_sha256":sha(raw),"collected_members_checked":len(declared),
            "arrays_checked":arrays_checked,"array_elements_checked":elements,"array_differences":0,
            "same_recorded_runtime":meta,"runs":summaries,"summary":recomputed,
            "complete_child_cpu_seconds":execution["child_cpu_seconds"],"complete_child_wall_ns":execution["child_wall_ns"],
            "outer_observed_cpu_ns":execution["outer_observed_cpu_ns"],"outer_wall_ns":execution["outer_wall_ns"],
            "entry_outside_run_boundaries_cpu_ns":result["entry_outside_run_boundaries_cpu_ns"],
            "source_setup_finalization_note":"Outer transport and full child costs are separate from pair metrics. Router/provisioning costs are not inferred as zero.",
            "scope":"All12 same-host paired runs retained. No shadow, no sparse state, no new float-relative/generalization/model-quality claim."}
    args.output.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"arrays":arrays_checked,"elements":elements,"differences":0,
                      "paired_cpu":{w:recomputed[w]["metrics"]["cpu_ns"]["median_paired_ratio"] for w in recomputed},
                      "paired_boundary_cpu":{w:recomputed[w]["metrics"]["boundary_cpu_ns"]["median_paired_ratio"] for w in recomputed}},sort_keys=True))

if __name__=="__main__":main()
