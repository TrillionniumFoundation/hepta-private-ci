"""Fresh frozen-cohort evaluation; no fitting and no parameter writes."""
import time
ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()
import argparse, hashlib, importlib.metadata, io, json, math, os, shutil, traceback
from pathlib import Path
import numpy as np
from data_model import FrozenModel, articles, fetch, select_articles, sha
from objective import evaluate, features

def check_finite_tree(value):
    if isinstance(value,dict):
        for item in value.values():check_finite_tree(item)
    elif isinstance(value,(list,tuple)):
        for item in value:check_finite_tree(item)
    elif isinstance(value,float) and not math.isfinite(value):
        raise ValueError("nonfinite evaluation diagnostic")

def write_json(path,value):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n");f.flush();os.fsync(f.fileno())

def write_bytes(path,raw):
    with Path(path).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())

def read_pinned(path,identity):
    raw=Path(path).read_bytes()
    if len(raw)!=identity["bytes"] or hashlib.sha256(raw).hexdigest()!=identity["sha256"]:
        raise ValueError("archive identity mismatch: "+str(path))
    return raw

def matrix_identity(a):
    a=np.ascontiguousarray(a)
    return {"shape":list(a.shape),"dtype":str(a.dtype),"sha256":hashlib.sha256(a.tobytes()).hexdigest()}

def fresh_articles(texts,tokenizer,config):
    previous=select_articles(texts,tokenizer,config["exclude_prior_development"]["count"],config["exclude_prior_development"]["seed"])
    exclude={a["article_index"] for a in previous}
    selected=[]
    for index in np.random.default_rng(config["seed"]).permutation(len(texts)):
        if int(index) in exclude:continue
        tokens=tokenizer.encode(texts[index]).ids
        if len(tokens)<config["qualification_tokens"]:continue
        selected.append({"article_index":int(index),"article_sha256":hashlib.sha256(texts[index].encode()).hexdigest(),"tokens":tokens[:129]})
        if len(selected)==config["count"]:break
    if len(selected)!=config["count"]:raise ValueError("insufficient fixed eligible articles")
    prior_hashes={a["article_sha256"] for a in previous}
    prior_prefixes={tuple(a["tokens"][:64]) for a in previous}
    seen_hashes=set();seen_prefixes=set()
    for article in selected:
        h=article["article_sha256"];p=tuple(article["tokens"][:64])
        if h in prior_hashes or p in prior_prefixes or h in seen_hashes or p in seen_prefixes:
            raise ValueError("FRESH_COHORT_IDENTITY_GUARD")
        seen_hashes.add(h);seen_prefixes.add(p)
    return selected,previous

