"""Bounded fixed public patch replay; result is not a full-paper qualification."""
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import urllib.request

HERE=Path(__file__).resolve().parent
START=time.monotonic()
OUT=Path(sys.argv[2])
INPUT=Path(sys.argv[3])
OUT.mkdir(mode=0o700,exist_ok=True)
INPUT.mkdir(mode=0o700,exist_ok=False)
sha=lambda raw:hashlib.sha256(raw).hexdigest()
WORK=dict(logits_batch_attempted=0,logits_batch_completed=0,jet_rows_attempted=0,jet_rows_completed=0,
          generator_calls=0,neural_gradients=0,optimizer_calls=0,parameter_state_loads=0,body_module_attempted=0,body_module_completed=0,
          classifier_module_attempted=0,classifier_module_completed=0)
LEDGER=[]
P=None


def save(name,raw):
    with (OUT/name).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return dict(bytes=len(raw),sha256=sha(raw))


def record(name,value):
    return save(name,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())


def checkpoint(event):
    entry=dict(event=event,work=dict(WORK),cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-START)
    raw=(json.dumps(entry,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    with (OUT/"PREFIX.jsonl").open("ab") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    LEDGER.append(entry)


def budget():
    if time.process_time()>P["limits"]["science_cpu_seconds"] or time.monotonic()-START>P["limits"]["science_wall_seconds"]:
        raise TimeoutError("frozen whole scientific process budget")


def verify():
    raw=(HERE/"PROTOCOL.json").read_bytes()
    if sha(raw)!=sys.argv[1]:raise ValueError("fixed protocol byte identity")
    p=json.loads(raw)
    if p["status"]!="FROZEN_ONE_PUBLIC_REPLAY":raise ValueError("public replay remains DRAFT")
    for name,expected in p["source_files"].items():
        if sha((HERE/name).read_bytes())!=expected:raise ValueError("source identity: "+name)
    if sha((HERE/"AUTHOR_SOURCES.json").read_bytes())!=p["author_sources_file_sha256"]:
        raise ValueError("complete author import source manifest")
    return p


def download_checkpoint(item,transfer,opener):
    import urllib.parse
    parsed=urllib.parse.urlsplit(item["url"])
    if parsed.scheme!="https" or parsed.hostname!="portal.nersc.gov" or parsed.query or parsed.fragment:
        raise ValueError("frozen direct checkpoint URL")
    transfer.check(item["bytes"]+1)
    row=dict(kind="complete_checkpoint",requested=item["bytes"],received=0,completed=False)
    transfer.events.append(row);transfer.requests+=1
    target=INPUT/item["output"];partial=INPUT/(item["output"]+".partial")
    digest=hashlib.sha256()
    with partial.open("xb") as stream:
        try:
            request=urllib.request.Request(item["url"],headers={"Accept-Encoding":"identity"})
            with opener.open(request,timeout=min(30,transfer.remaining())) as response:
                row["http_status"]=response.status
                if response.status!=200 or response.headers.get("Content-Encoding","identity")!="identity":
                    raise ValueError("complete checkpoint HTTP response")
                length=response.headers.get("Content-Length")
                if length is not None and length!=str(item["bytes"]):raise ValueError("checkpoint advertised extent")
                while True:
                    transfer.check();budget()
                    data=response.read(min(1<<20,item["bytes"]-row["received"]+1))
                    if not data:break
                    row["received"]+=len(data);transfer.received+=len(data)
                    if row["received"]>item["bytes"]:raise ValueError("complete checkpoint overrun")
                    stream.write(data);digest.update(data)
        finally:stream.flush();os.fsync(stream.fileno())
    if row["received"]!=item["bytes"] or digest.hexdigest()!=item["sha256"]:
        raise ValueError("complete checkpoint hash/size")
    os.link(partial,target);partial.unlink()
    row["completed"]=True
    return dict(bytes=row["received"],sha256=digest.hexdigest())


def installed_sources():
    rows=json.loads((HERE/"AUTHOR_SOURCES.json").read_bytes())["files"]
    result=[]
    for row in rows:
        module_name=row["path"][4:-3].replace("/",".")
        if module_name.endswith(".__init__"):module_name=module_name[:-9]
        module=importlib.import_module(module_name)
        raw=Path(module.__file__).read_bytes()
        if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"]:
            raise ValueError("installed author source differs: "+module_name)
        result.append(dict(module=module_name,bytes=len(raw),sha256=sha(raw)))
    import omnilearned._version as version
    result.append(dict(module="omnilearned._version",generated_by_original_hatch_build=True,
                       sha256=sha(Path(version.__file__).read_bytes())))
    return result


def state_digest(state):
    digest=hashlib.sha256()
    for name,value in sorted(state.items()):
        raw=value.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
        meta=json.dumps([name,str(value.dtype),list(value.shape)],separators=(",",":")).encode()
        digest.update(len(meta).to_bytes(8,"little"));digest.update(meta)
        digest.update(len(raw).to_bytes(8,"little"));digest.update(raw)
    return digest.hexdigest()


def one_condition(ad,core,arm,kind,raw,indices):
    batches=[]
    for start in range(0,len(indices),32):
        budget()
        chosen=indices[start:start+32]
        WORK["logits_batch_attempted"]+=1;WORK["jet_rows_attempted"]+=len(chosen)
        checkpoint(dict(stage="FORWARD_STARTED",arm=arm,variant=kind,start=start,rows=len(chosen)))
        output=core.logits(ad,raw[chosen],batch=32)
        if output.shape!=(len(chosen),210) or output.dtype!=np.float64 or not np.isfinite(output).all():
            raise ValueError("complete original logits shape/dtype/finite")
        name=f"{arm}_{kind}_{start:04d}.npy"
        import io
        buffer=io.BytesIO();np.save(buffer,output,allow_pickle=False)
        pin=save(name,buffer.getvalue())
        WORK["logits_batch_completed"]+=1;WORK["jet_rows_completed"]+=len(chosen)
        checkpoint(dict(stage="FORWARD_COMPLETED_AND_FSYNCED",arm=arm,variant=kind,start=start,output=pin))
        batches.append(output)
    return np.concatenate(batches)


result=dict(schema="hepta-public-wsp-fixed-patch-replay-v1",complete=False,scope="Fixed640 historical test jets; one soft perturbation; no full gates or agent rediscovery",work=WORK)
ad=original=None
transfer=None
actual_calls=[0,0]
try:
    P=verify()
    for name,value in P["environment"].items():
        if os.environ.get(name)!=value:raise ValueError("frozen environment: "+name)
    resource.setrlimit(resource.RLIMIT_CPU,(P["limits"]["science_cpu_seconds"],P["limits"]["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(P["limits"]["file_bytes"],P["limits"]["file_bytes"]))
    resource.setrlimit(resource.RLIMIT_AS,(P["limits"]["address_space_bytes"],P["limits"]["address_space_bytes"]))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def resource_signal(*_):
        raise TimeoutError("original scientific CPU or wall limit")
    signal.signal(signal.SIGALRM,resource_signal)
    signal.signal(signal.SIGXCPU,resource_signal)
    signal.setitimer(signal.ITIMER_REAL,max(.001,P["limits"]["science_wall_seconds"]-(time.monotonic()-START)))
    checkpoint("SOURCE_BOUND_BEFORE_DOWNLOAD")
    sys.path.insert(0,str(HERE.parent/"wsp_physics_public_transfer_20261130"))
    from range_zip import Archive,Budget,Ranges,NoRedirect
    transfer=Budget(P["limits"]["download_body_bytes"],P["limits"]["download_requests"],P["limits"]["download_wall_seconds"])
    sources={}
    for archive in P["archives"]:
        source=Ranges(archive["url"],archive["bytes"],transfer)
        reader=Archive(source)
        try:
            for member in archive["members"]:
                budget()
                sources[member["output"]]=reader.save(member["path"],member["sha256"],INPUT,member["output"],member.get("bytes"))
                checkpoint(dict(stage="COMPLETE_MEMBER_STAGED",name=member["output"],identity=sources[member["output"]]))
        finally:reader.zip.close()
    sources[P["checkpoint"]["output"]]=download_checkpoint(P["checkpoint"],transfer,urllib.request.build_opener(NoRedirect()))
    result["input_objects"]=sources
    record("INPUTS.json",dict(objects=sources,transfer=dict(received=transfer.received,requests=transfer.requests,events=transfer.events)))
    import numpy as np
    import torch
    if sys.version_info[:2]!=(3,10) or np.__version__!=P["numerics"]["numpy"] or torch.__version__!=P["numerics"]["torch"]:
        raise ValueError("frozen Python/NumPy/CPU-PyTorch profile")
    for name in ["einops","scipy","torchdiffeq"]:
        if importlib.metadata.version(name)!=P["numerics"][name]:raise ValueError("frozen package "+name)
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    if torch.cuda.is_available():raise ValueError("fixed CPU replay only")
    result["installed_author_sources"]=installed_sources()
    result["numeric_environment"]=dict(python=sys.version,torch=torch.__version__,numpy=np.__version__,
        affinity=sorted(os.sched_getaffinity(0)),torch_config=torch.__config__.show(),
        torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
        python_elf_sha256=sha(Path(sys.executable).resolve().read_bytes()),
        numpy_extension_sha256=sha(Path(np._core._multiarray_umath.__file__).read_bytes()),
        cuda_author_bit_parity_claim=False)
    from softrepair import core
    labels=np.load(INPUT/"labels.npy",allow_pickle=False)
    clean=np.load(INPUT/"clean.npy",mmap_mode="r",allow_pickle=False)
    soft=np.load(INPUT/"soft1e-3.npy",mmap_mode="r",allow_pickle=False)
    ok=np.load(INPUT/"soft1e-3.ok.npy",allow_pickle=False)
    if (clean.shape!=(20480,150,9) or soft.shape!=clean.shape or clean.dtype!=np.float32 or soft.dtype!=np.float32
            or labels.shape!=(20480,) or labels.dtype.kind not in "iu" or ok.shape!=(20480,) or ok.dtype!=np.bool_):
        raise ValueError("complete original prepared data layout")
    if not np.array_equal(labels,np.repeat(np.arange(2,12),2048)):raise ValueError("original class block layout")
    indices=np.concatenate([np.arange(i*2048,i*2048+64) for i in range(10)])
    result["selection"]=dict(P["selection"],indices=indices.tolist(),labels_sha256=sha(labels[indices].tobytes()),
        clean_selected_sha256=sha(np.asarray(clean[indices]).tobytes()),soft_selected_sha256=sha(np.asarray(soft[indices]).tobytes()),
        selected_valid_perturbations=int(ok[indices].sum()),meta=json.loads((INPUT/"meta.json").read_bytes()))
    torch.manual_seed(0)
    from softrepair.adapters.omnilearned import OmniLearnedAdapter
    ad=OmniLearnedAdapter(INPUT/P["checkpoint"]["output"],device="cpu",weights="trained",compute_checksum=True)
    original=core.original_state(ad);original_sha=state_digest(original)
    result["checkpoint_identity"]=dict(config=ad.checkpoint_identity().config,assumed_arguments=ad.checkpoint_identity().assumed_arguments,sha256=ad.checkpoint_identity().sha256)
    if any(p.requires_grad for p in ad.model.parameters()):raise ValueError("original adapter must freeze every parameter")
    candidate=core.load_candidate(INPUT/"edit_large.npz",original)
    result["original_state_sha256"]=original_sha;result["candidate_state_sha256"]=state_digest(candidate)
    parameter_names=set(dict(ad.model.named_parameters()))
    changes=[]
    for name,left in original.items():
        right=candidate[name]
        width=left.element_size()
        a=left.contiguous().reshape(-1).view(torch.uint8).numpy().reshape(-1,width)
        b=right.contiguous().reshape(-1).view(torch.uint8).numpy().reshape(-1,width)
        count=int(np.any(a!=b,axis=1).sum())
        if count:
            delta=right.double()-left.double()
            changes.append(dict(name=name,is_parameter=name in parameter_names,shape=list(left.shape),dtype=str(left.dtype),bitwise_changed=count,
                l2=float(torch.linalg.vector_norm(delta)),max_absolute=float(delta.abs().max())))
    result["changed_tensors"]=changes;result["changed_parameter_words"]=sum(a["bitwise_changed"] for a in changes if a["is_parameter"])
    result["state_words"]=sum(t.numel() for t in original.values())
    result["parameter_words"]=sum(t.numel() for t in ad.model.parameters())
    record("MODEL_AUDIT.json",{k:result[k] for k in ["checkpoint_identity","original_state_sha256","candidate_state_sha256","changed_tensors","changed_parameter_words","parameter_words","state_words"]})
    def module_observers(name):
        def before(*_):
            WORK[name+"_module_attempted"]+=1
            if torch.is_grad_enabled():raise ValueError("unexpected module gradients")
        def after(*_):WORK[name+"_module_completed"]+=1
        return before,after
    for name in ["body","classifier"]:
        before,after=module_observers(name)
        getattr(ad.model,name).register_forward_pre_hook(before)
        getattr(ad.model,name).register_forward_hook(after)
    if ad.model.generator is not None:
        def forbid_generator(*_):
            WORK["generator_calls"]+=1
            raise ValueError("fixed replay excludes generator forward")
        ad.model.generator.register_forward_pre_hook(forbid_generator)
    rng_before=torch.get_rng_state().clone()
    original_forward=ad.forward
    def observed_forward(*args,**kwargs):
        if torch.is_grad_enabled():raise ValueError("classifier called with gradients")
        actual_calls[0]+=1
        value=original_forward(*args,**kwargs)
        actual_calls[1]+=1
        return value
    ad.forward=observed_forward
    metrics={}
    outputs={}
    for arm in P["selection"]["arms"]:
        if arm=="AUTHOR_EDIT":
            core.set_state(ad,candidate);WORK["parameter_state_loads"]+=1
            if state_digest(ad.model.state_dict())!=result["candidate_state_sha256"]:raise ValueError("full replacement state differs")
            checkpoint("AUTHOR_COMPLETE_REPLACEMENT_STATE_INSTALLED")
        y0=one_condition(ad,core,arm,"clean",clean,indices)
        yp=one_condition(ad,core,arm,"soft1e-3",soft,indices)
        metric=core.clean_metrics(y0,labels[indices])
        if not metric["spread"]>0:raise ValueError("nonzero clean spread")
        metrics[arm]=dict(clean=metric,soft=core.irc_metrics(y0,yp,ok[indices],metric["spread"],labels[indices]))
        outputs[arm]=(y0,yp)
        record(arm+"_METRICS.json",metrics[arm])
    if actual_calls!=[80,80] or WORK["logits_batch_completed"]!=80 or WORK["jet_rows_completed"]!=2560:
        raise ValueError("fixed complete call/row accounting")
    if any(WORK[name+"_module_"+kind]!=80 for name in ["body","classifier"] for kind in ["attempted","completed"]):
        raise ValueError("actual module forward accounting")
    if not torch.equal(rng_before,torch.get_rng_state()):raise ValueError("classification changed global RNG")
    a,b=metrics["ORIGINAL"],metrics["AUTHOR_EDIT"]
    result["metrics"]=metrics
    result["paired_summary"]=dict(soft_response_ratio=b["soft"]["r"]/a["soft"]["r"],
        accuracy_delta=b["clean"]["acc"]-a["clean"]["acc"],nll_delta=b["clean"]["nll"]-a["clean"]["nll"],
        clean_spread_ratio=b["clean"]["spread"]/a["clean"]["spread"],
        max_class_accuracy_drop=max(a["clean"]["acc_per_class"][str(k)]-b["clean"]["acc_per_class"][str(k)] for k in range(2,12)),
        clean_centered_drift=float(np.linalg.norm(core.centred10(outputs["AUTHOR_EDIT"][0])-core.centred10(outputs["ORIGINAL"][0]),axis=1).mean()/a["clean"]["spread"]))
    result["classification_rng_unchanged"]=True
    if verify()!=P:raise ValueError("source/protocol changed during the one attempt")
    result["provisional_science_complete"]=True
except BaseException:
    result["error"]=traceback.format_exc()
finally:
    if original is not None and ad is not None:
        try:
            from softrepair import core
            core.set_state(ad,original);WORK["parameter_state_loads"]+=1
            result["restored_complete_original_state"]=state_digest(ad.model.state_dict())==result["original_state_sha256"]
        except BaseException:result["rollback_error"]=traceback.format_exc()
    if transfer is not None:
        result["transfer"]=dict(received=transfer.received,requests=transfer.requests,events=transfer.events)
    result["actual_adapter_forward_calls"]=actual_calls
    result["cpu_seconds_before_final_serialization"]=time.process_time()
    result["wall_seconds_before_final_serialization"]=time.monotonic()-START
    result["complete"]=bool(result.get("provisional_science_complete") and result.get("restored_complete_original_state")
        and not result.get("error") and not result.get("rollback_error"))
    result["full_paper_qualification"]=False
    result["fresh_holdout_claim"]=False
    result["agent_rediscovery"]=False
    result["hepta_quality_claim"]=False
    result["source_protocol_sha256"]=sys.argv[1]
    record("RESULT.json",result)
if not result["complete"]:raise SystemExit(1)
budget()
