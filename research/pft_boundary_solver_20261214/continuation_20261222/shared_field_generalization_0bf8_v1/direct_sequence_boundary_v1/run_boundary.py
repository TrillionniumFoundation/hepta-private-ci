"""One frozen direct output-head edit, followed by actual greedy rollout."""
import argparse, hashlib, importlib.metadata, json, os, shutil, time, traceback
from pathlib import Path
import numpy as np
from boundary_core import array_sha, construct, row_metrics
from data_model import FrozenModel, articles, fetch, select_articles, sha

def write_json(path,value):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n");f.flush();os.fsync(f.fileno())

def select_excluding(texts,tokenizer,count,seed,exclude):
    selected=[]
    for index in np.random.default_rng(seed).permutation(len(texts)):
        if int(index) in exclude:continue
        tokens=tokenizer.encode(texts[index]).ids
        if len(tokens)<129:continue
        selected.append({"article_index":int(index),
                         "article_sha256":hashlib.sha256(texts[index].encode()).hexdigest(),
                         "tokens":tokens[:129]})
        if len(selected)==count:return selected
    raise ValueError("not enough predeclared eligible articles")

def assert_fresh_articles(selected, prior, name):
    prior_hashes={a["article_sha256"] for a in prior}
    prior_prefixes={tuple(a["tokens"][:64]) for a in prior}
    seen_hashes=set();seen_prefixes=set()
    for article in selected:
        identity=article["article_sha256"];prefix=tuple(article["tokens"][:64])
        if identity in prior_hashes or prefix in prior_prefixes or identity in seen_hashes or prefix in seen_prefixes:
            raise ValueError("FRESH_ARTICLE_IDENTITY_GUARD: "+name)
        seen_hashes.add(identity);seen_prefixes.add(prefix)
    return {"selected_articles":len(selected),"prior_articles":len(prior),
            "article_sha256_and_64_token_prefix_disjoint":True,"resampling":False}

def hidden_observation(frozen,selection,positions,counts,offset=0):
    torch=frozen.torch
    hh=[];zz=[];yy=[];tt=[]
    with torch.inference_mode():
        for begin in range(0,len(selection),4):
            group=selection[begin:begin+4]
            ids=torch.tensor([a["tokens"][:128] for a in group],dtype=torch.long)
            h=frozen.model.gpt_neox(ids,attention_mask=torch.ones_like(ids),use_cache=False,return_dict=True).last_hidden_state
            h=h[:,positions,:].reshape(-1,h.shape[-1])
            z=frozen.output_head(h)
            hh.append(h.cpu().numpy().copy());zz.append(z.cpu().numpy().copy())
            for j,a in enumerate(group):
                for p in positions:yy.append(a["tokens"][p+1]);tt.append(offset+begin+j)
            counts["backbone_calls"]+=1;counts["head_calls"]+=1
            counts["head_rows"]+=len(h);counts["input_tokens"]+=len(group)*128
    return {"hidden":np.concatenate(hh),"logits":np.concatenate(zz),
            "labels":np.array(yy,dtype=np.int64),"tasks":np.array(tt,dtype=np.int64)}

def full_rollout(frozen,prefix,steps,counts):
    torch=frozen.torch
    tokens=list(prefix);produced=[];margins=[]
    started=time.perf_counter()
    with torch.inference_mode():
        for _ in range(steps):
            ids=torch.tensor([tokens],dtype=torch.long)
            z=frozen.model(ids,attention_mask=torch.ones_like(ids),use_cache=False,return_dict=True).logits[0,-1,:]
            top=torch.topk(z,2).values
            margins.append(float(top[0]-top[1]))
            word=int(z.argmax());produced.append(word);tokens.append(word)
            counts["full_model_calls"]+=1;counts["backbone_calls"]+=1;counts["head_calls"]+=1
            counts["head_rows"]+=ids.shape[1];counts["input_tokens"]+=ids.shape[1]
    return {"tokens":produced,"greedy_top2_margins":margins,"wall_seconds":time.perf_counter()-started}

