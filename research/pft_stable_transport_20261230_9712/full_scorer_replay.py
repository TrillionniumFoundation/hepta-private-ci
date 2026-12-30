"""Replay the complete frozen scorer subgraph with original native tensor shapes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import resource
import struct
import tarfile
import sys
import time
import numpy as np
import torch
from torch.nn import functional as F

BASE_SLICE_SHA = "242fbf9af6a180f06cf5cf355c4fb977d1495d3418494520d3cb344c09fe01df"
FRESH_SHA = "7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1"
PAYLOAD_SHA = "34c39d8f2938fb30c18a611e7a9746362f523323c666c70c1de04871425d494b"
ADAPTER_SHA = "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
FIELDS = {
    "scorer.0.bias": ([768], 0, 1536, "5bb471bafc94237c15c10c6612481d975a4f99e0d1f4b038feccc358d012dfd6"),
    "scorer.0.weight": ([768], 1536, 3072, "6dafe4709a848910385411be08be42f0f1081a45560678373a32b935bff3ad0b"),
    "scorer.1.bias": ([768], 3072, 4608, "6ae04a81761fb2144e2a74d3f05a001b3930a42fc186b61b941c37b0470a6db6"),
    "scorer.1.weight": ([768,768], 4608, 1184256, "0929ef55457361195de8e3575f05164d8107321fcee97bc0b9d4b8319010b545"),
    "scorer.3.bias": ([1], 1184256, 1184258, "762bca1c1aa198668ac63193e31b09c50c43465f98afddd169096c8746b7b496"),
    "scorer.3.weight": ([1,768], 1184258, 1185794, "d2379f15c1115b3c3b61def259e4f643982805204a08e215868ba7bc002a54da"),
}
FACTORS = {
    "model.scorer.1.A": ([2,768], "0df83a748ddb2bb16c70f77b293f2977a3c0d984c843f8a70c2bfbfc15dc8607"),
    "model.scorer.1.B": ([4,2], "8d94f739bb987cbe39966e4ffd75084245a97b2ea6ce7d06f1987bfcb3f13832"),
    "model.scorer.3.A": ([1,768], "0fd9497da3a574aad9b97d5527487f9d9a07f4339433961c24cff033657bd595"),
    "model.scorer.3.B": ([1,1], "7017ca1b53a4f2036ae5da8e9bf7a46245097e8cfac0b9db83da539aca048370"),
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def tensor_info(value):
    a=value.detach().cpu().numpy()
    return {"shape":list(a.shape),"dtype":str(a.dtype),"sha256":sha(np.ascontiguousarray(a).tobytes())}

def comparison(actual, expected):
    a=actual.detach().numpy()
    return {"shape":list(a.shape),"dtype":str(a.dtype),
            "finite":bool(np.isfinite(a).all()),
            "bitwise_equal":bool(np.array_equal(a.view(np.uint32), expected.view(np.uint32))),
            "max_abs_error":float(np.max(np.abs(a.astype(np.float64)-expected.astype(np.float64)))),
            "actual_sha256":sha(np.ascontiguousarray(a).tobytes()),
            "captured_sha256":sha(np.ascontiguousarray(expected).tobytes())}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--base-slice",type=Path,required=True)
    parser.add_argument("--fresh-tensors",type=Path,required=True)
    parser.add_argument("--payload",type=Path,required=True)
    parser.add_argument("--out-dir",type=Path,required=True)
    parser.add_argument("--expected-source-sha256",required=True)
    args=parser.parse_args()
    started=time.perf_counter()
    if sha(Path(__file__).read_bytes())!=args.expected_source_sha256:
        raise RuntimeError("Frozen source changed before execution")
    if str(torch.__version__)!="2.13.0+cpu" or torch.version.cuda is not None or torch.version.hip is not None:
        raise RuntimeError("Original CPU Torch environment mismatch")
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    raw=args.base_slice.read_bytes();fresh_raw=args.fresh_tensors.read_bytes();archive=args.payload.read_bytes()
    if len(raw)!=1185794 or sha(raw)!=BASE_SLICE_SHA or sha(fresh_raw)!=FRESH_SHA or sha(archive)!=PAYLOAD_SHA:
        raise RuntimeError("Frozen numerical inputs mismatch")
    weights={}
    for name,(shape,lo,hi,expected) in FIELDS.items():
        a=np.frombuffer(raw[lo:hi],dtype="<f2").reshape(shape).astype("<f4")
        if sha(a.tobytes())!=expected:raise RuntimeError("Original captured base tensor mismatch")
        weights[name]=torch.from_numpy(a)
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz") as z:
        child=z.extractfile("adapters/child.safetensors").read()
        common=z.extractfile("source/laya_common.py").read()
        rowlora=z.extractfile("runtime/learn/laya_cell/model.py").read()
    if sha(child)!=ADAPTER_SHA:
        raise RuntimeError("Original child adapter mismatch")
    header_length=struct.unpack("<Q",child[:8])[0];header=json.loads(child[8:8+header_length]);begin=8+header_length
    factors={}
    for name,(shape,expected) in FACTORS.items():
        spec=header[name]
        if spec["dtype"]!="F32" or spec["shape"]!=shape:raise RuntimeError("Adapter tensor type mismatch")
        lo,hi=spec["data_offsets"];a=np.frombuffer(child[begin+lo:begin+hi],dtype="<f4").reshape(shape).copy()
        if sha(a.tobytes())!=expected:raise RuntimeError("Original captured adapter tensor mismatch")
        factors[name]=torch.from_numpy(a)
    if sha(common)!="09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f" or sha(rowlora)!="64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d":
        raise RuntimeError("Original operation source mismatch")
    args.out_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=args.out_dir/"FULL_SCORER_BASELINE_RESULT.json";private=args.out_dir/"FULL_SCORER_Z.private.npz"
    if target.exists() or private.exists():raise RuntimeError("Preserve existing baseline evidence")
    body_rows=torch.tensor([0,1,2,3],dtype=torch.int64,device="cpu")
    head_rows=torch.tensor([0],dtype=torch.int64,device="cpu")
    records=[];captured_z={}
    with np.load(io.BytesIO(fresh_raw),allow_pickle=False) as original,torch.no_grad():
        for index in (0,15,31):
            for order in (0,1):
                prefix=f"r{index:02d}_o{order}"
                m=original[prefix+"_child_m"]
                if m.shape!=(1,7,768) or m.dtype!=np.float32:raise RuntimeError("Original group dimensions")
                x=torch.from_numpy(np.ascontiguousarray(m).copy())
                h1=F.layer_norm(x,(768,),weights["scorer.0.weight"],weights["scorer.0.bias"],1e-5)
                z=F.linear(h1,weights["scorer.1.weight"],weights["scorer.1.bias"]).index_add(
                    -1,body_rows,F.linear(F.linear(h1,factors["model.scorer.1.A"]),factors["model.scorer.1.B"]))
                h3=F.gelu(z,approximate="none")
                logits=F.linear(h3,weights["scorer.3.weight"],weights["scorer.3.bias"]).index_add(
                    -1,head_rows,F.linear(F.linear(h3,factors["model.scorer.3.A"]),factors["model.scorer.3.B"])).squeeze(-1)
                checks={name:comparison(value,original[prefix+"_child_"+name])
                        for name,value in (("h1",h1),("h3",h3),("logits",logits))}
                if any(value.dtype!=torch.float32 or value.device.type!="cpu" for value in (x,h1,z,h3,logits)):
                    raise RuntimeError("Unexpected execution dtype or device")
                captured_z[prefix+"_child_z"]=z.detach().numpy().copy()
                records.append({"group":prefix,"input_shape":[1,7,768],"checks":checks,
                                "pre_GELU_z_identity":tensor_info(z),"pre_GELU_z_finite":bool(torch.isfinite(z).all())})
    np.savez_compressed(private,**captured_z)
    unchanged=sha(args.base_slice.read_bytes())==BASE_SLICE_SHA and sha(args.fresh_tensors.read_bytes())==FRESH_SHA and sha(args.payload.read_bytes())==PAYLOAD_SHA
    if not unchanged or torch.cuda.is_initialized():raise RuntimeError("Read-only/native environment invariant failed")
    usage=resource.getrusage(resource.RUSAGE_SELF)
    result={"schema":"pft-laya-full-native-scorer-baseline-v1",
            "source_sha256":args.expected_source_sha256,"base_model_sha256":"9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204",
            "base_slice_sha256":BASE_SLICE_SHA,"base_slice_bytes":len(raw),"original_fresh_npz_sha256":FRESH_SHA,
            "original_payload_sha256":PAYLOAD_SHA,"child_adapter_sha256":ADAPTER_SHA,
            "original_common_source_sha256":sha(common),"original_RowLoRA_source_sha256":sha(rowlora),
            "python":sys.version,"numpy":np.__version__,"torch":str(torch.__version__),
            "device":"cpu","dtype":"torch.float32","torch_threads":torch.get_num_threads(),
            "torch_interop_threads":torch.get_num_interop_threads(),
            "operation_sequence":["LayerNorm(eps=1e-5)","Linear(768,768)+index_add(rows0..3,linear(linear(h1,A1),B1))","GELU(approximate=none)","Linear(768,1)+index_add(row0,linear(linear(h3,A3),B3))"],
            "original_full_linear_output_shapes_preserved":True,"groups_concatenated_for_execution":False,
            "records":records,"all_h1_h3_logits_bitwise_equal":all(c["bitwise_equal"] for r in records for c in r["checks"].values()),
            "all_outputs_finite":all(r["pre_GELU_z_finite"] and all(c["finite"] for c in r["checks"].values()) for r in records),
            "pre_GELU_private_artifact":{"filename":private.name,"bytes":private.stat().st_size,"sha256":sha(private.read_bytes()),"arrays":len(captured_z)},
            "input_files_unchanged":unchanged,"encoder_forwards":0,"fitting_steps":0,"production_writes":0,"GPU_initialized":False,
            "population_quality_evaluated":False,"native_production_quality_gate_admission_claimed":False,
            "cost":{"wall_seconds_after_import":time.perf_counter()-started,"process_cpu_user_seconds":usage.ru_utime,
                    "process_cpu_system_seconds":usage.ru_stime,"process_peak_rss_kib":usage.ru_maxrss}}
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"result_sha256":sha(target.read_bytes()),"result_bytes":target.stat().st_size,
                      "all_h1_h3_logits_bitwise_equal":result["all_h1_h3_logits_bitwise_equal"],
                      "all_outputs_finite":result["all_outputs_finite"],"pre_GELU_private_artifact":result["pre_GELU_private_artifact"],"cost":result["cost"]}),flush=True)
    if not (result["all_h1_h3_logits_bitwise_equal"] and result["all_outputs_finite"]):raise SystemExit(1)

if __name__=="__main__":
    main()
