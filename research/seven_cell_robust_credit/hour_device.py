"""Vectorized T4 check, no network access. Payload is supplied by hour_pack.py."""
from base64 import b64decode
from hashlib import sha256
from itertools import product
import json
from time import perf_counter_ns
import zlib

import numpy as np
import torch

PAYLOAD = None


def run(payload):
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("T4 not allocated")
    b = zlib.decompress(b64decode(payload["data"],validate=True))
    if len(b)!=132480 or sha256(b).hexdigest()!=payload["checksum"]:
        raise ValueError("public data checksum")
    device = torch.device("cuda:0")
    def array(x):
        return torch.as_tensor(x,dtype=torch.int32,device=device)
    obs = array(np.frombuffer(b,dtype="<u2").astype(np.int32).reshape(12,115,24,2))
    configs = list(product(range(0,769,4),(0,1,2,3,4,6,8,12,16,24,32,48,64,96,128),
                           (0,1,2,4,8,16,32,64,128,256,1024)))
    base,gain,band = array(configs).T.contiguous()
    q = array(payload["quota"])[:,:,None]
    # Each trajectory sees only the present day's score order and previous spending.
    # Only the monitor accesses its actual errors after choices are frozen.
    used = torch.zeros((3,12,len(configs)),dtype=torch.int32,device=device)
    picks = []
    torch.cuda.synchronize()
    t = perf_counter_ns()
    for j in range(115):
        ceiling = torch.minimum(q,(j+1)*q//115+band)
        floor = torch.maximum(q-24*(114-j),(j+1)*q//115-band)
        tax = base+(used-j*q//115)*gain
        scores = -obs[:,j,:,0].contiguous()
        target = -tax.permute(1,0,2).reshape(12,-1).contiguous()
        rank = torch.searchsorted(scores,target,out_int32=True).reshape(12,3,-1).transpose(0,1)
        nxt = torch.maximum(floor,torch.minimum(ceiling,used+rank))
        picks.append((nxt-used).to(torch.uint8))
        used = nxt
    torch.cuda.synchronize()
    expense = perf_counter_ns()-t
    counts = torch.stack(picks)
    if not (int(counts.max())<=24 and bool((used==q).all()) and
            bool((counts.sum(0)==q).all())):
        raise ArithmeticError("quota")
    hit = torch.zeros_like(used)
    loss = torch.zeros_like(used)
    for j in range(115):
        d = obs[:,j,:,1]
        keeping = (d<=20).to(torch.int32)
        for dest,orig,delta in ((hit,keeping,1-2*keeping),(loss,d,20-d)):
            inc = torch.cat((torch.zeros_like(d[:,:1]),delta.cumsum(1,dtype=torch.int32)),dim=1)
            row = inc+orig.sum(1,dtype=torch.int32)[:,None]
            dest += row[None,:,:].expand(3,-1,-1).gather(2,counts[j].long())
    result = torch.stack((hit,loss,used),dim=3)
    torch.cuda.synchronize()
    if result.device.type!="cuda" or result.shape!=(3,12,31845,3):
        raise ArithmeticError("device or grid")
    size = torch.cuda.max_memory_allocated()
    body = result.cpu().numpy().astype("<i4",copy=False)
    witness = counts.cpu().numpy()
    best = []
    for row in body:
        total = row.sum(0)
        i = min(range(len(configs)),key=lambda k:(total[k,1],-total[k,0],k))
        best.append([*configs[i],*map(int,total[i])])
    return dict(input=payload["checksum"],device=torch.cuda.get_device_name(0),
                tensor=str(result.device),torch=str(torch.__version__),cuda=str(torch.version.cuda),
                grid=len(configs),shape=list(body.shape),compute_ns=expense,peak_bytes=size,
                summary=sha256(body.tobytes()).hexdigest(),actions=sha256(witness.tobytes()).hexdigest(),best=best)


if __name__=="__main__":
    data = run(PAYLOAD)
    with open("hour_grid.json","x",encoding="ascii") as output:
        json.dump(data,output,sort_keys=True)
        output.write("\n")
    print(json.dumps(data,sort_keys=True))
