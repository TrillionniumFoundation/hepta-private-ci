"""Fixed-budget missing-sensor tests on the old GRID groups only."""
from pathlib import Path
import hashlib
import json
import sys

import numpy as np
import torch
from torch.nn import functional as F

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'kernel'))
import study as s
import bounded
import media

INPUTS=('full','no_audio','no_vision','delayed','noise')
MODES=('sampled','ordinary')
PLANS=('random','pre','post')
REPEATS=8
SIGMA=.10
GRID=s.KEYS
TRIALS=3


def censor(x,mode,seed):
    # Do not accept cached duplicate image features as an alternative source.
    assert mode in INPUTS
    f,_,*ps=x
    n=len(f)
    z=torch.zeros_like(f)
    z[:,:4]=f[:,:4]
    if mode=='no_audio':
        ps=[torch.full_like(p,1/16) for p in ps]
    else:
        z[:,4:1028]=f[:,4:1028]
    if mode=='no_vision':
        im=torch.full((n,3,16,16),.5)
    else:
        v=f[:,1796:].view(n,4,3,16,16)
        visible=v[:,[0,0,1]] if mode=='delayed' else v[:,:3]
        if mode=='noise':
            visible=(visible+SIGMA*torch.randn(visible.shape,generator=s.seedgen(seed))).clamp(0,1)
        im=visible[:,2].clone()
        z[:,1028:1796]=im.flatten(1)
        z[:,1796:4100]=visible.flatten(1)
    assert all(torch.isfinite(u).all() for u in (z,im,*ps))
    return (z,im,*ps)


def audited(x,mode,seed):
    result=censor(x,mode,seed)
    f,im,*p=[v.clone() for v in x]
    im.fill_(torch.nan)
    f[:,1028:1796]=torch.nan
    f[:,4100:]=torch.nan
    if mode=='no_vision':
        f[:,1796:]=torch.nan
    if mode=='delayed':
        f[:,3332:]=torch.nan
    if mode=='no_audio':
        f[:,4:1028]=torch.nan
        for v in p:
            v.fill_(torch.nan)
    poison=censor((f,im,*p),mode,seed)
    assert all(torch.equal(u,v) for u,v in zip(result,poison,strict=True))
    return result


def policies(x,people):
    # Fixed common permutations by speaker, independent of all feature values.
    f,im,e,m,_=x
    n=len(f)
    rng=s.seedgen(85200+n)
    ids=[]
    for name in sorted(set(people)):
        idx=torch.tensor(np.flatnonzero(people==name))
        assert len(idx)%16==0
        ids.extend(idx[torch.randperm(len(idx),generator=rng)].tolist())
    o=torch.tensor(ids)
    eligible=torch.ones(n,dtype=torch.bool)
    random=s.rank(torch.zeros(n),eligible,8)
    buy=s.rank(1-e[o].amax(1),eligible,8)
    pre=s.rank(s.entropy(e[o]),buy,4)
    scores=torch.zeros(n)
    scores[buy]=s.entropy(m[o[buy]])
    post=s.rank(scores,buy,4)
    second=s.rank(torch.zeros(n),random,4)
    plans={}
    for key,u,v in [('random',random,second),('pre',buy,pre),('post',buy,post)]:
        assert u.view(-1,16).sum(1).eq(8).all()
        assert v.view(-1,16).sum(1).eq(4).all()
        plans[key]=(u.long()+v.long())[o.argsort()]
    return plans


def context(x):
    # 27 shared coefficients per output. Each RGB channel uses the same 3x3x3 filter.
    v=x[0][:,1796:4100].reshape(-1,3,3,16,16).transpose(1,2)
    images=v.reshape(-1,3,16,16)
    windows=F.unfold(F.pad(images,(1,1,1,1),mode='replicate'),3)
    return windows.transpose(1,2).reshape(-1,27)


def target(y):
    return torch.cat([y[2][:,None],y[3]],1)


