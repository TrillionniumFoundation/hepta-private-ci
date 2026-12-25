"""FIT-only envelope and pose predictions for matched stochastic Hepta / sigmoid cores."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import study as s
import media
import bounded

EDGES=[round((j/25-1.5)*2048) for j in (38,41,44,47)]
MODES=('sampled','ordinary')
ARMS=('raw','group','point','independent','joint','rotate')
N=s.REPEATS
assert EDGES==[41,287,532,778]


def rms(x,dim=-1):
    return x.square().mean(dim).sqrt()


def center(v):
    return v-v.mean(-1,keepdim=True)


def envelope(a,v):
    sound=[rms(a[...,j:k]).clamp_min(.005) for j,k in zip(EDGES,EDGES[1:])]
    motion=rms(v.diff(dim=-4).flatten(-3)).clamp_min(.0005)
    return torch.cat((torch.stack(sound,-1),motion),-1).log()


def features(x,plans):
    f,im,*ps=x
    p=bounded.choose([(p,) for p in ps],plans)['post'][0]
    spectrum=f[:,4:1028].expm1().reshape(-1,32,32)
    level=spectrum.sum(2).clamp_min(1e-6).log()
    bands=spectrum.mean(1).reshape(-1,8,4).sum(2).clamp_min(1e-6).log()
    frames=f[:,1796:].view(-1,4,768)[:,:3]
    movement=rms(frames.diff(dim=1)).clamp_min(1e-6).log()
    return torch.cat((f[:,:4],p,level.reshape(-1,8,4).mean(2),
                      center(bands),movement),1)


def positions(x):
    f,im,*_=x
    past=f[:,1796:].reshape(-1,4,768)[:,:2]-im.flatten(1)[:,None]
    return past.transpose(1,2)


def matrix_power(c,power=.5):
    values,U=torch.linalg.eigh(c)
    return (U*values.clamp_min(1e-8).pow(power))@U.T


def cov(x):
    u=x-x.mean(0)
    C=u.T@u/len(u)
    return .95*C+.05*torch.diag(C.diag())


def rotation(people):
    idx=torch.arange(len(people))
    for sp in sorted(set(people)):
        tag=people==sp
        idx[tag]=idx[tag].roll(1)
    return idx


class Fit:
    def __init__(self,panel):
        x,(_,a,i,v),plans,_=panel
        obs=features(x,plans)
        self.loc=obs.mean(0)
        self.sd=obs.std(0).clamp_min(.1)
        z=self.encode(obs)
        y=envelope(a,v)
        self.level=y.mean(0)
        self.sigma=y.std(0).clamp_min(.05)
        self.beta=torch.linalg.solve(z.T@z+len(z)*torch.eye(z.shape[1]),z.T@(y-self.level))
        error=y-self.level-z@self.beta
        c=cov(error)
        self.color=matrix_power(c)
        self_ind=torch.block_diag(c[:3,:3],c[3:,3:])
        self.independent=matrix_power(self_ind)
        self.edge_scale=torch.stack([rms(center(t).flatten()) for t in y.chunk(2,1)])
        prior=positions(x).reshape(-1,2)
        future=(torch.cat((i[:,None],v),1)-x[1][:,None]).flatten(2).transpose(1,2).reshape(-1,5)
        self.pose=torch.linalg.lstsq(prior,future,driver='gels').solution

    def encode(self,t):
        return ((t-self.loc)/self.sd).clamp(-3,3)

    def predict(self,x,plans):
        return self.level+self.encode(features(x,plans))@self.beta

    def displacement(self,x):
        return (positions(x)@self.pose).transpose(1,2).reshape(-1,5,3,16,16)

    def rhythm(self,lg):
        a,v=lg.chunk(2,-1)
        a,v=center(a)/self.edge_scale[0],center(v)/self.edge_scale[1]
        return a,v,(a[...,None]*v[...,None,:]).flatten(-2)


def load(source,d,weights,mode,seed):
    info=d['training'][str(seed)][mode]
    file=weights/f'{mode}-{seed}.pt'
    assert s.digest(file)==info['checkpoint']
    net=media.Model(source,mode)
    net.load_state_dict(torch.load(file,weights_only=True,map_location='cpu')['model'])
    assert s.signature(net)==info['trained']
    return net.eval()


def draw(net,panel,seed):
    x,_,plans,people=panel
    rng=s.seedgen(410000+seed+len(people))
    paths=[bounded.choose(net.generate(x,rng)[0],plans)['post'] for _ in range(N)]
    return tuple(torch.stack(col) for col in zip(*paths,strict=True))


def transform(raw,im,prior,target):
    t,a,i,v=raw
    G=(target-envelope(a,v)).clamp(-1.7,1.7).exp()
    # Three gains, softly blended across each internal 8 ms boundary.
    cuts=[0,*EDGES[1:-1],1024]
    audio=a.clone()
    for j,(start,stop) in enumerate(zip(cuts,cuts[1:])):
        audio[...,start:stop]*=G[...,j,None]
        if j:
            weight=torch.linspace(0,1,16)
            scale=torch.lerp(G[...,j-1,None],G[...,j,None],weight)
            audio[...,start-8:start+8]=a[...,start-8:start+8]*scale
    delta=v.diff(dim=2)*G[...,3:,None,None,None]
    centered=torch.cat([torch.zeros_like(v[:,:,:1]),delta.cumsum(2)],2)
    avg=im+prior[:,1:].mean(1)+.6*(v.mean(2)-im)
    video=avg[:,:,None]+centered-centered.mean(2,keepdim=True)
    image=im+prior[:,0]+.6*(i-im)
    return t,audio.clamp(-1,.999969482421875),image.clamp(0,1),video.clamp(0,1)


def candidates(raw,panel,fit,source):
    x,_,plans,people=panel
    im=x[1]
    order=rotation(people)
    mu=fit.predict(x,plans)
    prior=fit.displacement(x)
    center0,white=source
    eps=(envelope(raw[1],raw[3])-center0)@white
    shared=eps@fit.color
    ls={'group':fit.level+shared,'point':mu.expand_as(shared),
        'independent':mu+eps@fit.independent,'joint':mu+shared,
        'rotate':mu[order]+shared}
    yield 'raw',raw
    for name,z in ls.items():
        r=prior if name not in ('rotate','group') else (prior[order] if name=='rotate' else prior*0)
        yield name,transform(raw,im,r,z)


def compare(out,panel,metric,fit):
    x,y,_,people=panel
    truth=envelope(y[1],y[3])
    realized=envelope(out[1],out[3])
    metrics=media.measure(list(zip(*out)),y,x[1],metric)
    feat=fit.rhythm(realized)
    actual=fit.rhythm(truth)
    # The per-request descriptor loss compares mean predictions with that request's truth.
    def rmse(a,b):
        return float(rms((a.mean(0)-b).flatten()))
    timing=[rmse(a,b) for a,b in zip(feat,actual)]
    shifted=[rmse(fit.rhythm(torch.cat((realized[...,:3].roll(k,-1),realized[...,3:]),-1))[2],
                  actual[2]) for k in (1,2)]
    pred=(realized.mean(0)-fit.level)/fit.sigma
    ref=(truth-fit.level)/fit.sigma
    distance=(pred-ref).square().mean(1)
    pair=[]
    pair_mse=[]
    for sp in sorted(set(people)):
        idx=people==sp
        M=torch.cdist(pred[idx],ref[idx],compute_mode='donot_use_mm_for_euclid_dist').square()
        keep=~torch.eye(len(M),dtype=torch.bool)
        gap=(M-M.diag()[:,None])[keep]
        pair.append(float((gap.gt(0).double()+gap.eq(0).double()/2).mean()))
        pair_mse.append(float(distance[idx].mean()))
    return dict(energy=metrics['es'],risk=metrics['risk'][0],moment=metrics['combined'],
                level_loss=float(distance.mean()),pair=pair,pair_mse=pair_mse,
                timing=timing,shift=shifted,errors=metrics['errors'],levels=metrics['levels'])


@torch.no_grad()
def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    meta=json.loads((weights/'media.json').read_bytes())
    out.mkdir(exist_ok=False)
    fit_panel=s.data(root,prefix,'fit')
    fit=Fit(fit_panel)
    metric=media.Metric(fit_panel)
    result=dict(arms=ARMS,modes=MODES,seeds=s.SEEDS,frames=[38,41,44,47],edges=EDGES,
                repetitions=N,source=s.digest(weights/'media.json'),evaluation={})
    models={}
    for seed in s.SEEDS:
        for mode in MODES:
            net=load(source,meta,weights,mode,seed)
            raw=draw(net,fit_panel,seed)
            z=envelope(raw[1],raw[3]).flatten(0,1)
            models[seed,mode]=(net,(z.mean(0),matrix_power(cov(z),-.5)))
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        result['evaluation'][key]={}
        for seed in s.SEEDS:
            scores={}
            for mode in MODES:
                net,cal=models[seed,mode]
                raw=draw(net,panel,seed)
                rows={k:compare(v,panel,metric,fit) for k,v in candidates(raw,panel,fit,cal)}
                ref=meta['evaluation'][key][str(seed)][mode]['post']['es']
                assert abs(rows['raw']['energy']-ref)<1e-10
                scores[mode]=rows
                print(key,seed,mode,[round(r['level_loss'],5) for r in rows.values()],flush=True)
            result['evaluation'][key][seed]=scores
    (out/'summary.json').write_text(json.dumps(result,allow_nan=False))
    print(s.digest(out/'summary.json'))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
