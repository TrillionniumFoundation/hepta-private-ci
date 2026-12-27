"""Standalone held-out Monte Carlo. Generate the packed HIA policy payload via funding.py."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import time
import zlib

import torch

PAYLOAD = "@TABLE@"
TABLE_SHA = "@SHA@"
SEED = 6122451
N = 8192


def simulate():
    start = time.monotonic()
    raw = zlib.decompress(base64.b64decode(PAYLOAD))
    if sha256(raw).hexdigest()!=TABLE_SHA:
        raise ValueError("wrong policy")
    device = torch.cuda.get_device_name(0)
    if "T4" not in device:
        raise ValueError("requires a T4")
    torch.manual_seed(SEED)
    table = torch.frombuffer(bytearray(raw),dtype=torch.uint8).reshape(15,257,257).to("cuda")
    trials = torch.arange(257,device="cuda")
    rows = torch.arange(N,device="cuda")
    out = {}
    for num in (28,40,45,50,60,72):
        hits = torch.randint(80,(N,256),device="cuda")<num
        successes = torch.cat((torch.zeros(N,1,dtype=torch.int64,device="cuda"),hits.cumsum(1)),dim=1)
        for j,h in enumerate((16,64,256,1024,4096)):
            entry = {}
            previous = {}
            for index,mode in enumerate(("abandon","forced","fixed")):
                path = table[3*j+index,trials,successes]
                if not path.is_cuda or (path[:,-1]==2).any():
                    raise ValueError("bad horizon")
                reads = (path!=2).to(torch.int32).argmax(1)
                buy = path[rows,reads]==1
                opened = path[:,0]==2
                # Fixed p supplies the exact future-use expectation, unseen by the policy.
                net = buy.double()*(h*(64*(num/80)-36))-4*reads-128*opened.long()
                previous[mode] = net
                entry[mode] = dict(reads=int(reads.sum()),adoptions=int(buy.sum()),
                                   mean=float(net.mean()),se=float(net.std()/(N**.5)))
            for name in ("forced","fixed"):
                diff = previous["abandon"]-previous[name]
                entry["minus_"+name] = [float(diff.mean()),float(diff.std()/(N**.5))]
            out[f"{num}_{h}"] = entry
    torch.cuda.synchronize()
    return dict(device=device,torch=str(torch.__version__),seed=SEED,n=N,table=TABLE_SHA,
                results=out,elapsed_s=time.monotonic()-start)


if __name__=="__main__":
    result = simulate()
    with Path("result.json").open("x") as stream:
        json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
    print(result["device"],result["table"],result["n"])