class Filter:
    def __init__(self,fit):
        x,y=fit[:2]
        Y=target(y)
        self.mean=Y.mean(0)
        self.w={}
        u=Y.permute(0,2,3,4,1).reshape(-1,5)
        I=torch.eye(27)
        persistence=I[:,22:23].expand(-1,5)
        for mode in ('full','delayed','noise'):
            count=TRIALS if mode=='noise' else 1
            A=torch.zeros(27,27)
            B=torch.zeros(27,5)
            for trial in range(count):
                z=context(audited(x,mode,29001+trial))
                A+=z.T@z/len(z)
                B+=z.T@u/len(z)
            lam=1e-4*count
            self.w[mode]=torch.linalg.solve(A+lam*I,B+lam*persistence)
        self.w['no_audio']=self.w['full']

    def __call__(self,x,mode):
        n=len(x[0])
        if mode=='no_vision':
            return self.mean.expand(n,-1,-1,-1,-1)
        w=self.w[mode]
        return (context(x)@w).view(n,3,16,16,5).permute(0,4,1,2,3).clamp(0,1)

    def metadata(self):
        def digest(t):
            return hashlib.sha256(t.contiguous().numpy().tobytes()).hexdigest()
        return {k:digest(v) for k,v in {**self.w,'no_vision':self.mean}.items()}


def model(source,metadata,weights,seed,mode):
    info=metadata['training'][str(seed)][mode]
    file=weights/f'{mode}-{seed}.pt'
    assert s.digest(file)==info['checkpoint']
    net=media.Model(source,mode)
    net.load_state_dict(torch.load(file,weights_only=True,map_location='cpu')['model'])
    assert s.signature(net)==info['trained']
    return net.eval()


def score(net,seed,x,y,people,routes,base):
    n=len(people)
    rng=s.seedgen(410000+seed+n)
    shift=base-x[1][:,None]
    records={}
    for _ in range(REPEATS):
        heads=bounded.choose(net.generate(x,rng)[0],routes)
        for idx,(p,a,i,v) in heads.items():
            raw=s.loss((p,a,i,v),y)
            I=(i+shift[:,0]).clamp(0,1)
            V=(v+shift[:,1:]).clamp(0,1)
            revised=s.loss((p,a,I,V),y)
            assert torch.equal(raw[:,1:3],revised[:,1:3])
            for k,val in ((idx,raw),(idx+'_filter',revised)):
                records.setdefault(k,[]).append(val)
    metrics={}
    for k,v in records.items():
        moments=torch.stack(v).mean(0)
        metrics[k]=dict(values=s.summarize(moments),
                        speakers=[float(moments[people==r,0].mean()) for r in sorted(set(people))])
    return metrics


@torch.no_grad()
def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    h=s.digest(weights/'media.json')
    assert h=='c112fb1c19c3bce8c9874479cd9d8c99f01a45aa6df470868067056b1f9f629f'
    metadata=json.loads((weights/'media.json').read_bytes())
    out.mkdir(exist_ok=False)
    fit=s.data(root,prefix,'fit')
    filtered=Filter(fit)
    nets={(seed,mode):model(source,metadata,weights,seed,mode)
          for seed in s.SEEDS for mode in MODES}
    d=dict(seeds=s.SEEDS,arms=MODES,conditions=INPUTS,source=h,
           repetitions=REPEATS,noise_sd=SIGMA,ridge=1e-4,
           filter_hash=filtered.metadata(),panels={})
    for k,key in enumerate(GRID):
        orig,y,_,people=s.data(root,prefix,key)
        assert not set(fit[3]).intersection(people)
        n=len(people)
        ref=None
        panel={}
        for cond in INPUTS:
            x=audited(orig,cond,9355+k)
            plans=policies(x,people)
            if cond=='full':
                ref=plans
            if cond=='no_audio':
                assert torch.equal(plans['pre'],plans['post']) and torch.equal(plans['post'],plans['random'])
            else:
                assert all(torch.equal(plans[p],ref[p]) for p in PLANS)
            base=filtered(x,cond)
            result=dict(n=n,spent=[n,n//2,n//4],speakers=len(set(people)),
                        swaps=int((plans['pre']!=plans['post']).sum())//2,
                        checks='masked_inputs_nan_equal',values={})
            for seed in s.SEEDS:
                rows={}
                for mode in MODES:
                    rows[mode]=score(nets[seed,mode],seed,x,y,people,plans,base)
                result['values'][seed]=rows
            print(key,cond,[round(np.mean([a['sampled'][p]['values'][0]
                  for a in result['values'].values()]),6)
                  for p in ('random','pre','post','post_filter')],flush=True)
            panel[cond]=result
        d['panels'][key]=panel
    path=out/'ablation.json'
    path.write_text(json.dumps(d,allow_nan=False))
    print(s.digest(path))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
