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

def load_archive(output,review):
    receipt_raw,rp=I.read(output/"RECEIPT.json",2*1024**2,review["producer_receipt"])
    receipt=I.parse(receipt_raw);I.require(receipt["schema"]==C.SCHEMA+".receipt" and receipt["passed"] is True,"Producer receipt failed")
    report_raw,_=I.read(output/"ARCHIVE_REPORT.json",2*1024**2,receipt["report"])
    report=I.parse(report_raw);I.require(I.exact(report["archive"],receipt["archive"]),"Whole archive receipt join")
    I.require(receipt["archive"]["path"]==str(output/"ORIGINALS.zip"),"Fixed archive path")
    archive,ap=I.read(output/"ORIGINALS.zip",C.LIMITS["producer"]["archive_bytes"],{k:receipt["archive"][k] for k in ("bytes","sha256")})
    members=report["members"];I.require(type(members) is dict and len(members)<128,"Archive member budget")
    bodies={}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        I.require(z.namelist()==sorted(members),"Whole archive member closure")
        total=0
        for name in z.namelist():
            info=z.getinfo(name);total+=info.file_size
            I.require(info.compress_type==zipfile.ZIP_STORED and info.file_size<=8*1024**2 and total<=16*1024**2,"Whole stored ZIP bound")
            raw=z.read(name);I.require(I.exact(I.pin(raw),members[name]),"Complete member SHA/CRC/EOF")
            current,meta=I.read(output/name,8*1024**2,members[name]);I.require(current==raw,"Archive/raw-original identity")
            bodies[name]=raw
    index=I.parse(bodies["FILE_INDEX.json"]);I.require(index["schema"]==C.SCHEMA+".file-index","FILE_INDEX schema")
    I.require(I.exact(index["members"],{k:v for k,v in members.items() if k!="FILE_INDEX.json"}),"Complete indexed files")
    I.require(I.exact(members["RESULT.json"],receipt["result"]) and receipt["failure"] is None,"Result/receipt")
    return bodies,dict(receipt=rp,archive=ap,member_count=len(members))

