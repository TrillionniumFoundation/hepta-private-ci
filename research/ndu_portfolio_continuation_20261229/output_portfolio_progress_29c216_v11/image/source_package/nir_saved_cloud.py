"""Independent saved arithmetic and source/data joins; never imports model/torch."""
import io, math, struct, zipfile
from fractions import Fraction as F
from pathlib import Path
import nir_contract as C
import nir_io as I

def qwire(x):return [x.numerator,x.denominator]
def f32(raw):
    I.require(len(raw)%4==0,"F32 extent")
    result=[F.from_float(x[0]) for x in struct.iter_unpack("<f",raw)]
    I.require(all(0<=x<=1 for x in result),"Image/state word domain")
    return result

def expected_parameters(kind):
    if kind=="mlp":
        return [(n,s) for n,s in (("encoder.weight",[41,784]),("encoder.bias",[41]),("body.weight",[41,41]),("body.bias",[41]),("decoder.weight",[784,41]),("decoder.bias",[784]))]
    rows=[("stem.input_projection.weight",[32,28]),("stem.input_projection.bias",[32])]
    for layer in range(2):
        for part in ("drive","time","gate","out"):
            rows += [(f"stem.blocks.{layer}.{part}.weight",[32,32]),(f"stem.blocks.{layer}.{part}.bias",[32])]
    return rows+[("decoder.0.weight",[64,128]),("decoder.0.bias",[64]),("decoder.2.weight",[784,64]),("decoder.2.bias",[784])]

def registered_linear(phase):
    if phase in ("hold_decode","continue_decode"):
        return [("decoder.0",[C.N,128],[C.N,64]),("decoder.2",[C.N,64],[C.N,784])]
    if phase=="mlp_baseline":
        return [("encoder",[C.N,784],[C.N,41]),("body",[C.N,41],[C.N,41]),("decoder",[C.N,41],[C.N,784])]
    t=28 if phase=="whole28_control" else 14
    rows=[("stem.input_projection",[C.N,t,28],[C.N,t,32])]
    for layer in range(2):
        for part in ("drive","time","gate","out"):rows.append((f"stem.blocks.{layer}.{part}",[C.N,t,32],[C.N,t,32]))
    if phase=="whole28_control":rows += [("decoder.0",[C.N,128],[C.N,64]),("decoder.2",[C.N,64],[C.N,784])]
    return rows

