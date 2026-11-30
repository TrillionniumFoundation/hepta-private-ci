"""Paired frozen-checkpoint wall compression on the registered 512-window panel."""
import ast
import base64
import hashlib
import io
import json
import math
import os
import statistics
import time
import types
import zipfile
from pathlib import Path

os.umask(0o077)
os.nice(15)
os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
for env in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[env]="1"
for env in ("CUDA_VISIBLE_DEVICES","ROCR_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES"):
    os.environ[env]=""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

ROOT=Path.home()/".local/state"
JOB=ROOT/"hepta-compute/jobs/0f63b86519bdf776fb0398d67ec6cfff8aea13685e495fa93907d1674bd06b47"
RESULT=ROOT/"hcsn-3be0-wikitext-wall-svd-v1.json"
DATA=ROOT/"hcsn-3be0-wikitext-canonical-test-panel-v1.u8"
ARMS=["exact","svd1","svd2","svd4","walsh1","walsh2","current_bit","fixed_off"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(src):
    large=[n.value for n in ast.walk(ast.parse(src)) if isinstance(n,ast.Constant) and isinstance(n.value,str) and len(n.value)>1500]
    assert len(large)==1
    return base64.b64decode(large[0])


def architecture():
    original=(JOB/"source.py").read_bytes()
    assert sha(original)=="8638b1bc9e8d0225f818c1ea7bfbed1e7f40898a1c7ff6eca8cbc9ca39053660"
    package=unpack(original)
    assert sha(package)=="ec58b26db07477ca6269000aad82068e77f0bf4c32b75edcd81053605af776cb"
    payload=unpack(package)
    assert sha(payload)=="1fecf230304c15de15ae28cae21e16f37641a70ae4c55d1709251c6efd7ab801"
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        study=z.read("study.py")
        table=json.loads(z.read("tables.json"))
    nodes=[n for n in ast.parse(study).body if getattr(n,"name",None) in ("probabilities_three","Wall","Model","Attention")
        or isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ("D","C","LAYERS","T")]
    env={"nn":nn,"F":F,"torch":torch}
    exec(compile(ast.Module(body=nodes,type_ignores=[]),"<original-package-study>","exec"),env)
    return env,table


def decomposition(table, off):
    u,s,v=np.linalg.svd(table,full_matrices=False)
    # bit zero is the oldest of the six causal positions.
    bits=((np.arange(64)[:,None] >> np.arange(5,-1,-1))&1)*2-1
    masks=((np.arange(64)[:,None] >> np.arange(5,-1,-1))&1).astype(bool)
    basis=np.stack([bits[:,m].prod(axis=1) for m in masks],axis=1)
    c=table.ravel()@basis/64
    np.testing.assert_allclose(basis@c,table.ravel(),atol=1e-14)
    active={"walsh1":masks.sum(1)<=1,"walsh2":masks.sum(1)<=2,
            "current_bit":(masks.sum(1)==0)|((masks.sum(1)==1)&masks[:,-1])}
    approximations={"exact":table,"fixed_off":off}
    for n in (1,2,4):
        approximations["svd"+str(n)]=(u[:,:n]*s[:n])@v[:n]
    approximations.update({arm:(basis[:,include]@c[include]).reshape(8,8) for arm,include in active.items()})
    meta={"singular_values":s.tolist(),"walsh_order_coeff_squared":{str(i):float(np.sum(c[masks.sum(1)==i]**2)) for i in range(7)},
          "one_bit_coefficients_oldest_to_newest":[float(c[(masks.sum(1)==1)&masks[:,j]][0]) for j in range(6)],
          "worst_case_absolute_boundary_error":{k:float(np.max(np.abs(m-table))) for k,m in approximations.items()}}
    return approximations,meta


def rank_boundary(cell,u,s,v,probabilities):
    # Identical original causal probability formation, factorized last lookup.
    U=torch.from_numpy((u*s).astype(np.float32));V=torch.from_numpy(v.T.astype(np.float32))
    def f(self,x):
        batch,seq,_=x.shape
        h=self.after(x+self.ff(self.pre(x)))
        p=self.send(h).reshape(batch,seq,256,6).sigmoid()
        padded=F.pad(p,(0,0,0,0,5,0),value=.5)
        called=torch.stack([padded[:,j:j+seq,:,j] for j in range(6)],dim=-1)
        left=probabilities(called[...,:3].float())
        right=probabilities(called[...,3:].float())
        return ((left@U)*(right@V)).sum(-1)
    cell.boundary=types.MethodType(f,cell)


def run():
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    raw=DATA.read_bytes();assert sha(raw)=="8617611018f87d46c4ec864d064bccb0c57435d03d3c90632c8cff06ba9d084a"
    rows=torch.from_numpy(np.frombuffer(raw,dtype=np.uint8).reshape(512,22).copy()).long()
    d=JOB/"outputs/artifacts";rb=(d/"result.json").read_bytes()
    assert sha(rb)=="8e4d62ecd15313553eef7d3505c65deeb4f462e2256f47b0fd36226e03072ad2"
    r=json.loads(rb);assert r["panel_ids"]["test"]["data_sha256"]==sha(raw)
    env,tables=architecture();out={"schema":"wikitext-frozen-wall-compression-v1","base_result_sha256":sha(rb),
        "panel_sha256":sha(raw),"source_sha256":sha(Path(__file__).read_bytes()),"device":"CPU FP32 on original FP16 deployment state",
        "comparisons":ARMS,"seeds":[],"per_case_timing":"single low-priority core with no synchronization across unrelated system work; diagnostic inference only"}
    off=((np.array(tables["off"])-tables["center"])/tables["scale"]).reshape(8,8).astype(np.float16).astype(np.float64)
    with torch.inference_mode(),zipfile.ZipFile(d/"weights.zip") as weights:
        for seed in r["configuration"]["seeds"]:
            key=f"full-{seed}";item=r["arms"][key]["deploy"];wb=weights.read(item["file"]);assert sha(wb)==item["sha256"]
            state=torch.load(io.BytesIO(wb),weights_only=True,map_location="cpu")
            net=env["Model"]("full",tables).eval();net.load_state_dict(state)
            dense=net.blocks[0].table.double().numpy().copy()
            assert all(np.array_equal(b.table.double().numpy(),dense) for b in net.blocks)
            approx,spectrum=decomposition(dense,off)
            u,s,v=np.linalg.svd(dense,full_matrices=False)
            seedrow={"seed":seed,"archive_sha256":sha(wb),"registered_T4_cold_panel_bpb":item["cold_test_bpb"],"arms":{}}
            # Every fixed choice is evaluated, no tuning or BP.
            for arm in ARMS:
                net=env["Model"]("full",tables).eval();net.load_state_dict(state)
                if arm.startswith("svd"):
                    n=int(arm[-1])
                    for cell in net.blocks:rank_boundary(cell,u[:,:n],s[:n],v[:n],env["probabilities_three"])
                elif arm!="exact":
                    for cell in net.blocks:cell.table.copy_(torch.from_numpy(approx[arm]).float())
                # Warm and verify the genuinely factorized path against a dense
                # representation of the same approximated wall before scoring.
                first=net(rows[:4,:-1])
                dense_alt=env["Model"]("full",tables).eval();dense_alt.load_state_dict(state)
                for cell in dense_alt.blocks:cell.table.copy_(torch.from_numpy(approx[arm]).float())
                equiv=float((dense_alt(rows[:4,:-1])-first).abs().max())
                assert equiv<.007
                logits=[];loss=[];times=[];observed=0
                for batch in rows.split(16):
                    start=time.perf_counter();pred=net(batch[:,:-1]);times.append(time.perf_counter()-start)
                    ce=F.cross_entropy(pred.flatten(0,1),batch[:,1:].flatten(),reduction="none").reshape(-1,21)
                    logits.append(pred);loss.append(ce.double().mean(1)/math.log(2.));observed+=len(batch)*21
                pred=torch.cat(logits);bpb=torch.cat(loss)
                if arm=="exact":
                    original=pred.clone();baseline=bpb.clone()
                delta=bpb-baseline
                seedrow["arms"][arm]={"bpb":float(bpb.mean()),"delta_bpb":float(delta.mean()),
                    "max_per_window_abs_bpb":float(delta.abs().max()),"changed_argmax_tokens":int((pred.argmax(-1)!=original.argmax(-1)).sum()),
                    "target_tokens":observed,"max_logit_abs_delta":float((pred-original).abs().max()),
                    "mean_block_forward_ms":statistics.mean(times)*1000,
                    "dense_equivalence_max_logit_abs":equiv}
            out["geometry"]=spectrum;out["seeds"].append(seedrow)
            tmp=RESULT.with_suffix(".tmp");tmp.write_text(json.dumps(out,sort_keys=True));tmp.replace(RESULT)
            print("score",seed,[round(seedrow["arms"][m]["delta_bpb"],7) for m in ARMS],flush=True)


if __name__=="__main__":
    run()