def backbone_hash(frozen):
    digest=hashlib.sha256();excluded=[]
    head=frozen.output_head.weight
    excluded=[name for name,param in frozen.model.named_parameters() if param is head]
    assert len(excluded)==1
    for name,value in sorted(frozen.model.state_dict().items()):
        if name==excluded[0]:continue
        a=value.detach().cpu().contiguous().numpy()
        digest.update(name.encode());digest.update(str(a.dtype).encode())
        digest.update(json.dumps(list(a.shape)).encode());digest.update(a.tobytes())
    return digest.hexdigest(),excluded[0]

def run(out,protocol,record):
    started,cpu=time.perf_counter(),time.process_time()
    root=Path(__file__).resolve().parent
    names=["run_boundary.py","boundary_core.py","data_model.py","PROTOCOL.json"]
    write_json(out/"SOURCE_MANIFEST.json",{n:{"bytes":(root/n).stat().st_size,"sha256":sha(root/n)} for n in names})
    write_json(out/"PROTOCOL.json",protocol)
    record["environment"]={"python":os.sys.version,"packages":{n:importlib.metadata.version(n) for n in ["numpy","torch","transformers","tokenizers","pyarrow","safetensors"]}}
    loader_protocol={"model":protocol["model"],"target_positions":protocol["protection"]["hidden_positions"]}
    model_cache=out/"model_cache";model_cache.mkdir()
    record["cache_reuse"]={"model_files":[],"dataset_files":[]}
    existing_model=os.environ.get("PFT_READONLY_MODEL_CACHE")
    if existing_model:
        for name,expected in protocol["model"]["files"].items():
            source=Path(existing_model)/name
            if source.is_file() and sha(source)==expected:
                shutil.copyfile(source,model_cache/name)
                record["cache_reuse"]["model_files"].append(name)
    frozen=FrozenModel(model_cache,loader_protocol);torch=frozen.torch
    count={"backbone_calls":0,"head_calls":0,"head_rows":0,"input_tokens":0,"full_model_calls":0,"backbone_backward_calls":0,"optimizer_steps":0}
    record["counts"]=count
    observed={"backbone_calls":0,"head_module_calls":0,"head_module_rows":0,"full_model_calls":0,"input_tokens":0}
    def backbone_hook(module,args,output):
        observed["backbone_calls"]+=1
        observed["input_tokens"]+=int(np.prod(output.last_hidden_state.shape[:-1]))
    def head_hook(module,args,output):
        observed["head_module_calls"]+=1
        observed["head_module_rows"]+=int(np.prod(output.shape[:-1]))
    def model_hook(module,args,output):
        observed["full_model_calls"]+=1
    hooks=[frozen.model.gpt_neox.register_forward_hook(backbone_hook),
           frozen.output_head.register_forward_hook(head_hook),
           frozen.model.register_forward_hook(model_hook)]
    record["instrumented_module_counts"]=observed
    before_backbone,head_name=backbone_hash(frozen)
    record["model"]={"public_file_identities":frozen.identities,"full_state_before":frozen.before,"backbone_before":before_backbone,"head_parameter_name":head_name}
    def read_split(split):
        path=out/"dataset_cache"/(split+"-00000-of-00001.parquet");path.parent.mkdir(parents=True,exist_ok=True)
        existing_dataset=os.environ.get("PFT_READONLY_DATASET_CACHE")
        if existing_dataset:
            source=Path(existing_dataset)/path.name
            if source.is_file() and sha(source)==protocol["dataset"]["files"][split]["sha256"]:
                shutil.copyfile(source,path)
                record["cache_reuse"]["dataset_files"].append(split)
        identity=fetch(protocol["dataset"]["base_url"]+"/"+path.name,path,16*1024*1024)
        assert identity==protocol["dataset"]["files"][split]
        record.setdefault("events",[]).append({"event":"read_"+split,"elapsed":time.perf_counter()-started})
        return articles(path)
    texts=read_split("train")
    prior=protocol["target"]["exclude_prior_training_article_draw"]
    original=select_articles(texts,frozen.tokenizer,prior["count"],prior["seed"])
    protection=original[-16:]
    target=select_excluding(texts,frozen.tokenizer,1,protocol["target"]["article_permutation_seed"],{a["article_index"] for a in original})[0]
    record["target_article"]=target;record["protected_articles"]=protection
    record["fresh_target_identity"]=assert_fresh_articles([target],original,"target")
    target_tokens=target["tokens"][64:72];prefix=target["tokens"][:64]
    record["known_solution_tokens"]=target_tokens
    record["known_solution_text"]=frozen.tokenizer.decode(target_tokens)
    protect=hidden_observation(frozen,protection,[63,127],count)
    target_data=hidden_observation(frozen,[target],list(range(63,71)),count)
    assert target_data["labels"].tolist()==target_tokens
    parent_head=frozen.output_head.weight.detach().cpu().numpy().copy()
    record["parent_rollout"]=full_rollout(frozen,prefix,8,count)
    prepatch={}
    for name,data in [("target",target_data),("protection",protect)]:
        for key in ("hidden","labels","tasks"):prepatch[name+"_"+key]=data[key]
    prepatch["prefix_tokens"]=np.array(prefix,dtype=np.int64)
    prepatch["solution_tokens"]=np.array(target_tokens,dtype=np.int64)
    np.savez_compressed(out/"PREPATCH_INPUTS.npz",**prepatch)
    record["prepatch_inputs_sha256"]=sha(out/"PREPATCH_INPUTS.npz")
    edited,factors,construction=construct(parent_head,target_data["hidden"],target_tokens,protect["hidden"],protocol["algebra"])
    record["construction"]=construction
    np.savez_compressed(out/"EDITED_HEAD.npz",weight=edited)
    np.savez_compressed(out/"PATCH_FACTORS.npz",**factors)
    with torch.no_grad():frozen.output_head.weight.copy_(torch.from_numpy(edited))
    assert np.array_equal(frozen.output_head.weight.detach().cpu().numpy(),edited)
    record["model"]["backbone_after_edit"],_=backbone_hash(frozen)
    assert record["model"]["backbone_after_edit"]==before_backbone
    record["model"]["full_state_after_edit"]=frozen.state_digest()
    record["patch_committed_before_test"]={"edited_head_sha256":array_sha(edited),"artifact_sha256":sha(out/"EDITED_HEAD.npz"),"elapsed":time.perf_counter()-started}
    write_json(out/"PATCH_COMMIT.json",record["patch_committed_before_test"])
    record["edited_rollout"]=full_rollout(frozen,prefix,8,count)
    with torch.inference_mode():
        ph=torch.tensor(protect["hidden"],dtype=torch.float32)
        edited_protection=frozen.output_head(ph).cpu().numpy().copy()
        count["head_calls"]+=1;count["head_rows"]+=len(ph)
        th=torch.tensor(target_data["hidden"],dtype=torch.float32)
        edited_target=frozen.output_head(th).cpu().numpy().copy()
        count["head_calls"]+=1;count["head_rows"]+=len(th)
        ids=torch.tensor([protection[0]["tokens"][:128]],dtype=torch.long)
        full=frozen.model(ids,attention_mask=torch.ones_like(ids),use_cache=False,return_dict=True).logits[0,[63,127],:].cpu().numpy().copy()
        count["full_model_calls"]+=1;count["backbone_calls"]+=1;count["head_calls"]+=1
        count["head_rows"]+=128;count["input_tokens"]+=128
    record["protection_full_forward_probe_max_error"]=float(np.max(np.abs(full-edited_protection[:2])))
    record["protection"]=row_metrics(protect["logits"],edited_protection,protect["labels"],protect["tasks"])
    target_margin=[]
    for i,y in enumerate(target_tokens):
        competitors=np.delete(edited_target[i],y)
        target_margin.append(float(edited_target[i,y]-competitors.max()))
    record["deployed_teacher_forced_target_margins"]=target_margin
    record["target_metrics"]=row_metrics(target_data["logits"],edited_target,target_data["labels"],target_data["tasks"])
    record["parent_already_matched_known_sequence"]=record["parent_rollout"]["tokens"]==target_tokens
    record["new_sequence_gain"]=(record["edited_rollout"]["tokens"]==target_tokens and not record["parent_already_matched_known_sequence"])
    record["target_metrics"]["parent_sequence_log_probability"]=-8*record["target_metrics"]["task_rows"][0]["parent_nll"]
    record["target_metrics"]["edited_sequence_log_probability"]=-8*record["target_metrics"]["task_rows"][0]["edited_nll"]
    tests=read_split("test")
    previous=protocol["heldout"]["exclude_prior_test_article_draw"]
    previous_articles=select_articles(tests,frozen.tokenizer,previous["count"],previous["seed"])
    selected=select_excluding(tests,frozen.tokenizer,16,protocol["heldout"]["seed"],{a["article_index"] for a in previous_articles})
    record["heldout_articles"]=selected
    record["fresh_heldout_identity"]=assert_fresh_articles(selected,previous_articles,"heldout")
    heldout=hidden_observation(frozen,selected,[63,127],count,offset=1000)
    with torch.inference_mode():
        hh=torch.tensor(heldout["hidden"],dtype=torch.float32)
        original_logits=torch.nn.functional.linear(hh,torch.tensor(parent_head)).cpu().numpy().copy()
        count["head_calls"]+=1;count["head_rows"]+=len(hh)
    record["heldout"]=row_metrics(original_logits,heldout["logits"],heldout["labels"],heldout["tasks"])

    arrays={}
    for name,data in [("target",target_data),("protection",protect),("heldout",heldout)]:
        for key in ("hidden","labels","tasks"):arrays[name+"_"+key]=data[key]
    arrays["prefix_tokens"]=np.array(prefix,dtype=np.int64)
    arrays["solution_tokens"]=np.array(target_tokens,dtype=np.int64)
    np.savez_compressed(out/"INPUTS.npz",**arrays)
    with np.load(out/"EDITED_HEAD.npz",allow_pickle=False) as saved:
        assert np.array_equal(saved["weight"],edited)
    with np.load(out/"PATCH_FACTORS.npz",allow_pickle=False) as saved:
        assert all(np.array_equal(saved[k],v) for k,v in factors.items())
    independent={}
    independent_wall,independent_cpu=time.perf_counter(),time.process_time()
    numpy_score_rows=0
    for name,data,z0,z1 in [("protection",protect,protect["logits"],edited_protection),
                            ("heldout",heldout,original_logits,heldout["logits"])]:
        computed=[]
        for w,observed_logits in [(parent_head,z0),(edited,z1)]:
            scores=np.stack([np.asarray(w,dtype=np.float64)@np.asarray(h,dtype=np.float64) for h in data["hidden"]])
            computed.append(scores);numpy_score_rows+=len(data["hidden"])
        metrics=row_metrics(computed[0],computed[1],data["labels"],data["tasks"])
        independent[name]={"independent_f64_metrics":metrics,
             "parent_full_vocab_score_max_difference":float(np.max(np.abs(computed[0]-z0))),
             "edited_full_vocab_score_max_difference":float(np.max(np.abs(computed[1]-z1))),
             "task_mean_delta_difference":abs(metrics["mean_delta_nll"]-record[name]["mean_delta_nll"]),
             "all_coordinates_checked_per_head":int(z0.size)}
    record["independent"]=independent
    record["independent_score_reconstruction_cost"]={
        "wall_seconds":time.perf_counter()-independent_wall,
        "cpu_seconds":time.process_time()-independent_cpu,
        "numpy_full_vocabulary_row_matvecs":numpy_score_rows,
        "full_vocabulary_score_coordinates":numpy_score_rows*parent_head.shape[0],
        "score_reconstruction":"Independent NumPy F64 row matvecs compared with Torch F32 matrix products.",
        "metric_implementation":"row_metrics is shared; this is not an independent metrics implementation.",
        "outside_torch_module_counts":True}
    assert all(v["task_mean_delta_difference"]<=1e-4 for v in independent.values())
    assert sha(out/"model_cache"/"model.safetensors")==protocol["model"]["files"]["model.safetensors"]
    assert backbone_hash(frozen)[0]==before_backbone
    record["gates"]={
        "target_exact_eight_token_rollout":record["edited_rollout"]["tokens"]==target_tokens,
        "target_teacher_forced_margin":min(target_margin)>=protocol["algebra"]["margin"]-2e-4,
        "protected_argmax_unchanged":record["protection"]["argmax_changes"]==0,
        "protected_max_logit_change":record["protection"]["max_logit_change"]<=protocol["gates"]["protected_max_logit_delta_limit"],
        "protected_full_forward_probe":record["protection_full_forward_probe_max_error"]<=2e-4,
        "heldout_mean_nonincrease":record["heldout"]["mean_delta_nll"]<=0.,
        "heldout_worst_quarter_nonincrease":record["heldout"]["worst_quarter_delta_nll"]<=0.,
        "heldout_kl":record["heldout"]["mean_kl"]<=protocol["gates"]["heldout_kl_limit"]}
    record["endpoint_and_protection_pass"]=all(record["gates"][k] for k in list(record["gates"])[:5])
    record["heldout_all_gates_pass"]=all(record["gates"][k] for k in list(record["gates"])[5:])
    assert observed["backbone_calls"]==count["backbone_calls"]
    assert observed["input_tokens"]==count["input_tokens"]
    assert observed["full_model_calls"]==count["full_model_calls"]
    assert observed["head_module_calls"]+1==count["head_calls"]
    assert observed["head_module_rows"]+len(heldout["hidden"])==count["head_rows"]
    record["independent_parent_functional_head_calls"]=1
    for handle in hooks:handle.remove()
    record["original_public_model_file_unchanged"]=True
    record["wall_seconds_before_final_artifacts"]=time.perf_counter()-started
    record["cpu_seconds_before_final_artifacts"]=time.process_time()-cpu
    record["state"]="completed"

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--out",required=True)
    args=parser.parse_args();out=Path(args.out)
    out.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((Path(__file__).resolve().parent/"PROTOCOL.json").read_text())
    record={"schema":"pft.direct_sequence_boundary.result.v1","state":"started",
            "scope":protocol["scope"],"events":[]}
    success=False
    try:
        run(out,protocol,record);success=True
    except BaseException as exc:
        record["state"]="failed";record["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    write_json(out/"RESULTS.json",record)
    files={p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in out.iterdir() if p.is_file()}
    total=sum(x["bytes"] for x in files.values())
    within_limit=total+4096<=protocol["artifacts"]["limit_bytes"]
    required=set(protocol["artifacts"]["files"])-{"COMPLETION.json"}
    complete=success and within_limit and required.issubset(files)
    write_json(out/"COMPLETION.json",{"schema":"pft.direct_sequence_boundary.completion.v1",
        "compute_succeeded":success,"delivery_complete":complete,"artifact_bytes_before_completion":total,
        "artifact_size_within_limit":within_limit,"completion_size_reserve_bytes":4096,
        "required_files_present":required.issubset(files),"files":files,"test_driven_rerun":False})
    print(json.dumps({"compute_succeeded":success,"delivery_complete":complete,"endpoint_and_protection_pass":record.get("endpoint_and_protection_pass"),"heldout_all_gates_pass":record.get("heldout_all_gates_pass"),"artifact_bytes":total}),flush=True)
    raise SystemExit(0 if complete else 1)
