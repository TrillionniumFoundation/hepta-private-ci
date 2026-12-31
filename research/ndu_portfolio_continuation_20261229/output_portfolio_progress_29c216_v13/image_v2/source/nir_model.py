"""Real frozen-image forward only. Imported solely by the producer entry."""
import io, os, platform, struct, sys, time
from pathlib import Path
import nir_contract as C
import nir_io as I

def assets(source,writer):
    originals={}; descriptors={}
    for kind,description in C.ARCHIVES.items():
        raw,meta=I.read(description["path"],8*1024**2,{k:description[k] for k in ("bytes","sha256")})
        writer.put("assets/"+kind+".zip",raw);descriptors[kind]=meta
        rows=I.parse((source/"inputs"/(kind.upper()+"_MEMBERS.json")).read_bytes())
        originals[kind]=I.zip_members(raw,rows)
    subset=originals["private"]["data/fashion_subset.zip"]
    I.require(I.exact(I.pin(subset),C.SUBSET),"Original subset identity")
    rows=I.parse((source/"inputs/DATASET_MEMBERS.json").read_bytes())
    dataset=I.zip_members(subset,rows)
    selection=I.parse((source/"inputs/REGISTERED_TEST_INPUT.json").read_bytes())
    pixels=dataset["test.images.u8"][:C.N*C.H*C.W]
    labels=dataset["test.labels.u8"][:C.N]
    indices=dataset["test.indices.u32le"][:4*C.N]
    I.require(I.exact(I.pin(pixels),selection["images_u8"]),"Registered first-eight pixels")
    I.require(I.exact(I.pin(labels),selection["labels_u8"]) and I.exact(I.pin(indices),selection["indices_u32le"]),"Registered labels/indices")
    writer.put("INPUT.u8",pixels);writer.put("LABELS.u8",labels);writer.put("OFFICIAL_INDICES.u32le",indices)
    writer.json("ASSET_BEFORE.json",descriptors)
    return originals,dataset,pixels,descriptors

