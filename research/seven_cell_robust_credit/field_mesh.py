"""Enumerate coefficient slots, comparing binary32 dense and Q27 factored values.

Only the unedited smooth table before the three crease adjustments is compared.
Each mesh is streamed by slabs, never saved as a complete checkpoint.
"""
from pathlib import Path
import json
import math
import time

Q = 1 << 27
DIMS = [(32, 31), (48, 46), (57, 55)]
GAIN = [.35,.18,.55,.80,.25,.65,.30]
TONIC = [.20,.35,.10,.05,.10,.15,.05]
COST = [.05,.08,.12,.20,.25,.18,.10]
DECAY = [.12,.03,.08,.10,.20,.15,.06]
SHIFT = [-.15,-.30,0.,.10,.30,.15,-.10]


def check(ok):
    if not ok:
        raise ValueError("coefficient audit")


def compare(n, m, gpu):
    if gpu:
        import torch as xp
        def index(t):
            return xp.arange(t, dtype=xp.int64, device="cuda")
        def dense(values):
            v = xp.stack(xp.broadcast_tensors(*values))
            check(v.is_cuda and v.dtype == xp.float64)
            return v
        def fp32(x):
            return x.float().double()
        def reduce(x):
            return xp.amax(x, dim=(1,2,3,4)).cpu().tolist()
    else:
        import numpy as xp
        def index(t):
            return xp.arange(t,dtype=xp.int64)
        def dense(values):
            return xp.stack(xp.broadcast_arrays(*values))
        def fp32(x):
            return x.astype(xp.float32).astype(xp.float64)
        def reduce(x):
            return x.max(axis=(1,2,3,4)).tolist()
    def fraction(x, divisor):
        return x.to(xp.float64)/divisor if gpu else x/divisor
    def quant(x):
        return xp.round(x*Q)/Q

    z = fraction(index(n),n-1)
    budget = fraction(index(m),m-1)**2
    post = quant(1/(1+xp.exp(3-2*fraction(index(3*n-2),n-1))))
    inv = quant(1/(1+z))
    slope = quant(budget/(.25+budget))
    ii = index(n)[:,None,None,None]
    jj = index(n)[None,:,None,None]
    y = 2*fraction(jj,n-1)-1
    u,b = z[None,None,:,None],budget[None,None,None,:]
    totals = []
    for f in range(7):
        message = quant(xp.tanh((1+f/10)*(-2+2*fraction(index(2*n-1),n-1))))
        discount = quant(xp.exp(-DECAY[f]*(1+z/2)))
        top = [0.]*14
        count = 0
        for start in range(0,n,8):
            i = ii[start:start+8]
            x = 2*fraction(i,n-1)-1
            e = y-x
            a = xp.exp(-DECAY[f]*(1+.5*u))
            p = 1/(1+xp.exp(-(2*x+y)))
            v = -(.5+COST[f])*e**2-.1*u-.05*(1-b)
            direct = fp32(dense([
                GAIN[f]*e/(1+u)+TONIC[f]*x, 1.5*(u-.5)+.5*(1-b)-.25*y+SHIFT[f],
                p,e,x+.25*(1-u)*e,v,u,b/(.25+b)*(1-.5*u),a*(1-.25*e**2),
                (1-u)*b,.5*u*b,v+b*p-.15*u,xp.tanh((1+.1*f)*(x+y))*b,u+.5*(1-b)
            ]))
            belief = post[2*i+jj]
            utility = -(.5+COST[f])*(x*x+y*y-2*x*y)+.05*b-.1*u-.05
            factor = dense([
                GAIN[f]*e*inv[None,None,:,None]+TONIC[f]*x,
                1.5*u-.25-.5*b-.25*y+SHIFT[f],
                belief,e,.25*((3+u)*x+(1-u)*y),utility,u,
                slope[None,None,None,:]*(1-u/2),
                discount[None,None,:,None]*(1-e*e/4),
                b-u*b,u*b/2,utility+b*belief-.15*u,message[i+jj]*b,.5+u-.5*b
            ])
            check(direct.shape == factor.shape == (14,len(i),n,n,m))
            err = reduce(xp.abs(direct-factor))
            check(all(math.isfinite(vv) for vv in err))
            top = list(map(max,top,err))
            count += math.prod(direct.shape)
            del direct, factor
        check(count == 14*n**3*m)
        totals.append(top)
    return dict(n=n, m=m, slots=7*count, errors=totals,
                maximum=max(map(max,totals)), table=25*n+m-9)


if __name__ == "__main__":
    import torch
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic_ns()
    rows = [compare(n,m,True) for n,m in DIMS]
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated()
    check(peak > 0)
    result = dict(gpu=torch.cuda.get_device_name(), torch=str(torch.__version__),
                  cuda=str(torch.version.cuda), peak_gpu_bytes=peak, rows=rows,
                  wall_ns=time.monotonic_ns()-start)
    with Path("field_device.json").open("x",encoding="utf-8") as stream:
        stream.write(json.dumps(result,sort_keys=True,allow_nan=False)+"\n")
