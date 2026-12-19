"""Paired inertial streams, six classes. Protocol and interpretation in HAR_ZH.md."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import traceback
from urllib.request import urlopen
from zipfile import ZipFile

import torch
import torch.nn.functional as F
import numpy as np
import cuda_hx as hx
import flow
import torch_compare as tc

URL = "https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip"
SHA = "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0"


def load():
    file = Path("UCI HAR Dataset.zip")
    if file.is_file():
        data = file.read_bytes()
    else:
        with urlopen(URL,timeout=60) as r, ZipFile(BytesIO(r.read(70000000))) as outer:
            item = outer.getinfo("UCI HAR Dataset.zip")
            if item.file_size!=60999314:
                raise ValueError("UCI archive size")
            data = outer.read(item)
    if hashlib.sha256(data).hexdigest()!=SHA:
        raise ValueError("UCI dataset hash")
    sets = []
    with ZipFile(BytesIO(data)) as z:
        for split in ("train","test"):
            def column(which, typ=float):
                key = f"UCI HAR Dataset/{split}/{which}_{split}.txt"
                return np.loadtxt(BytesIO(z.read(key)),dtype=typ)
            a = np.stack([column("Inertial Signals/"+s+"_"+j)
                          for s in ("total_acc","body_gyro") for j in "xyz"],-1)
            sets.append([a,column("y",int)-1,column("subject",int)])
    (a,y,i),(b,z,j) = sets
    if (a.shape!=(7352,128,6) or b.shape!=(2947,128,6) or len(set(i)&set(j))
            or len(set(i))!=21 or len(set(j))!=9):
        raise ValueError("split or sensor mismatch")
    x = (np.concatenate((a,b))-a.mean((0,1)))/(a.std((0,1))+1e-6)
    return (torch.tensor(x,dtype=torch.float32,device="cuda"),
            torch.tensor(np.r_[y,z],device="cuda"),j)


def report(test,y,group):
    ok = (test.argmax(-1)==y[7352:]).cpu().numpy()
    return [int(ok.sum()),round(F.cross_entropy(test,y[7352:]).item(),6),
            [int(ok[group==g].sum()) for g in sorted(set(group))]]


def fit(name,seed,x,y,group,table,pos,warm=False):
    kind = "hx" if name in ("leak","acc","gyro") else name
    if name=="acc": x = x[:,:,:3]
    if name=="gyro": x = x[:,:,3:]
    src = flow if kind=="hx" else tc.baselines
    start = tc.begin()
    p = tc.tensor_map(src.init(kind,x.shape[2],16,6,np.random.default_rng(seed)),"cuda",x.dtype)
    opt = torch.optim.Adam(list(p.values()),lr=.005)
    rng = np.random.default_rng(seed+1000)
    def forward(q):
        if kind=="hx": return hx.fused(p,q,table)
        return tc.predict(kind,p,q,table,pos)
    for epoch in range(15):
        order = torch.tensor(rng.permutation(7352),device="cuda")
        for ix in order.split(256):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(forward(x[ix]),y[ix])
            loss.backward()
            opt.step()
            if warm: return
    with torch.no_grad():
        logits = torch.cat([forward(q) for q in x[7352:].split(256)])
        if not torch.isfinite(logits).all().item(): raise ValueError("diverged")
        timing = tc.stop(*start)
        result = [name,seed,sum(v.numel() for v in p.values()),round(timing["seconds"],6),
                  timing["peak_extra_bytes"],*report(logits,y,group)]
        if x.shape[-1]==6:
            for part in (slice(0,3),slice(3,None)):
                q = x[7352:].clone()
                q[:,:,part] = 0
                t = torch.cat([forward(u) for u in q.split(256)])
                result.append(int((t.argmax(-1)==y[7352:]).sum().item()))
        else: result.extend([None,None])
        if kind=="hx":
            wire = torch.cat([hx.Boundary.apply(u@p["win"]+p["b"],p["w"],table)
                              for u in x[7352:].split(256)])
            prev = F.pad(wire[:,:-1],(0,0,1,0))
            margin = .32+(wire-.35*prev)/2.6
            falls = (margin<=0)&(F.pad(margin[:,:-1],(0,0,1,0),value=.32)>0)
            result.append(round(falls.float().mean().item(),7))
        else: result.append(None)
        return result


def solve(name,seed,x,y,group,table):
    start = tc.begin()
    count = 0
    if name!="raw":
        p = tc.tensor_map(flow.init("hx",6,16,6,np.random.default_rng(seed)),"cuda",x.dtype)
        count = sum(p[k].numel() for k in ("win","b","w"))
        x = torch.cat([hx.Boundary.apply(u@p["win"]+p["b"],p["w"],table)
                       for u in x.split(256)])
    mu = x.mean(1)
    std = x.std(1,unbiased=False)
    delta = x.diff(dim=1).abs().mean(1)
    kv = torch.cat([mu,std,delta],1).double()
    a,b = kv[:7352].mean(0),kv[:7352].std(0,unbiased=False)+1e-6
    f = F.pad((kv-a)/b,(0,1),value=1.)
    w = torch.linalg.solve(f[:7352].T@f[:7352]+7.352*torch.eye(f.shape[1],device=x.device,dtype=f.dtype),
                           f[:7352].T@F.one_hot(y[:7352],6).double())
    logits = f[7352:]@w
    if not torch.isfinite(logits).all().item(): raise ValueError("diverged")
    timing = tc.stop(*start)
    return [name,seed,count+w.numel(),round(timing["seconds"],6),timing["peak_extra_bytes"],
            *report(logits,y,group)]


def main():
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.manual_seed(422)
    x,y,group = load()
    c = torch.tensor(np.stack([flow._CALL.c.T,flow._PANIC.c.T],axis=2),device="cuda").float()
    leak = torch.zeros_like(c)
    leak[:,3,0],leak[:,3,1] = flow.C0,flow.P0
    pos = torch.tensor(tc.baselines._positions(128,16),device="cuda").float()
    out = dict(device=torch.cuda.get_device_name(),version=str(torch.__version__),
               group_sizes=[int((group==g).sum()) for g in sorted(set(group))],
               fields="model seed weights seconds extra_bytes hits CE per_person_hits no_acc_hits no_gyro_hits down_per_cell_step",
               trained=[],ridge=[])
    kinds = ("hx","leak","lif","transformer","wide","acc","gyro")
    for name in kinds:
        fit(name,7,x,y,group,leak if name=="leak" else c,pos,True)
    with torch.no_grad():
        solve("raw",7,x,y,group,c)
        solve("fixed",7,x,y,group,c)
    for seed in (13,41,97):
        for name in np.random.default_rng(seed).permutation(kinds).tolist():
            out["trained"].append(fit(name,seed,x,y,group,leak if name=="leak" else c,pos))
        with torch.no_grad():
            for name,table in [("raw",c),("fixed",c),("fixed_leak",leak)]:
                out["ridge"].append(solve(name,seed,x,y,group,table))
    return out


if __name__=="__main__":
    try:
        result = json.dumps(main(),allow_nan=False,separators=(",",":"))
    except Exception:
        result = json.dumps({"failure":traceback.format_exc()[-2000:]})
    Path("result.json").write_text(result)
