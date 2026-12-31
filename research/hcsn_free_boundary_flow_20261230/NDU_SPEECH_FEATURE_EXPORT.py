#!/usr/bin/env python3
"""Pure private PT -> numeric NPZ/manifest conversion; zero new model calls."""
import argparse,hashlib,io,json,os,sys,time
from pathlib import Path
PT_BYTES=14853461
PT_SHA="58bb6db15faa4f22072f3c7edb4f3ab131e9cdf86f36281142e10fc457c3055e"
RECEIPT_SHA="c011a0135f3be193545a3284e3492091bed119e167c1be92c066da7ac3633c8f"
def need(ok,message):
    if not ok: raise ValueError(message)
def info(a):
    return dict(shape=list(a.shape),dtype=str(a.dtype),bytes=a.nbytes,
                sha256=hashlib.sha256(a.tobytes(order="C")).hexdigest())
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--cache-root",required=True); ap.add_argument("--receipt-json",required=True)
    args=ap.parse_args(); start=time.monotonic(); cpu=time.process_time()
    root=Path(args.cache_root).absolute()
    need(root.resolve()==root and root.is_dir(),"declared cache root")
    receipt_raw=args.receipt_json.encode()
    need(len(receipt_raw)==12962 and hashlib.sha256(receipt_raw).hexdigest()==RECEIPT_SHA,"frozen feature receipt")
    receipt=json.loads(receipt_raw)
    need(receipt["status"]=="PASSED_PARENT_REPLAY_AND_PRIVATE_FEATURE_CACHE","successful cache")
    for r in receipt["split_records"]:
        if r["split"]!="train": need(r["maximum_absolute_error"]<=1e-12 and r["predeclared_tolerance"]==1e-12,"fixed replay gate")
    path=root/"NDU_ORIGINAL_NDU_SPEECH_FEATURES.pt"
    need(path.is_file() and not path.is_symlink() and path.stat().st_size==PT_BYTES,"regular original PT")
    raw=path.read_bytes(); need(hashlib.sha256(raw).hexdigest()==PT_SHA,"frozen PT hash")
    need(not (root/"cache.npz").exists() and not (root/"manifest.json").exists(),"new private exports")
    import numpy as np
    import torch
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    data=torch.load(io.BytesIO(raw),weights_only=True,map_location="cpu")
    need(data["schema"]=="hepta.ndu.original-speech-fixed-feature-cache.v1" and data["arm"]=="original_ndu","cache schema")
    arrays={}
    def add(name,tensor):
        need(type(tensor) is torch.Tensor and tensor.device.type=="cpu" and bool(torch.isfinite(tensor).all()),"numeric CPU tensor")
        a=tensor.detach().contiguous().numpy().copy()
        need(a.dtype in (np.dtype("float64"),np.dtype("int64")) and not a.dtype.hasobject,"fixed numeric dtype")
        arrays[name]=a
    add("W0",data["W"]); add("b0",data["b"])
    split_map={"train":"train","val":"validation","test":"test"}
    fields={"H":"H","Z":"Z","targets":"targets","lengths":"lengths",
            "mse_reference":"original_speech_mse","image_mse":"original_image_mse",
            "image_continuation":"original_image_continuation","speech_continuation":"original_speech_continuation"}
    for alias,split in split_map.items():
        for out,key in fields.items(): add(alias+"_"+out,data["splits"][split]["tensors"][key])
    need(arrays["W0"].shape==(4096,64) and arrays["b0"].shape==(4096,),"frozen head shape")
    npz=root/"cache.npz"
    with os.fdopen(os.open(npz,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as stream:
        np.savez(stream,**arrays); stream.flush(); os.fsync(stream.fileno())
    with np.load(npz,allow_pickle=False) as check:
        need(set(check.files)==set(arrays),"exact numeric NPZ keys")
        for name,a in arrays.items(): need(info(check[name])==info(a),"numeric NPZ identity")

    npz_raw=npz.read_bytes()
    manifest=dict(schema="hepta.wsp.speech-cache.npz.v1",arm="original_ndu",
        source_pt=dict(file=path.name,bytes=PT_BYTES,sha256=PT_SHA),
        feature_receipt_sha256=RECEIPT_SHA,checkpoint=data["checkpoint"],
        checkpoint_generation=data["checkpoint_generation"],source_commit=data["source_commit"],
        source_freeze_sha256=data["source_freeze_sha256"],source_files=data["source_files"],
        prepared_manifest_sha256=data["prepared_manifest_sha256"],source_result_sha256=data["result_sha256"],
        arrays={name:info(a) for name,a in arrays.items()},split_alias_map=split_map,
        support={alias:dict(source_rows=data["splits"][split]["source_rows"],
            sample_ids=data["splits"][split]["sample_ids"],
            normalized_input_identities=data["splits"][split]["normalized_input_identities"],
            batch_offsets=list(range(0,65,8))) for alias,split in split_map.items()},
        original_joint_objectives={alias:dict(own=data["splits"][split]["original_own_objective"],
            common_ndu=data["splits"][split]["original_common_ndu_objective"]) for alias,split in split_map.items()},
        feature_execution_receipt=receipt,
        ndarray_archive=dict(file="cache.npz",bytes=len(npz_raw),sha256=hashlib.sha256(npz_raw).hexdigest()),
        head_contract=dict(weight_shape=[4096,64],hidden_shape=[64,64],preactivation_shape=[64,4096],
            preactivation="H @ W0.T + b0",activation="tanh",mask="arange(4096)<lengths",
            mse="sum((prediction-target)^2*mask,axis=1)/lengths"),
        ndu_contract=dict(implementation="original Torch CPU FP64 implicit backup; no custom native shared library",
            delta=1.,rho=.02,lam=.005,beta=.1,bound=4.,rate_bound=.02,rate=0.,
            atoms=128,probability_per_atom=1./128,image_atoms=64,speech_atoms=64,logits="all zero",
            image_continuation="-.25-image_mse",speech_continuation="-.25-.5*speech_mse",
            F="mean(y)-.1*(sqrt(1+variance(y))-1)",h="1.02*U+.005*log(cosh(U))",
            root_bracket=[-4.,0.],bisection_iterations=80,
            residual_diagnostic_tolerance=2e-12,residual_is_outward_bound=False,
            model_minibatches_do_not_define_separate_ndu_roots=True),
        hcsn_model_configuration=data["model_configuration"],
        no_new_forward_in_export=True,no_optimization=True,no_source_checkpoint_write=True,
        private_arrays_not_for_publication=True)
    metadata=json.dumps(manifest,sort_keys=True,indent=2,allow_nan=False).encode()+b"\n"
    manifest_path=root/"manifest.json"
    with os.fdopen(os.open(manifest_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as stream:
        stream.write(metadata); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(dict(schema="hepta.wsp.speech-cache-export-receipt.v1",status="PASSED",
        root_alias="NDU_SPEECH_CACHE_V1",source_pt_sha256=PT_SHA,source_receipt_sha256=RECEIPT_SHA,
        npz=dict(file="cache.npz",bytes=len(npz_raw),sha256=hashlib.sha256(npz_raw).hexdigest(),mode="0o600"),
        manifest=dict(file="manifest.json",bytes=len(metadata),sha256=hashlib.sha256(metadata).hexdigest(),mode="0o600"),
        arrays=len(arrays),readback_allow_pickle=False,readback_all_array_identities_match=True,
        new_forward_calls=0,parameter_edits=0,training_calls=0,solver_calls=0,
        native_HIA_calls=0,private_paths_published=False,raw_tensors_published=False,
        total_cpu_seconds=time.process_time()-cpu,total_wall_seconds=time.monotonic()-start),
        sort_keys=True,indent=2,allow_nan=False))
if __name__=="__main__": main()
