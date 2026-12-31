#!/usr/bin/env python3
"""Frozen original_ndu speech replay and private features. No fitting or edits."""
import argparse,hashlib,io,json,os,resource,struct,sys,time
from pathlib import Path
from datetime import datetime,timezone
COMMIT="82655405824dbd8bd56d55fd86ae0d11ae35d849"
SCOPE="research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1"
GRAD="research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
RP=(391831,"d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080")
NP=(2283,"8d379f01ea8d583778cf66f953103c8a9ee484a66987f0ab1bed3d028f7d2afe")
MP=(90792,"c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b")
FP=(8463,"d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee")
ATOL=1e-12
REPORT=dict(schema="hepta.ndu.speech-feature-cache.v1",status="STARTED",stage="parse",
 arm="original_ndu",predeclared_replay_tolerance=ATOL,forward_attempts=0,forward_completed=0,
 backward_calls=0,optimization_steps=0,parameter_edits=0,image_forward_calls=0,
 solver_calls=0,native_HIA_calls=0,source_checkpoint_overwritten=False)
ALIASES={}
def need(ok,message):
    if not ok: raise ValueError(message)
def exact(path,size,digest,label,maximum=4*1024*1024):
    need(type(size) is int and 0<size<=maximum,"bounded: "+label)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size==size,"regular: "+label)
    raw=path.read_bytes()
    need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,"identity: "+label)
    return raw
def identity(t):
    raw=t.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return dict(shape=list(t.shape),dtype=str(t.dtype),device=str(t.device),sha256=hashlib.sha256(raw).hexdigest())

