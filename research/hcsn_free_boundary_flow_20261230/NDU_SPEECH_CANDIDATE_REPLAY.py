#!/usr/bin/env python3
"""Prepared real-model candidate replay. No fitting or production adoption."""
import argparse,copy,hashlib,io,json,math,os,resource,struct,sys,time
from pathlib import Path
from datetime import datetime,timezone
COMMIT="82655405824dbd8bd56d55fd86ae0d11ae35d849"
SCOPE="research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1"
GRAD="research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
RP=(391831,"d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080")
NP=(2283,"8d379f01ea8d583778cf66f953103c8a9ee484a66987f0ab1bed3d028f7d2afe")
MP=(90792,"c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b")
FP=(8463,"d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee")
CP=(2842143,"712e4f2632e4a0efa78ad1b3cf5f2d199baaaff5ddf7a43e20872db5f48701ed")
CACHE=(14825568,"107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c")
CM=(45980,"9b986220869f21e3cbdda99636c55c928f42d582808f363cda7a1883c6c3b9da")
ATOL=1e-12
OTOL=2e-12
MARGIN=8e-12
KEYS=("speech.decoder.2.weight","speech.decoder.2.bias")
REPORT=dict(schema="hepta.wsp.real-candidate-replay.v1",status="STARTED",stage="parse",
 forward_attempts=0,forward_completed=0,backward_calls=0,optimization_steps=0,
 source_checkpoint_written=False,production_model_replaced=False,
 candidate_checkpoint_files_written=0,NDU_root_calls=0,NDU_scalar_iterations=0)
ALIASES={}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def exact(path,size,digest,label,maximum=32*1024*1024):
    need(type(size) is int and 0<size<=maximum,"bounded: "+label)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size==size,"regular: "+label)
    raw=path.read_bytes()
    need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,"identity: "+label)
    return raw
def identity(t):
    raw=t.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return dict(shape=list(t.shape),dtype=str(t.dtype),device=str(t.device),sha256=hashlib.sha256(raw).hexdigest())
def identities(payload):
    out={}
    need(set(payload["models"])=={"image","speech"},"two modalities")
    for kind in ("image","speech"):
        own=payload["models"][kind]
        need(own["head"] is None and len(own["model"])==22,"original model schema")
        for name,t in own["model"].items():
            need(type(t) is torch.Tensor and t.dtype==torch.float64 and t.device.type=="cpu" and bool(torch.isfinite(t).all()),"finite parameter")
            out[kind+"."+name]=identity(t)
    return out
def write_new(path,raw):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

