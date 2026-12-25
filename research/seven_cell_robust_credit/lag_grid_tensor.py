"""CUDA/NumPy fixed-weight sweep. Integer dot products use signed base-2^20 digits."""
from hashlib import sha256
import json

DIGIT=1<<20


def split(row):
    v=list(row)
    pieces=[]
    while not pieces or any(v):
        current=[(1 if q>=0 else -1)*(abs(q)%DIGIT) for q in v]
        pieces.append(current)
        v=[(x-y)//DIGIT for x,y in zip(v,current,strict=True)]
    return pieces


def solve(record,gpu):
    x,y,den,base,adds=record
    n=len(x)
    if not 0<n<=384 or max(map(abs,x+y))>1<<48 or den<=0:
        raise ValueError("domain")
    if not len(y)==len(base)==len(adds)==n or n*DIGIT**2>=1<<62:
        raise ValueError("digit capacity")
    if gpu:
        import torch
        def tensor(raw):
            return torch.tensor(raw,device="cuda",dtype=torch.int64)
        def host(a):
            return a.cpu().numpy()
    else:
        import numpy as np
        def tensor(raw):
            return np.array(raw,dtype=np.int64)
        def host(a):
            return a
    q=tensor(list(range(4097)))[:,None]
    raw=(4096-q)*tensor(x)+q*tensor(y)
    forecast=((abs(raw)+2048)>>12)*((raw>0)*1-(raw<0)*1)
    displacement=forecast-tensor(x)
    sign=(displacement>0)*1-(displacement<0)*1
    parts=[sign*((abs(displacement)>>(20*j))&(DIGIT-1)) for j in range(3)]
    def dot(left,right):
        result=[0]*4097
        for i,a in enumerate(left):
            for j,b in enumerate(right):
                products=host((a*b).sum(1)).tolist()
                result=[v+(t<<(20*(i+j))) for v,t in zip(result,products,strict=True)]
        return result
    squared=dot(parts,parts)
    terms=dot(parts,[tensor(row) for row in split(base)])
    bias=dot(parts,[tensor(row) for row in split(adds)])
    before=[den*a+2*b for a,b in zip(squared,terms,strict=True)]
    after=[v+2*den*b for v,b in zip(before,bias,strict=True)]
    if before[0]!=0 or after[0]!=0:
        raise ValueError("zero")
    packed=host(forecast).astype("<i8",copy=False).tobytes()
    return sha256(packed).hexdigest(),before,after


def pin(rows):
    return sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest()


def report(rows,gpu):
    checks=[]
    for row in rows:
        h,u,w=solve(row,gpu)
        checks.append([h,pin([u,w]),u.index(min(u)),w.index(min(w))])
    return dict(checks=checks,forecasts=4097*sum(len(x[0]) for x in rows),costs=2*4097*len(rows))


if __name__=="__main__":
    import torch
    with open("grid.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=report(DATA,True)),f,sort_keys=True)
    print(torch.cuda.get_device_name(0),len(DATA))
