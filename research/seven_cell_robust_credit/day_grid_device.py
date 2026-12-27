"""GPU evaluation of the exact 4097-point native score family. Historical oracle only."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import time
import zlib

import numpy as np
import torch

DATA = None


def decode(panel):
    b = zlib.decompress(base64.b64decode(panel["data"],validate=True))
    assert hashlib.sha256(b).hexdigest() == panel["sha256"]
    assert b[:4]==b"DCT1" and len(b)==panel["bytes"]
    pos = 4
    def take(fmt):
        nonlocal pos
        values = struct.unpack_from(fmt,b,pos)
        pos += struct.calcsize(fmt)
        return values
    groups = []
    n = 0
    for y in range(2016,2025):
        rows = [take("<HIQ") for _ in range(48)]
        sides = [[],[]]
        for _ in range(take("<H")[0]):
            w, count = take("<BB")
            assert w < 2 and 0 < count <= 24
            xs = []
            for _ in range(count):
                j,s,err = take("<BII")
                assert j//24 == w and err <= 10**6
                m,d,t = rows[j]
                assert 1 <= m <= 256 and d <= m*10**6 and s <= m*10**6 and d <= t <= m*m*10**6
                xs.append([j%24,m,d,s,t,err])
            assert sorted(set(v[0] for v in xs)) == [v[0] for v in xs]
            sides[w].append(xs)
            n += count
        groups.extend(sides)
    assert pos == len(b) and n == panel["n"] == 24840
    return groups


def sweep(side,device):
    arr = np.zeros((len(side),24,6),dtype=np.int64)
    arr[:,:,1] = 1
    size = []
    for i,day in enumerate(side):
        arr[i,:len(day),:] = day
        size.append(len(day))
    tensor = torch.tensor(arr,device=device,dtype=torch.int64)
    slot = torch.arange(24,device=device)
    widths = torch.tensor(size,device=device)[:,None]
    mask = slot < widths
    chosen = slot < widths//4
    h,m,d,s,t,err = tensor.unbind(-1)
    constant = 4096*m*d
    coefficient = m*s-t
    den = m*m
    # Make keys unique, even in a tie or a partially populated day.
    result = []
    for start in range(0,4097,512):
        w = torch.arange(start,min(start+512,4097),device=device)[:,None,None]
        nom = constant + w*coefficient
        score = torch.div(nom.clamp(min=0),den,rounding_mode="floor").clamp(max=4096000000)
        key = torch.where(mask,32*score+(24-h),-1-slot)
        order = key.argsort(descending=True,dim=-1)
        ranked = err.expand_as(order).gather(-1,order)
        loss = torch.where(chosen,20,ranked).sum(dim=(1,2))
        hits = ((chosen==(ranked>20))&mask).sum(dim=(1,2))
        result.append(torch.stack((loss,hits),dim=1))
    answer = torch.cat(result)
    assert answer.is_cuda and answer.shape == (4097,2)
    return answer


def run():
    assert torch.cuda.is_available() and "T4" in torch.cuda.get_device_name(0)
    start=time.perf_counter_ns()
    groups=decode(DATA)
    torch.cuda.synchronize()
    t=time.perf_counter_ns()
    out=torch.stack([sweep(g,"cuda:0") for g in groups])
    torch.cuda.synchronize()
    end=time.perf_counter_ns()
    assert out.is_cuda and tuple(out.shape)==(18,4097,2)
    table=out.cpu().numpy()
    assert table.min()>=0 and table.max()<2**32
    raw=table.astype("<u4").tobytes()
    with Path("day_grid.bin").open("xb") as f:
        f.write(raw)
    info=dict(device=torch.cuda.get_device_name(0),torch=str(torch.__version__),
              cuda=str(torch.version.cuda),input=DATA["sha256"],shape=list(out.shape),
              device_results=out.is_cuda,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
              peak=torch.cuda.max_memory_allocated(),compute_ns=end-t,elapsed_ns=end-start)
    with Path("day_grid.json").open("x") as f:
        json.dump(info,f,sort_keys=True)
    print(info["device"],info["bytes"],info["sha256"])


if __name__=="__main__":
    run()