def main():
    ap=argparse.ArgumentParser()
    for n in ("repo-root","freeze-file","inputs-root","results-root","cache-root","candidate-npz","candidate-meta","output-root","protocol-sha256"):
        ap.add_argument("--"+n,required=True)
    for n in ("candidate-npz-size","candidate-meta-size"): ap.add_argument("--"+n,type=int,required=True)
    for n in ("candidate-npz-sha256","candidate-meta-sha256"): ap.add_argument("--"+n,required=True)
    ap.add_argument("--arm",choices=("ridge","gd"),required=True)
    a=ap.parse_args(); started,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    repo,inputs,results,cache_root,dest=[Path(x).absolute() for x in
        (a.repo_root,a.inputs_root,a.results_root,a.cache_root,a.output_root)]
    for root in (repo,inputs,results,cache_root):
        need(root.resolve()==root and root.is_dir(),"declared root")
    need(not dest.exists() and dest.parent.is_dir() and dest.parent.resolve()==dest.parent,"new private output directory")
    need(not any(dest==r or r in dest.parents for r in (repo,inputs,results)),"output outside original sources/data/results")
    ALIASES.update({str(repo):"FROZEN_REPO",str(inputs):"FROZEN_INPUTS",str(results):"FROZEN_RESULTS",
                   str(cache_root):"BASE_FEATURE_CACHE",str(dest):"CANDIDATE_REPLAY_OUTPUT"})
    REPORT.update(arm=a.arm,protocol_sha256=a.protocol_sha256,stage="identities")
    result=json.loads(exact(results/"RESULT.json",*RP,"original RESULT"))
    norm=json.loads(exact(results/"NORMALIZED_INPUT_IDENTITIES.json",*NP,"normalized identities"))
    im=json.loads(exact(inputs/"INPUT_MANIFEST.json",*MP,"input manifest"))
    freeze=json.loads(exact(Path(a.freeze_file),*FP,"source freeze"))
    source_paths=set()
    for row in freeze["files"]:
        name=row["relative_path"]; rel=Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts and str(rel)==name and name not in source_paths,"source relative path")
        exact(repo/rel,row["bytes"],row["sha256"],name,262144); source_paths.add(name)
    need(len(source_paths)==33,"all frozen sources")
    arm=next(x for x in result["arms"] if x["arm"]=="original_ndu")
    parent_raw=exact(results/"private"/"CURRENT.original_ndu.pt",*CP,"original CURRENT")
    cache_raw=exact(cache_root/"cache.npz",*CACHE,"base cache")
    cache_manifest=json.loads(exact(cache_root/"manifest.json",*CM,"base cache manifest"))
    candidate_raw=exact(Path(a.candidate_npz),a.candidate_npz_size,a.candidate_npz_sha256,"candidate NPZ")
    meta=json.loads(exact(Path(a.candidate_meta),a.candidate_meta_size,a.candidate_meta_sha256,"candidate metadata"))
    ALIASES[str(Path(a.candidate_npz).parent)]="CANDIDATE_SOURCE"
    REPORT.update(parent_checkpoint_sha256=CP[1],cache_sha256=CACHE[1],cache_manifest_sha256=CM[1],
        candidate_npz_sha256=a.candidate_npz_sha256,candidate_metadata_sha256=a.candidate_meta_sha256,
        source_commit=COMMIT,source_freeze_sha256=FP[1],original_result_sha256=RP[1])
    payloads={}
    for name in ["speech.pt","speech.config.json"]+[f"speech.{s}.{suffix}" for s in ("train","validation","test") for suffix in ("s16le","valid.u32le")]:
        pin=im["files"][name]; payloads[name]=exact(inputs/name,pin["bytes"],pin["sha256"],name)
    REPORT["stage"]="safe_load_and_patch"
    global torch,np
    import torch
    import numpy as np
    need(str(torch.__version__)=="2.9.1+cpu" and sys.version.split()[0]=="3.12.3" and torch.version.cuda is None,"original runtime")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    parent=torch.load(io.BytesIO(parent_raw),weights_only=True,map_location="cpu")
    need(set(parent)=={"models","accepted_steps","generation"} and parent["accepted_steps"]==6,"parent CURRENT schema")
    parent_ids=identities(parent)
    need(parent_ids==arm["final_parameter_identities"],"44 parent identities")

    expected_arrays={"W","b"}|{f"{s}_{kind}" for s in ("train","val","test") for kind in ("prediction","mse")}
    with np.load(io.BytesIO(candidate_raw),allow_pickle=False) as z:
        need(set(z.files)==expected_arrays,"eight candidate arrays")
        candidate_arrays={k:z[k].copy(order="C") for k in z.files}
    for key,value in candidate_arrays.items():
        shape=(4096,64) if key=="W" else (4096,) if key=="b" else (64,4096) if key.endswith("_prediction") else (64,)
        need(value.dtype==np.float64 and value.shape==shape and bool(np.isfinite(value).all()),"finite fixed-shape candidate array")
    with np.load(io.BytesIO(cache_raw),allow_pickle=False) as z:
        need(set(z.files)==set(cache_manifest["arrays"]),"base cache keys")
        base_H={s:z[s+"_H"].copy(order="C") for s in ("train","val","test")}
    verify_metadata(meta,a,parent,cache_manifest,candidate_arrays)
    candidate=copy.deepcopy(parent)
    own=candidate["models"]["speech"]["model"]
    own["decoder.2.weight"]=torch.from_numpy(candidate_arrays["W"].copy())
    own["decoder.2.bias"]=torch.from_numpy(candidate_arrays["b"].copy())
    candidate_ids=identities(candidate)
    need(set(candidate_ids)==set(parent_ids),"candidate parameter registry")
    need(all(candidate_ids[k]==parent_ids[k] for k in parent_ids if k not in KEYS),"all other 42 parameters unchanged")
    changed={k:int(torch.count_nonzero(own[k.split(".",1)[1]]!=parent["models"]["speech"]["model"][k.split(".",1)[1]]))
             for k in KEYS}
    is_edit=any(candidate_ids[k]!=parent_ids[k] for k in KEYS)
    need(is_edit==REPORT["runner_reported_nonzero_edit"],"candidate selection edit status")
    REPORT["candidate_parameter_tensor_assignments"]=2
    if is_edit:
        candidate["generation"]=hashlib.sha256(json.dumps(dict(parent_checkpoint_sha256=CP[1],
            protocol_sha256=a.protocol_sha256,arm=a.arm,parameter_identities=candidate_ids),
            sort_keys=True,separators=(",",":")).encode()).hexdigest()
    stream=io.BytesIO(); torch.save(candidate,stream); checkpoint_raw=stream.getvalue()
    restored=torch.load(io.BytesIO(checkpoint_raw),weights_only=True,map_location="cpu")
    need(identities(restored)==candidate_ids,"serialized candidate roundtrip")
    REPORT.update(changed_elements=changed,nonzero_edit=is_edit,unchanged_other_parameter_tensors=42,
        parent_generation=parent["generation"],candidate_generation=candidate["generation"],
        accepted_steps_in_checkpoint_are_inherited_parent_history=True)
    sys.path[:0]=[str(repo/SCOPE),str(repo/GRAD)]
    import model_data,training_models,training_law,training_implicit_ndu
    modules,types=model_data.module_types(repo)
    with torch.random.fork_rng(devices=[]):
        model,_=model_data.construct("speech",dict(payloads=payloads),modules,types)
        predictor=training_models.Predictor("speech","original",model)
        model.load_state_dict(restored["models"]["speech"]["model"],strict=True); model.eval()
    actual_ids={k:identity(v) for k,v in predictor.parameters().items()}
    need(actual_ids=={k:v for k,v in candidate_ids.items() if k.startswith("speech.")},"restored exact candidate")
    split_reports=[]

    for split,alias in (("train","train"),("validation","val"),("test","test")):
        REPORT["stage"]="replay_"+split
        target=torch.frombuffer(bytearray(payloads[f"speech.{split}.s16le"]),dtype=torch.int16).reshape(64,4096).float().div(32768).double()
        lengths=torch.tensor(struct.unpack("<64I",payloads[f"speech.{split}.valid.u32le"]),dtype=torch.int64)
        need(identity(target)==norm[split]["speech.target"] and identity(lengths)==norm[split]["speech.lengths"],"original split identity")
        rows=list(range(64)) if split!="train" else [b*64+i for b in range(4) for i in range(16)]
        need(im["speech"]["split_records"][split]["source_rows"]==rows,"original row order")
        need(bool(((lengths>0)&(lengths<=4096)).all()),"valid lengths")
        mask=torch.arange(4096)[None,:]<lengths[:,None]
        need(bool((target[~mask]==0).all()),"original padding")
        hidden,zs,outputs=[],[],[]
        def before(module,args): hidden.append(args[0].detach().clone())
        def after(module,args,out): zs.append(out.detach().clone())
        h1=model.decoder[2].register_forward_pre_hook(before)
        h2=model.decoder[2].register_forward_hook(after)
        t0=time.monotonic()
        try:
            with torch.no_grad():
                for start in range(0,64,8):
                    REPORT["forward_attempts"]+=1
                    out=predictor.forward(target[start:start+8],lengths[start:start+8],candidate["generation"])
                    REPORT["forward_completed"]+=1
                    outputs.append(out.detach().clone())
        finally:
            h1.remove(); h2.remove()
        H,Z,pred=torch.cat(hidden),torch.cat(zs),torch.cat(outputs)
        need(H.shape==(64,64) and Z.shape==pred.shape==(64,4096),"captured candidate shapes")
        need(torch.equal(H,torch.from_numpy(base_H[alias])),"unchanged exact hidden features")
        need(bool(torch.isfinite(pred).all()) and bool(torch.isfinite(Z).all()),"finite real candidate outputs")
        pred_ref=torch.from_numpy(candidate_arrays[alias+"_prediction"])
        mse_ref=torch.from_numpy(candidate_arrays[alias+"_mse"])
        mse=((pred-target).square()*mask).sum(1)/lengths
        ref_check=((pred_ref-target).square()*mask).sum(1)/lengths
        pred_error=float((pred-pred_ref).abs().max())
        mse_error=float((mse-mse_ref).abs().max())
        ref_mse_error=float((ref_check-mse_ref).abs().max())
        row=dict(split=split,examples=64,batches=8,forward_wall_seconds=time.monotonic()-t0,
            reference_prediction_max_abs_difference=pred_error,reference_mse_max_abs_difference=mse_error,
            cached_prediction_mse_consistency_max_abs_difference=ref_mse_error,
            predeclared_prediction_mse_tolerance=ATOL,comparison_includes_padding=True,
            hidden_features_exact_match=True,preactivation_range=[float(Z.min()),float(Z.max())])
        split_reports.append(row); REPORT["split_records"]=split_reports
        need(pred_error<=ATOL and mse_error<=ATOL and ref_mse_error<=ATOL,"real candidate/cache replay gate")
        if split=="train":
            row["train_valid_slab_max_abs"]=float(Z[mask].abs().max())
            row["train_slab_bound"]=math.log(2)/2-2**-20
            need(row["train_valid_slab_max_abs"]<=row["train_slab_bound"],"real post-cast train slab")
        original=arm["final_train"] if split=="train" else arm["final"][split]
        image_y=torch.tensor(original["content"]["continuation"][:64],dtype=torch.float64)
        summaries=[]
        for speech_loss in (mse,mse_ref):
            y=torch.cat((image_y,-.25-.5*speech_loss))
            trace=training_implicit_ndu.Trace(maximum_calls=1)
            with torch.no_grad():
                u=training_implicit_ndu.ndu_backup(y,torch.zeros_like(y),y.new_tensor(0.),
                    training_law.profile(.1),trace)
                summary=training_law.summary(y,u,.1)
            REPORT["NDU_root_calls"]+=len(trace.records)
            REPORT["NDU_scalar_iterations"]+=sum(x["scalar_iterations"] for x in trace.records)
            summaries.append(summary)
        actual,reference=summaries
        row.update(actual_original_NDU=actual,cached_reference_original_NDU=reference,
            original_F_max_abs_difference=abs(actual["rhs"]-reference["rhs"]),
            original_U_max_abs_difference=abs(actual["value"]-reference["value"]),
            predeclared_objective_tolerance=OTOL)
        need(row["original_F_max_abs_difference"]<=OTOL and row["original_U_max_abs_difference"]<=OTOL,
             "original joint NDU cache replay gate")
        if split=="train":
            row["delta_F_from_parent"]=actual["rhs"]-original["own_objective"]["rhs"]
            row["delta_U_from_parent"]=actual["value"]-original["own_objective"]["value"]
            if is_edit:
                need(row["delta_F_from_parent"]>=MARGIN and row["delta_U_from_parent"]>=0,
                     "nonzero edit failed original training acceptance recheck")

    REPORT["stage"]="write_private_candidate"
    need({k:identity(v) for k,v in predictor.parameters().items()}==
         {k:v for k,v in candidate_ids.items() if k.startswith("speech.")},"replay changed candidate parameters")
    need(exact(results/"private"/"CURRENT.original_ndu.pt",*CP,"unchanged source CURRENT")==parent_raw,
         "source CURRENT unchanged after replay")
    checkpoint_sha=hashlib.sha256(checkpoint_raw).hexdigest()
    sidecar=dict(schema="hepta.wsp.derived-private-checkpoint.v1",arm=a.arm,
        checkpoint=dict(file="candidate.CURRENT.pt",bytes=len(checkpoint_raw),sha256=checkpoint_sha),
        parent_checkpoint=dict(file="CURRENT.original_ndu.pt",bytes=CP[0],sha256=CP[1],
            generation=parent["generation"],accepted_steps=parent["accepted_steps"]),
        candidate_generation=candidate["generation"],generation_rule="parent content plus protocol, method and all parameter identities",
        inherited_accepted_steps_are_parent_training_history=True,
        mutable_parameter_keys=["models.speech.model."+k.split(".",1)[1] for k in KEYS],
        mutable_parameter_identity_keys=list(KEYS),changed_elements=changed,other_42_parameters_unchanged=True,
        parameter_identities=candidate_ids,protocol_sha256=a.protocol_sha256,
        candidate_npz_sha256=a.candidate_npz_sha256,candidate_metadata_sha256=a.candidate_meta_sha256,
        source_commit=COMMIT,source_freeze_sha256=FP[1],cache_sha256=CACHE[1],cache_manifest_sha256=CM[1],
        source_checkpoint_not_written=True,production_adoption=False,split_replay=split_reports)
    sidecar_raw=json.dumps(sidecar,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n"
    dest.mkdir(mode=0o700)
    write_new(dest/"candidate.CURRENT.pt",checkpoint_raw)
    REPORT["candidate_checkpoint_files_written"]=1
    write_new(dest/"candidate.manifest.json",sidecar_raw)
    REPORT.update(status="PASSED_NONZERO_CANDIDATE_REPLAY" if is_edit else "PASSED_PARENT_ZERO_STEP_REPLAY",
        stage="completed",checkpoint=sidecar["checkpoint"],
        checkpoint_manifest=dict(file="candidate.manifest.json",bytes=len(sidecar_raw),sha256=hashlib.sha256(sidecar_raw).hexdigest()),
        private_output_alias="CANDIDATE_REPLAY_OUTPUT",source_checkpoint_unchanged=True,
        candidate_parameters_unchanged_during_replay=True,model_requires_grad_set_preserved=True,
        autograd_mode="torch.no_grad",examples_forwarded=192,batches_forwarded=24,
        explicit_NDU_summary_calls=6,image_forward_calls=0,
        private_tensors_published=False,private_absolute_paths_published=False,
        strict_numerical_budget_proof=False,pristine_holdout=False,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.monotonic()-started,
        created_utc=datetime.now(timezone.utc).isoformat())

def verify_metadata(meta,args,parent,base,arrays):
    need(meta["schema"]=="hepta.wsp.speech-private-candidate.v1" and meta["arm"]==args.arm,"candidate schema/method")
    protocol="45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7"
    need(args.protocol_sha256==protocol,"approved frozen protocol")
    p=meta["provenance"]
    need(p["checkpoint_sha256"]==CP[1] and p["checkpoint_generation"]==parent["generation"],"candidate parent")
    need(p["cache_sha256"]==CACHE[1] and p["cache_manifest_sha256"]==CM[1],"candidate base cache")
    need(p["source_commit"]==COMMIT and p["source_freeze_sha256"]==FP[1]
         and p["prepared_manifest_sha256"]==MP[1] and p["source_result_sha256"]==RP[1],"candidate provenance")
    need(p["theory_protocol_sha256"]==protocol,"candidate protocol")
    objective={"training_implicit_ndu":"b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f",
        "training_cotangents":"5b34805ecb0f59b5dff313c3ac183d7a8d51b65c53b425848ad47bef8f18b205",
        "training_law":"ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f"}
    need(p["original_objective_source_sha256"]==objective,"candidate original objective")
    for split in ("train","val","test"):
        raw=json.dumps(base["support"][split],sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        need(p["support_sha256"][split]==hashlib.sha256(raw).hexdigest(),"candidate stable support")
    need(meta["parameter_keys"]==["models.speech.model."+k.split(".",1)[1] for k in KEYS],"exact two editable keys")
    need(meta["candidate"]["bytes"]==args.candidate_npz_size
         and meta["candidate"]["sha256"]==args.candidate_npz_sha256
         and meta["candidate"]["file"]==Path(args.candidate_npz).name==args.arm+".candidate.npz","candidate serialization")
    need(meta["prediction_includes_padding"] is True and meta["mask_and_order_from_frozen_cache_manifest"] is True
         and meta["production_checkpoint_written"] is False,"candidate reference/adoption boundary")

    need(set(meta["arrays"])==set(arrays),"candidate declared arrays")
    ids={}
    for name,array in arrays.items():
        ids[name]=dict(shape=list(array.shape),dtype=str(array.dtype),bytes=array.nbytes,
            sha256=hashlib.sha256(array.tobytes(order="C")).hexdigest())
        need(ids[name]==meta["arrays"][name],"candidate array identity")
    head={k:ids[k] for k in ("W","b")}
    raw=json.dumps(head,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    need(meta["training_selection"]["parameter_identity"]==dict(arrays=head,sha256=hashlib.sha256(raw).hexdigest()),
         "training-selected head identity")
    state=parent["models"]["speech"]["model"]
    edited=any(ids[k]["sha256"]!=identity(state["decoder.2."+name])["sha256"]
               for k,name in (("W","weight"),("b","bias")))
    need(meta["training_selection"]["retained_nonzero_edit"] is edited,"training zero-step status")
    REPORT["runner_training_selection_status"]=meta["training_selection"]["status"]
    REPORT["runner_reported_nonzero_edit"]=edited
    REPORT["runner_source_sha256"]=p["runner_sha256"]
    REPORT["machine_protocol_sha256"]=p["machine_protocol_sha256"]
    need(p["runner_sha256"]=="78b8b4df185d36c9b7972cd69befaca5809c6ed3487bfeb9cbb586d083312fd1",
         "independently reviewed runner identity")
    need(p["machine_protocol_sha256"]=="d8e3c5002c889a2c29373edc47b57c5140a3ebba9049f33cd9c0d3347c80cb40",
         "independently reviewed machine protocol identity")

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        REPORT["status"]="FAILED_REPLAY_NO_ADOPTION"
        message=str(error)
        for private,alias in ALIASES.items(): message=message.replace(private,alias)
        REPORT["error"]=dict(type=type(error).__name__,message=message[:1200])
        print(json.dumps(REPORT,sort_keys=True,indent=2,allow_nan=False))
        raise SystemExit(1)
    print(json.dumps(REPORT,sort_keys=True,indent=2,allow_nan=False))