def summarize(metrics):
    changes=sorted((row["delta_nll"] for row in metrics["task_rows"]),reverse=True)
    count=len(changes);k=max(1,count//4)
    return {**metrics,"worst_quarter_count":k,
            "worst_quarter_delta_nll":math.fsum(changes[:k])/k,
            "worst_delta_nll":max(changes),"best_delta_nll":min(changes),
            "improved_tasks":sum(x<0 for x in changes),"worsened_tasks":sum(x>0 for x in changes),
            "unchanged_tasks":sum(x==0 for x in changes)}

def scalar_independent(data,matrix,regular,settings,work):
    started,cpu=time.perf_counter(),time.process_time()
    columns=matrix.shape[1]
    work["independent_status"]="started"
    reference=(data["z"].astype(np.float64)+data["phi"][:,:columns]@matrix.T).astype(np.float32)
    work.update({"independent_reference_gemms_completed":1,"independent_reference_rows_completed":len(data["z"]),"independent_row_matvecs_completed":0,"independent_normalization_rows_completed":0})
    rows=[];max_scores=0.;max_normalized=0.
    for index,(z,phi,y,task) in enumerate(zip(data["z"],data["phi"],data["y"],data["task"])):
        z0=z.astype(np.float64)
        z1=(z0+matrix@phi[:columns]).astype(np.float32).astype(np.float64)
        work["independent_row_matvecs_completed"]+=1
        score_error=np.abs(z1-reference[index].astype(np.float64))
        max_scores=max(max_scores,float(np.max(score_error)))
        max_normalized=max(max_normalized,float(np.max(score_error/(settings["score_atol"]+settings["score_rtol"]*np.abs(reference[index])))))
        m0=float(np.max(z0));m1=float(np.max(z1))
        l0=m0+math.log(math.fsum(map(float,np.exp(z0-m0))))
        l1=m1+math.log(math.fsum(map(float,np.exp(z1-m1))))
        work["independent_normalization_rows_completed"]+=2
        lp0=z0-l0;lp1=z1-l1
        parent_nll=-float(lp0[y]);nll=-float(lp1[y])
        kl=math.fsum(map(float,np.exp(lp0)*(lp0-lp1)))
        rows.append({"task":int(task),"nll":nll,"parent_nll":parent_nll,"delta_nll":nll-parent_nll,"kl":kl})
    task_rows=[]
    for task in sorted({row["task"] for row in rows}):
        group=[row for row in rows if row["task"]==task]
        task_rows.append({"task":task,**{key:math.fsum(row[key] for row in group)/len(group) for key in ("nll","parent_nll","delta_nll","kl")}})
    result={key:math.fsum(row[key] for row in task_rows)/len(task_rows) for key in ("nll","parent_nll","delta_nll","kl")}
    result["task_rows"]=task_rows
    differences={key:abs(result[key]-regular[key]) for key in ("nll","parent_nll","delta_nll","kl")}
    task_error=max(abs(a[key]-b[key]) for a,b in zip(task_rows,regular["task_rows"]) for key in ("nll","parent_nll","delta_nll","kl"))
    work["independent_status"]="completed"
    return {"metrics":result,"maximum_task_metric_difference":task_error,
            "aggregate_metric_differences":differences,"full_vocabulary_stored_score_max_difference":max_scores,
            "full_vocabulary_score_coordinates_checked":int(reference.size),
            "maximum_normalized_score_difference":max_normalized,
            "rowwise_head_matvecs":len(rows),"full_matrix_score_products":1,
            "wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu,
            "metric_implementation":"Separate scalar math.fsum normalizers and task reducers; no objective.evaluate or shared row_metrics.",
            "numeric_checks_are_interval_bounds":False}
def follow_path(value,path):
    for key in path:value=value[key]
    return value

def run(args,out,protocol,protocol_raw,record):
    root=Path(__file__).resolve().parent
    source_names=["tail_evaluate.py","data_model.py","objective.py","PROTOCOL.json"]
    write_json(out/"SOURCE_MANIFEST.json",{n:{"bytes":(root/n).stat().st_size,"sha256":sha(root/n)} for n in source_names})
    write_bytes(out/"PROTOCOL.json",protocol_raw)
    binding_raw=Path(args.binding).read_bytes()
    if len(args.binding_sha256)!=64 or any(c not in "0123456789abcdef" for c in args.binding_sha256):
        raise ValueError("binding SHA256 syntax")
    if hashlib.sha256(binding_raw).hexdigest()!=args.binding_sha256:
        raise ValueError("binding SHA256 mismatch")
    write_bytes(out/"BINDING.json",binding_raw)
    record["binding_sha256"]=args.binding_sha256
    record["protocol_sha256"]=hashlib.sha256(protocol_raw).hexdigest()
    binding=json.loads(binding_raw)
    if binding["schema"]!="pft.tail-evaluation.binding.v1":raise ValueError("binding schema")
    for key in ("stage_a_source_commit","stage_a_result_commit"):
        value=binding[key]
        if len(value)!=40 or any(c not in "0123456789abcdef" for c in value):raise ValueError("missing committed Stage A identity")
    old_raw=read_pinned(args.old_coefficients,protocol["input_bindings"]["old_coefficients"])
    tail_raw=read_pinned(args.tail_coefficients,binding["tail_coefficients"])
    selection_raw=read_pinned(args.selection,binding["selection"])
    selection=json.loads(selection_raw)
    flags={key:follow_path(selection,path) for key,path in binding["selection_flag_paths"].items()}
    for key in ("full_solver_qualified","bias_solver_qualified","full_candidate_selected","bias_candidate_selected"):
        if not isinstance(flags[key],bool):raise ValueError("selection flag must be actual Boolean")
    with np.load(io.BytesIO(old_raw),allow_pickle=False) as f:
        basis=f[protocol["input_bindings"]["old_coefficients"]["basis_key"]]
        old_mean=f[protocol["input_bindings"]["old_coefficients"]["mean_key"]]
    with np.load(io.BytesIO(tail_raw),allow_pickle=False) as f:
        raw_candidate=f["raw_candidate"];selected=f["selected"]
        bias_raw=f["bias_raw"];bias_selected=f["bias_selected"]
    if basis.shape!=(128,8) or old_mean.shape!=(50304,9):raise ValueError("original array dimensions")
    matrices={"parent":np.zeros_like(old_mean),"old_mean":old_mean,
              "new_raw":raw_candidate,"new_selected":selected,
              "bias_raw":bias_raw,"bias_selected":bias_selected}
    for key,matrix in matrices.items():
        expected=(50304,1) if key.startswith("bias") else (50304,9)
        if matrix.shape!=expected or matrix.dtype!=np.float64 or not np.isfinite(matrix).all():
            raise ValueError("coefficient contract: "+key)
    for name,raw,chosen in (("full",raw_candidate,selected),("bias",bias_raw,bias_selected)):
        if flags[name+"_candidate_selected"]:
            if not np.array_equal(raw,chosen):raise ValueError("selected candidate mismatch")
        elif np.any(chosen):raise ValueError("parent selection must be zero")
    record["events"].append({"event":"committed_stage_A_bound_before_validation","elapsed_seconds":time.perf_counter()-ENTRY_WALL})
    record["stage_A_selection"]=selection;record["selection_flags"]=flags
    record["coefficient_identities"]={k:matrix_identity(v) for k,v in matrices.items()}
    record["environment"]={"python":os.sys.version,"packages":{k:importlib.metadata.version(k) for k in ("numpy","scipy","torch","transformers","tokenizers","pyarrow","safetensors")}}
    cache=out/"model_cache";cache.mkdir()
    reused=[]
    if os.environ.get("PFT_READONLY_MODEL_CACHE"):
        for name,expected in protocol["model"]["files"].items():
            source=Path(os.environ["PFT_READONLY_MODEL_CACHE"])/name
            if source.is_file() and sha(source)==expected:
                shutil.copyfile(source,cache/name);reused.append(name)
    frozen=FrozenModel(cache,{"model":protocol["model"],"target_positions":protocol["fresh_cohort"]["positions"]})
    if frozen.before!=protocol["parent_state_sha256"]:raise ValueError("parent full state mismatch")
    record["model"]={"state_sha256_before":frozen.before,"files":frozen.identities,"reused_cache_files":reused,
                     "requested_threads":2,"actual_torch_threads":frozen.torch.get_num_threads()}
    observed={"backbone_calls":0,"head_calls":0,"head_rows":0,"input_tokens":0}
    record["module_counts"]=observed
    def bhook(module,args,output):
        observed["backbone_calls"]+=1;observed["input_tokens"]+=int(np.prod(output.last_hidden_state.shape[:-1]))
    def hhook(module,args,output):
        observed["head_calls"]+=1;observed["head_rows"]+=int(np.prod(output.shape[:-1]))
    handles=[frozen.model.gpt_neox.register_forward_hook(bhook),frozen.output_head.register_forward_hook(hhook)]
    split=protocol["fresh_cohort"]["split"];name=split+"-00000-of-00001.parquet"
    path=out/"dataset_cache"/name;path.parent.mkdir()
    if os.environ.get("PFT_READONLY_DATASET_CACHE"):
        source=Path(os.environ["PFT_READONLY_DATASET_CACHE"])/name
        if source.is_file() and sha(source)==protocol["dataset"]["files"][split]["sha256"]:shutil.copyfile(source,path)
    identity=fetch(protocol["dataset"]["base_url"]+"/"+name,path,16*1024*1024)
    if identity!=protocol["dataset"]["files"][split]:raise ValueError("fresh dataset identity")
    record["events"].append({"event":"read_fresh_validation_after_stage_A_binding","elapsed_seconds":time.perf_counter()-ENTRY_WALL})
    selected_articles,prior_articles=fresh_articles(articles(path),frozen.tokenizer,protocol["fresh_cohort"])
    record["fresh_articles"]=selected_articles
    record["excluded_prior_articles"]=[{k:v for k,v in item.items() if k!="tokens"} for item in prior_articles]
    observed_start,observed_cpu=time.perf_counter(),time.process_time()
    observation_complete=False
    try:
        data=frozen.observe(selected_articles,4000);data["phi"]=features(data["hidden"],basis)
        observation_complete=True
    finally:
        record["observation_cost"]={"wall_seconds":time.perf_counter()-observed_start,
                                    "cpu_seconds":time.process_time()-observed_cpu,
                                    "completed":observation_complete,
                                    "cost_is_partial":not observation_complete}
    if not all(np.isfinite(data[k]).all() for k in ("hidden","z","phi")):raise ValueError("nonfinite model observation")
    if data["z"].shape!=(32,50304) or len(np.unique(data["task"]))!=16 or np.max(np.linalg.norm(data["phi"],axis=1))>1+2e-14:
        raise ValueError("observation dimensions/feature bound")
    padded=np.full((32,128),-1,dtype=np.int64)
    for i,prefix in enumerate(data["prefixes"]):padded[i,:len(prefix)]=prefix
    np.savez_compressed(out/"OBSERVATIONS.npz",**{k:data[k] for k in ("hidden","z","phi","y","task")},prefix_tokens=padded)
    evaluations={};independent={};aliases={};done={}
    record["evaluations"]=evaluations;record["independent"]=independent
    eval_start,eval_cpu=time.perf_counter(),time.process_time()
    operation_ledger=[];record["evaluation_operation_ledger"]=operation_ledger
    record["aliases_for_exactly_equal_fields"]=aliases
    evaluation_complete=False
    try:
        for key,matrix in matrices.items():
            identity=matrix_identity(matrix)
            signature=("zero" if not np.any(matrix) else repr(identity))
            if signature in done:
                alias=done[signature];evaluations[key]=evaluations[alias];independent[key]=independent[alias];aliases[key]=alias;continue
            done[signature]=key
            work={"field":key,"regular_status":"started","independent_status":"not_started"}
            operation_ledger.append(work)
            metrics=summarize(evaluate(data,matrix));check_finite_tree(metrics)
            work.update({"regular_status":"completed","regular_gemms_completed":2,
                         "regular_rows_completed":len(data["z"]),"regular_normalization_rows_completed":2*len(data["z"])})
            evaluations[key]=metrics
            audit=scalar_independent(data,matrix,metrics,protocol["evaluation"],work);check_finite_tree(audit);independent[key]=audit
            if audit["maximum_normalized_score_difference"]>1:raise ValueError("full vocabulary score mismatch: "+key)
            if audit["maximum_task_metric_difference"]>protocol["evaluation"]["absolute_metric_tolerance"]:
                raise ValueError("independent per-task metric mismatch: "+key)
            if max(audit["aggregate_metric_differences"].values())>protocol["evaluation"]["absolute_metric_tolerance"]:
                raise ValueError("independent aggregate mismatch: "+key)
        evaluation_complete=True
    finally:
        counts={name:sum(item.get(name,0) for item in operation_ledger) for name in (
            "regular_gemms_completed","regular_rows_completed","regular_normalization_rows_completed",
            "independent_reference_gemms_completed","independent_reference_rows_completed",
            "independent_row_matvecs_completed","independent_normalization_rows_completed")}
        record["evaluation_cost"]={"wall_seconds":time.perf_counter()-eval_start,
            "cpu_seconds":time.process_time()-eval_cpu,"completed":evaluation_complete,
            "cost_is_partial":not evaluation_complete,"unique_fields_started":len(done),
            "unique_fields_fully_evaluated":sum(item["independent_status"]=="completed" for item in operation_ledger),
            "completed_operation_counts":counts,
            "unreturned_operation_work_unknown":any(item["regular_status"]=="started" or item["independent_status"]=="started" for item in operation_ledger),
            "per_completed_unique_field":{"regular_gemms":2,"regular_rows":32,
                "independent_reference_gemms":1,"independent_reference_rows":32,
                "independent_row_matvecs":32,"full_vocabulary_normalization_rows":128},
            "torch_head_rows_counted_separately_in_module_counts":True,
            "one_feature_projection_gemm_rows":32}
    if observed!={"backbone_calls":4,"head_calls":4,"head_rows":32,"input_tokens":2048}:raise ValueError("instrumented module count mismatch")
    if frozen.calls!=4 or frozen.input_tokens!=2048:raise ValueError("independent caller count mismatch")
    if frozen.state_digest()!=frozen.before or any(p.grad is not None or p.requires_grad for p in frozen.model.parameters()):
        raise ValueError("parent model state/gradient changed")
    for handle in handles:handle.remove()
    record["model"]["state_sha256_after"]=frozen.state_digest()
    record["model"].update({"backbone_backward_calls":0,"optimizer_steps":0,"parameter_writes":0})
    chosen=evaluations["new_selected"];raw=evaluations["new_raw"];bias=evaluations["bias_selected"];mean=evaluations["old_mean"]
    thresholds=protocol["gates"]
    gates={"selected_nonparent":bool(np.any(selected)),
           "both_families_solver_qualified":flags["full_solver_qualified"] and flags["bias_solver_qualified"],
           "selected_mean_nonincrease":chosen["delta_nll"]<=thresholds["selected_mean_delta_nll_max"],
           "selected_worst_quarter_nonincrease":chosen["worst_quarter_delta_nll"]<=thresholds["selected_worst_quarter_delta_nll_max"],
           "selected_kl":chosen["kl"]<=thresholds["selected_kl_max"],
           "raw_tail_gain_over_old_mean":mean["worst_quarter_delta_nll"]-raw["worst_quarter_delta_nll"]>=thresholds["raw_tail_gain_over_old_mean_required"],
           "full_tail_gain_over_selected_bias":bias["worst_quarter_delta_nll"]-chosen["worst_quarter_delta_nll"]>=thresholds["full_tail_gain_over_selected_bias_required"]}
    record["gates"]=gates;record["primary_success"]=all(gates.values())
    record["raw_tail_gain_over_old_mean"]=mean["worst_quarter_delta_nll"]-raw["worst_quarter_delta_nll"]
    record["selected_tail_gain_over_selected_bias"]=bias["worst_quarter_delta_nll"]-chosen["worst_quarter_delta_nll"]
    record["status"]="completed"

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("out","binding","binding-sha256","old-coefficients","tail-coefficients","selection"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    protocol_raw=(Path(__file__).resolve().parent/"PROTOCOL.json").read_bytes()
    protocol=json.loads(protocol_raw)
    record={"schema":"pft.task_tail_fresh_validation.result.v1","status":"started","events":[],"scope":protocol["scope"]}
    success=False
    try:
        run(args,out,protocol,protocol_raw,record);success=True
    except BaseException as exc:
        record["status"]="failed";record["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    record["wall_seconds_before_final_outputs"]=time.perf_counter()-ENTRY_WALL
    record["cpu_seconds_before_final_outputs"]=time.process_time()-ENTRY_CPU
    record["compute_succeeded"]=success
    identities={p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in out.iterdir() if p.is_file()}
    expected=set(protocol["artifacts"]["required"])-{"COMPARISON.json","COMPLETION.json"}
    missing=sorted(expected-set(identities))
    complete=success and not missing
    for attempt in range(2):
        record["delivery_complete"]=complete
        raw=(json.dumps(record,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
        all_files={**identities,"COMPARISON.json":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}}
        completion={"schema":"pft.task_tail_fresh_validation.completion.v1","compute_succeeded":success,
                    "delivery_complete":complete,"missing_files":missing,"files":all_files,
                    "automatic_reruns":0,"test_driven_refits":0}
        completion_raw=(json.dumps(completion,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
        total=sum(v["bytes"] for v in all_files.values())+len(completion_raw)
        if total<=protocol["artifacts"]["maximum_total_bytes"]:break
        complete=False;record["delivery_failure"]="artifact_budget_exceeded"
    with (out/"COMPARISON.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    with (out/"COMPLETION.json").open("xb") as f:f.write(completion_raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"compute_succeeded":success,"delivery_complete":complete,"primary_success":record.get("primary_success"),"artifact_bytes":total}),flush=True)
    raise SystemExit(0 if complete else 1)
