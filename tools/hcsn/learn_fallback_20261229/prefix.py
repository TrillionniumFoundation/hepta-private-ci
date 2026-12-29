"""Post-hoc prefix loss checks for fixed credit rules."""
from fractions import Fraction
import argparse
import json
from hashlib import sha256
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_fallback_20261229'
sys.path.insert(0,str(HERE.parent/'learn_covariance_20261229'))
from cross import PINS,source,rerun,np,digest,check,cells,summarize
from guard import Guard

PLAN='0617903621819b511e1f9e6adf8980cf49dd14d79b37dd8f75c84f2f0c4eb1a2'
CROSS='550d041d0673e0fa1f8fc66696d8abc62e40421dc88d6fc4207d4d9d7412b305'
BUDGET=Fraction(1,256)


def panel(root,key):
    cross=OUT.parent/'hcsn_learn_covariance_20261229'/'RESULT.json'
    check(digest(cross)==CROSS,'linked scores')
    previous=json.loads(cross.read_bytes())
    check(previous['code']==digest(HERE.parent/'learn_covariance_20261229'/'cross.py'),'linked code')
    info,_,_,_,p,y,mask=source(root,key)
    scores=previous['panels'][key]['scores']
    arms={}
    if key=='ett':
        out,_,_=rerun(p[...,:10],y,mask)
        arms.update(ema=out['ema'],cov=out['cov'])
    else:
        arms['ema']=p[...,info['methods'].index('old' if key=='pm' else 'smooth')]
        arms['cov']=p[...,info['methods'].index('analytic')]
    for k in ['reset']+(['hourly','combined','surrogate'] if key=='pm' else [])+['physical']:
        arms[k]=p[...,info['methods'].index(k)]
    for k,a in arms.items():
        check(np.max(abs(cells((a-y)**2,mask)-scores[k]['cell']))<1e-12,'linked risk')
    return arms,y,mask


def aggregate(series,y,mask):
    losses=np.zeros(series.shape[1:])
    out=np.empty_like(y)
    for t,p in enumerate(series):
        w=np.exp(-.5*(losses-losses.min(axis=1,keepdims=True)))
        out[t]=np.sum(p*w,axis=1)/w.sum(axis=1)
        ok=mask[t]
        losses[ok]+=(p[ok]-y[t,ok,None])**2
    return out


def hedge_audit(series,y,mask,v):
    # Independent vectorized prefix sums, including missing-label carry.
    current=np.where(mask[...,None],(series-y[...,None])**2,0.)
    history=np.cumsum(current,axis=0)
    cumulative=np.cumsum(np.where(mask,(v-y)**2,0.),axis=0)
    delta=cumulative-history.min(axis=2)
    k=series.shape[-1]
    cap=2*math.log(k)
    check(float(delta.max())<=cap+1e-10,'cumulative bound')
    prior=np.concatenate([np.zeros_like(history[:1]),history[:-1]],axis=0)
    value=-.5*prior
    norm=np.logaddexp.reduce(value,axis=2,keepdims=True)
    projected=np.einsum('tij,tij->ti',np.exp(value-norm),series)
    gap=float(abs(v-projected).max())
    check(gap<1e-10,'weights')
    potential=2*(math.log(k)-np.logaddexp.reduce(-.5*history,axis=2))
    check(np.max(cumulative-potential)<1e-10,'potential')
    return dict(k=k,prediction_gap=gap,bound=cap,largest_prefix_excess=float(delta[mask].max()),
                valid_prefixes=int(mask.sum()),verified=True)


def checked_trajectory(base,proposed,y,mask,epsilon):
    # Python guard operates online. A separate exact integer checker is allowed to
    # inspect settled output to choose a common dyadic denominator for the audit only.
    policy=Guard(epsilon)
    out=np.empty_like(y)
    for t,(a,p) in enumerate(zip(base,proposed,strict=True)):
        out[t]=policy.issue(a,p)
        policy.settle(y[t] if mask[t] else None)
    peak,budget,limited,at_anchor=verify(base,proposed,y,mask,out,epsilon)
    check(policy.balance()==budget,'exact settlement')
    return out,peak,limited,at_anchor


def verify(base,proposed,y,mask,out,epsilon):
    # Every normal binary64 prediction within [1/16,15/16] is exact on 2^-56.
    scale=max(1<<56,max(float(v).as_integer_ratio()[1] for v in y[mask]))
    def integer(x):
        p,q=float(x).as_integer_ratio()
        check(scale%q==0,'grid')
        return p*(scale//q)
    spent=limited=at_anchor=0
    peak=None
    cap=epsilon*scale**2
    limit=cap.numerator//cap.denominator
    for t,(a,p,x) in enumerate(zip(base,proposed,out,strict=True)):
        B=integer(a)
        X=integer(x)
        check(min(a,p)<=x<=max(a,p),'segment')
        def safe(r):
            return (spent+r*r-B*B<=limit and
                    spent+(r-scale)**2-(B-scale)**2<=limit)
        check(safe(X),'endpoint budget')
        if x!=p:
            limited+=1
            at_anchor+=int(x==a)
            check(not safe(integer(math.nextafter(x,p))),'nearest admissible proposal')
        if mask[t]:
            Y=integer(y[t])
            spent+=(X-Y)**2-(B-Y)**2
            check(spent<=limit,'prefix')
            peak=spent if peak is None else max(peak,spent)
    check(peak is not None,'valid lane')
    return Fraction(peak,scale**2),Fraction(cap-spent,scale**2),limited,at_anchor

def score(values,y,mask):
    table=summarize(cells((values-y)**2,mask))
    table['digest']=sha256(np.asarray(values,dtype='<f8').tobytes()).hexdigest()
    return table


def run_panel(root,key):
    arms,y,mask=panel(root,key)
    scores={k:score(v,y,mask) for k,v in arms.items()}
    series=np.stack(list(arms.values()),axis=2)
    mixtures={}
    for name,data in [('without_physical',series[:,:,:-1]),('with_physical',series)]:
        out=aggregate(data,y,mask)
        mixtures[name]=dict(score=score(out,y,mask),audit=hedge_audit(data,y,mask,out))
    guarded={}
    for k,base in arms.items():
        if k=='physical':continue
        results=[]
        for j in range(y.shape[1]):
            results.append(checked_trajectory(base[:,j],arms['physical'][:,j],y[:,j],mask[:,j],BUDGET))
        v=np.column_stack([entry[0] for entry in results])
        peak=max(q[1] for q in results)
        check(peak<=BUDGET,'budget')
        guarded[k]=dict(score=score(v,y,mask),largest_prefix_excess=float(peak),
                        at_anchor_after_limit=sum(q[3] for q in results),
                        limited=sum(q[2] for q in results),issued=int(v.size),
                        valid_prefixes=int(mask.sum()),verified_exact=True)
    return dict(arms=list(arms),scores=scores,mixtures=mixtures,guarded=guarded,
                counts=mask.sum(axis=0).tolist())


def run(root):
    check(PLAN==digest(OUT/'PLAN.md'),'plan')
    panels={key:run_panel(root,key) for key in PINS}
    return dict(panels=panels,post_hoc=True,native=False,reran_backbone=False,claims_eligibility=False,
                epsilon=str(BUDGET),plan=PLAN,linked=CROSS,archives=PINS,
                guard=digest(HERE/'guard.py'),code=digest(Path(__file__)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    print(json.dumps(run(parser.parse_args().root),indent=2,sort_keys=True,allow_nan=False))
