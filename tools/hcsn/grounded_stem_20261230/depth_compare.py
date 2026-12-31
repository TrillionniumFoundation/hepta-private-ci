"""Controlled delay-only comparisons. Same 28-bit words, same target interval."""
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
from depth_register import words
ROOT=Path(__file__).resolve().parents[3]
pins={'tools/parameter_field/observable_readout.py':'9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487',
      'tools/parameter_field/__init__.py':'17de8c2754cf73d1e980bbdd83742bda33da8b807e84e02f274a69c9053cb152',
      'tools/hcsn/theta_memory_20261229/memory.py':'e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b'}
for key,pin in pins.items():
    if sha256((ROOT/key).read_bytes()).hexdigest()!=pin:
        raise ValueError('source')
from tools.parameter_field import observable_readout as fields
from tools.hcsn.theta_memory_20261229 import memory as theta
if not all(Path(a.__file__).resolve()==ROOT/p for a,p in zip([fields,theta],list(pins)[::2],strict=True)):
    raise ValueError('module')

def assess(x,y):
    a=y[:,12:]*x[:,:-12]
    if not np.isfinite(a).all():
        raise ValueError('nonfinite')
    return dict(n=int(a.size),wrong=int((a<=0).sum()),min=float(a.min()),
                max=float(a.max()),rmse=float(np.sqrt(np.mean((a-1)**2))))

def attention(x,beta):
    # Standard causal dot-product softmax. Known absolute position and its square.
    # q dot k divided by sqrt(2) = -beta*(j-(t-12))^2 plus a query constant.
    n=x.shape[1]
    a=np.arange(n,dtype=np.float32)
    q=np.stack([2*beta*(a-12),np.full_like(a,-beta)],1)*np.float32(np.sqrt(2))
    k=np.stack([a,a*a],1)
    logits=(q@k.T)/np.float32(np.sqrt(2))
    logits[a[:,None]<a]=-np.inf
    score=np.exp(logits-logits.max(axis=1,keepdims=True))
    p=score/score.sum(axis=1,keepdims=True)
    y=p@x.astype(np.float32)
    w=p[12:,:].diagonal()
    return dict(**assess(x,y),min_mass=float(w.min()),dtype=str(y.dtype))

def solve(kernel,steps):
    # A desired impulse law specified by hand, with a unit binary log-odds gap at age 12.
    z=np.zeros((steps,2),np.float64)
    z[12,0]=1
    z-=np.logaddexp.reduce(z,axis=1,keepdims=True)
    info=fields.solve_observable_readout(kernel[:steps],z,require_consistent=False)
    w=info.field[0]-info.field[1]
    diag=info.diagnostics
    return w,dict(rank=diag['numerical_rank'],matched=diag['consistent_at_tolerance'],
                  norm=float(np.linalg.norm(w)),feature_width=len(w))

def trial(x,dt,observations,dtype):
    law=theta.from_tolerance(.01)
    a=np.exp(-dt*law.rates)
    b=-np.expm1(-dt*law.rates)
    n=x.shape[1]
    H=law.features(np.arange(n)*dt)*b
    w,diagnostics=solve(H,observations)
    state=np.zeros((x.shape[0],28,len(w)),dtype=dtype)
    out=np.zeros_like(x,dtype=dtype)
    a,b,w=(z.astype(dtype) for z in (a,b,w))
    for j in range(n):
        state=state*a+x[:,j,:,None].astype(dtype)*b
        out[:,j]=state@w
    # Independent unit-DC recurrence from the pinned reference.
    t=law.initial()
    for v in x[0,:,0]:
        t=law.lowpass_step(t,dt,value=float(v))
    if dtype==np.float64 and abs(t-state[0,0]).max()>1e-12:
        raise ValueError('recurrence')
    ideal=H@w
    margin=2*ideal[12]-abs(ideal).sum()
    return dict(**assess(x,out),**diagnostics,dt=dt,observations=observations,dtype=np.dtype(dtype).name,
           margin_f64=float(margin),tail_l1=float(abs(ideal[13:]).sum()),amp=float(ideal[12]))

def evaluate():
    x=words()
    y=np.ones_like(x)
    fifo=np.ones((len(x),12,28),int)
    for t in range(x.shape[1]):
        y[:,t]=fifo[:,t%12]
        fifo[:,t%12]=x[:,t]
    result=dict(fifo=assess(x,y),present=assess(x,x),
        softmax={str(b):attention(x,b) for b in (.25,1.,4.)},
        theta=[trial(x,dt,h,d) for dt in (.125,1.,8.) for h in (13,113) for d in (np.float64,np.float32)],
        sources=pins)
    return result

if __name__=='__main__':
    print(json.dumps(evaluate(),sort_keys=True))