def verify(source,mf_sha,work,plan_raw,binding_raw,writer):
    import cloud_contract as K
    from cloud_storage import Archive
    work=Path(work);plan=I.parse(plan_raw);binding=I.parse(binding_raw)
    I.require(binding["schema"]==K.PROFILE+".mechanical-binding"
              and binding["source_manifest_sha256"]==mf_sha
              and I.exact(binding["root_plan"],I.pin(plan_raw))
              and binding["rule_preapproved"] is True
              and binding["future_root_observation_claimed"] is False,"Explicit mechanical reader rule")
    _archive=Archive(work,"producer",binding["producer_manifest"],current_originals=True)
    bodies=_archive.bodies;get=lambda n:I.parse(bodies[n])
    try:
        I.require(_archive.m["source_manifest_sha256"]==mf_sha and I.exact(_archive.m["root_plan"],I.pin(plan_raw)),"Producer archive generation")
        before=get("SOURCE_BEFORE.json");after=get("SOURCE_AFTER.json")
        current=I.source_snapshot(source,mf_sha)
        I.require(I.exact(before,after) and I.exact(before,current),"Whole source before/after/current")
        with zipfile.ZipFile(io.BytesIO(bodies["SOURCE_ORIGINALS.zip"])) as z:
            names={m["relative"]:m for m in before["members"]}
            I.require(len(z.namelist())==len(names) and set(z.namelist())==set(names),"Source archive exact closure")
            for n,r in names.items():I.require(I.exact(I.pin(z.read(n)),{k:r[k] for k in ("bytes","sha256")}),"Full source archive member")
        I.require(bodies["ROOT_PLAN.original.json"]==plan_raw and I.exact(I.pin(bodies["SOURCE_ORIGINALS.zip"]),plan["source_archive"]),"Exact approved source/plan originals")
        request=get("REQUEST.json")
        I.require(request["schema"]==K.PROFILE+".role-request" and request["role"]=="producer"
                  and request["source_manifest_sha256"]==mf_sha and I.exact(request["root_plan"],I.pin(plan_raw)),"Fixed producer request")
        raw,life_pin=I.read(work/"producer.lifecycle.json",256<<10,binding["producer_lifecycle"])
        life=I.parse(raw);writer.put("PRODUCER_LIFECYCLE.original.json",raw)
        I.require(life["schema"]==K.PROFILE+".owned-child" and life["role"]=="producer"
                  and life["owned_process_reaped"] is True and life["retry_count"]==0 and type(life["retry_count"]) is int
                  and type(life["exit_code"]) is int and life["exit_code"]==0 and life["complete_streams"] is True
                  and type(life["pid"]) is int and life["pid"]>0 and I.exact(life["pid"],request["pid"])
                  and I.exact(life["argv"][1:],["-E","-s","-B","-u"]+request["argv"])
                  and life["argv"][0]==request["executable"],"Actual owned PID/argv/terminal binding")
        I.require(set(life["streams"])=={"stdout","stderr"},"Both full producer streams")
        for label,row in life["streams"].items():
            I.require(set(row)=={"bytes","sha256","seen","stored","complete"} and type(row["bytes"]) is int
                      and type(row["seen"]) is int and type(row["stored"]) is int
                      and 0<=row["seen"]==row["stored"]==row["bytes"]<=K.LOG_BYTES and row["complete"] is True,"Strict full stream counters")
            body,_=I.read(work/f"producer.{label}.log",K.LOG_BYTES,{k:row[k] for k in ("bytes","sha256")})
            writer.put("PRODUCER_"+label+".original.log",body)
        process=get("PROCESS.json")
        I.require(process["passed"] is True and type(process["exit_code"]) is int and process["exit_code"]==0
                  and I.exact(process["clock"]["limits"],K.CHILD_LIMITS["producer"]),"Actual producer clock contract")
        result=get("RESULT.json");I.require(result["schema"]==C.SCHEMA+".producer-result" and result["observations_complete"] is True,"Complete producer result")
        inp=get("CLOUD_INPUT_BEFORE.json")
        I.require(I.exact(inp,get("CLOUD_INPUT_AFTER.json")) and set(inp)==set(K.PRIVATE_NAMES),"Actual five private files unchanged")
        for n,d in K.PRIVATE_PARTS.items():I.require(I.exact({k:inp[n][k] for k in ("bytes","sha256")},d),"Private part source pins")
        I.require(I.exact({k:inp["ROOT_PLAN.json"][k] for k in ("bytes","sha256")},I.pin(plan_raw))
                  and I.exact({k:inp["CARRIER_SOURCE.zip"][k] for k in ("bytes","sha256")},plan["source_archive"]),"Source/plan private identity")
        platform=get("PLATFORM_AT_START.json")
        att=I.parse(bodies["INPUT_ATTESTATION.before.original.json"]);res=I.parse(bodies["PROCESS_RESOURCES.original.json"])
        I.require(I.exact(platform["input_attestation"],binding["platform"]["input_attestation"])
                  and I.exact(platform["resource_attestation"],binding["platform"]["resource_attestation"])
                  and I.exact(platform["identity"],binding["platform"]["identity"])
                  and I.exact({k:platform["input_attestation"][k] for k in ("bytes","sha256")},I.pin(bodies["INPUT_ATTESTATION.before.original.json"]))
                  and I.exact({k:platform["resource_attestation"][k] for k in ("bytes","sha256")},I.pin(bodies["PROCESS_RESOURCES.original.json"])),"Whole platform originals/binding")
        I.require(res["code_sha256"]==plan["entry"]["sha256"] and I.exact(res["profile"],K.PROCESS_PROFILE)
                  and att["router_binding"]["task_id"]==K.TASK and att["all_file_bytes_verified_before_child"] is True,"CPU600 same experiment")
        environment=get("ENVIRONMENT.json");observed=get("ENVIRONMENT_OBSERVED.json");imports=get("ENVIRONMENT_IMPORTED.json");cap=get("ENVIRONMENT_CAPABILITY.json")
        I.require(observed["model_calls_so_far"]==0 and type(observed["model_calls_so_far"]) is int
                  and I.exact(observed["required_policy"],K.RUNTIME_POLICY),"Before-model observed dependency evidence")
        import re
        vv=[]
        for key in ("python","torch","numpy"):
            I.require(environment[key]==imports[key],"Observed imported version")
            m=re.match(r"^(\d+)\.(\d+)\.(\d+)",environment[key]);I.require(m is not None,"Version syntax")
            vv.append(tuple(map(int,m.groups())))
        I.require(vv[0][0]==3 and 10<=vv[0][1]<=13 and vv[1][0]==2 and vv[1][1]>=1 and vv[2][0] in (1,2),"Cloud version-family contract")
        for k,v in dict(byteorder="little",device="cpu",dtype="float32",scan_mode="sequential",torch_threads=1,interop_threads=1,deterministic=True).items():
            I.require(I.exact(environment[k],v),"Actual cloud execution configuration")
        I.require(I.exact(cap,dict(cpu_numpy_probe_hex="00000000",probe_shape=[1],probe_dtype="float32",
            cpu_tensor_operations=1,model_calls=0,torch_threads=1,interop_threads=1,deterministic=True,device="cpu",default_dtype="torch.float32")),"Finite non-model dependency probe")
        runtime=get("RUNTIME_BEFORE.json")
        I.require(I.exact(runtime,get("RUNTIME_AFTER.json")) and set(runtime)=={"python","torch_init","numpy_init","linear","torch_C"},"Observed runtime files before/after")
        for row in runtime.values():
            I.require(set(row)=={"path","bytes","sha256","token"} and type(row["bytes"]) is int and 0<row["bytes"]<=16<<20
                      and type(row["token"]) is list and len(row["token"])==8 and all(type(x) is int for x in row["token"]),"Runtime full pins/tokens")
        asset_before=get("ASSET_BEFORE.json");I.require(I.exact(asset_before,get("ASSET_AFTER.json")),"Whole actual cloud asset generation")
        I.require(asset_before["schema"]==K.PROFILE+".asset-generation"
                  and I.exact(asset_before["physical_inputs"],inp)
                  and I.exact(asset_before["historical_rog_origins"],C.ARCHIVES)
                  and asset_before["current_path_is_rog_origin"] is False and asset_before["whole_private_file_created"] is False,"Separate current transport and historical origin")
        archives={}
        for kind,desc in C.ARCHIVES.items():
            raw=bodies["assets/"+kind+".zip"]
            I.require(I.exact(I.pin(raw),{k:desc[k] for k in ("bytes","sha256")})
                      and I.exact(asset_before["logical_archives"][kind],I.pin(raw)),"Complete original private/public ZIP")
            archives[kind]=I.zip_members(raw,I.parse((source/"inputs"/(kind.upper()+"_MEMBERS.json")).read_bytes()))
        retention=dict(manifest=_archive.manifest_meta,logical=_archive.m["logical"],member_count=len(bodies),producer_lifecycle=life_pin)
    finally:
        _archive.close()

    subset=archives["private"]["data/fashion_subset.zip"];I.require(I.exact(I.pin(subset),C.SUBSET),"Original dataset")
    data=I.zip_members(subset,I.parse((source/"inputs/DATASET_MEMBERS.json").read_bytes()))
    pixels=data["test.images.u8"][:8*784];labels=data["test.labels.u8"][:8];indices=data["test.indices.u32le"][:32]
    I.require(bodies["INPUT.u8"]==pixels and bodies["LABELS.u8"]==labels and bodies["OFFICIAL_INDICES.u32le"]==indices,"Original test inputs/labels/order")
    selected=I.parse((source/"inputs/REGISTERED_TEST_INPUT.json").read_bytes())
    I.require(I.exact(list(struct.unpack("<8I",indices)),selected["official_indices"]) and I.exact(list(labels),selected["labels"]),"Registered deterministic sample")
    for key,raw in (("images_u8",pixels),("labels_u8",labels),("indices_u32le",indices)):I.require(I.exact(I.pin(raw),selected[key]),"Registered input pin")
    models=get("MODELS.json")
    for label,kind in (("chunk","hcsn_state"),("control","hcsn_state"),("mlp","mlp")):
        config=I.parse(archives["public"]["results/"+kind+".config.json"])
        I.require(I.exact(models["configuration"][label],config),"Saved complete model config")
        params=[dict(name=n,parameters=math.prod(s),trainable=not (kind=="hcsn_state" and n.startswith(("stem.blocks.1.gate.","stem.blocks.1.out.")))) for n,s in expected_parameters(kind)]
        manifest=dict(allocated_parameters=sum(x["parameters"] for x in params),active_parameters=sum(x["parameters"] for x in params if x["trainable"]),tensors=params,
            dense_forward_macs_per_image=312832 if kind=="hcsn_state" else 65969,
            inactive_terminal_gate_out_forward_macs_per_image=57344 if kind=="hcsn_state" else 0,
            cost_scope="Executed dense forward matrix products only; excludes nonlinearities, scan, backward, evaluation and runtime overhead")
        I.require(I.exact(models["parameter_manifests"][label],manifest),"Exact original parameter/cost manifest")
    for k,v in dict(hcsn_type_loads=1,model_instances=3,checkpoint_loads=3,training_calls=0,backward_calls=0).items():I.require(type(models[k]) is int and models[k]==v,"Model-call registry")
    I.require(models["chunk_and_control_distinct_objects"] is True,"Independent reloaded control object")
    wb=bodies["WEIGHTS_BEFORE.f32"];wa=bodies["WEIGHTS_AFTER.f32"];I.require(wb==wa,"Complete loaded parameters unchanged")
    weights_before=get("WEIGHTS_BEFORE.json");I.require(I.exact(weights_before,get("WEIGHTS_AFTER.json")),"Parameter metadata before/after")
    I.require(I.exact(weights_before["whole"],I.pin(wb)),"Loaded parameter whole bytes")
    expected=[];offset=0
    for modelname,kind in (("chunk","hcsn_state"),("control","hcsn_state"),("mlp","mlp")):
        with zipfile.ZipFile(io.BytesIO(archives["private"]["results/"+kind+".pt"])) as z:
            I.require(z.read(kind+"/byteorder")==b"little","Checkpoint byte order")
            for i,(name,shape) in enumerate(expected_parameters(kind)):
                raw=z.read(kind+"/data/"+str(i))
                I.require(len(raw)==4*math.prod(shape),"Original tensor storage shape")
                I.require(wb[offset:offset+len(raw)]==raw,"Loaded tensor equals complete original checkpoint storage")
                I.require(all(math.isfinite(x[0]) for x in struct.iter_unpack("<f",raw)),"Finite original weights")
                expected.append(dict(model=modelname,name=name,shape=shape,offset=offset,**I.pin(raw)));offset+=len(raw)
    I.require(offset==len(wb) and I.exact(expected,weights_before["tensors"]),"Full parameter coverage")
    tensor_index=get("TENSOR_INDEX.json")
    shapes={k:[8,28,28] for k in ("INPUT",*C.MODEL_OUTPUTS)}
    shapes.update({k:[8,14,28] for k in ("PREFIX_INPUT","SUFFIX_INPUT")})
    shapes.update({k:[2,2,8,32] for k in ("PREFIX_STATE","CONTINUE_INITIAL_STATE","CONTINUE_STATE","PREFIX_STATE_AFTER_CONTINUE","FULL_STATE")})
    shapes.update({k:[8,128] for k in ("HOLD_LATENT","CONTINUE_LATENT","FULL_LATENT")})
    I.require(set(tensor_index)==set(shapes),"Full tensor registry")
    tensors={}
    for name,shape in shapes.items():
        row=tensor_index[name];raw=bodies[name+".f32"]
        I.require(I.exact(row,dict(path=name+".f32",shape=shape,dtype="F32LE",**I.pin(raw))) and len(raw)==4*math.prod(shape),"Tensor exact metadata")
        tensors[name]=raw
    expected_input=b"".join(struct.pack("<f",x/255) for x in pixels)
    I.require(tensors["INPUT"]==expected_input,"Exact original byte-to-F32 image")
    for name,start,stop in (("PREFIX_INPUT",0,14),("SUFFIX_INPUT",14,28)):
        raw=b"".join(expected_input[(b*784+start*28)*4:(b*784+stop*28)*4] for b in range(8))
        I.require(tensors[name]==raw,"Same full input / compute progress split")
    I.require(tensors["PREFIX_STATE"]==tensors["CONTINUE_INITIAL_STATE"]==tensors["PREFIX_STATE_AFTER_CONTINUE"],"Complete two-layer state carry, no mutation")
    for state,latent in (("PREFIX_STATE","HOLD_LATENT"),("CONTINUE_STATE","CONTINUE_LATENT"),("FULL_STATE","FULL_LATENT")):
        raw=tensors[state]
        projected=b"".join(raw[((layer*2+part)*8+b)*128:((layer*2+part)*8+b+1)*128] for b in range(8) for layer in range(2) for part in range(2))
        I.require(projected==tensors[latent],"State-only decoder actual input")
    I.require(tensors["ZERO"]==bytes(8*784*4) and tensors["HALF"]==struct.pack("<f",0.5)*(8*784),"Complete adverse baselines")
    trace=get("CALL_TRACE.json");I.require(len(trace["phases"])==6 and len(trace["linear_calls"])==36,"Six phases and 36 actual dense calls")
    cursor=0
    expected_inputs=(
      {"pixels":tensor_index["PREFIX_INPUT"]},{"latent":tensor_index["HOLD_LATENT"]},
      {"pixels":tensor_index["SUFFIX_INPUT"],"initial_state":tensor_index["CONTINUE_INITIAL_STATE"]},
      {"latent":tensor_index["CONTINUE_LATENT"]},{"pixels":tensor_index["INPUT"]},{"pixels":tensor_index["INPUT"]})
    expected_outputs=(
      {"state":tensor_index["PREFIX_STATE"]},{"image":tensor_index["HOLD"]},
      {"state":tensor_index["CONTINUE_STATE"],"preserved_prefix":tensor_index["PREFIX_STATE_AFTER_CONTINUE"]},
      {"image":tensor_index["CONTINUE"]},{k:tensor_index[k] for k in ("FULL","FULL_LATENT","FULL_STATE")},{"image":tensor_index["MLP"]})
    for seq,phase in enumerate(C.PHASES):
        p=trace["phases"][seq];model="control" if seq==4 else ("mlp" if seq==5 else "chunk")
        I.require(I.exact(p,get("events/"+str(seq).zfill(2)+"_after.json")),"Whole completed phase original")
        expected_before=dict(sequence=seq,phase=phase,model=model,inputs=expected_inputs[seq])
        I.require(I.exact(get("events/"+str(seq).zfill(2)+"_before.json"),expected_before),"Whole before-event original")
        for k,v in expected_before.items():I.require(I.exact(p[k],v),"Phase inputs/model/order")
        I.require(I.exact(p["outputs"],expected_outputs[seq]),"Phase output words/parent-state binding")
        for k in ("wall_ns","cpu_ns"):I.require(type(p[k]) is int and 0<=p[k]<=150*10**9,"Measured phase duration")
        I.require(I.exact((p["first_linear_call"],p["linear_calls"],p["dense_macs"]),(cursor,C.LINEAR_COUNTS[seq],C.PHASE_MACS[seq])),"Actual call/MAC ledger")
        for module,xshape,yshape in registered_linear(phase):
            expected_call=dict(sequence=cursor,phase=phase,model=model,module=module,input_shape=xshape,output_shape=yshape,
               in_features=xshape[-1],out_features=yshape[-1],positions=math.prod(xshape[:-1]),macs=math.prod(xshape)*yshape[-1])
            I.require(I.exact(trace["linear_calls"][cursor],expected_call),"Each actual dense operation dimensions")
            cursor+=1
    I.require(sum(x["macs"] for x in trace["linear_calls"])==C.TOTAL_MACS,"Whole experiment dense cost")
    for k,v in dict(dense_macs=C.TOTAL_MACS,linear_calls=36,phase_calls=6,training_calls=0,backward_calls=0).items():I.require(type(result[k]) is int and result[k]==v,"Result counts")
    for k,n in (("quality_approx","QUALITY_APPROX.json"),("tensor_index","TENSOR_INDEX.json"),("trace","CALL_TRACE.json")):I.require(I.exact(result[k],I.pin(bodies[n])),"Result/full output pin")
    target=f32(tensors["INPUT"]);quality={};per_image={};approx=get("QUALITY_APPROX.json")
    I.require(set(approx)==set(C.MODEL_OUTPUTS),"All six quality outputs")
    for name in C.MODEL_OUTPUTS:
        words=f32(tensors[name])
        values=[sum(((words[j]-target[j])**2 for j in range(i*784,(i+1)*784)),F(0))/784 for i in range(8)]
        avg=sum(values,F(0))/8;per_image[name]=values
        I.require(type(approx[name]["per_image_mse"]) is list and len(approx[name]["per_image_mse"])==8,"Reported quality shape")
        for x,y in zip(values,approx[name]["per_image_mse"]):
            I.require(type(y) is float and math.isfinite(y) and abs(x-F.from_float(y))<=F(*C.QUALITY_FLOAT_TOLERANCE),"Reported float64 MSE vs exact output words")
        I.require(type(approx[name]["mean_mse"]) is float and abs(avg-F.from_float(approx[name]["mean_mse"]))<=F(*C.QUALITY_FLOAT_TOLERANCE),"Aggregate quality")
        quality[name]=dict(per_image=[qwire(x) for x in values],mean=qwire(avg))
    differences={}
    for left,right in (("CONTINUE","FULL"),("CONTINUE_STATE","FULL_STATE")):
        a=f32(tensors[left]);b=f32(tensors[right]);d=max(abs(x-y) for x,y in zip(a,b))
        differences[left+"__"+right]=dict(max_abs=qwire(d),bitwise_equal=tensors[left]==tensors[right],within_registered_tolerance=d<=F(*C.SPLIT_TOLERANCE))
    gains={name:[per_image[name][i]-per_image["CONTINUE"][i] for i in range(8)] for name in ("HOLD","MLP","ZERO","HALF")}
    by_class={}
    for label in sorted(set(labels)):
        ids=[i for i,x in enumerate(labels) if x==label]
        by_class[str(label)]=dict(count=len(ids),continue_vs_hold_mse_gain=qwire(sum((gains["HOLD"][i] for i in ids),F(0))/len(ids)))
    required={"REQUEST.json","ROOT_PLAN.original.json","SOURCE_BEFORE.json","SOURCE_AFTER.json","SOURCE_ORIGINALS.zip",
       "assets/private.zip","assets/public.zip","INPUT.u8","LABELS.u8","OFFICIAL_INDICES.u32le","ASSET_BEFORE.json","ASSET_AFTER.json",
       "MODELS.json","ENVIRONMENT.json","RUNTIME_BEFORE.json","RUNTIME_AFTER.json","WEIGHTS_BEFORE.f32","WEIGHTS_BEFORE.json","WEIGHTS_AFTER.f32","WEIGHTS_AFTER.json",
       "TENSOR_INDEX.json","CALL_TRACE.json","QUALITY_APPROX.json","RESULT.json","PROCESS.json","FILE_INDEX.json",
       "CLOUD_INPUT_BEFORE.json","CLOUD_INPUT_AFTER.json","PLATFORM_AT_START.json",
       "INPUT_ATTESTATION.before.original.json","PROCESS_RESOURCES.original.json",
       "ENVIRONMENT_OBSERVED.json","ENVIRONMENT_IMPORTED.json","ENVIRONMENT_CAPABILITY.json"}
    required|={name+".f32" for name in shapes}
    required|={"events/"+str(i).zfill(2)+"_"+suffix+".json" for i in range(6) for suffix in ("before","after")}
    I.require(set(bodies)==required,"Successful original exact member closure")
    passed=all(v["within_registered_tolerance"] for v in differences.values())
    out=dict(schema=C.SCHEMA+".saved-result",passed=passed,all_original_bytes_checked=True,
       retained=retention,exact_quality=quality,continue_mse_gain={k:dict(per_image=[qwire(x) for x in v],mean=qwire(sum(v,F(0))/8)) for k,v in gains.items()},
       per_class=by_class,split_equivalence=differences,dense_macs=C.TOTAL_MACS,linear_calls=36,phase_calls=6,
       cloud_producer_lifecycle=life_pin,mechanical_binding=I.pin(binding_raw),
       future_root_observation_claimed=False,scheduler_and_release_admission_here=False,
       cloud_version_policy=K.RUNTIME_POLICY,cross_version_equivalence_claimed=False,
       model_reexecution_here=False,checkpoint_deserialization_here=False,negative_quality_results_preserved=True,
       scope=["Exact quality of saved F32 outputs against the same original input target.",
        "Whole original checkpoint storage equals all three saved loaded parameter sets; no model execution is independently repeated.",
        "State/latent/phase byte joins and actual-hook dimension arithmetic; logs are not an independent proof of model execution.",
        "Partial decode has no training or optimality qualification; future action selection is not registered here."])
    _archive.stable()
    writer.json("SAVED_ARITHMETIC.json",out)
    return out

