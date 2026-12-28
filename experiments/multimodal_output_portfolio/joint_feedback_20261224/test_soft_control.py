"""Check direct path sums, derivatives, tower property and hard optimum bound."""
import json
import math
from pathlib import Path
import torch
from soft_control import KEYS,plan,replay,objectives
from window_control import FEE, GAIN, BITS, schedule, require


def enumerate_moment(planned,obs,target):
    answer,policy,_=planned
    mult=torch.tensor(GAIN,dtype=torch.double)
    values=[]
    errors=[]
    for i,(v,y) in enumerate(zip(obs.tolist(),target.tolist(),strict=True)):
        terms=[]
        mass=[]
        def put(h,p,price):
            z=p*answer[i,h]
            mass.append(z.sum())
            terms.append(z@torch.exp(price/256-mult[:,y]))
        put(0,policy[0][i,0],33)
        for j in range(4):
            a=policy[0][i,j+1]
            pair=1<<j,v[j]<<j
            h=KEYS.index(pair)
            put(h,a*policy[h][i,0],41+FEE[j])
            for r,k in enumerate([t for t in range(4) if t!=j],1):
                d=KEYS.index((pair[0]+(1<<k),pair[1]+(v[k]<<k)))
                put(d,a*policy[h][i,r],40+FEE[j]+FEE[k])
        require(len(terms)==17,"paths")
        values.append(sum(terms))
        errors.append(abs(sum(mass).item()-1))
    return torch.stack(values),max(errors)


def test(path=None):
    torch.set_num_threads(1)
    torch.manual_seed(935)
    torch.use_deterministic_algorithms(True)
    n=16
    x=torch.randn(n,256,dtype=torch.double,requires_grad=True)
    obs=torch.tensor(BITS,dtype=torch.long)
    y=torch.randperm(n)
    w=torch.randn(n,dtype=torch.double).softmax(0)
    p=x.softmax(1).reshape(-1,16,16)
    planned=plan(p)
    ref,mass=enumerate_moment(planned,obs,y)
    err=ref-replay(planned,obs,y)
    g,=torch.autograd.grad(w@err,x)
    def loss(v):
        ce,nll=objectives(v,obs,y,w)
        return ce-.01*nll
    grad,=torch.autograd.grad(loss(x),x)
    require(float(grad.norm())>1e-7,"zero")
    with torch.no_grad():
        step=1e-5
        d=grad/grad.norm()
        diff=(loss(x+d*step)-loss(x-d*step))/(2*step)
        fd=abs((grad*d).sum()-diff).item()
        moments=[]
        for event in range(16):
            vec=[]
            for target in range(16):
                v=replay(planned,obs[event].expand(n,4),torch.full_like(y,target))
                vec.append(v*p[:,event,target])
            moments.append(sum(vec))
        tower=(sum(moments)-planned[2]).abs().max().item()
        optimum=torch.as_tensor(schedule(p.numpy())['value'])
        gap=(planned[2]-optimum).min().item()
        hard=(plan(p,beta=1e8)[2]-optimum).abs().max().item()
        result=dict(cases=n,charged_paths=n*17,answers=n*17*16,events=n*256,
                    mass_error=mass,gradient_norm=grad.norm().item(),
                    path_error=err.abs().max().item(),derivative_error=g.abs().max().item(),
                    finite_difference_error=fd,tower_error=tower,min_gap=gap,hard_error=hard)
        require(max(mass,tower,result['path_error'],result['derivative_error'])<2e-13,"parity")
        require(gap>=-1e-14 and hard<1e-7 and fd<1e-8,"limits")
    if path is not None:
        with path.open('x') as f:
            print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
    print(result)


if __name__=='__main__':
    import sys
    test(None if len(sys.argv)==1 else Path(sys.argv[1]))
