"""Exhaust the six bounded marginal-decision weights on a T4, using revealed public pairs."""
from base64 import b64decode
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns
import zlib

import numpy as np
import torch

EXAMPLES = None


def evaluate(info):
    data = zlib.decompress(b64decode(info["payload"],validate=True))
    if sha256(data).hexdigest()!=info["code"]:
        raise ValueError("input")
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("required T4")
    raw = np.frombuffer(data,dtype=[("x","i1",6),("d","<u2"),("a","<i4"),("h","i1")])
    sizes = [v[2] for v in info["schedule"]]
    assert len(sizes)==96 and sum(sizes)==len(raw) and min(sizes)>0
    params = list(product((-4,-2,-1,0,1,2,4),repeat=6))
    # Carry out only integer-valued operations with exact binary32 intermediates.
    # Each score partial sum is bounded by 3048. Each nonzero reward contributes
    # to one site only. Every partial sum is bounded by that site's L1 norm.
    bins = np.zeros((len(raw),len(sizes),3),dtype=np.int32)
    pos = 0
    for j,size in enumerate(sizes):
        view = slice(pos,pos+size)
        bins[view,j,0] = raw["a"][view]
        bins[view,j,1] = raw["h"][view]
        bins[view,j,2] = 1
        pos += size
    assert np.abs(bins.astype(np.int64)).sum(0).max()<2**24 and np.abs(raw["x"].astype(np.int16)).max()<=127
    assert raw["d"].max()<=3048
    torch.backends.cuda.matmul.allow_tf32 = False
    def gpu(v):
        return torch.tensor(np.array(v,dtype=np.float32),device="cuda:0")
    features,prices,target,choices = gpu(raw["x"]).T.contiguous(),gpu(raw["d"]),gpu(bins.reshape(len(raw),-1)),gpu(params)
    torch.cuda.synchronize()
    t = perf_counter_ns()
    masks = sha256()
    totals = sha256()
    passes = 0
    for tile in choices.split(1024):
        move = tile@features>prices
        outcomes = move.float()@target
        assert outcomes.is_cuda and move.is_cuda and torch.equal(outcomes,outcomes.round())
        a = move.cpu().numpy().astype(np.uint8)
        b = outcomes.to(torch.int32).cpu().numpy().astype("<i4",copy=False)
        masks.update(a.tobytes())
        totals.update(b.tobytes())
        passes += int(a.sum())
    torch.cuda.synchronize()
    return dict(input=info["code"],configs=len(params),positions=len(raw),moves=passes,
                mask=masks.hexdigest(),summary=totals.hexdigest(),elapsed_ns=perf_counter_ns()-t,
                peak=torch.cuda.max_memory_allocated(),torch=str(torch.__version__),
                cuda=str(torch.version.cuda),device=torch.cuda.get_device_name(0))


if __name__=="__main__":
    result = evaluate(EXAMPLES)
    with Path("margin_device.json").open("x") as out:
        out.write(json.dumps(result,sort_keys=True)+"\n")
