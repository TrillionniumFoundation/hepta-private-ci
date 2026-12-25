"""Exact four-output hidden failure model. Pure NumPy, emits result.json in the current directory."""
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
from itertools import product
import json
import numpy as np

BITS=np.array(list(product((0,1),repeat=4)))
TREES=np.array([(i,j,k) for i in range(4) for j in range(4) if i!=j
                for k in range(4) if i!=k])
OPEN=np.flatnonzero(TREES[:,1]==TREES[:,2])
ETA=3.
D=.58
U=1.35


def law():
    # Text/audio/image/video drafts share one of four possible hidden modes.
    conditional=np.array([[.04,.17,.04,.12],[.64,.80,.08,.03],
                          [.02,.14,.73,.65],[.65,.12,.15,.81]])
    q=np.prod(np.where(BITS[None],conditional[:,None],1.-conditional[:,None]),axis=-1)
    mode=np.array([[.58,.16,.16,.10],[.05,.60,.20,.15],[.20,.24,.51,.05],
                   [.15,.30,.05,.50],[.08,.32,.35,.25],[.18,.24,.31,.27]])
    weights=np.array([[.26,.28,.20,.26],[.45,.16,.23,.16],[.13,.13,.32,.42],
                      [.20,.30,.23,.27],[.4,.3,.1,.2],[.18,.2,.45,.17]])
    return mode@q,weights


def tables(weights):
    first,a,b=TREES.T
    signal=BITS[:,first].T
    second=np.where(signal,b[:,None],a[:,None])
    errors=np.broadcast_to(BITS,(len(first),16,4)).copy()
    idx=np.arange(len(first))[:,None]
    errors[idx,np.arange(16),first[:,None]]=0
    errors[idx,np.arange(16),second]=0
    loss=.65*np.einsum("ptj,cj->cpt",errors,weights)+.35*errors.any(2)
    return signal,loss


def metrics(p,loss,signal):
    # p is either one law per context or a batch of fitted laws for every context.
    def avg(f):
        return np.einsum("...ct,cpt->...cp",p,f)
    m=avg(loss)
    ce=np.log(avg(np.exp(ETA*loss)))/ETA
    z=1/(U-loss)
    def agg(t):
        return t/(D+(1-D)*t)
    def branch(mask):
        prob=avg(np.broadcast_to(mask,loss.shape))
        assert np.all(prob>0)
        return prob*agg(avg(z*mask)/prob)
    nested=agg(branch(signal)+branch(1-signal))
    return dict(neutral=m,exp=ce,flat=agg(agg(avg(z))),recursive=nested)


def choose(fit,key,blind=False):
    values=fit[key]
    if blind:
        return OPEN[values[...,OPEN].argmin(-1)]
    return values.argmin(-1)


def at(table,idx):
    return table[np.arange(table.shape[0]),idx]


def run():
    p,w=law()
    signal,loss=tables(w)
    exact=metrics(p,loss,signal)
    solutions={}
    for key in exact:
        idx=choose(exact,key)
        op=choose(exact,key,True)
        solutions[key]=dict(feedback=TREES[idx].tolist(),blind=TREES[op].tolist(),
               blind_cost=float(at(exact[key],op).mean()),
               evaluated={metric:float(at(table,idx).mean()) for metric,table in exact.items()})
    rng=np.random.default_rng(405318)
    results={}
    for n in (24,96,384,1536,6144):
        samples=np.stack([rng.multinomial(n,prob,size=256) for prob in p],axis=1)
        # Jeffreys smoothing under joint and product models.
        joint=(samples+.5)/(n+8.)
        marg=(samples@BITS+.5)/(n+1.)
        indep=np.prod(np.where(BITS,marg[...,None,:],1.-marg[...,None,:]),axis=-1)
        est={}
        for name,law0 in (("joint",joint),("product",indep)):
            fit=metrics(law0,loss,signal)
            for metric in ("exp","recursive"):
                true=exact[metric]
                cost=at(true,choose(fit,metric)).mean(-1)
                neutral=at(true,choose(fit,"neutral")).mean(-1)
                static=at(true,choose(fit,metric,True)).mean(-1)
                flat=at(true,choose(fit,"flat")).mean(-1)
                est[name+"_"+metric]=[float(t.mean()) for t in
                    (cost,cost-neutral,cost-static,cost-flat,cost-true.min(1).mean())]
        results[str(n)]=est
    # Distinct information structures, identical full terminal distribution and budget.
    # Action 0 reveals whether terminal utility is .5 or 1.5. Action 1 returns no information.
    # The second mandatory step has no decisions. Lower Z is preferred.
    f=lambda u:u/(D+(1-D)*u)
    z0=f((f(2.)+f(2/3))/2)
    z1=f(f(4/3))
    assert z1>z0
    return dict(context_count=len(p),tree_count=len(TREES),open_count=len(OPEN),eta=ETA,
                optimum=solutions,repeat=256,fits=results,information=[z0,z1,z1-z0])


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run(),f,allow_nan=False,separators=(",",":"))
