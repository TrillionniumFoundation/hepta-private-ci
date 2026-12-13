"""Use visible motion to choose between carrying the last frame and denoising."""
import json
from pathlib import Path
import sys

import torch
import ablation as a

s=a.s
FIT_NOISE=(0.,.015,.03,.05,.075,.10)
CHECKS={'full':0.,'low':.025,'medium':.05,'high':.075,'noise':.10,
        'no_audio':None,'no_vision':None,'delayed':None}


def corrupted(x,sigma,seed):
    if sigma==0:
        return a.audited(x,'full',seed)
    z,_,*p=a.audited(x,'full',seed)
    obs=z[:,1796:4100].reshape(-1,3,3,16,16)
    noisy=(obs+sigma*torch.randn(obs.shape,generator=s.seedgen(seed))).clamp(0,1)
    im=noisy[:,2].clone()
    z[:,1796:4100]=noisy.flatten(1)
    z[:,1028:1796]=im.flatten(1)
    if sigma==a.SIGMA:
        reference=a.audited(x,'noise',seed)
        assert all(torch.equal(b,c) for b,c in zip((z,im,*p),reference,strict=True))
    return z,im,*p


def observable(x):
    frames=x[0][:,1796:4100].reshape(-1,3,768)
    missing=frames.eq(0).all(2).all(1)
    motion=(frames[:,2]-frames[:,1]).square().mean(1).sqrt()
    return motion,missing


def carry(x):
    return x[1][:,None].expand(-1,5,-1,-1,-1)


def cost(p,y):
    d=p-y
    sq=lambda u:u.square().flatten(1).mean(1)
    k=30*sq(d[:,0])+30*sq(d[:,1:])+10*sq(d[:,0]-d[:,1])
    return (1.5*k).exp()


def calibrate(fit,filters,statistic=observable):
    x,y=fit[:2]
    Y=a.target(y)
    rows=[]
    for j,level in enumerate(FIT_NOISE):
        observed=corrupted(x,level,59418+j)
        q,bad=statistic(observed)
        assert not bad.any()
        rows.append(torch.stack((q,cost(carry(observed),Y),cost(filters(observed,'noise'),Y)),1))
    z=torch.cat(rows)
    q,c0,c1=z[z[:,0].argsort(stable=True)].T
    cuts=torch.where(q[1:]!=q[:-1])[0]
    t=torch.cat([torch.tensor([-1.]),(q[cuts]+q[cuts+1])*.5,q[-1:]])
    prefix=(c0-c1).cumsum(0)
    loss=c1.sum()+torch.cat([torch.zeros(1),prefix[cuts],prefix[-1:]])
    direct=torch.where(q[None]>t[:,None],c1[None],c0[None]).sum(1)
    assert (direct-loss).abs().max()<1e-9
    threshold=t[loss.argmin()]
    return threshold,dict(noise=FIT_NOISE,n=len(z),candidates=len(t),threshold=float(threshold),
             best=float(loss.min()/len(z)),all_carry=float(c0.mean()),all_filter=float(c1.mean()))


def auto(x,filters,threshold,statistic=observable):
    q,missing=statistic(x)
    use=(q>threshold)&~missing
    base=carry(x).clone()
    if use.any():
        # Only visible selected inputs are sent to the 27-tap filter.
        base[use]=filters(tuple(v[use] for v in x),'noise')
    base[missing]=filters.mean
    return base,int(use.sum()),int(missing.sum())


@torch.no_grad()
def run(entry,root,prefix,ancestor,weights,out,statistic=observable):
    src=s.setup(entry,ancestor)
    info=json.loads((weights/'media.json').read_bytes())
    assert s.digest(weights/'media.json')=='c112fb1c19c3bce8c9874479cd9d8c99f01a45aa6df470868067056b1f9f629f'
    out.mkdir(exist_ok=False)
    fit=s.data(root,prefix,'fit')
    filters=a.Filter(fit)
    threshold,summary=calibrate(fit,filters,statistic)
    print(summary,flush=True)
    nets={(seed,mode):a.model(src,info,weights,seed,mode) for seed in s.SEEDS for mode in a.MODES}
    data=dict(calibration=summary,filter_hash=filters.metadata(),panels={})
    for k,key in enumerate(s.KEYS):
        original,y,_,sp=s.data(root,prefix,key)
        rows={}
        for name,sd in CHECKS.items():
            x=(a.audited(original,name,9355+k) if sd is None else corrupted(original,sd,9355+k))
            base,use,absent=auto(x,filters,threshold,statistic)
            plans={'post':a.policies(x,sp)['post']}
            r=dict(n=len(sp),sigma=sd,use=use,absent=absent,values={})
            for seed in s.SEEDS:
                r['values'][seed]={mode:a.score(nets[seed,mode],seed,x,y,sp,plans,base)
                                   for mode in a.MODES}
            rows[name]=r
            print(key,name,use,absent,
                  round(sum(v['sampled']['post_filter']['values'][0] for v in r['values'].values())/3,6),
                  flush=True)
        data['panels'][key]=rows
    path=out/'selector.json'
    path.write_text(json.dumps(data,allow_nan=False))
    print(s.digest(path))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
