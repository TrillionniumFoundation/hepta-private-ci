"""Separate request-specific pose and spectrum from the relative timing test."""
from pathlib import Path
import json
import sys

import numpy as np
import torch
import conditional as c

s=c.s
ARMS=('raw','specific','mispaired','aligned')


def bands(a):
    z=torch.fft.rfft(a,norm='ortho')[...,1:].abs()
    return c.center(c.rms(z.unflatten(-1,(8,64))).clamp_min(1e-5).log())


def timbre(x):
    f=x[0]
    level=f[:,4:1028].expm1().view(-1,32,32)[:,:,:8].mean(1).clamp_min(1e-8)
    return .5*c.center(level.log())


def recolor(a,desired):
    fft=torch.fft.rfft(a,norm='ortho')
    scale=(desired-bands(a)).mul(.6).clamp(-1.,1.).exp()
    fft[...,1:]*=scale.repeat_interleave(64,dim=-1)
    v=torch.fft.irfft(fft,norm='ortho')
    return (v*(c.rms(a)/c.rms(v).clamp_min(1e-6))[...,None]).clamp(-1,.999969482421875)


def rhythm_adjust(out,fit,mu,cal):
    t,a,i,v=out
    source,white=cal
    levels=c.envelope(a,v)
    target=mu+(levels-source)@white@fit.color
    correction=torch.cat([c.center(t) for t in (target-levels).chunk(2,-1)],-1)
    gain=(.4*correction).clamp(-.75,.75).exp()
    audio=a.clone()
    for j,(start,stop) in enumerate(zip(c.EDGES,c.EDGES[1:])):
        alpha=torch.ones(stop-start)
        alpha[:8]=torch.linspace(0.,1.,8)
        alpha[-8:]=alpha[:8].flip(0)
        audio[...,start:stop]*=1.+alpha*(gain[...,j,None]-1.)
    delta=v.diff(dim=2)*gain[...,3:,None,None,None]
    shape=torch.cat((torch.zeros_like(v[:,:,:1]),delta.cumsum(2)),2)
    video=v.mean(2,keepdim=True)+shape-shape.mean(2,keepdim=True)
    return t,audio.clamp(-1,.999969482421875),i,video.clamp(0,1)


def paired(x,y,people):
    # Among all unordered same-speaker pairs, assign the two targets jointly.
    # Equivalent to comparing the two possible sums of squared errors.
    rates=[]
    gaps=[]
    for sp in sorted(set(people)):
        a=x[people==sp]
        b=y[people==sp]
        j,k=torch.triu_indices(len(a),len(a),1)
        gap=((a[j]-a[k])*(b[j]-b[k])).mean(1)
        rates.append(float((gap.gt(0).double()+.5*gap.eq(0).double()).mean()))
        gaps.append(float(gap.mean()))
    return dict(rates=rates,gap=gaps)


def descriptors(a,i,v,im,fit):
    level=c.envelope(a,v)
    music,movement,interaction=fit.rhythm(level)
    return dict(bands=bands(a),pose=(v.mean(-4)-im).flatten(-3),image=(i-im).flatten(-3),
                level=(level-fit.level)/fit.sigma,voice=music,motion=movement,interaction=interaction)


def score(out,panel,fit,metric):
    x,y,_,people=panel
    target=descriptors(*y[1:],x[1],fit)
    pred=descriptors(*out[1:],x[1],fit)
    values={}
    for key,z in target.items():
        a=pred[key].mean(0)
        values[key]=dict(**paired(a,z,people),error=float(c.rms((a-z).flatten())))
    full=c.media.measure(list(zip(*out)),y,x[1],metric)
    scores=[]
    # Rotation controls use the same three measured audio intervals.
    for lag in (0,1,2):
        shifted=pred['voice'].roll(lag,-1)
        interaction=(shifted[...,None]*pred['motion'][...,None,:]).flatten(-2)
        se=(interaction.mean(0)-target['interaction']).square().mean(1)
        scores.append([float(se[people==sp].mean()) for sp in sorted(set(people))])
    return dict(energy=full['es'],risk=full['risk'][0],descriptors=values,
                lag_mse=scores,errors=full['errors'])


def models(raw,panel,fit,cal,transfer):
    x,_,plans,people=panel
    t,a,i,v=raw
    tone=transfer+.5*timbre(x)
    pose=fit.displacement(x)
    yield 'raw',raw
    def adjust(perm):
        return (t,recolor(a,tone[perm]),(i+pose[perm,0]).clamp(0,1),
                (v+pose[perm,1:]).clamp(0,1))
    current=adjust(torch.arange(len(people)))
    yield 'specific',current
    yield 'mispaired',adjust(c.rotation(people))
    yield 'aligned',rhythm_adjust(current,fit,fit.predict(x,plans),cal)


@torch.no_grad()
def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    meta=json.loads((weights/'media.json').read_bytes())
    out.mkdir(exist_ok=False)
    train=s.data(root,prefix,'fit')
    fit=c.Fit(train)
    metric=c.media.Metric(train)
    transfer=(bands(train[1][1])-.5*timbre(train[0])).mean(0)
    data=dict(seeds=s.SEEDS,arms=ARMS,modes=c.MODES,source=s.digest(weights/'media.json'),
              pose=fit.pose.tolist(),evaluation={})
    nets={}
    for seed in s.SEEDS:
        for mode in c.MODES:
            net=c.load(source,meta,weights,mode,seed)
            raw=c.draw(net,train,seed)
            e=c.envelope(raw[1],raw[3]).flatten(0,1)
            nets[seed,mode]=net,(e.mean(0),c.matrix_power(c.cov(e),-.5))
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        data['evaluation'][key]={}
        for seed in s.SEEDS:
            group={}
            for mode in c.MODES:
                net,cal=nets[seed,mode]
                raw=c.draw(net,panel,seed)
                stats={k:score(v,panel,fit,metric) for k,v in models(raw,panel,fit,cal,transfer)}
                assert abs(stats['raw']['energy']-meta['evaluation'][key][str(seed)][mode]['post']['es'])<1e-10
                group[mode]=stats
                print(key,seed,mode,[(k,round(np.mean(r['rates']),5))
                                    for k,r in stats['specific']['descriptors'].items()],flush=True)
            data['evaluation'][key][seed]=group
    file=out/'specific.json'
    file.write_text(json.dumps(data,allow_nan=False))
    print(s.digest(file))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
