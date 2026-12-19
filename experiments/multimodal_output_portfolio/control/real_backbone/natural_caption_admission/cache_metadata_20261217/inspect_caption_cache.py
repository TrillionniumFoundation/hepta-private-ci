import os, sys, json, time, re, stat, hashlib, platform, resource
from pathlib import Path
start=time.monotonic()
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(8,9))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
deadline=start+8
keys=("HF_HOME","HF_HUB_CACHE","HUGGINGFACE_HUB_CACHE","TRANSFORMERS_CACHE","XDG_CACHE_HOME","CKPT_ROOT","DATA_ROOT","TORCH_HOME")
config={k:os.environ[k] for k in keys if os.environ.get(k)}
task=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-cloud-v2-20261214-v1")
home=Path.home()
hubs=[]
for k in ("HF_HUB_CACHE","HUGGINGFACE_HUB_CACHE","TRANSFORMERS_CACHE"):
    if k in config: hubs.append(Path(config[k]).expanduser())
if "HF_HOME" in config: hubs.append(Path(config["HF_HOME"]).expanduser()/"hub")
if "XDG_CACHE_HOME" in config: hubs.append(Path(config["XDG_CACHE_HOME"]).expanduser()/"huggingface/hub")
hubs.append(home/".cache/huggingface/hub")
roots=[task]+[Path(config[k]).expanduser() for k in ("CKPT_ROOT","DATA_ROOT") if k in config]
roots=list(dict.fromkeys(roots)); hubs=list(dict.fromkeys(hubs))
report={"schema":"hepta.caption-cache-metadata.v1","scope":"fixed model/data paths only",
        "python":platform.python_version(),"affinity":sorted(os.sched_getaffinity(0)),
        "configured_path_keys":config,"task_root":str(task),"hub_probes":[],"model_directories":[],
        "data_files":[],"errors":[],"limits":{"wall_supervisor_seconds":10,"cpu_seconds":[8,9],"address_space_bytes":256*1024**2},
        "network_calls":0,"model_loaded":False,"credentials_read":False,"weights_hashed":False}
def guard():
    if time.monotonic()>deadline: raise TimeoutError("bounded metadata discovery reached internal deadline")
def info(path):
    guard()
    try:
        st=path.stat()
        if not stat.S_ISREG(st.st_mode): return None
        return {"path":str(path),"bytes":st.st_size,"symlink":path.is_symlink()}
    except FileNotFoundError: return None
    except OSError as e:
        report["errors"].append({"path":str(path),"type":type(e).__name__,"errno":e.errno}); return None
configs={"config.json","config_sentence_transformers.json","modules.json","sentence_bert_config.json",
         "tokenizer_config.json","1_Pooling/config.json","2_Dense/config.json","3_Dense/config.json"}
files=("model.safetensors","2_Dense/model.safetensors","3_Dense/model.safetensors","tokenizer.json","tokenizer.model",
       "tokenizer_config.json","config.json","config_sentence_transformers.json","generation_config.json","modules.json",
       "sentence_bert_config.json","special_tokens_map.json","added_tokens.json","1_Pooling/config.json",
       "2_Dense/config.json","3_Dense/config.json")
allowed_fields=("architectures","model_type","torch_dtype","dtype","hidden_size","num_hidden_layers","num_attention_heads",
                "head_dim","intermediate_size","vocab_size","max_position_embeddings","auto_map","default_prompt_name",
                "prompts","similarity_fn_name","model_max_length","tokenizer_class","padding_side","truncation_side",
                "max_seq_length","do_lower_case","word_embedding_dimension","pooling_mode_cls_token","pooling_mode_mean_tokens",
                "pooling_mode_max_tokens","in_features","out_features","bias","activation_function")
