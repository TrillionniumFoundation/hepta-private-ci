"""Apply one shared set of HCSN weights to actual and zero-write streams."""
import gc
import json
from pathlib import Path
import time
import numpy as np
import torch
from fork_forward import read,restore
from fork_panel import A,check,decode,label,sha
from prefix_panel import ARMS,DELAYS,SCALES,generate,panel


def run(model,t):
    x,z=generate(t)
    start=time.monotonic_ns()
    with torch.inference_mode():
        v=read(model,x)
        u=read(model,z)
    torch.cuda.synchronize()
    end=time.monotonic_ns()
    # Pair only the two runs of this very row. No inter-row statistics here.
    a,b=v[5],u[5]
    check((b==b[:,:,:1]).all())
    check(np.array_equal(v[0],u[0]))
    reps=(v[0],a,b,(a+b)*.5,a-b,np.concatenate((a,b),axis=-1),v[6]-u[6],v[1]-u[1])
    check(len(reps)==len(ARMS))
    y=label(x[:A])
    raw=np.stack([decode(f,y) for f in reps]).astype("<f4").tobytes()
    done=time.monotonic_ns()
    return raw,dict(gap=t,sha256=sha(raw),full_forward_ns=end-start,fit_ns=done-end,
                    actual=[sha(f.tobytes()) for f in v],shadow=[sha(f.tobytes()) for f in u],
                    widths=[a.shape[-1] for a in reps],
                    pairs=int(np.prod(x.shape[:3])),steps=x.shape[-2])


def main(cfg):
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    check(cfg["panel"]==panel())
    card=dict(gpu=torch.cuda.get_device_name(),cuda=str(torch.version.cuda),
              torch=str(torch.__version__),numpy=np.__version__,inputs=panel(),
              tf32=torch.backends.cuda.matmul.allow_tf32,models={})
    pieces=[]
    for key in SCALES:
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        start=time.monotonic_ns()
        pins=cfg["models"][key]
        model,ident,n=restore(key,pins)
        check(ident==pins["payloads"])
        model.to("cuda")
        torch.cuda.synchronize()
        entry=dict(device=str(next(model.parameters()).device),parameters=n,payloads=ident,
                   setup_ns=time.monotonic_ns()-start,probes=[])
        for t in DELAYS:
            raw,g=run(model,t)
            pieces.append(raw)
            entry["probes"].append(g)
        entry["peak_bytes"]=torch.cuda.max_memory_allocated()
        card["models"][key]=entry
        print(key,n,entry["peak_bytes"],flush=True)
        del model
    data=b"".join(pieces)
    card.update(bytes=len(data),sha256=sha(data))
    with Path("prefix_scores.bin").open("xb") as f:
        f.write(data)
    with Path("prefix_device.json").open("x") as f:
        f.write(json.dumps(card,sort_keys=True,allow_nan=False)+"\n")