def main():
    ap=argparse.ArgumentParser()
    for n in ("repo-root","freeze-file","inputs-root","results-root","cache-root"): ap.add_argument("--"+n,required=True)
    a=ap.parse_args()
    started,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))
    repo,inputs,results,dest=[Path(x).absolute() for x in (a.repo_root,a.inputs_root,a.results_root,a.cache_root)]
    for root in (repo,inputs,results): need(root.resolve()==root and root.is_dir(),"declared root")
    need(not dest.exists() and dest.parent.is_dir() and dest.parent.resolve()==dest.parent,"new cache directory")
    ALIASES.update({str(repo):"FROZEN_REPO",str(inputs):"FROZEN_INPUTS",str(results):"FROZEN_RESULTS",str(dest):"SPEECH_CACHE"})
    REPORT["stage"]="identities"
    result=json.loads(exact(results/"RESULT.json",*RP,"RESULT"))
    norm=json.loads(exact(results/"NORMALIZED_INPUT_IDENTITIES.json",*NP,"normalized"))
    manifest=json.loads(exact(inputs/"INPUT_MANIFEST.json",*MP,"input manifest"))
    freeze=json.loads(exact(Path(a.freeze_file),*FP,"source freeze"))
    need(result["status"]=="PASSED_FUNCTIONAL_UPDATE","source execution")
    need(manifest["validation_test_previously_exposed"] is True and manifest["pristine_confirmation"] is False,"exposed data")
    seen={}
    for row in freeze["files"]:
        name=row["relative_path"]; rel=Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts and str(rel)==name and name not in seen,"source path")
        exact(repo/rel,row["bytes"],row["sha256"],name,262144)
        seen[name]={k:row[k] for k in ("bytes","sha256")}
    need(len(seen)==33,"complete frozen sources")
    arm=next(x for x in result["arms"] if x["arm"]=="original_ndu")
    need(arm["architecture"]=="original" and arm["accepted_updates"]==6,"original arm")
    need(arm["final_train"]["reused_last_actual_same_value_generation"] is True and arm["final_train"]["new_forward_for_this_summary"] is False,"same-parent train")
    cp_name="CURRENT.original_ndu.pt"; cp_pin=result["evidence"]["private_files"][cp_name]
    cp_raw=exact(results/"private"/cp_name,cp_pin["bytes"],cp_pin["sha256"],cp_name)
    names=["speech.pt","speech.config.json"]
    for split in ("train","validation","test"): names+=["speech."+split+".s16le","speech."+split+".valid.u32le"]
    payloads,inputs_seen={},[]
    for name in names:
        pin=manifest["files"][name]
        payloads[name]=exact(inputs/name,pin["bytes"],pin["sha256"],name)
        inputs_seen.append(dict(file=name,**pin))
    references={}
    for split in ("validation","test"):
        pin=arm["final"][split]["private_predictions"]["speech"]; name="FINAL.original_ndu.speech."+split+".pt"
        need(pin["file"]==name and {k:pin[k] for k in ("bytes","sha256")}==result["evidence"]["private_files"][name],"reference identity")
        references[split]=(pin,exact(results/"private"/name,pin["bytes"],pin["sha256"],name))
    REPORT.update(source_commit=COMMIT,source_freeze_sha256=FP[1],verified_sources=33,current_checkpoint=dict(file=cp_name,**cp_pin),
      prepared_manifest_sha256=MP[1],selected_input_files=inputs_seen,result_sha256=RP[1],normalized_sha256=NP[1])

    REPORT["stage"]="safe_restore"
    global torch
    import torch
    need(str(torch.__version__)=="2.9.1+cpu" and sys.version.split()[0]=="3.12.3" and torch.version.cuda is None,"original CPU runtime")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    sys.path[:0]=[str(repo/SCOPE),str(repo/GRAD)]
    import model_data,training_models
    modules,types=model_data.module_types(repo)
    current=torch.load(io.BytesIO(cp_raw),weights_only=True,map_location="cpu")
    need(type(current) is dict and set(current)=={"models","accepted_steps","generation"},"CURRENT schema")
    need(current["accepted_steps"]==6 and set(current["models"])=={"image","speech"},"CURRENT step")
    observed={}
    for kind in ("image","speech"):
        own=current["models"][kind]
        need(type(own) is dict and set(own)=={"model","head"} and own["head"] is None and len(own["model"])==22,"original schema")
        for name,t in own["model"].items():
            need(type(t) is torch.Tensor and t.device.type=="cpu" and t.dtype==torch.float64 and bool(torch.isfinite(t).all()),"finite parameter")
            observed[kind+"."+name]=identity(t)
    need(observed==arm["final_parameter_identities"],"all 44 final identities")
    with torch.random.fork_rng(devices=[]):
        model,_=model_data.construct("speech",dict(payloads=payloads),modules,types)
        predictor=training_models.Predictor("speech","original",model)
        model.load_state_dict(current["models"]["speech"]["model"],strict=True)
        model.eval()
    expected={k:v for k,v in observed.items() if k.startswith("speech.")}
    need({k:identity(v) for k,v in predictor.parameters().items()}==expected,"restored exact speech")
    need(model.decoder[2].weight.shape==(4096,64) and model.decoder[2].bias.shape==(4096,),"decoder shape")
    REPORT.update(python_version=sys.version.split()[0],torch_version=str(torch.__version__),
        current_generation=current["generation"],verified_parameter_tensors=44,restored_speech_tensors=22,
        custom_shared_library_required_for_forward=False,
        restored_active_flags={k:p.requires_grad for k,p in model.named_parameters()})
    datasets={}
    for split in ("train","validation","test"):
        target=torch.frombuffer(bytearray(payloads["speech."+split+".s16le"]),dtype=torch.int16).reshape(64,4096).float().div(32768).double()
        lengths=torch.tensor(struct.unpack("<64I",payloads["speech."+split+".valid.u32le"]),dtype=torch.int64)
        rows=list(range(64)) if split!="train" else [b*64+i for b in range(4) for i in range(16)]
        need(manifest["speech"]["split_records"][split]["source_rows"]==rows,"original source rows")
        need(identity(target)==norm[split]["speech.target"]==norm[split]["speech.source"],"target identity")
        need(identity(lengths)==norm[split]["speech.lengths"],"length identity")
        mask=torch.arange(4096)[None,:]<lengths[:,None]
        need(bool(((lengths>0)&(lengths<=4096)).all()) and bool((target[~mask]==0).all()),"lengths and padding")
        datasets[split]=dict(target=target,lengths=lengths,rows=rows,mask=mask)

    cached,passes={},[]
    for split in ("validation","test","train"):
        REPORT["stage"]="forward_"+split
        data=datasets[split]; hidden,zs,outputs=[],[],[]
        ref=None
        if split!="train":
            pin,raw=references[split]
            ref=torch.load(io.BytesIO(raw),weights_only=True,map_location="cpu")
            need(set(ref)=={"reconstruction","per_example_mse","continuation","lengths","rows","generation"} and ref["generation"]==arm["final"][split]["generation"] and ref["rows"]==list(range(64)),"reference schema")
            need(torch.equal(ref["lengths"],data["lengths"]),"reference mask")
        def pre(module,args):
            need(len(args)==1 and args[0].shape[1:]==(64,),"H shape")
            hidden.append(args[0].detach().clone())
        def post(module,args,out):
            need(out.shape[1:]==(4096,),"Z shape")
            zs.append(out.detach().clone())
        h1=model.decoder[2].register_forward_pre_hook(pre)
        h2=model.decoder[2].register_forward_hook(post)
        forward_start=time.monotonic()
        try:
            with torch.no_grad():
                for start in range(0,64,8):
                    REPORT["forward_attempts"]+=1
                    out=predictor.forward(data["target"][start:start+8],data["lengths"][start:start+8],
                        current["generation"] if ref is None else ref["generation"])
                    REPORT["forward_completed"]+=1
                    outputs.append(out.detach().clone())
        finally:
            h1.remove(); h2.remove()
        need(len(hidden)==len(zs)==8,"eight captures per split")
        H,Z,pred=torch.cat(hidden),torch.cat(zs),torch.cat(outputs)
        row=dict(split=split,examples=64,batches=8,forward_wall_seconds=time.monotonic()-forward_start,
                 capture_H_shape=list(H.shape),capture_Z_shape=list(Z.shape))
        if ref is not None:
            error=float((pred-ref["reconstruction"]).abs().max())
            row.update(reference=dict(file=pin["file"],bytes=pin["bytes"],sha256=pin["sha256"]),
                       maximum_absolute_error=error,comparison_includes_padding=True,
                       predeclared_tolerance=ATOL,replay_passed=error<=ATOL)
            passes.append(row); REPORT["split_records"]=passes
            need(error<=ATOL,"reference replay failed; no train cache or fitting")
        else:
            passes.append(row); REPORT["split_records"]=passes
        original_eval=arm["final_train"] if split=="train" else arm["final"][split]
        content=original_eval["content"]
        speech_mse=torch.tensor(content["speech"]["per_example_mse"],dtype=torch.float64)
        actual_mse=((pred-data["target"]).square()*data["mask"]).sum(1)/data["lengths"]
        mse_error=float((actual_mse-speech_mse).abs().max())
        row["speech_mse_difference_from_original"]=mse_error
        need(mse_error<=ATOL,"original same-parent speech MSE mismatch")
        image_mse=torch.tensor(content["image"]["per_example_mse"],dtype=torch.float64)
        cy=torch.tensor(content["continuation"],dtype=torch.float64)
        need(cy.shape==(128,) and torch.equal(cy[:64],-.25-image_mse)
             and torch.equal(cy[64:],-.25-.5*speech_mse),"original paired continuation")
        tensors=dict(H=H,Z=Z,targets=data["target"].clone(),lengths=data["lengths"].clone(),
            original_image_mse=image_mse,original_image_continuation=cy[:64].clone(),
            original_speech_mse=speech_mse,original_speech_continuation=cy[64:].clone())
        need(all(bool(torch.isfinite(t).all()) for t in tensors.values()),"finite cache")
        cached[split]=dict(tensors=tensors,source_rows=data["rows"],
            sample_ids=["speech."+split+".row."+str(x) for x in data["rows"]],
            normalized_input_identities=norm[split],original_own_objective=original_eval["own_objective"],
            original_common_ndu_objective=original_eval["common_ndu_objective"])
        row.update(valid_coordinates=int(data["mask"].sum()),hidden_range=[float(H.min()),float(H.max())],
                   preactivation_range=[float(Z.min()),float(Z.max())],
                   tensor_identities={k:identity(t) for k,t in tensors.items()})

    REPORT["stage"]="freeze_private_cache"
    need({k:identity(v) for k,v in predictor.parameters().items()}==expected,"capture changed parent parameters")
    W,b=model.decoder[2].weight.detach().clone(),model.decoder[2].bias.detach().clone()
    cache=dict(schema="hepta.ndu.original-speech-fixed-feature-cache.v1",arm="original_ndu",
        checkpoint=dict(file=cp_name,**cp_pin),checkpoint_generation=current["generation"],
        source_commit=COMMIT,source_freeze_sha256=FP[1],prepared_manifest_sha256=MP[1],
        result_sha256=RP[1],source_files=seen,original_parameter_identities=observed,
        W=W,b=b,splits=cached,model_configuration=model.configuration,
        profile=dict(batch_size=8,examples_per_split=64,speech_samples=4096,hidden_width=64,
            mask="arange(4096)<lengths",speech_continuation="-.25-.5*MSE",
            image_continuation="-.25-MSE",speech_mse="sum((prediction-target)^2*mask)/lengths",
            image_terms_reused=True,image_forward_calls=0,edit_protocol_not_executed=True))
    stream=io.BytesIO(); torch.save(cache,stream); raw=stream.getvalue()
    dest.mkdir(mode=0o700)
    name="NDU_ORIGINAL_NDU_SPEECH_FEATURES.pt"; path=dest/name
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    digest=hashlib.sha256(raw).hexdigest()
    need(hashlib.sha256(path.read_bytes()).hexdigest()==digest,"private cache readback")
    REPORT.update(status="PASSED_PARENT_REPLAY_AND_PRIVATE_FEATURE_CACHE",stage="completed",
        private_cache=dict(root_alias="NDU_SPEECH_CACHE_V1",file=name,bytes=len(raw),sha256=digest,
            mode=oct(path.stat().st_mode&0o777)),W_identity=identity(W),b_identity=identity(b),
        examples_forwarded=192,batches_forwarded=24,split_records=passes,
        fixed_image_atoms_per_split=64,image_terms_reused_from_same_parent=True,
        requires_grad_set_preserved=True,autograd_mode="torch.no_grad",
        model_parameters_unchanged=True,source_checkpoint_not_written=True,
        exposed_splits=["train","previously_exposed_validation","previously_exposed_test"],
        pristine_confirmation=False,new_edit_or_budget_proof=False,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.monotonic()-started,
        created_utc=datetime.now(timezone.utc).isoformat())

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        REPORT["status"]="FAILED_STOPPED_WITHOUT_RETRY"
        msg=str(error)
        for private,alias in ALIASES.items(): msg=msg.replace(private,alias)
        REPORT["error"]=dict(type=type(error).__name__,message=msg[:1200])
        print(json.dumps(REPORT,sort_keys=True,indent=2,allow_nan=False))
        raise SystemExit(1)
    print(json.dumps(REPORT,sort_keys=True,indent=2,allow_nan=False))
