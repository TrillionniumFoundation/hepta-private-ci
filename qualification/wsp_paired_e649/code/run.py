"""Durable sample-boundary paired generation on the fixed unquantized checkpoints."""
import argparse
import fcntl
import gc
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
INSTRUCTION=r"Please reason step by step, and put your final answer within \boxed{}."

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()

def atomic(p,x):
    tmp=p.with_suffix(p.suffix+".tmp")
    with tmp.open("w") as f:
        json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
    tmp.replace(p)

def append(p,x):
    with p.open("a") as f:
        f.write(json.dumps(x,ensure_ascii=False,allow_nan=False)+"\n");f.flush();os.fsync(f.fileno())

def model_auxiliary_identity():
    files={}
    for arm in ("base","candidate"):
        directory=ROOT/"models"/arm
        for path in sorted(directory.rglob("*")):
            relative=path.relative_to(directory)
            if ".cache" in relative.parts:continue
            if path.is_symlink():raise ValueError("Model assets must be regular files: "+str(path))
            if path.is_file() and path.suffix!=".safetensors":
                files[str(path.relative_to(ROOT))]=sha(path)
    return files

def source_identity():
    files=[ROOT/"PROTOCOL.md",ROOT/"evidence/runtime_identity.json",*sorted((ROOT/"code").glob("*.py"))]
    for name in ("grader_identity.json","ifeval_admission.json","ifeval_constructor_profile.json",
                 "adapter_checks.json","ifeval_source_manifest.json","upstream_manifest.json",
                 "math500_manifest.json","base_download_manifest.json"):
        p=ROOT/"evidence"/name
        if p.exists():files.append(p)
    files.extend(sorted((ROOT/"upstream").rglob("*.py")))
    result={str(p.relative_to(ROOT)):sha(p) for p in files}
    result.update(model_auxiliary_identity())
    return result