def verify(source,mf_sha,output,review,writer):
    bodies,retention=load_archive(output,review)
    get=lambda n:I.parse(bodies[n])
    before=get("SOURCE_BEFORE.json");after=get("SOURCE_AFTER.json")
    current=I.source_snapshot(source,mf_sha)
    I.require(I.exact(before,after) and I.exact(before,current),"Whole actual source generation before/after/current")
    with zipfile.ZipFile(io.BytesIO(bodies["SOURCE_ORIGINALS.zip"])) as z:
        names={m["relative"]:m for m in before["members"]}
        I.require(len(z.namelist())==len(names) and set(z.namelist())==set(names),"Exact source ZIP closure")
        for n,r in names.items():I.require(I.exact(I.pin(z.read(n)),{k:r[k] for k in ("bytes","sha256")}),"Source ZIP per-member identity")
    request=get("REQUEST.json");producer_review=I.review(bodies["ROOT_REVIEW.original.json"],"producer",mf_sha)
    I.require(request["schema"]==C.SCHEMA+".producer-request" and request["source_manifest_sha256"]==mf_sha,"Producer request")
    I.require(I.exact(request["review"],I.pin(bodies["ROOT_REVIEW.original.json"])),"Full producer review bytes")
    external=review["external_H_originals"]
    I.require(type(external) is dict and set(external)=={"normal","start","status","logs"},"Four complete H originals required")
    retained_H={}
    for label,descriptor in external.items():
        I.require(set(descriptor)=={"path","bytes","sha256"} and type(descriptor["bytes"]) is int and 0<=descriptor["bytes"]<=1024**2,"H original descriptor")
        raw,meta=I.read(descriptor["path"],1024**2,{k:descriptor[k] for k in ("bytes","sha256")})
        I.parse(raw);writer.put("H_"+label+".original.json",raw);retained_H[label]=meta
    normal=I.parse((writer.root/"H_normal.original.json").read_bytes())
    I.require(normal["host"]=="rog" and normal["executable"]==C.INTERPRETER,"Actual normal host/interpreter")
    I.require(I.exact(normal["args"],["-E","-s","-B","-u"]+request["argv"]),"Actual request/normal argv")
    for k,v in dict(timeout_seconds=180,cpu_quota_percent=100,memory_max_bytes=4*1024**3,nice=15).items():
        I.require(type(normal[k]) is int and normal[k]==v,"Actual normal resource")
    I.require(normal["idempotency_key"]==C.KEY+"-producer-once","Actual original operation key")
    process=get("PROCESS.json")
    I.require(process["passed"] is True and process["exit_code"]==0 and type(process["exit_code"]) is int,"Producer terminal process")
    I.require(I.exact(process["clock"]["limits"],C.LIMITS["producer"]),"Actual resource contract")
    result=get("RESULT.json");I.require(result["schema"]==C.SCHEMA+".producer-result" and result["observations_complete"] is True,"Producer result")
    observed=get("ENVIRONMENT_OBSERVED.json")
    I.require(set(observed)=={"python","torch","numpy","byteorder","executable","physical_executable","torch_imported","numpy_imported","model_imports_so_far","environment_admitted"},"Exact preliminary environment observation")
    I.require(observed["torch_imported"] is True and observed["numpy_imported"] is True and type(observed["model_imports_so_far"]) is int and observed["model_imports_so_far"]==0 and observed["environment_admitted"] is False,"Pre-model environment observation stage")
    environment=get("ENVIRONMENT.json")
    for k in ("python","torch","numpy","byteorder","executable","physical_executable"):
        I.require(I.exact(observed[k],environment[k]),"Observed environment precedes and matches admitted execution")
    for k,v in C.ENVIRONMENT.items():I.require(I.exact(environment[k],v),"Environment")
    I.require(environment["torch_threads"]==1 and type(environment["torch_threads"]) is int and environment["interop_threads"]==1 and type(environment["interop_threads"]) is int and environment["deterministic"] is True,"Execution configuration")
    runtime=get("RUNTIME_BEFORE.json");I.require(I.exact(runtime,get("RUNTIME_AFTER.json")) and set(runtime)=={"python","torch_init","numpy_init","linear","torch_C"},"Observed runtime file generations")
    for name,row in runtime.items():
        I.require(set(row)=={"path","bytes","sha256","token"} and type(row["bytes"]) is int and 0<row["bytes"]<=16*1024**2,"Runtime complete pin")
        I.require(type(row["token"]) is list and len(row["token"])==8 and all(type(x) is int for x in row["token"]),"Runtime POSIX token")
    asset_before=get("ASSET_BEFORE.json");I.require(I.exact(asset_before,get("ASSET_AFTER.json")),"Actual original asset generation")
    archives={}
    for kind,desc in C.ARCHIVES.items():
        raw=bodies["assets/"+kind+".zip"];I.require(I.exact(I.pin(raw),{k:desc[k] for k in ("bytes","sha256")}),"Whole original archive")
        for k in ("path","bytes","sha256"):I.require(I.exact(asset_before[kind][k],desc[k]),"Original asset source identity")
        archives[kind]=I.zip_members(raw,I.parse((source/"inputs"/(kind.upper()+"_MEMBERS.json")).read_bytes()))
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
    required={"REQUEST.json","ROOT_REVIEW.original.json","SOURCE_BEFORE.json","SOURCE_AFTER.json","SOURCE_ORIGINALS.zip",
       "assets/private.zip","assets/public.zip","INPUT.u8","LABELS.u8","OFFICIAL_INDICES.u32le","ASSET_BEFORE.json","ASSET_AFTER.json",
       "MODELS.json","ENVIRONMENT.json","ENVIRONMENT_OBSERVED.json","RUNTIME_BEFORE.json","RUNTIME_AFTER.json","WEIGHTS_BEFORE.f32","WEIGHTS_BEFORE.json","WEIGHTS_AFTER.f32","WEIGHTS_AFTER.json",
       "TENSOR_INDEX.json","CALL_TRACE.json","QUALITY_APPROX.json","RESULT.json","PROCESS.json","FILE_INDEX.json"}
    required|={name+".f32" for name in shapes}
    required|={"events/"+str(i).zfill(2)+"_"+suffix+".json" for i in range(6) for suffix in ("before","after")}
    I.require(set(bodies)==required,"Successful original exact member closure")
    passed=all(v["within_registered_tolerance"] for v in differences.values())
    out=dict(schema=C.SCHEMA+".saved-result",passed=passed,all_original_bytes_checked=True,
       retained=retention,exact_quality=quality,continue_mse_gain={k:dict(per_image=[qwire(x) for x in v],mean=qwire(sum(v,F(0))/8)) for k,v in gains.items()},
       per_class=by_class,split_equivalence=differences,dense_macs=C.TOTAL_MACS,linear_calls=36,phase_calls=6,
       external_H_originals=retained_H,external_H_semantics_verified_here=False,external_H_semantics_basis="root review of complete originals",
       model_reexecution_here=False,checkpoint_deserialization_here=False,negative_quality_results_preserved=True,
       scope=["Exact quality of saved F32 outputs against the same original input target.",
        "Whole original checkpoint storage equals all three saved loaded parameter sets; no model execution is independently repeated.",
        "State/latent/phase byte joins and actual-hook dimension arithmetic; logs are not an independent proof of model execution.",
        "Partial decode has no training or optimality qualification; future action selection is not registered here."])
    writer.json("SAVED_ARITHMETIC.json",out)
    return out

