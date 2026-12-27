"""Evaluate projected directions and curvature tests on finite synthetic worlds."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

S,Q,L = 2**32,2**28,3865470566
DEPTH = 10
N = 8192
LEVELS = 7
BETA = 0.6


def check(ok):
    if not ok:
        raise ValueError("curvature experiment")


def packed(a):
    return np.ascontiguousarray(a,dtype="<i8").tobytes()


def sample(kind,n,seed):
    # Dyadic exogenous draws. Shape [family, training or future world, state].
    rng = np.random.Generator(np.random.PCG64(seed))
    def draw(b,count=1,states=2):
        return rng.integers(-b,b+1,size=(n,count,states),dtype=np.int64)
    if kind=="generic":
        r = (draw(80)+draw(16,12))/1024
        p = (draw(80)+draw(16,12))/1024
        q = (512+draw(184)+draw(80,12))/1024
        d = (draw(152)+draw(64,12))/1024
        terminal = draw(200,12)/1024
        prior = (512+draw(400,12,1))/1024
        raw = draw(L)
        raw[::2,:,0] = L-2**21
        raw[1::4,:,1] = -L+2**21
        gamma = np.where(np.arange(n)[:,None,None]%2,0.15,-0.15)
    else:
        check(kind=="flat")
        sign = np.array([1,-1],dtype=np.float64)
        b = (64+draw(12,1,1))/1024
        r = b*sign+draw(2,12)/2**22
        p = -BETA*b/2+(draw(20)+draw(10,12))/2**22
        q = 0.5+draw(3,12)/2**20
        d = 0.25+draw(3,12)/2**20
        terminal = b*sign+draw(2,12)/2**22
        prior = 0.5+draw(4,12,1)/2**10
        raw = draw(0)
        gamma = np.full((n,1,1),-0.15)
    check(np.max(np.abs(r)+np.abs(p))<=0.2)
    check(np.min(q-np.abs(d))>=0 and np.max(q+np.abs(d))<=1)
    return [r,p,q,d,terminal,prior,gamma],raw


def expectation(prob,values):
    return values[...,1:2]+prob*(values[...,0:1]-values[...,1:2])


def fold(prior,values):
    return expectation(prior,values).mean(1)


def value(data,x):
    r,p,q,d,v,prior,gamma = data
    c,prob = r+p*x,q+d*x
    for _ in range(DEPTH):
        z = expectation(prob,v)
        v = c+z*(BETA+gamma*z)
    return fold(prior,v)


def credit(data,x,xp):
    r,p,q,d,v,prior,gamma = data
    c,prob = r+p*x,q+d*x
    history = []
    for _ in range(DEPTH):
        z = expectation(prob,v)
        history.append((d*(v[...,0:1]-v[...,1:2]),BETA+2*gamma*z))
        v = c+z*(BETA+gamma*z)
    mass = xp.stack([prior[...,0],1-prior[...,0]],2)
    gradient = 0
    for influence,k in reversed(history):
        gradient = gradient+mass*(p+k*influence)
        moved = mass*k
        mass = xp.stack([(moved*prob).sum(2),(moved*(1-prob)).sum(2)],2)
    return fold(prior,v),gradient.mean(1),history


def envelope(data,x,step,history):
    _,p,q,d,_,prior,gamma = data
    prob,after = q+d*x,q+d*(x+step)
    deriv,error = step*0,step*0
    for influence,k in history:
        a = influence*step+expectation(prob,deriv)
        extra = d*step*(deriv[...,0:1]-deriv[...,1:2])
        e = abs(extra)+expectation(after,error)
        deriv = p*step+k*a
        error = abs(k)*e+abs(gamma)*(abs(a)+e)**2
    return fold(prior,deriv),fold(prior,error)


def host(x):
    return x if isinstance(x,(np.ndarray,np.generic)) else x.detach().cpu().numpy()


def evaluate(kind,seed,n,device,verify=None):
    arrays,raw = sample(kind,n,seed)
    stamp = sha256(b"".join(np.ascontiguousarray(a,dtype="<f8").tobytes() for a in arrays+[raw])).hexdigest()
    if device:
        import torch as xp
        arrays = [xp.as_tensor(a,dtype=xp.float64,device="cuda") for a in arrays]
        raw = xp.as_tensor(raw,dtype=xp.float64,device="cuda")
        check(raw.is_cuda and arrays[0].is_cuda)
    else:
        xp = np
        raw = raw.astype(np.float64)
    x = raw/S
    train = [v[:,:4] if v.shape[1]==12 else v for v in arrays]
    base,grad,history = credit(train,x,xp)
    size = xp.maximum(abs(grad[:,0:1]),abs(grad[:,1:2]))
    direction = grad/xp.where(size>0,size,size*0+1)
    chosen = {}
    selections = {}
    for name in ("normalized","envelope","armijo","best"):
        chosen[name] = x*0
        selections[name] = base*0-1
    best = base*0
    proposals = sha256()
    bounds = sha256()
    worst = 0
    discrepancy = 0
    invalid = 0
    for level in range(LEVELS):
        # The proposed integer displacement is rounded before common projection.
        target = xp.clip(raw+xp.round(direction[:,None,:]*(2**(27-level))),-L,L)
        step = (target-raw)/S
        h = xp.maximum(abs(step[:,:,0]),abs(step[:,:,1]))
        scale = xp.where(h>0,h,h*0+1)
        predicted,error = envelope(train,x,step,history)
        dot = (grad*step[:,0,:]).sum(1)[:,None]
        change = value(train,x+step)-base
        discrepancy = max(discrepancy,float(host(abs(predicted-dot).max())))
        worst = max(worst,float(host((abs(change-predicted)-error).max())))
        # Small downward/upward cushions for this binary64 study, not a rounding proof.
        g = xp.floor(xp.maximum(predicted/scale-1e-12,scale*0)*Q)
        k = xp.ceil((2*error/(scale*scale)+1e-12)*Q)
        m = h*S
        valid = (g<=4*Q)&(k>=0)&(k<=128*Q)&(m<=2**27)
        invalid += int(host((~valid).sum()))
        # Slope, penalty and step converted separately to i64 before comparison.
        gg,kk,mm = (xp.where(valid,a,a*0).to(xp.int64) if device else
                    xp.where(valid,a,a*0).astype(np.int64) for a in (g,k,m))
        allow = valid&(mm>0)&(gg*S>kk*mm)
        if verify is not None:
            verify(gg,kk,mm,allow)
        for a in (gg,kk,mm,allow):
            bounds.update(packed(host(a)))
        proposals.update(packed(host(target)))
        tests = {"normalized":(level==0)&(h>0),"envelope":allow,
                 "armijo":(dot>0)&(change>=dot/2),"best":change>best}
        for name,ok in tests.items():
            take = ok if name=="best" else ok&(selections[name]<0)
            chosen[name] = xp.where(take[:,:,None],step,chosen[name])
            selections[name] = xp.where(take,selections[name]*0+level,selections[name])
        best = xp.maximum(best,change)
    check(discrepancy<1e-12 and worst<1e-12)
    # No future value evaluation until every decision has been fixed.
    test = [v[:,4:] if v.shape[1]==12 else v for v in arrays]
    baseline = value(test,x)
    results = {}
    future = {}
    for name,step in chosen.items():
        diff = host(value(train,x+step)-base).ravel()
        after = host(value(test,x+step)-baseline).ravel()
        check(np.isfinite(diff).all() and np.isfinite(after).all())
        future[name] = after
        indices = host(selections[name]).ravel().astype(int)
        results[name] = dict(levels=np.bincount(indices+1,minlength=LEVELS+1).tolist(),
            train_loss=int((diff< -1e-12).sum()),train_gain=float(diff.mean()),
            future_loss=int((after< -1e-12).sum()),future_gain=float(after.mean()),
            min_future=float(after.min()),projection=sha256(packed(host(step)*S)).hexdigest())
    pairs = {}
    for name in ("normalized","armijo","best"):
        d = future["envelope"]-future[name]
        pairs[name] = dict(mean=float(d.mean()),wins=int((d>1e-12).sum()),losses=int((d< -1e-12).sum()))
    return dict(kind=kind,seed=seed,n=n,inputs=stamp,offers=proposals.hexdigest(),
                integers=bounds.hexdigest(),invalid=invalid,excess=worst,dot_error=discrepancy,
                results=results,paired=pairs)


def study():
    import torch
    check(torch.cuda.is_available())
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.cuda.synchronize()
    start = perf_counter_ns()
    data = [evaluate(kind,seed,N,True) for kind,seed in (("generic",795301),("flat",795302))]
    torch.cuda.synchronize()
    return dict(gpu=torch.cuda.get_device_name(0),torch=str(torch.__version__),
                cuda=str(torch.version.cuda),wall_ns=perf_counter_ns()-start,
                peak=torch.cuda.max_memory_allocated(),data=data)


if __name__=="__main__":
    result = study()
    with Path("curvature_device.json").open("x") as stream:
        stream.write(json.dumps(result,sort_keys=True,allow_nan=False)+"\n")
