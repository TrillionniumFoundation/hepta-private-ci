"""Paired dialogue bootstrap from separate marginal gap histograms. No text or dialogue identifiers."""
import hashlib
import json
import numpy as np

ITERS=65536
CHUNK=512
SEED=241225


def prepare(raw):
    hist=json.loads(raw)
    if sorted(hist)!=["full","instant","last","slow","wide"]:
        raise ValueError("members")
    rows=[]
    for name in sorted(hist):
        counts=hist[name]
        if any(type(x) is not int or type(n) is not int or n<=0 or abs(x)>2000 for x,n in counts):
            raise ValueError("cells")
        v=[x for x,n in counts for _ in range(n)]
        if sorted(v)!=v or len(v)!=1000:
            raise ValueError("counts")
        rows.append(v)
    return sorted(hist),np.array(rows,dtype=np.int64)


def summary(raw,values):
    names,rows=prepare(raw)
    if values.shape!=(len(names),ITERS):
        raise ValueError("shape")
    report={}
    for k,r,a in zip(names,rows,values,strict=True):
        ordered=np.sort(a)
        def percentile(p):
            return int(ordered[(ITERS*p+999)//1000-1])
        report[k]=dict(observed=int(r.sum()),points=[percentile(i) for i in (5,25,500,975,995)],
                       nonpositive=int((a<=0).sum()),nonnegative=int((a>=0).sum()))
    return dict(draws=ITERS,seed=SEED,count=1000,report=report,source=hashlib.sha256(raw).hexdigest(),
                sums=hashlib.sha256(np.ascontiguousarray(values,dtype="<i8").tobytes()).hexdigest())


def batches():
    rng=np.random.Generator(np.random.PCG64(SEED))
    for _ in range(ITERS//CHUNK):
        yield rng.integers(0,1000,(CHUNK,1000),dtype=np.int64)


def cpu(raw):
    _,rows=prepare(raw)
    x=np.concatenate([rows[:,take].sum(axis=2,dtype=np.int64) for take in batches()],axis=1)
    return summary(raw,x)


def device(raw):
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name():
        raise ValueError("T4 required")
    _,rows=prepare(raw)
    t=torch.tensor(rows,dtype=torch.int64,device="cuda")
    values=[]
    for sample in batches():
        idx=torch.as_tensor(sample,device="cuda",dtype=torch.int64)
        choices=t[:,idx]
        sums=choices.sum(dim=2)
        if not (idx.is_cuda and choices.is_cuda and sums.is_cuda):
            raise ValueError("placement")
        values.append(sums)
    out=torch.cat(values,dim=1).cpu().numpy()
    torch.cuda.synchronize()
    return dict(device=torch.cuda.get_device_name(),result=summary(raw,out))


if __name__=="__main__":
    with open("gaps.json","x") as f:
        json.dump(device(DATA),f,sort_keys=True)
