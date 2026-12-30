"""Sufficient simultaneous one-count bounds. Computed on the locked heads, no new role calls."""
from pathlib import Path
from collections import Counter
import argparse,json
import numpy as np
import guard as G
import guard_check as C
from calendar_form.contract import canonical,envelope,require
S=G.S
ROOT=G.ROOT
CLASS=np.repeat(np.arange(10),G.E.GROUPS)


def lock(write=False):
    basis=envelope(external_actions=0,formal_ticks=0,parent=G.lock(),
        program=S.h(Path(__file__).read_bytes()),checker=S.h((ROOT/'guard_check.py').read_bytes()),
        task='post-design.known-control.one-count.all-visible.both.observations')
    return G.E.prior.save('STABILITY_LOCK',basis,write,ROOT)


def proof(raw,phase,expected):
    visible=np.array([(3*(i%8)+5*(i//8))%8<phase for i in range(64)])
    x=np.array(list(raw),dtype=np.int64)*visible
    low=np.maximum(x-1,0)
    high=np.minimum(x+1,16)*visible
    geometry=C.geometry()
    original=[]
    for t,d in geometry:
        original.append((((2*x-t)*d)*visible).sum(axis=1))
    winners=[int(v.argmax()) for v in original]
    require(all(CLASS[j]==expected for j in winners[:4]))
    ink=np.array([low.sum(),low[:24].sum(),low[40:].sum()])
    if (ink<np.array([64,8,8])).any():
        return 'ink',low
    t=geometry[0][0][winners[0]]
    left=4*t*low-low*low
    right=4*t*high-high*high
    if np.minimum(left,right).sum()<2*(t*t*visible).sum():
        return 'energy',np.where(left<=right,low,high)
    for mode,(unused,d) in enumerate(geometry):
        arm=mode if mode<4 else 0
        pivot=winners[arm]
        # Lower margin against every opposing class or rotated template.
        delta=geometry[arm][1][pivot]-d
        penalty=2*(np.maximum(delta,0)@(x-low)+np.maximum(-delta,0)@(high-x))
        gap=original[arm][pivot]-original[mode]-penalty
        if mode<4:
            gap=gap-(CLASS<expected).astype(np.int64)
            gap[CLASS==expected]=10**9
        else:
            gap-=1
        challenger=int(gap.argmin())
        if gap[challenger]<0:
            note=('raw','smooth','contour','blocks','cw','ccw')[mode]
            return note,np.where(delta[challenger]>=0,low,high)
    return 'certified',None


def audit(rows,pairs):
    trials=[]
    reasons=Counter()
    good=[]
    for j,pair in enumerate(pairs):
        vote=C.action(pair)[0]['new']
        if vote<0:
            continue
        for phase in (7,8):
            key,fallback=proof(rows[j],phase,vote)
            if fallback is not None:
                reasons[str(phase)+'.'+key]+=1
                changed=bytes(int(fallback[i]) if (3*(i%8)+5*(i//8))%8<phase else x for i,x in enumerate(rows[j]))
                require(max(abs(a-b) for a,b in zip(rows[j],changed,strict=True))<=1)
                trials.append((j,vote,changed))
                break
        else:
            good.append(j)
    effects=Counter()
    if trials:
        changed=[t[2] for t in trials]
        checks=zip(C.scores(changed,7),C.scores(changed,8),strict=True)
        for (_,vote,_),pair in zip(trials,checks,strict=True):
            other=C.action(pair)[0]['new']
            effects['same' if vote==other else 'refused' if other<0 else 'different']+=1
    require(len(trials)==sum(effects.values())==sum(reasons.values()))
    return dict(total=len(rows),initial_answers=len(good)+len(trials),certified=len(good),
                first_failure=dict(reasons),endpoint=dict(effects)),good


def compute(home,public):
    bank=C.O.sets(home,public)
    checks={}
    filtered={}
    for name,rows in bank.items():
        pairs=list(zip(C.scores(rows,7),C.scores(rows,8),strict=True))
        report,good=audit(rows,pairs)
        checks[name]=dict(report,identity=S.h(canonical(good)))
        filtered[name]=[(j,C.action(pairs[j])[0]['new']) for j in good]
    return checks,filtered


def verify(home,public,write=False):
    spec=lock()
    src=C.O.source.verify(public)
    raw=(ROOT/'RESULTS.json').read_bytes()
    main=json.loads(raw)
    checks,kept=compute(home,public)
    for name,v in checks.items():
        require(v['initial_answers']==main['panels'][name]['methods']['new']['answered'])
    for name,y in [('semeion',C.O.source.labels(public)),('optical',C.C.OLD_SCORE.labels(S.OPT,home))]:
        subset=kept[name]
        hit=sum(y[i]==v for i,v in subset)
        checks[name]['correct']=hit
        checks[name]['error']=len(subset)-hit
    result=envelope(external_actions=0,formal_ticks=0,spec=spec,sources=src,primary=S.h(raw),panels=checks)
    G.E.prior.save('STABILITY',result,write,ROOT)
    for name,v in checks.items():print(name,v['initial_answers'],v['certified'],v['endpoint'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--public',type=Path,required=True)
    args=p.parse_args()
    verify(args.data,args.public)
