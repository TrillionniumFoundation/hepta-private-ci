"""Delayed query against the fully reconstructed HCSN event weights."""
import gc
import json
from pathlib import Path
import time

import numpy as np
import torch

from fork_panel import A, ARMS, BLOCKS, DELAYS, SCALES, SEEDS, check, decode, generate, label, panel, sha
from frozen.direct_stem_20261227.consumer import forward_checked
from frozen.direct_stem_20261227.program import DirectProgram
from frozen.direct_stem_20261227.upstream.model import HCSNStem


def restore(scale,expected):
    # Only one CPU instance and one device instance at a time.
    p = DirectProgram(scale)
    model = HCSNStem(p.config,device="meta",dtype=torch.float32)
    model.requires_grad_(False)
    model.to_empty(device="cpu")
    params = dict(model.named_parameters())
    check(len(params)==len(p.specs)==expected["count"])
    check(not list(model.named_buffers()))
    count = 0
    digests = []
    for spec in p.specs:
        v = params.pop(spec.name)
        check(tuple(v.shape)==tuple(spec.shape) and not v.requires_grad and v.device.type=="cpu")
        a = v.numpy().reshape(-1)
        step = 1<<20
        for i in range(0,len(a),step):
            u = p.fill(spec,i,min(step,len(a)-i))
            check(np.isfinite(u).all())
            a[i:i+len(u)] = u
        digests.append((spec.name,sha(a.astype("<f4",copy=False).tobytes())))
        count += len(a)
    check(not params and count==expected["scalars"])
    digest = sha(json.dumps(sorted(digests),separators=(",",":")).encode())
    return model.eval(),digest,count


def read(model,x):
    # A fresh initial state for each row. No history or label is fed to
    # any readout other than its designated representation.
    rows=x.reshape(-1,*x.shape[-2:])
    width=model.config.width
    layer_index=torch.arange(16,device="cuda")*(width//16)
    blocks=[]
    step=8*max(1,min(24,1536//(8*x.shape[-2])))
    for i in range(0,len(rows),step):
        z=torch.from_numpy(rows[i:i+step]).to("cuda")
        out=forward_checked(model,z,scan_mode="sequential")
        h=out["hidden"][:,-1]
        m=out["heads"]["MEM"][:,-1]
        c=z[:,-1]
        pred=torch.stack((.75*c[:,4]+.25*c[:,28],.5*(c[:,5]-c[:,6]),
                          .5*c[:,6]+.25*(c[:,29]+c[:,30]),.5*(c[:,7]+c[:,31])),dim=-1)
        s=out["state"]
        # Use identical input projection dimensions to form the innovation.
        innovation=h-model.input_projection(z)[:,-1]
        fields=[c,m,m-pred,h,innovation,torch.cat(s[0],1),torch.cat(s[-1],1),
                torch.cat([t.index_select(1,layer_index) for p in s for t in p],1)]
        check(len(fields)==len(ARMS) and all(a.is_cuda and torch.isfinite(a).all() for a in fields))
        blocks.append([a.contiguous().cpu().numpy() for a in fields])
        del out,fields,s
    return [np.concatenate(a).reshape(BLOCKS,2,4,-1) for a in zip(*blocks,strict=True)]


def evaluate(key,config):
    pins=config["models"][key]
    start=time.monotonic_ns()
    model,payload,count=restore(key,pins)
    check(payload==pins["payloads"])
    model.to("cuda")
    torch.cuda.synchronize()
    setup=time.monotonic_ns()-start
    parts=[]
    checks=[]
    for seed,delay in zip(SEEDS,DELAYS,strict=True):
        x=generate(seed,delay)
        t=time.monotonic_ns()
        with torch.inference_mode():
            reps=read(model,x)
        torch.cuda.synchronize()
        v=time.monotonic_ns()
        train=label(x[:A])
        values=np.stack([decode(m,train) for m in reps]).astype("<f4")
        finish=time.monotonic_ns()
        raw=values.tobytes()
        checks.append(dict(delay=delay,widths=[z.shape[-1] for z in reps],
                           representations=[sha(z.tobytes()) for z in reps],
                           sha256=sha(raw),forward_and_features_ns=v-t,fit_and_predict_ns=finish-v))
        parts.append(raw)
    return b"".join(parts),dict(payloads=payload,parameters=count,setup_ns=setup,probes=checks,
                                device=str(next(model.parameters()).device),
                                peak_bytes=torch.cuda.max_memory_allocated())


def main(config):
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    check(panel()==config["panel"])
    info=dict(gpu=torch.cuda.get_device_name(),cuda=str(torch.version.cuda),
              torch=str(torch.__version__),numpy=np.__version__,inputs=panel(),
              tf32=torch.backends.cuda.matmul.allow_tf32,models={})
    parts=[]
    for k in SCALES:
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        data,entry=evaluate(k,config)
        parts.append(data)
        info["models"][k]=entry
        print(k,entry["parameters"],entry["peak_bytes"],flush=True)
    raw=b"".join(parts)
    info.update(bytes=len(raw),sha256=sha(raw))
    with Path("fork_scores.bin").open("xb") as f:
        f.write(raw)
    with Path("fork_device.json").open("x") as f:
        f.write(json.dumps(info,sort_keys=True,allow_nan=False)+"\n")
