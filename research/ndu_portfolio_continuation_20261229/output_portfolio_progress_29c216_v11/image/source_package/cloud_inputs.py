"""Fixed cloud inputs and observed prerequisites; no model import at module load."""
import importlib.metadata, io, os, platform, re, stat, sys, zipfile
from pathlib import Path, PurePosixPath
import nir_io as I
import nir_contract as C
import cloud_contract as K

def checked_plan(raw,source_zip,entry):
    p=I.parse(raw)
    fields={"schema","task","approved","flags","provider","account","profile","source_manifest_sha256",
            "source_archive","entry","parent_manifest_sha256","parent_source_archive_reference","runtime_policy",
            "private_original_parts","future_actual"}
    I.require(type(p) is dict and set(p)==fields and p["schema"]==K.PROFILE+".root-plan" and p["task"]==K.TASK
              and p["approved"] is True,"Exact preauthorized plan")
    I.require(type(p["flags"]) is dict and set(p["flags"])==set(K.FLAGS) and all(p["flags"][f] is True for f in K.FLAGS),"Root flags")
    I.require(p["provider"]=="colab" and p["account"]==K.ACCOUNT and p["profile"]==K.PLATFORM_PROFILE
              and p["parent_manifest_sha256"]==K.PARENT_MF and I.exact(p["parent_source_archive_reference"],K.PARENT_ZIP)
              and I.exact(p["runtime_policy"],K.RUNTIME_POLICY) and I.exact(p["private_original_parts"],K.PRIVATE_PARTS)
              and p["future_actual"] is None and I.exact(p["source_archive"],I.pin(source_zip))
              and I.exact(p["entry"],I.pin(entry)),"Exact new source/runtime/assets contract")
    I.require(type(p["source_manifest_sha256"]) is str and re.fullmatch("[a-f0-9]{64}",p["source_manifest_sha256"]) is not None,"MF digest")
    return p

def snapshot_inputs(root):
    root=Path(root)
    I.require(root.is_absolute() and root==root.resolve() and {p.name for p in root.iterdir()}==set(K.PRIVATE_NAMES),"Exact five private inputs")
    rows={};total=0
    for n in K.PRIVATE_NAMES:
        cap=(64<<10) if n=="ROOT_PLAN.json" else (K.SOURCE_CAP if n=="CARRIER_SOURCE.zip" else 3<<20)
        raw,meta=I.read(root/n,cap,K.PRIVATE_PARTS.get(n));I.require(len(raw)>0,"Nonempty private file")
        rows[n]=meta;total+=len(raw)
    I.require(total<=8<<20,"Official total input cap");return rows

def package(raw,mf_sha):
    I.require(len(raw)<=K.SOURCE_CAP,"Source ZIP cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();I.require(len(names)==len(set(names))<64,"Exact finite source count")
        mf_raw=z.read("SOURCE_MANIFEST.json");I.require(I.sha(mf_raw)==mf_sha,"Frozen source MF")
        mf=I.parse(mf_raw);rows=mf["files"]
        I.require(mf["schema"]==C.SCHEMA+".source-manifest" and mf["transport_profile"]==K.PROFILE,"Unique new cloud source")
        expected={r["path"]:r for r in rows}
        I.require(len(rows)==len(expected) and set(names)==set(expected)|{"SOURCE_MANIFEST.json"},"Source closure")
        result={};total=0
        for n in names:
            p=PurePosixPath(n);info=z.getinfo(n)
            I.require(not p.is_absolute() and ".." not in p.parts and len(p.parts)<=12 and len(n.encode())<=256
                      and not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16)
                      and info.compress_type==zipfile.ZIP_STORED and not info.flag_bits&1,"Safe stored source member")
            b=z.read(n);total+=len(b);I.require(len(b)<=K.SOURCE_CAP and total<=K.SOURCE_CAP,"Source expanded cap")
            if n!="SOURCE_MANIFEST.json":I.require(I.exact(I.pin(b),{k:expected[n][k] for k in ("bytes","sha256")}),"Full source SHA/CRC/EOF")
            result[n]=b
        # The original 163772 ZIP is a historical reference, not a recovered whole-source claim.
        I.require("provenance/PARENT_FINAL_READS.original.json" in result and "provenance/PARENT_RECOVERY_SCOPE.json" in result,"Complete actual recovered parent readbacks")
        return result

def platform_binding(work,inputs,entry_raw):
    work=Path(work);root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    I.require(work.is_absolute() and work==work.resolve() and str(work).startswith("/content/") and root.parent==work.parent,"Official cloud placement")
    ap=Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]);I.require(ap==work/"hepta-input-attestation.json","Official attestation path")
    ar,am=I.read(ap,64<<10);rr,rm=I.read(work/"hepta-process-resources.json",64<<10);a=I.parse(ar);r=I.parse(rr)
    expected=[dict(name=n,**{k:inputs[n][k] for k in ("bytes","sha256")}) for n in sorted(inputs)]
    I.require(a["schema"]=="hepta-colab-private-input-attestation-cpu600-v1" and a["router_binding"]["task_id"]==K.TASK
              and a["all_file_bytes_verified_before_child"] is True and a["all_file_bytes_unchanged_after_child"] is None
              and a["input_root"]==str(root) and I.exact(sorted(a["files"],key=lambda x:x["name"]),expected)
              and type(a["total_bytes"]) is int and a["total_bytes"]==sum(x["bytes"] for x in expected),"Actual private input binding")
    I.require(r["schema"]=="hepta-colab-private-process-resource-cpu600-v1" and I.exact(r["profile"],K.PROCESS_PROFILE)
              and r["cgroup_enforced"] is False and r["source_imports_before_limits"] is False
              and r["code_sha256"]==I.sha(entry_raw),"Platform source/resource identity")
    for k in ("job_id","payload_sha256","endpoint","kernel_id","session_id"):I.require(I.exact(a[k],r["identity"][k]),"One runtime identity")
    limits={"CPU":[550,560],"AS":[16<<30,16<<30],"FSIZE":[4<<20,4<<20],"NOFILE":[64,64],"CORE":[0,0]}
    I.require(type(r["actual_rlimits"]) is dict and set(r["actual_rlimits"])==set(limits),"All actual rlimits")
    for k,bounds in limits.items():
        row=r["actual_rlimits"][k]
        I.require(type(row) is list and len(row)==2 and all(type(v) is int and 0<=v<=b for v,b in zip(row,bounds)),"Typed platform caps")
    I.require(type(r["affinity"]) is list and len(r["affinity"])==1 and type(r["affinity"][0]) is int
              and type(r["nice"]) is int and r["nice"]>=15,"One CPU nice15")
    return dict(input_attestation=am,resource_attestation=rm,identity=r["identity"]),ar,rr

