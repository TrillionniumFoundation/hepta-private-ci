"""Change the reset clock on the very same third-round GRID checkpoint."""
from pathlib import Path
import json
import sys
import time

import torch
V8=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(V8/'continuous'),str(V8/'kernel')]
import study as s
import bounded
import media
from adapter import ImmediateReset

ARCHIVE='c112fb1c19c3bce8c9874479cd9d8c99f01a45aa6df470868067056b1f9f629f'
CLOCKS=('end','count','timed')
REPS=8


class Model(ImmediateReset,media.Model):
    def __init__(self,source,clock,scale=1.):
        super().__init__(source,'sampled')
        self.intervals=tuple(scale*t for t in s.DT)
        self.clock=clock
        self.trace=None

    def advance(self,z,state,p,j,rng,innovations=None):
        if self.clock=='end':
            h,next_state,aux=self.core.step(z+self.sense(p).tanh(),state,dt=self.intervals[j],
                                          generator=rng,innovations=innovations)
            count=next_state[0]['event']
        else:
            h,next_state,aux=super().advance(z,state,p,j,rng,innovations)
            count=aux['count']
        if self.trace is not None:
            self.trace.append((count,next_state[0]['adaptation'],next_state[0]['voltage']))
        return h,next_state,aux


def archive(weights):
    path=weights/'media.json'
    assert s.digest(path)==ARCHIVE
    return json.loads(path.read_bytes())


def load(source,weights,meta,seed,clock,scale=1.):
    row=meta['training'][str(seed)]['sampled']
    f=weights/f'sampled-{seed}.pt'
    assert s.digest(f)==row['checkpoint']
    model=Model(source,clock,scale)
    model.load_state_dict(torch.load(f,weights_only=True,map_location='cpu')['model'],strict=True)
    assert s.signature(model)==row['trained']
    return model


@torch.no_grad()
def evaluate(net,panel,metric,seed,reps=REPS):
    x,y,plans,people=panel
    n=len(people)
    plan=plans['post']
    rng=s.seedgen(410000+seed+n)
    net.eval()
    frames=[]
    events=[]
    elapsed=0.
    for _ in range(reps):
        net.trace=[]
        start=time.perf_counter()
        outputs,_,_=net.generate(x,rng)
        frames.append(bounded.choose(outputs,{'post':plan})['post'])
        elapsed+=time.perf_counter()-start
        assert len(net.trace)==3
        # Count only purchased rows even though the offline replay evaluates all candidates.
        for j,(count,adapt,voltage) in enumerate(net.trace):
            live=plan>=j
            N=count[live]
            events.append((N.numel(),int((N>0).sum()),int((N>=2).sum()),int(N.sum()),
                           float(adapt[live].square().sum()),float(voltage[live].square().sum()),
                           int(N.max())))
        net.trace=None
    total,hits,multiple,count,sqa,sqv,_=map(sum,zip(*events))
    assert total==n*7//4*32*reps
    stats=media.measure(frames,y,x[1],metric)
    moment=torch.stack([s.loss(o,y)[:,0] for o in frames]).mean(0)
    mean_output=tuple(torch.stack(col).mean(0) for col in zip(*frames))
    row=dict(risk=stats['risk'],es=stats['es'],combined=stats['combined'],
           speakers=[float(moment[people==sp].mean()) for sp in sorted(set(people))],
           total=total,hits=hits,multiple=multiple,events=count,peak=max(r[-1] for r in events),
           adaptation_rms=(sqa/total)**.5,voltage_rms=(sqv/total)**.5,
           forward_seconds=elapsed)
    return row,mean_output


def difference(old,new):
    p=old[0]
    q=new[0]
    return dict(changed=int((p.argmax(1)!=q.argmax(1)).sum()),
                tv=float(.5*(p-q).abs().sum(1).mean()),
                media_rmse=[float((u-v).square().mean().sqrt())
                            for u,v in zip(old[1:],new[1:])])


def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    record=archive(weights)
    out.mkdir(exist_ok=False)
    metric=media.Metric(s.data(root,prefix,'fit'))
    overall=dict(archive=ARCHIVE,clocks=CLOCKS,reps=REPS,seeds=s.SEEDS,panels={})
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        d={}
        for scale in (1,2):
            d[scale]={}
            for seed in s.SEEDS:
                group={}
                for clock in CLOCKS:
                    net=load(source,weights,record,seed,clock,scale)
                    row,mean=evaluate(net,panel,metric,seed)
                    if clock=='end':
                        initial=mean
                    row['difference']=difference(initial,mean)
                    group[clock]=row
                print(key,scale,seed,[(round(r['risk'][0],6),round(r['es'],6),r['peak'])
                      for r in group.values()],flush=True)
                d[scale][seed]=group
        overall['panels'][key]=d
    path=out/'compare.json'
    path.write_text(json.dumps(overall,allow_nan=False))
    print(s.digest(path))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