def run(source,writer):
    originals,dataset,pixels,asset_before=assets(source,writer)
    import numpy as np
    import torch
    writer.json("ENVIRONMENT_OBSERVED.json",dict(python=platform.python_version(),torch=str(torch.__version__),numpy=str(np.__version__),
        byteorder=sys.byteorder,executable=sys.executable,physical_executable=str(Path(sys.executable).resolve()),
        torch_imported=True,numpy_imported=True,model_imports_so_far=0,environment_admitted=False))
    I.require(platform.python_version()==C.ENVIRONMENT["python"] and torch.__version__==C.ENVIRONMENT["torch"] and np.__version__==C.ENVIRONMENT["numpy"],"Frozen runtime versions")
    I.require(sys.byteorder=="little","Little-endian runtime")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_default_dtype(torch.float32)
    runtime_paths={"python":str(Path(sys.executable).resolve()),"torch_init":str(Path(torch.__file__).resolve()),
      "numpy_init":str(Path(np.__file__).resolve()),"linear":str(Path(torch.nn.modules.linear.__file__).resolve()),
      "torch_C":str(Path(torch._C.__file__).resolve())}
    runtime_before={k:I.read(v,16*1024**2)[1] for k,v in runtime_paths.items()}
    writer.json("RUNTIME_BEFORE.json",runtime_before)
    repo=source/"frozen_repo"
    sys.path.insert(0,str(repo/C.FROZEN_NATURAL/"image_reconstruction"))
    import image_models as M
    I.require(Path(M.__file__).resolve()==repo/C.FROZEN_NATURAL/"image_reconstruction/image_models.py","Actual image module source")
    I.require(Path(sys.modules["text_models"].__file__).resolve()==repo/C.FROZEN_NATURAL/"text_models.py","Actual loader source")
    types=M.pinned_types(repo)
    config_h=I.parse(originals["public"]["results/hcsn_state.config.json"])
    config_m=I.parse(originals["public"]["results/mlp.config.json"])
    models={}; configuration={};parameter_manifests={}
    for name,kind,config in (("chunk","hcsn_state",config_h),("control","hcsn_state",config_h),("mlp","mlp",config_m)):
        model=M.make_model(kind,types)
        I.require(I.exact(model.configuration,config["model"]),"Original whole architecture")
        checkpoint=originals["private"]["results/"+kind+".pt"]
        I.require(I.exact(I.pin(checkpoint),{k:config["checkpoint"][k] for k in ("bytes","sha256")}),"Exact trained checkpoint")
        state=torch.load(io.BytesIO(checkpoint),map_location="cpu",weights_only=True)
        model.load_state_dict(state,strict=True);model.eval()
        I.require(all(p.dtype==torch.float32 and p.device.type=="cpu" and bool(torch.isfinite(p).all()) for p in model.parameters()),"Finite CPU F32 trained weights")
        models[name]=model;configuration[name]=config
        parameter_manifests[name]=M.parameter_manifest(model)
    writer.json("MODELS.json",dict(configuration=configuration,parameter_manifests=parameter_manifests,
       hcsn_type_loads=1,model_instances=3,checkpoint_loads=3,training_calls=0,backward_calls=0,
       chunk_and_control_distinct_objects=models["chunk"] is not models["control"]))
    writer.json("ENVIRONMENT.json",dict(python=platform.python_version(),torch=torch.__version__,numpy=np.__version__,
      byteorder=sys.byteorder,torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
      deterministic=torch.are_deterministic_algorithms_enabled(),device="cpu",dtype="float32",scan_mode="sequential",
      executable=sys.executable,physical_executable=str(Path(sys.executable).resolve())))
    tensor_rows={}
    def tensor(name,t):
        I.require(t.dtype==torch.float32 and t.device.type=="cpu" and bool(torch.isfinite(t).all()),"Finite CPU F32 retained tensor")
        t=t.detach().contiguous();raw=t.numpy().tobytes(order="C");p=writer.put(name+".f32",raw)
        tensor_rows[name]=dict(path=name+".f32",shape=list(t.shape),dtype="F32LE",**p)
        return p
    def state_tensor(state):
        I.require(len(state)==2 and all(len(pair)==2 for pair in state),"Two complete HCSN layer states")
        return torch.stack([torch.stack(list(pair),dim=0) for pair in state],dim=0)
    def flatten(state):return torch.cat([v for pair in state for v in pair],dim=-1)
    def weights(label):
        raw=bytearray();rows=[]
        for modelname in ("chunk","control","mlp"):
            for name,t in models[modelname].state_dict().items():
                part=t.detach().contiguous().numpy().tobytes()
                rows.append(dict(model=modelname,name=name,shape=list(t.shape),offset=len(raw),**I.pin(part)))
                raw.extend(part)
        p=writer.put(label+".f32",bytes(raw));writer.json(label+".json",dict(tensors=rows,whole=p))
        return bytes(raw),rows
    before_weights,before_rows=weights("WEIGHTS_BEFORE")
    images=torch.frombuffer(bytearray(pixels),dtype=torch.uint8).reshape(C.N,C.H,C.W).float().div(255)
    tensor("INPUT",images);prefix=images[:,:C.PREFIX,:].contiguous();suffix=images[:,C.PREFIX:,:].contiguous()
    tensor("PREFIX_INPUT",prefix);tensor("SUFFIX_INPUT",suffix)
    phases=[];linear=[];current=[None];handles=[]
    def make_hook(modelname,path):
        def hook(module,arguments,output):
            I.require(current[0] is not None and len(arguments)==1,"Linear outside registered phase")
            x=arguments[0]
            I.require(x.shape[-1]==module.in_features and output.shape[-1]==module.out_features,"Actual dense dimensions")
            positions=x.numel()//module.in_features
            linear.append(dict(sequence=len(linear),phase=current[0],model=modelname,module=path,
                input_shape=list(x.shape),output_shape=list(output.shape),in_features=module.in_features,
                out_features=module.out_features,positions=positions,macs=positions*module.in_features*module.out_features))
        return hook
    for name,model in models.items():
        for path,module in model.named_modules():
            if isinstance(module,torch.nn.Linear):handles.append(module.register_forward_hook(make_hook(name,path)))
    def call(phase,model,input_pins,fn):
        index=len(phases);I.require(phase==C.PHASES[index],"Fixed call order")
        writer.json("events/"+str(index).zfill(2)+"_before.json",dict(sequence=index,phase=phase,model=model,inputs=input_pins))
        current[0]=phase;start_wall=time.monotonic_ns();start_cpu=time.process_time_ns();start=len(linear)
        try:result=fn()
        finally:current[0]=None
        wall=time.monotonic_ns()-start_wall;cpu=time.process_time_ns()-start_cpu
        rows=linear[start:];macs=sum(r["macs"] for r in rows)
        I.require(len(rows)==C.LINEAR_COUNTS[index] and macs==C.PHASE_MACS[index],"Registered actual dense MAC/call count")
        record=dict(sequence=index,phase=phase,model=model,inputs=input_pins,wall_ns=wall,cpu_ns=cpu,
                    first_linear_call=start,linear_calls=len(rows),dense_macs=macs)
        phases.append(record);return result,record
    try:
        with torch.inference_mode():
            p,trace=call("common_prefix","chunk",{"pixels":tensor_rows["PREFIX_INPUT"]},
                         lambda:models["chunk"].stem(prefix,state=None,scan_mode="sequential"))
            prefix_state=p["state"];tensor("PREFIX_STATE",state_tensor(prefix_state))
            trace["outputs"]={"state":tensor_rows["PREFIX_STATE"]};writer.json("events/00_after.json",trace)
            latent=flatten(prefix_state);tensor("HOLD_LATENT",latent)
            hold,trace=call("hold_decode","chunk",{"latent":tensor_rows["HOLD_LATENT"]},lambda:models["chunk"].decode(latent))
            tensor("HOLD",hold);trace["outputs"]={"image":tensor_rows["HOLD"]};writer.json("events/01_after.json",trace)
            continuation_state=[tuple(v.clone() for v in pair) for pair in prefix_state]
            tensor("CONTINUE_INITIAL_STATE",state_tensor(continuation_state))
            continued,trace=call("continue_encode","chunk",{"pixels":tensor_rows["SUFFIX_INPUT"],"initial_state":tensor_rows["CONTINUE_INITIAL_STATE"]},
                lambda:models["chunk"].stem(suffix,state=continuation_state,scan_mode="sequential"))
            tensor("CONTINUE_STATE",state_tensor(continued["state"]));tensor("PREFIX_STATE_AFTER_CONTINUE",state_tensor(prefix_state))
            trace["outputs"]={"state":tensor_rows["CONTINUE_STATE"],"preserved_prefix":tensor_rows["PREFIX_STATE_AFTER_CONTINUE"]};writer.json("events/02_after.json",trace)
            cont_latent=flatten(continued["state"]);tensor("CONTINUE_LATENT",cont_latent)
            cont,trace=call("continue_decode","chunk",{"latent":tensor_rows["CONTINUE_LATENT"]},lambda:models["chunk"].decode(cont_latent))
            tensor("CONTINUE",cont);trace["outputs"]={"image":tensor_rows["CONTINUE"]};writer.json("events/03_after.json",trace)
            full,trace=call("whole28_control","control",{"pixels":tensor_rows["INPUT"]},lambda:models["control"](images,trace=False))
            tensor("FULL",full["reconstruction"]);tensor("FULL_LATENT",full["latent"])
            full_pairs=[tuple(full["states"][2*i:2*i+2]) for i in range(2)]
            tensor("FULL_STATE",state_tensor(full_pairs));trace["outputs"]={k:tensor_rows[k] for k in ("FULL","FULL_LATENT","FULL_STATE")}
            writer.json("events/04_after.json",trace)
            mlp,trace=call("mlp_baseline","mlp",{"pixels":tensor_rows["INPUT"]},lambda:models["mlp"](images,trace=False))
            tensor("MLP",mlp["reconstruction"]);trace["outputs"]={"image":tensor_rows["MLP"]};writer.json("events/05_after.json",trace)
            zero=torch.zeros_like(images);half=torch.full_like(images,0.5);tensor("ZERO",zero);tensor("HALF",half)
            outputs=dict(HOLD=hold,CONTINUE=cont,FULL=full["reconstruction"],MLP=mlp["reconstruction"],ZERO=zero,HALF=half)
            quality={}
            for name,out in outputs.items():
                I.require(bool(((out>=0)&(out<=1)).all()),"Decoder output outside [0,1]")
                per=(out.double()-images.double()).square().mean(dim=(1,2))
                quality[name]=dict(per_image_mse=per.tolist(),mean_mse=float(per.mean()))
    finally:
        for handle in handles:handle.remove()
    after_weights,after_rows=weights("WEIGHTS_AFTER")
    I.require(after_weights==before_weights and I.exact(before_rows,after_rows),"Parameters changed")
    writer.json("TENSOR_INDEX.json",tensor_rows);writer.json("CALL_TRACE.json",dict(phases=phases,linear_calls=linear))
    writer.json("QUALITY_APPROX.json",quality)
    asset_after={}
    for kind,description in C.ARCHIVES.items():
        _,meta=I.read(description["path"],8*1024**2,{k:description[k] for k in ("bytes","sha256")});asset_after[kind]=meta
    I.require(I.exact(asset_before,asset_after),"Original input archive generation changed")
    writer.json("ASSET_AFTER.json",asset_after)
    runtime_after={k:I.read(v,16*1024**2)[1] for k,v in runtime_paths.items()}
    I.require(I.exact(runtime_before,runtime_after),"Observed runtime files changed")
    writer.json("RUNTIME_AFTER.json",runtime_after)
    return dict(schema=C.SCHEMA+".producer-result",observations_complete=True,model_runs_new=6,
      exact_source_fixed=True,split="first eight original test entries",shared_complete_input=True,
      no_new_observation=True,shared_prefix_rows=14,remaining_rows=14,training_calls=0,backward_calls=0,
      dense_macs=sum(r["macs"] for r in linear),linear_calls=len(linear),phase_calls=len(phases),
      quality_approx=writer.files["QUALITY_APPROX.json"],tensor_index=writer.files["TENSOR_INDEX.json"],
      trace=writer.files["CALL_TRACE.json"],split_equivalence_and_exact_quality_adjudicated_by_saved_reader=True,
      new_scientific_result_is_this_run=True,
      limitations=["Partial-state decode is a new research action; checkpoint was trained for whole28.",
       "Dense MACs exclude nonlinear/state arithmetic, serialization, loading and measurement overhead; wall/CPU/RSS are separate.",
       "This is not the MP1 native/Agentd profile, not new training, and not a full FourRegistry validation."])