def inspect_model(directory, allowed_root, revision=None):
    guard()
    if not directory.is_dir(): return
    item={"directory":str(directory),"revision":revision,"files":[]}
    for name in files:
        p=directory/name; record=info(p)
        if record is None: continue
        try:
            resolved=p.resolve(strict=True)
            if not resolved.is_relative_to(allowed_root.resolve()):
                record["content_skipped"]="outside selected cache root"; item["files"].append(record); continue
            if re.fullmatch("[0-9a-f]{64}",resolved.name):
                record["cache_filename_sha256_hint"]=resolved.name
                record["hint_verified_from_file_bytes"]=False
            if name in configs and record["bytes"]<=2*1024**2:
                guard(); raw=resolved.read_bytes()
                if len(raw)!=record["bytes"]: raise ValueError("file changed during metadata read")
                value=json.loads(raw)
                record["sha256"]=hashlib.sha256(raw).hexdigest()
                if name=="modules.json" and isinstance(value,list):
                    record["modules"]=[{k:r[k] for k in ("idx","name","path","type") if k in r}
                                       for r in value[:16] if isinstance(r,dict)]
                    record["module_count"]=len(value)
                elif isinstance(value,dict):
                    record["selected_config"]={k:value[k] for k in allowed_fields if k in value}
        except (OSError,ValueError) as e:
            record["metadata_error"]={"type":type(e).__name__,"message":str(e)[:180]}
        item["files"].append(record)
    report["model_directories"].append(item)
try:
    for hub in hubs:
        guard(); model=hub/"models--google--embeddinggemma-300m"
        probe={"hub":str(hub),"model_path":str(model),"exists":model.is_dir(),"snapshots_examined":[]}
        if model.is_dir():
            ref=model/"refs/main"; revisions=[]
            if ref.is_file() and ref.stat().st_size<=256:
                value=ref.read_text().strip()
                if re.fullmatch("[0-9a-f]{40}",value): revisions.append(value); probe["main_revision"]=value
            snaps=model/"snapshots"
            entries=sorted(p.name for p in snaps.iterdir() if p.is_dir() and re.fullmatch("[0-9a-f]{40}",p.name)) if snaps.is_dir() else []
            revisions=list(dict.fromkeys(revisions+["57c266a740f537b4dc058e1b0cda161fd15afa75"]+entries))[:8]
            probe["available_snapshot_count"]=len(entries); probe["snapshot_scan_limited"]=len(entries)>8
            for rev in revisions:
                if (snaps/rev).is_dir(): inspect_model(snaps/rev,hub,rev); probe["snapshots_examined"].append(rev)
        report["hub_probes"].append(probe)
    relevant=re.compile("embeddinggemma|flowbind|asset|checkpoint|cache|coco|annotation|stats|muni|data",re.I)
    task_dirs=[task]; frontier=[task]
    for depth in range(2):
        nxt=[]
        for directory in frontier:
            guard()
            if not directory.is_dir(): continue
            seen=0
            for child in directory.iterdir():
                guard(); seen+=1
                if seen>64: report["errors"].append({"path":str(directory),"type":"entry_limit_64"}); break
                if child.is_dir() and not child.is_symlink() and relevant.search(child.name):
                    nxt.append(child)
        task_dirs.extend(nxt); frontier=nxt
    bases=list(dict.fromkeys(roots+task_dirs))
    relatives=("","annotations","coco/annotations","coco2017/annotations","image_text_audio_raw/coco_val2014",
               "coco_val2014","assets/image_text_audio/stats","stats")
    names=("gemmae_text_mean.pt","gemmae_text_std.pt","captions_val2017.json","instances_val2017.json",
           "annotations_trainval2017.zip","captions_val2014.json","instances_val2014.json")
    seen_files=set(); seen_models=set()
    for base in bases:
        for sub in ("embeddinggemma-300m","flowbind/embeddinggemma-300m"):
            p=base/sub
            if str(p) not in seen_models and p.is_dir(): inspect_model(p,base); seen_models.add(str(p))
        for sub in relatives:
            for name in names:
                p=base/sub/name
                if str(p) in seen_files: continue
                seen_files.add(str(p)); record=info(p)
                if record is not None: report["data_files"].append(record)
    report["searched_task_directories"]=[str(p) for p in task_dirs]
    report["data_candidate_paths_checked"]=len(seen_files)
    report["status"]="completed"
except BaseException as e:
    report["status"]="partial"
    report["terminal_error"]={"type":type(e).__name__,"message":str(e)[:180]}
report["elapsed_seconds"]=time.monotonic()-start
print(json.dumps(report,separators=(",",":"),allow_nan=False))
