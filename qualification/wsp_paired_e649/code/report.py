"""Report durable attempts and paired question-cluster uncertainty without dropping failures."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import time

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()

def file_sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def key(item_id,replicate,arm):
    return hashlib.sha256(canonical([item_id,replicate,arm])).hexdigest()[:24]

def interval(values,seed):
    import numpy as np
    if not values:return None
    a=np.array(values,dtype=np.float64);mean=float(a.mean())
    if len(a)==1:return {"mean":mean,"ci95":[-1.,1.],"questions":1,"method":"one question: uninformative bounded interval"}
    rng=np.random.default_rng(seed)
    means=np.empty(10000,dtype=np.float64)
    for start in range(0,len(means),250):
        sample=rng.integers(0,len(a),size=(min(250,len(means)-start),len(a)))
        means[start:start+len(sample)]=a[sample].mean(axis=1)
    return {"mean":mean,"ci95":[float(x) for x in np.quantile(means,[.025,.975])],
            "questions":len(a),"bootstrap_draws":10000,"seed":seed,
            "method":"percentile bootstrap over question-level paired means",
            "caution":"Descriptive time-limited prefix interval; not an equivalence test or a guarantee for unobserved tasks. Identical observed differences can give a degenerate empirical interval."}

def summarize(output):
    output=Path(output);manifest=json.loads((output/"manifest.json").read_text())
    identity=manifest["identity"];expected={}
    for job in manifest["jobs"]:
        for item in job["samples"]:
            row=manifest["rows"][item["row"]]
            expected[(row["id"],item["replicate"],job["arm"])]=row
    observations={};attempted=set();attempt_rows=[];integrity_errors=[];parse_errors=[]
    total_token_lower=0;total_generation_wall=0.;total_cpu_lower=0.;peak_mlx=0;peak_rss=0
    for ident,row in expected.items():
        base=output/"samples"/key(*ident)
        for attempt in sorted(base.glob("attempt-*")):
            attempted.add(ident)
            request_path=attempt/"request.json"
            request=json.loads(request_path.read_text()) if request_path.exists() else {}
            if request and request.get("manifest_identity")!=identity:raise ValueError("attempt identity changed")
            journal_tokens=0;journal_wall=0.;journal_cpu=0.;journal_peak=0
            journal=attempt/"tokens.jsonl"
            if journal.exists():
                for lineno,line in enumerate(journal.read_text().splitlines(),1):
                    try:
                        v=json.loads(line);journal_tokens=max(journal_tokens,int(v["start"])+len(v["tokens"]))
                        journal_wall=max(journal_wall,float(v["elapsed_seconds"]))
                        journal_cpu=max(journal_cpu,float(v.get("cpu_seconds",0)))
                        journal_peak=max(journal_peak,int(v.get("peak_mlx_bytes",0)))
                    except Exception as e:parse_errors.append({"path":str(journal),"line":lineno,"error":str(e)})
            terminal_path=attempt/"terminal.json"
            value=json.loads(terminal_path.read_text()) if terminal_path.exists() else None
            if value:
                if value["manifest_identity"]!=identity:raise ValueError("terminal identity changed")
                valid=True
                for name,digest in value.get("raw_files",{}).items():
                    path=attempt/name
                    if not path.exists() or file_sha(path)!=digest:
                        integrity_errors.append(str(path));valid=False
                total_token_lower+=int(value["generation_tokens"])
                total_generation_wall+=float(value["wall_seconds"])
                total_cpu_lower+=float(value.get("cpu_seconds",0))
                peak_mlx=max(peak_mlx,int(value.get("peak_mlx_bytes",0)))
                peak_rss=max(peak_rss,int(value.get("peak_process_rss_bytes",0)))
                if value.get("outcome")=="complete" and valid and ident not in observations:
                    observations[ident]=value
            else:
                total_token_lower+=journal_tokens;total_generation_wall+=journal_wall
                total_cpu_lower+=journal_cpu;peak_mlx=max(peak_mlx,journal_peak)
            attempt_rows.append({"item_id":ident[0],"replicate":ident[1],"arm":ident[2],
                "attempt":attempt.name,"outcome":value.get("outcome") if value else "interrupted_or_running",
                "durable_tokens":value["generation_tokens"] if value else journal_tokens,
                "wall_seconds_lower_bound":value["wall_seconds"] if value else journal_wall})
    panels={}
    paired_rows=[]
    all_pairs=sorted({(i,r) for i,r,a in expected})
    for kind in ("math","ifeval"):
        pair_ids=[p for p in all_pairs if expected[(p[0],p[1],"base")].get("kind","math")==kind]
        by_question=defaultdict(list);grades={"base":[],"candidate":[]};incomplete=[];bad_grade=[];completed=0
        cap=defaultdict(int);arm_completed=defaultdict(int);pair_attempted=0
        for item_id,replicate in pair_ids:
            a=observations.get((item_id,replicate,"base"));b=observations.get((item_id,replicate,"candidate"))
            seen=[arm for arm in ("base","candidate") if (item_id,replicate,arm) in attempted]
            if seen:pair_attempted+=1
            for arm,rec in (("base",a),("candidate",b)):
                if rec:
                    arm_completed[arm]+=1;cap[arm]+=rec.get("finish_reason")=="length"
            if not a or not b:
                if seen:incomplete.append({"item_id":item_id,"replicate":replicate,"attempted_arms":seen,
                                          "completed_arms":[arm for arm,rec in (("base",a),("candidate",b)) if rec]})
                continue
            completed+=1
            pair=[]
            for rec in (a,b):
                grade=rec.get("grade",{})
                pair.append(None if grade.get("pending") or grade.get("grader_error") or not isinstance(grade.get("correct"),bool) else int(grade["correct"]))
            if None in pair:
                bad_grade.append({"item_id":item_id,"replicate":replicate,"grades":[a.get("grade"),b.get("grade")]});continue
            av,bv=pair;diff=bv-av;by_question[item_id].append(diff)
            grades["base"].append(av);grades["candidate"].append(bv)
            paired_rows.append({"kind":kind,"item_id":item_id,"replicate":replicate,"base":av,"candidate":bv,"difference":diff})
        question_means=[sum(v)/len(v) for _,v in sorted(by_question.items())]
        arm_attempted={arm:sum((i,r,arm) in attempted for i,r in pair_ids) for arm in ("base","candidate")}
        panels[kind]={"planned_questions":len({i for i,r in pair_ids}),"planned_pairs":len(pair_ids),
            "attempted_pairs":pair_attempted,"completed_pairs":completed,"graded_pairs":len(grades["base"]),
            "graded_questions":len(by_question),"unattempted_pairs":len(pair_ids)-pair_attempted,
            "attempted_by_arm":arm_attempted,"completed_by_arm":dict(arm_completed),
            "cap_count_completed_by_arm":dict(cap),"incomplete_pairs":incomplete,"grader_unavailable_pairs":bad_grade,
            "paired_correct_count":{arm:sum(v) for arm,v in grades.items()},
            "paired_accuracy":{arm:sum(v)/len(v) if v else None for arm,v in grades.items()},
            "question_cluster_paired_difference":interval(question_means,649 if kind=="math" else 650),
            "full_matrix_completed":completed==len(pair_ids),"claim_status":"partial fixed-profile observation"}
    literal={}
    for item_id,char,threshold in (("ifeval_1122","#",4),("ifeval_1129","!",6)):
        arms={}
        for arm in ("base","candidate"):
            rec=observations.get((item_id,0,arm))
            if rec:
                grade=rec.get("grade",{});response=grade.get("response_after_thinking")
                if response is not None:
                    arms[arm]={"observed":True,"symbol":char,"literal_count":response.count(char),
                               "threshold":threshold,"literal_constraint_met":response.count(char)>=threshold,
                               "official_profile_correct":grade.get("correct")}
                    continue
            arms[arm]={"observed":False,"status":"not observed"}
        literal[item_id]=arms
    loads=[json.loads(p.read_text()) for p in (output/"loads").glob("*.json")]
    sessions=[json.loads(l) for l in (output/"sessions.jsonl").read_text().splitlines() if l.strip()] if (output/"sessions.jsonl").exists() else []
    budget=json.loads((output/"budget.json").read_text()) if (output/"budget.json").exists() else None
    return {"schema":"hepta-wsp-partial-evidence-report-v1","manifest_identity":identity,
        "reported_unix":time.time(),"planned_samples":len(expected),"attempted_samples":len(attempted),
        "complete_samples":len(observations),"attempt_count":len(attempt_rows),
        "durable_generated_token_lower_bound_all_attempts":total_token_lower,
        "generation_wall_seconds_lower_bound_all_attempts":total_generation_wall,
        "generation_cpu_seconds_lower_bound_all_attempts":total_cpu_lower,
        "peak_mlx_bytes_observed":peak_mlx,"peak_process_rss_bytes_observed":peak_rss,
        "load_audit_seconds_all_workers":sum(x.get("load_and_audit_seconds",0) for x in loads),
        "load_audit_cpu_seconds_all_workers":sum(x.get("load_and_audit_cpu_seconds",0) for x in loads),
        "load_worker_count":len(loads),"resource_budget":budget,
        "completed_invocations_wall_seconds":sum(x.get("wall_seconds",0) for x in sessions if x.get("event")=="invocation_end"),
        "completed_invocations_child_cpu_seconds":sum(x.get("child_cpu_seconds",0) for x in sessions if x.get("event")=="invocation_end"),
        "integrity_errors":integrity_errors,"journal_parse_errors":parse_errors,
        "panels":panels,"paired_rows":paired_rows,"attempts":attempt_rows,
        "ifeval_two_row_literal_sensitivity":literal,
        "interpretation":"Both arms must be complete and graded to enter a paired difference. Missing arms and grader errors remain explicit. Completed token-limit generations remain in the accuracy denominator. Failure costs include all attempts. Retention non-significance does not establish no regression."}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);args=p.parse_args()
    print(json.dumps(summarize(args.output),indent=2,ensure_ascii=False))

