"""Frozen two-seed comparison on held synthetic subjects of the joint service model."""
import json
from pathlib import Path
import torch
from experiments.multimodal_output_portfolio.joint_clock_hcsn_20261228 import qualify as q

def need(ok,desc):
    if not ok: raise RuntimeError(desc)

def held():
    # Regenerate and bind the original projection without reusing the latent rows.
    gen=torch.Generator().manual_seed(281602)
    latent=torch.randn(15,3,dtype=torch.float64,generator=gen)
    projection=torch.randn(4,3,3,dtype=torch.float64,generator=gen)
    signal=lambda z:torch.tanh(torch.einsum('bi,mid->bmd',z,projection))
    x,m=q.data()
    need(torch.equal(signal(latent),x),'source mapping')
    gen=torch.Generator().manual_seed(285297)
    latent=torch.randn(300,3,dtype=torch.float64,generator=gen)
    return signal(latent),m.repeat(20,1)

def run(seed,arm):
    model=q.JointClockPortfolio(3,width=4,horizon=4,seed=seed).double()
    params=list(model.named_parameters())
    trained=[v for k,v in params if arm=='all' or (k.startswith('actor.')==(arm=='actor'))]
    previous=[p.detach().clone() for _,p in params]
    train,masks=q.data()
    x,m=held()
    def costs(x,mask):
        y=model(x,mask)
        z=q.joint_feature_cost(y,x,torch.ones_like(mask),service_price=.07)
        return q.finite_input_root_cost(z,1.0),z,y.spent_service
    def evaluate():
        with torch.no_grad():
            total,rows,spent=costs(x,m)
            return dict(root=total.item(),values=rows.tolist(),mean_service=spent.mean().item())
    start=evaluate()
    hist=[]
    for k in range(26):
        f,_,spent=costs(train,masks)
        hist.append([f.item(),spent.detach().mean().item()])
        if k==25:break
        model.zero_grad(set_to_none=True)
        f.backward()
        with torch.no_grad():
            for p in trained:
                need(p.grad is not None and bool(torch.isfinite(p.grad).all()),'gradient')
                p.add_(p.grad,alpha=-.05)
    stop=evaluate()
    flags=[int(not torch.equal(b,v.detach()))for b,(_,v) in zip(previous,params)]
    return dict(seed=seed,arm=arm,train=hist,start=start,stop=stop,updated=flags,
                eligible=[int(any(v is p for p in trained))for _,v in params],names=[k for k,v in params])

if __name__=='__main__':
    import base64,zlib
    torch.set_num_threads(1)
    runs=[run(seed,arm) for seed in (281606,281607)for arm in ('all','rest','actor')]
    raw=json.dumps(dict(version=torch.__version__,runs=runs),sort_keys=True,allow_nan=False,separators=(',',':')).encode()
    print(base64.b64encode(zlib.compress(raw,9)).decode())