def plan(args):
    if args.kind=="formal" and args.max_tokens!=32768:
        raise ValueError("Formal protocol forbids shortened generation")
    rows=[json.loads(l) for l in args.data.read_text().splitlines() if l.strip()]
    if len({x["id"] for x in rows})!=len(rows):raise ValueError("duplicate item")
    rebuild=json.loads((ROOT/"evidence/rebuild_manifest.json").read_text())
    check_path=ROOT/"evidence/adapter_checks.json"
    if not check_path.exists() and args.kind!="formal":check_path=ROOT/"evidence/numeric_admission.json"
    checks=json.loads(check_path.read_text())
    if args.kind=="formal" and not checks.get("grade_admitted"):raise ValueError("Official grader admission missing")
    for path,digest in checks["source_sha256"].items():
        if sha(ROOT/"code"/path)!=digest:raise ValueError("adapter check source changed")
    if args.kind=="formal":
        if args.block_size!=1:raise ValueError("Formal campaign requires adjacent complete question pairs")
        if args.max_hours!=24 or args.pair_guard_seconds!=2400 or args.replicates!=4:
            raise ValueError("Formal profile requires exactly 24 hours, 2400-second guard and four math replicates")
        if sha(ROOT/"data/math500.jsonl")!="62cbdb17299e5c8d5f761fc9842532b99a54baa0c2e84b5dba64fe33b54526c1":raise ValueError("Frozen MATH data differs")
        if sha(ROOT/"data/ifeval.jsonl")!="7a14bd7c7e1d6ca0c538cf3f852735161074bd9ade20fc8082f80b9382fd92c5":raise ValueError("Frozen IFEval data differs")
        frozen=(ROOT/"data/math500.jsonl").read_bytes()+(ROOT/"data/ifeval.jsonl").read_bytes()
        if args.data.read_bytes()!=frozen:raise ValueError("Formal input is not the complete frozen panel concatenation")
        if sum(x.get("kind")=="math" for x in rows)!=500 or sum(x.get("kind")=="ifeval" for x in rows)!=541:raise ValueError("Full panel counts differ")
        if args.schedule!="2math1ifeval":raise ValueError("Admitted stage uses the fixed 2:1 schedule")
        retention=json.loads((ROOT/"evidence/ifeval_admission.json").read_text())
        if not retention.get("admitted"):raise ValueError("Official IFEval grader admission missing")
        from grader_pin import verify as verify_graders
        verify_graders(json.loads((ROOT/"evidence/grader_identity.json").read_text()))
    from campaign_order import ordered_pairs
    jobs=[]
    if args.schedule=="2math1ifeval" or args.block_size==1:
        for pair_index,(i,replicate) in enumerate(ordered_pairs(rows,args.replicates,args.schedule)):
            arms=("base","candidate") if pair_index%2==0 else ("candidate","base")
            for arm in arms:jobs.append({"arm":arm,"pair_index":pair_index,"samples":[{"row":i,"replicate":replicate}]})
    else:
        row_order=sorted(range(len(rows)),key=lambda i:hashlib.sha256(
            ("hepta-wsp-e649:question-order:"+rows[i]["id"]).encode()).digest())
        for replicate in range(args.replicates):
            for block in range(0,len(row_order),args.block_size):
                arms=("base","candidate") if (block//args.block_size+replicate)%2==0 else ("candidate","base")
                for arm in arms:
                    ids=[{"row":i,"replicate":replicate} for i in row_order[block:block+args.block_size]]
                    jobs.append({"arm":arm,"pair_index":None,"samples":ids})
    manifest={"schema":"hepta-public-wsp-paired-v1","kind":args.kind,"data_sha256":sha(args.data),
              "rows":rows,"grade_admitted":bool(checks.get("grade_admitted")),"source_sha256":source_identity(),"settings":{"thinking":True,
              "temperature":.6,"top_p":.95,"top_k":20,"presence_penalty":1.5,
              "max_tokens":args.max_tokens,"replicates":args.replicates,"master_seed":0,
              "kv_quantized":False,"model_quantized":False,"context_truncated":False},
              "model_sha256":{"base":rebuild["base_sha256"],"candidate":rebuild["candidate_sha256"]},
              "jobs":jobs,"schedule":args.schedule,
              "resource_contract":{"max_hours":args.max_hours,
              "pair_admission_guard_seconds":args.pair_guard_seconds,
              "stop_unit":"complete question pair; interrupted last pair remains explicitly missing",
              "deadline_persists_across_restarts":True},
              "grading_admission_sha256":sha(check_path),
              "model_auxiliary_sha256":model_auxiliary_identity()}
    manifest["identity"]=hashlib.sha256(canonical(manifest)).hexdigest()
    args.output.mkdir(parents=True,exist_ok=True)
    path=args.output/"manifest.json"
    if path.exists():
        if json.loads(path.read_text())!=manifest:raise ValueError("run manifest differs")
    else:atomic(path,manifest)
    return manifest

def verify_manifest(manifest):
    claimed=manifest["identity"];copy=dict(manifest);copy.pop("identity")
    if hashlib.sha256(canonical(copy)).hexdigest()!=claimed:raise ValueError("manifest changed")
    if model_auxiliary_identity()!=manifest["model_auxiliary_sha256"]:
        raise ValueError("Model config/tokenizer asset inventory or bytes changed")
    for path,digest in manifest["source_sha256"].items():
        if sha(ROOT/path)!=digest:raise ValueError("runtime source changed: "+path)

def sample_key(row,replicate,arm):
    return hashlib.sha256(canonical([row["id"],replicate,arm])).hexdigest()[:24]

def previous_complete(base,identity):
    for p in sorted(base.glob("attempt-*/terminal.json")):
        v=json.loads(p.read_text())
        if v["manifest_identity"]!=identity:raise ValueError("existing sample has another identity")
        if v["outcome"]=="complete":
            for name,digest in v["raw_files"].items():
                if sha(p.parent/name)!=digest:raise ValueError("complete raw evidence changed")
            return v
    return None

def generate_one(model,tok,row,replicate,arm,manifest,out):
    import mlx.core as mx
    from mlx_lm.generate import generate_step
    from exact_mlx import sampler,GeneratedPresence,sample_seed
    from grading import grade
    key=sample_key(row,replicate,arm)
    base=out/"samples"/key;base.mkdir(parents=True,exist_ok=True)
    previous=previous_complete(base,manifest["identity"])
    if previous is not None:return {"reused":True,**previous}
    n=len(list(base.glob("attempt-*")));attempt=base/f"attempt-{n:03d}";attempt.mkdir()
    settings=manifest["settings"]
    user=row.get("prompt") or row["problem"]+"\n"+INSTRUCTION
    prompt=tok.apply_chat_template([{"role":"user","content":user}],tokenize=False,
                                  add_generation_prompt=True,enable_thinking=True)
    ids=tok.encode(prompt,add_special_tokens=False)
    seed=sample_seed(row["id"],replicate)
    started=time.time();clock=time.perf_counter();cpu=time.process_time()
    identity={"manifest_identity":manifest["identity"],"item_id":row["id"],
              "replicate":replicate,"arm":arm,"seed":seed,"prompt_tokens":len(ids),
              "start_unix":started,"settings":settings,"attempt":n}
    atomic(attempt/"request.json",{**identity,"prompt":prompt,"prompt_token_ids":ids})
    tokens=[];first=None;last_flush=0;outcome="failed";finish=None;error=None
    eos=set(tok.eos_token_ids)
    iterator=None
    mx.reset_peak_memory()
    try:
        if len(ids)>2048:raise ValueError("prompt exceeds declared total context allowance")
        mx.random.seed(seed)
        iterator=generate_step(mx.array(ids),model,max_tokens=settings["max_tokens"],
            sampler=sampler,logits_processors=[GeneratedPresence(1.5)],
            max_kv_size=None,kv_bits=None,prefill_step_size=2048)
        for token,logprobs in iterator:
            if first is None:first=time.perf_counter()
            tokens.append(int(token))
            if len(tokens)%256==0:
                append(attempt/"tokens.jsonl",{"start":last_flush,"tokens":tokens[last_flush:],
                        "elapsed_seconds":time.perf_counter()-clock,"cpu_seconds":time.process_time()-cpu,
                        "active_mlx_bytes":mx.get_active_memory(),"peak_mlx_bytes":mx.get_peak_memory()})
                last_flush=len(tokens)
                atomic(out/"heartbeat.json",{**identity,"generated":len(tokens),
                      "elapsed_seconds":time.perf_counter()-clock,"time_unix":time.time()})
            if token in eos:
                finish="stop";break
        if finish is None and len(tokens)==settings["max_tokens"]:finish="length"
        if finish is None:raise RuntimeError("generation ended without EOS or declared cap")
        outcome="complete"
    except BaseException:
        error=traceback.format_exc()
    finally:
        if iterator is not None:iterator.close()
        if len(tokens)>last_flush:
            append(attempt/"tokens.jsonl",{"start":last_flush,"tokens":tokens[last_flush:],
                    "elapsed_seconds":time.perf_counter()-clock,"cpu_seconds":time.process_time()-cpu})
        text=tok.decode(tokens,skip_special_tokens=False)
        (attempt/"response.txt").write_text(text)
        atomic(attempt/"token_ids.json",tokens)
        elapsed=time.perf_counter()-clock
        record={**identity,"outcome":outcome,"finish_reason":finish,"error":error,
                "generation_tokens":len(tokens),"wall_seconds":elapsed,
                "cpu_seconds":time.process_time()-cpu,"prefill_seconds":first-clock if first else None,
                "tokens_per_second_whole_sample":len(tokens)/elapsed if elapsed else None,
                "peak_mlx_bytes":mx.get_peak_memory(),"peak_process_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "end_unix":time.time(),"raw_files":{}}
        if outcome=="complete" and not manifest["grade_admitted"]:
            record["grade"]={"pending":True,"reason":"hardware pilot only; official grader dependency not yet admitted"}
        elif outcome=="complete" and row.get("answer") is not None and row.get("kind","math")=="math":
            record["grade"]=grade(text,row["answer"])
        elif outcome=="complete" and row.get("kind")=="ifeval":
            from strict_ifeval import grade_ifeval
            record["grade"]=grade_ifeval(row,text)
        for name in ["request.json","response.txt","token_ids.json","tokens.jsonl"]:
            if (attempt/name).is_file():record["raw_files"][name]=sha(attempt/name)
        atomic(attempt/"terminal.json",record)
        mx.clear_cache();gc.collect()
    print(json.dumps({k:v for k,v in record.items() if k not in ("raw_files","settings","error")}),flush=True)
    if outcome!="complete":raise RuntimeError("sample failed; retained at "+str(attempt))
    return record

def worker(args):
    import mlx.core as mx
    from exact_mlx import load_exact,audit_loaded,versions
    manifest=json.loads((args.output/"manifest.json").read_text());verify_manifest(manifest)
    from runtime_pin import verify as verify_runtime
    verify_runtime(json.loads((ROOT/"evidence/runtime_identity.json").read_text()))
    job=manifest["jobs"][args.job_index];arm=job["arm"]
    if manifest["kind"]=="formal":
        from grader_pin import verify as verify_graders
        verify_graders(json.loads((ROOT/"evidence/grader_identity.json").read_text()))
    modelpath=ROOT/"models"/arm
    shards=list(modelpath.glob("model*.safetensors"))
    if len(shards)!=1 or sha(shards[0])!=manifest["model_sha256"][arm]:raise ValueError("model bytes changed")
    mx.set_memory_limit(6*1024**3);mx.set_cache_limit(512*1024**2)
    load0=time.perf_counter();cpu0=time.process_time()
    model,tok,cfg=load_exact(modelpath)
    sys.path.insert(0,str(ROOT/"upstream/exp8_math/code"))
    import st_numpy as st
    audit=audit_loaded(model,modelpath,st)
    load_record={"job_index":args.job_index,"arm":arm,"load_and_audit_seconds":time.perf_counter()-load0,
                 "load_and_audit_cpu_seconds":time.process_time()-cpu0,"versions":versions(),
                 "eos_token_ids":sorted(tok.eos_token_ids),"audit":audit}
    audits=args.output/"loads";audits.mkdir(exist_ok=True)
    name=f"job-{args.job_index:04d}-{time.time_ns()}.json"
    atomic(audits/name,load_record)
    print(json.dumps({"loaded":arm,"job_index":args.job_index,
                      "load_and_audit_seconds":load_record["load_and_audit_seconds"],
                      "language_tensors":len(audit["checked_tensors"]),"parameter_bytes":audit["parameter_bytes"]}),flush=True)
    for item in job["samples"]:
        row=manifest["rows"][item["row"]]
        generate_one(model,tok,row,item["replicate"],arm,manifest,args.output)

def orchestrate(args):
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/"writer.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        manifest=plan(args)
        if getattr(args,"freeze_only",False):
            print(json.dumps({"frozen_manifest_identity":manifest["identity"],"generation_started":False,"budget_started":False}),flush=True)
            return
        began=time.perf_counter();initial_cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        deadline=None;budget_path=args.output/"budget.json"
        if args.max_hours is not None:
            if budget_path.exists():
                budget=json.loads(budget_path.read_text())
                if budget["manifest_identity"]!=manifest["identity"]:raise ValueError("budget identity differs")
                if budget["hours"]!=args.max_hours:raise ValueError("budget cannot be reset or extended")
            else:
                start=time.time()
                budget={"manifest_identity":manifest["identity"],"hours":args.max_hours,
                        "start_unix":start,"deadline_unix":start+args.max_hours*3600}
                atomic(budget_path,budget)
            deadline=budget["deadline_unix"]
        append(args.output/"sessions.jsonl",{"event":"start_or_resume","time_unix":time.time(),
               "manifest_identity":manifest["identity"],"deadline_unix":deadline})
        stop=None
        try:
            for j,job in enumerate(manifest["jobs"]):
                pending=[]
                for item in job["samples"]:
                    row=manifest["rows"][item["row"]]
                    base=args.output/"samples"/sample_key(row,item["replicate"],job["arm"])
                    if previous_complete(base,manifest["identity"]) is None:pending.append(item)
                if not pending:continue
                if deadline is not None:
                    remaining=deadline-time.time()
                    # At an interrupted pair, finish its missing arm if the global deadline permits.
                    pair_started=False
                    if job.get("pair_index") is not None:
                        first=manifest["jobs"][j-j%2]
                        item=first["samples"][0];row=manifest["rows"][item["row"]]
                        first_base=args.output/"samples"/sample_key(row,item["replicate"],first["arm"])
                        pair_started=previous_complete(first_base,manifest["identity"]) is not None
                    if remaining<=0 or (not pair_started and remaining<args.pair_guard_seconds):
                        stop="hard_deadline" if remaining<=0 else "pair_admission_guard"
                        append(args.output/"sessions.jsonl",{"event":stop,"next_job":j,
                               "remaining_seconds":remaining,"time_unix":time.time(),
                               "manifest_identity":manifest["identity"]})
                        break
                cmd=[sys.executable,str(Path(__file__).resolve()),str(args.data),str(args.output),
                     "--worker","--job-index",str(j)]
                before=time.perf_counter();timed_out=False
                try:
                    r=subprocess.run(cmd,check=False,timeout=max(.001,deadline-time.time()) if deadline else None)
                    returncode=r.returncode
                except subprocess.TimeoutExpired:
                    returncode=None;timed_out=True
                append(args.output/"processes.jsonl",{"argv":cmd,"job_index":j,"returncode":returncode,
                       "timed_out":timed_out,"wall_seconds":time.perf_counter()-before,"time_unix":time.time()})
                if timed_out:
                    stop="hard_deadline";break
                if returncode:
                    stop="worker_failed"
                    raise RuntimeError("worker failed; raw attempts retained, no silent retry")
            if stop is None:stop="complete_matrix"
        finally:
            u=resource.getrusage(resource.RUSAGE_CHILDREN)
            append(args.output/"sessions.jsonl",{"event":"invocation_end","reason":stop,
                   "manifest_identity":manifest["identity"],"wall_seconds":time.perf_counter()-began,
                   "child_cpu_seconds":u.ru_utime+u.ru_stime-initial_cpu.ru_utime-initial_cpu.ru_stime,
                   "time_unix":time.time()})
            from report import summarize
            result=summarize(args.output)
            result["stop_reason"]=stop
            atomic(args.output/"terminal.json",result)

def main():
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--kind",choices=["diagnostic","pilot","formal"],default="pilot")
    p.add_argument("--max-tokens",type=int,default=32768);p.add_argument("--replicates",type=int,default=1)
    p.add_argument("--block-size",type=int,default=1);p.add_argument("--max-hours",type=float)
    p.add_argument("--schedule",choices=["dataset","2math1ifeval"],default="dataset")
    p.add_argument("--pair-guard-seconds",type=int,default=2400)
    p.add_argument("--freeze-only",action="store_true")
    p.add_argument("--worker",action="store_true");p.add_argument("--job-index",type=int)
    args=p.parse_args()
    if args.worker:worker(args)
    else:orchestrate(args)
if __name__=="__main__":
    main()