def asset_bytes(root):
    rows=snapshot_inputs(root);b={n:I.read(Path(root)/n,3<<20,K.PRIVATE_PARTS[n])[0] for n in K.PRIVATE_PARTS}
    raw={"private":b["IMAGE_PRIVATE.part00"]+b["IMAGE_PRIVATE.part01"],"public":b["IMAGE_PUBLIC.zip"]}
    for k,v in raw.items():I.require(I.exact(I.pin(v),{n:C.ARCHIVES[k][n] for n in ("bytes","sha256")}),"Whole original ZIP in memory")
    description=dict(schema=K.PROFILE+".asset-generation",physical_inputs=rows,logical_archives={k:I.pin(v) for k,v in raw.items()},
        historical_rog_origins=C.ARCHIVES,current_path_is_rog_origin=False,whole_private_file_created=False)
    return raw,description

def assets(source,writer):
    raw,description=asset_bytes(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]));originals={}
    for k,b in raw.items():
        writer.put("assets/"+k+".zip",b)
        originals[k]=I.zip_members(b,I.parse((source/"inputs"/(k.upper()+"_MEMBERS.json")).read_bytes()))
    subset=originals["private"]["data/fashion_subset.zip"];I.require(I.exact(I.pin(subset),C.SUBSET),"Exact dataset")
    dataset=I.zip_members(subset,I.parse((source/"inputs/DATASET_MEMBERS.json").read_bytes()))
    selected=I.parse((source/"inputs/REGISTERED_TEST_INPUT.json").read_bytes())
    data={"INPUT.u8":dataset["test.images.u8"][:8*784],"LABELS.u8":dataset["test.labels.u8"][:8],
          "OFFICIAL_INDICES.u32le":dataset["test.indices.u32le"][:32]}
    for key,n in (("images_u8","INPUT.u8"),("labels_u8","LABELS.u8"),("indices_u32le","OFFICIAL_INDICES.u32le")):
        I.require(I.exact(I.pin(data[n]),selected[key]),"Same registered eight");writer.put(n,data[n])
    writer.json("ASSET_BEFORE.json",description);return originals,dataset,data["INPUT.u8"],description

def environment(writer):
    versions={"python":platform.python_version(),"byteorder":sys.byteorder,"executable":sys.executable,
              "physical_executable":str(Path(sys.executable).resolve())}
    for n in ("torch","numpy"):
        try:versions[n+"_distribution"]=importlib.metadata.version(n)
        except importlib.metadata.PackageNotFoundError:versions[n+"_distribution"]=None
    writer.json("ENVIRONMENT_OBSERVED.json",dict(observed=versions,required_policy=K.RUNTIME_POLICY,model_calls_so_far=0))
    import torch
    import numpy as np
    observed=dict(versions,torch=str(torch.__version__),numpy=str(np.__version__));writer.json("ENVIRONMENT_IMPORTED.json",observed)
    def version(s):
        m=re.match(r"^(\d+)\.(\d+)\.(\d+)",s);I.require(m is not None,"Version syntax");return tuple(map(int,m.groups()))
    pv,tv,nv=version(platform.python_version()),version(torch.__version__),version(np.__version__)
    I.require(pv[0]==3 and 10<=pv[1]<=13 and tv[0]==2 and tv[1]>=1 and nv[0] in (1,2) and sys.byteorder=="little","Explicit cloud family gate")
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True);torch.set_default_dtype(torch.float32)
    zero=torch.zeros((1,),dtype=torch.float32,device="cpu");probe=zero.numpy().tobytes()
    writer.json("ENVIRONMENT_CAPABILITY.json",dict(cpu_numpy_probe_hex=probe.hex(),probe_shape=[1],probe_dtype="float32",
        cpu_tensor_operations=1,model_calls=0,torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
        deterministic=torch.are_deterministic_algorithms_enabled(),device=str(zero.device),default_dtype=str(torch.get_default_dtype())))
    I.require(probe==bytes(4) and torch.get_num_threads()==1 and torch.get_num_interop_threads()==1
              and torch.are_deterministic_algorithms_enabled() is True,"Actual CPU/F32/Numpy/configuration")
    paths={"python":str(Path(sys.executable).resolve()),"torch_init":str(Path(torch.__file__).resolve()),
           "numpy_init":str(Path(np.__file__).resolve()),"linear":str(Path(torch.nn.modules.linear.__file__).resolve()),
           "torch_C":str(Path(torch._C.__file__).resolve())}
    before={k:I.read(p,16<<20)[1] for k,p in paths.items()};writer.json("RUNTIME_BEFORE.json",before)
    return torch,np,paths,before

