"""T4 forward through the frozen event HCSN. CPU constructs all parameters."""
import base64
import gc
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from scope_panel import SCALES, check, design, inputs_record, panel, sha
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


def run(scale,pins,row):
    start = time.monotonic_ns()
    model,digest,count = restore(scale,pins)
    t0 = time.monotonic_ns()
    check(sha(row)==pins["row"])
    old = model.heads["ACT"]
    initial = np.r_[old.weight[0].numpy(),old.bias[:1].numpy()].astype(float)
    delta = np.frombuffer(row,dtype="<f4").astype(float)-initial
    ref,x = design()
    # Identical batch/sequence shape for reference and queries. No
    # cross-example attention, labels, grouping, or policy feedback.
    features = torch.from_numpy(np.concatenate((ref[None],x))).to("cuda")
    model.to("cuda")
    torch.cuda.synchronize()
    t1 = time.monotonic_ns()
    a = forward_checked(model,features,scan_mode="sequential")
    torch.cuda.synchronize()
    t2 = time.monotonic_ns()
    hidden = a["hidden"]
    fields = {"hidden":hidden,**a["heads"]}
    check(len(fields)==8 and all(v.is_cuda and torch.isfinite(v).all() for v in fields.values()))
    check(all(z.is_cuda and torch.isfinite(z).all() and ((z>=0)&(z<=1)).all()
              for pair in a["state"] for z in pair))
    h = hidden.cpu().numpy()
    act = a["heads"]["ACT"].cpu().numpy()
    rows = inputs_record(h[1:],act[1:],delta,h[0])
    c = time.monotonic_ns()
    evidence = dict(payloads=digest,same_as_retained=digest==pins["payloads"],
                    parameters=count,tensor_count=pins["count"],
                    rows_sha256=sha(rows.tobytes()),input_shape=list(features.shape),
                    hidden_shape=list(hidden.shape),reference_edit=float(h[0,-1].astype(float)
                                                                         @ delta[:-1]+delta[-1]),
                    output_hashes={k:sha(v.cpu().numpy().tobytes()) for k,v in fields.items()},
                    device=str(hidden.device),peak_bytes=torch.cuda.max_memory_allocated(),
                    construct_cpu_ns=t0-start,transfer_ns=t1-t0,forward_ns=t2-t1,
                    reduce_check_ns=c-t2)
    return rows.tobytes(),evidence


def main(config,edits):
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.set_float32_matmul_precision("highest")
    torch.set_num_threads(1)
    check(panel()==config["panel"])
    status = dict(gpu=torch.cuda.get_device_name(),cuda=str(torch.version.cuda),
                  torch=str(torch.__version__),numpy=np.__version__,inputs=panel(),
                  tf32=torch.backends.cuda.matmul.allow_tf32,models={})
    parts = []
    for k in SCALES:
        gc.collect()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        raw,info = run(k,config["models"][k],base64.b64decode(edits[k],validate=True))
        parts.append(raw)
        status["models"][k]=info
        print(k,info["parameters"],info["same_as_retained"],info["rows_sha256"],flush=True)
    data=b"".join(parts)
    status.update(bytes=len(data),sha256=sha(data))
    with Path("scope_witness.bin").open("xb") as f:
        f.write(data)
    with Path("scope_device.json").open("x") as f:
        f.write(json.dumps(status,sort_keys=True,allow_nan=False)+"\n")
