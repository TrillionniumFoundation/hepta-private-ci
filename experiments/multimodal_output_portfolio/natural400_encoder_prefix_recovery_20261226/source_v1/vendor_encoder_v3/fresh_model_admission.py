"""Read-only, full-byte model admission. Never downloads assets or credentials."""
from hashlib import sha1,sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import stat
import sys

API_SHA="b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
LOCK_SHA="d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
MODEL_REV="f9972ac22e696a105c482202646979e33e4b5a1e"
EXPECTED_PARAMS=744371488
API_TENSOR_ELEMENTS=744371512
HISTORICAL_RESULT_SHA="bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3"

def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))

def stable(path,cap):
    path=Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path,*path.parents)):
        raise ValueError("Canonical nonsymlink input")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError("Bounded singly linked regular input")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Input changed during read")
    return raw

def asset_identity(root,api,check):
    root=Path(root)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():
        raise ValueError("Actual canonical fixed model directory")
    members=api["siblings"]
    if (len(members)!=15 or
        {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}!={r["rfilename"] for r in members}):
        raise ValueError("All fifteen complete model assets")
    out={}
    for row in members:
        check();name=row["rfilename"];path=root/name
        if any(p.is_symlink() for p in (path,*path.parents)):
            raise ValueError("Model source must not traverse symlinks")
        n=0;h=sha256();g=sha1()
        with path.open("rb") as f:
            a=os.fstat(f.fileno())
            if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size!=row["size"]:
                raise ValueError("Exact original model file extent")
            g.update(b"blob "+str(a.st_size).encode()+b"\0")
            while True:
                check();chunk=f.read(1048576)
                if not chunk:break
                n+=len(chunk);h.update(chunk);g.update(chunk)
            b=os.fstat(f.fileno())
        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns):
            raise ValueError("Model input changed")
        if (n!=row["size"] or ("lfs" in row and h.hexdigest()!=row["lfs"]["sha256"])
            or ("lfs" not in row and g.hexdigest()!=row["blobId"])):
            raise ValueError("Exact complete model asset hash")
        out[name]={"bytes":n,"sha256":h.hexdigest(),"git_blob_sha1":g.hexdigest()}
    return out

def load(model_root,api_raw,lock_raw,*,store,check):
    if (type(api_raw) is not bytes or type(lock_raw) is not bytes
        or sha256(api_raw).hexdigest()!=API_SHA or sha256(lock_raw).hexdigest()!=LOCK_SHA):
        raise ValueError("Frozen API and complete environment lock")
    api,lock=parse(api_raw),parse(lock_raw)
    if api["sha"]!=MODEL_REV or api["id"]!="google/embeddinggemma-2":
        raise ValueError("Fixed original foundation model")
    actual={d.metadata["Name"].lower().replace("_","-").replace(".","-"):d.version
            for d in importlib.metadata.distributions() if d.metadata.get("Name")}
    if (platform.python_version()!=lock["python"] or actual!=lock["packages"]
        or platform.system()!="Linux" or len(os.sched_getaffinity(0))!=1):
        raise ValueError("Actual complete CPU environment differs")
    assets=asset_identity(model_root,api,check)
    store.capture("encoder_admitted_original_assets",{"api_raw":api_raw,"lock_raw":lock_raw,
        "assets":assets,"python_executable":sys.executable,"model_root":str(model_root),
        "job_identity":os.environ.get("HEPTA_RUNTIME_JOB_ID")})
    tfroot=Path(importlib.metadata.distribution("transformers").locate_file("transformers"))
    originals={}
    for name,record in lock["transformers_sources"].items():
        raw=stable(tfroot/name,262144)
        if (len(raw)!=record["bytes"] or sha256(raw).hexdigest()!=record["sha256"]
            or sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=record["git"]):
            raise ValueError("Actual transformer implementation differs")
        originals[name]=raw
    store.capture("encoder_actual_transformer_sources",originals)
    for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
        os.environ[k]="1"
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false")
    import numpy as np
    import torch
    from PIL import Image
    from transformers import AutoModel,AutoProcessor
    from transformers.video_utils import VideoMetadata
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.manual_seed(0);np.random.seed(0);torch.use_deterministic_algorithms(True)
    if torch.__version__!="2.14.1+cpu" or torch.version.cuda is not None:
        raise ValueError("Fixed CPU torch backend")
    check();store.event("encoder_processor_load_intent",{"assets":assets})
    processor=AutoProcessor.from_pretrained(str(model_root),local_files_only=True,trust_remote_code=False)
    store.capture("encoder_processor_loaded",{"class":type(processor).__module__+"."+type(processor).__qualname__,
        "asset_identity":assets,"note":"Opaque library construction, not a forward tensor return"})
    check();store.event("encoder_model_load_intent",{"assets":assets,"dtype":"torch.float32","attention":"eager"})
    model,loading=AutoModel.from_pretrained(str(model_root),local_files_only=True,
        trust_remote_code=False,dtype=torch.float32,attn_implementation="eager",output_loading_info=True)
    def plain(v):
        if type(v) is set:return sorted(v)
        if type(v) in (list,tuple):return [plain(x) for x in v]
        if type(v) is dict:return {k:plain(x) for k,x in v.items()}
        return v
    store.capture("encoder_model_loading_return",{"loading":plain(loading),
        "class":type(model).__module__+"."+type(model).__qualname__,
        "parameters":sum(p.numel() for p in model.parameters()),
        "note":"Full original weights remain retained by the admitted complete assets"})
    if any(loading.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")):
        raise ValueError("Complete exact model loading")
    if (sum(p.numel() for p in model.parameters())!=EXPECTED_PARAMS
        or model.vision_tower is None or model.audio_tower is None
        or any(p.dtype!=torch.float32 or p.device.type!="cpu" for p in model.parameters())):
        raise ValueError("Exact full CPU F32 model")
    if processor.feature_extractor.sampling_rate!=16000 or processor.feature_extractor.dither!=0:
        raise ValueError("Frozen audio processor")
    for mode in ("image","audio","video"):
        if getattr(processor,mode+"_token_id")!=getattr(model.config,mode+"_token_id"):
            raise ValueError("Original modality token identity")
    model.eval()
    return {"model":model,"processor":processor,"torch":torch,"np":np,"Image":Image,
        "VideoMetadata":VideoMetadata,"assets":assets,"api":api,"model_root":Path(model_root),
        "transformer_originals":originals,"transformer_root":tfroot}
