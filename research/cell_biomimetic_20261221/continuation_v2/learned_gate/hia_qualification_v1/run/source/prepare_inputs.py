"""Materialize the frozen 1536 original observations; no fit, RNG or native."""
import argparse,json,resource,struct,time,traceback
from pathlib import Path
from common import (Q,LIMIT,TOTAL,FAMILIES,STUDY_FREEZE,EVIDENCE_MANIFEST,VERIFICATION,
    BOUND_HEADS,require,admit_source,heads,original_samples,dump,manifest)

def full_scores(head,features):
    result=[]
    for weight,bias in zip(head["weight_q24"],head["bias_q24"]):
        total=bias*Q
        require(-(1<<63)<total<(1<<63),"initial i64 accumulator")
        for w,x in zip(weight,features):
            product=w*x
            require(-(1<<63)<product<(1<<63),"i64 product")
            total+=product
            require(-(1<<63)<total<(1<<63),"each i64 accumulator prefix")
        value=abs(total)//Q
        if total<0:value=-value
        require(-LIMIT<=value<=LIMIT,"no rescaling: original output outside ABI")
        result.append(value)
    return result+[0,0]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--reviewed-freeze",required=True)
    args=ap.parse_args()
    source=Path(__file__).resolve().parent
    admit_source(source,args.reviewed_freeze)
    head=heads(source)
    require(not args.out.exists(),"create-only materialized input directory")
    args.out.mkdir(parents=True)
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    count=0;files={};ids=set();error=None
    try:
        for sample in original_samples(args.run,source):
            require(sample["id"] not in ids,"unique fixed observation")
            ids.add(sample["id"])
            score=full_scores(head[sample["seed_index"]],sample["features_q24"])
            winner=max(range(3),key=lambda k:score[k])
            ordered=sorted(score[:3]);gap=ordered[-1]-ordered[-2]
            margin=0 if gap<=Q//8 else winner
            require(winner==sample["saved_q24_action"] and
                    margin==sample["saved_margin_action"] and
                    gap==sample["saved_q24_gap"],"original action and gap equality")
            row=dict(sample,expected_scores_q24=score,expected_return=48,
                expected_output_hex=struct.pack("<5qQ",*score,0).hex(),
                stable_action=winner,margin_action=margin)
            key=(sample["seed_index"],sample["family"])
            if key not in files:
                path=args.out/f"cases_s{key[0]}_{key[1]}.jsonl"
                files[key]=[path,path.open("x",encoding="utf-8"),0]
            target=files[key]
            target[1].write(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n")
            target[1].flush()
            target[2]+=1;count+=1
        require(count==TOTAL and len(files)==48 and
                all(row[2]==32 for row in files.values()),"complete fixed selection")
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    finally:
        for path,stream,n in files.values():stream.close()
    report={"status":"PASS_PINNED_INPUTS_AND_REFERENCE_ONLY" if error is None else "FAILED_PREPARATION",
        "qualification_source_freeze_sha256":args.reviewed_freeze,
        "study_source_freeze_sha256":STUDY_FREEZE,"evidence_manifest_sha256":EVIDENCE_MANIFEST,
        "verification_sha256":VERIFICATION,"bound_heads_sha256":BOUND_HEADS,
        "original_run":str(args.run),"rows_written":count,"planned_rows":TOTAL,
        "groups":[{"path":p.name,"rows":n} for p,_,n in files.values()],
        "reference_score_rows_in_completed_materialized_observations":3*count,
        "incomplete_reference_work_not_assumed_zero_on_failure":error is not None,
        "new_fits":0,"rng_draws":0,"native_calls":0,
        "wall_ns":time.perf_counter_ns()-start,"process_cpu_ns":time.process_time_ns()-cpu,
        "process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        "cost_scope":"input admission, original NPZ reads, bigint reference and serialization in this Linux process",
        "error":error}
    dump(args.out/"PREPARATION_RESULT.json",report)
    manifest(args.out)
    print(json.dumps(report,sort_keys=True),flush=True)
    if error is not None:raise SystemExit(1)
if __name__=="__main__":main()
