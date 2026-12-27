"""Post-design diagnostics: is abstention forced for every global optimum?"""
from argparse import ArgumentParser
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import json
from model import build,S,B,ROOT,sha
from witness import values
from proof import number


def support(nodes,roots,winners):
    """All positive-mass histories reachable under some point-optimal policy."""
    active=set(roots)
    for i,(_,_,_,options) in enumerate(nodes):
        if i in active:
            for a,_,kids in options:
                if a in winners[i]:
                    active.update(j for w,j in kids if w)
    return active


def submitted(nodes,roots,sets,active):
    # Secondary optimization over the entire optimal face at the unique optimum knot.
    lo={}
    hi={}
    for i in sorted(active,reverse=True):
        immediate=[F(a!=0) for a in sets[i] if a in (0,4,5)]
        lower,upper=list(immediate),list(immediate)
        for a,d,edges in nodes[i][3]:
            if a in sets[i]:
                lower.append(sum(F(w,d)*lo[j] for w,j in edges if w))
                upper.append(sum(F(w,d)*hi[j] for w,j in edges if w))
        lo[i]=min(lower)
        hi[i]=max(upper)
    return tuple(sum(t[i] for i in roots)/len(roots) for t in (lo,hi))


def surcharge(gaps,n,target):
    """If s >= target, at least n*target roots in aggregate must avoid immediate STOP."""
    need=max(F(),n*target-(n-len(gaps)))
    cost=F(0)
    for delta in sorted(gaps):
        step=min(1,need)
        cost+=delta*step
        need-=step
    assert need==0
    return cost/n


def characterize(nodes,roots,g,certificate):
    assert certificate['unique_knot'] and certificate['threshold']['ratio']=='0'
    eta=F(certificate['certificate']['competitor']['ratio'])*g
    assert eta.denominator==1
    table,winners,_=values(nodes,g,0,True)
    runner=values(nodes,g,int(eta),True)[0]
    n=len(roots)
    best=sum(max(table[i].values()) for i in roots)/n
    next_value=sum(max(runner[i].values()) for i in roots)/n-F(eta,4*g)
    margin=best-next_value
    assert margin>0 and number(margin)==certificate['knot_gap']
    active=support(nodes,roots,winners)
    lo,hi=submitted(nodes,roots,winners,active)
    root_gaps=[table[i][0]-max(v for a,v in table[i].items() if a!=0)
               for i in roots if winners[i]==(0,)]
    action_gap=min(max(table[i].values())-v for i in active
                   for a,v in table[i].items() if a not in winners[i])
    targets={}
    for s in (F(1,80),F(1,50),F(1,20),F(1,10),F(1,2),F(1)):
        root=surcharge(root_gaps,n,s)
        first=max(F(0),s-hi)*action_gap
        limit=min(margin,max(root,first))
        targets[str(s)]=dict(root=number(root),first=number(first),loss_at_least=number(limit),
                             score_at_most=number(best-limit))
    return dict(anchor=number(best),other_knot_gap=number(margin),strict_stop=len(root_gaps),
                root_sets=Counter(','.join(map(str,winners[i])) for i in roots),
                strict_stop_plain=sum(winners[i]==(0,) for i in roots[:64]),
                strict_stop_stress=sum(winners[i]==(0,) for i in roots[64:]),
                smallest_strict_root_gap=number(min(root_gaps)),reachable_under_any_optimum=len(active),
                positive_ties=sum(len(winners[i])>1 for i in active),
                submission_min=number(lo),submission_max=number(hi),
                smallest_positive_gap=number(action_gap),coverage=targets)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--repo',type=Path,required=True)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--compare',type=Path)
    args=cli.parse_args()
    cfg,q,r,roots,_=build(args.repo)
    arm=json.loads((ROOT/'answer.json').read_bytes())['arms'][0]
    assert arm['allow']
    obj={}
    for key,rows,g in (('grid',q,S),('raw_optimal',r,B)):
        x=characterize(rows,roots,g,arm[key])
        obj[key]=x
        print(key,x['root_sets'],x['positive_ties'],x['strict_stop_plain'],x['strict_stop_stress'])
        print({k:x[k]['value'] for k in ('submission_min','submission_max','smallest_strict_root_gap',
                                          'smallest_positive_gap')})
        print({s:record['loss_at_least']['value'] for s,record in x['coverage'].items()})
    data=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
    if args.out:
        with args.out.open('xb') as f:
            f.write(data)
    if args.compare:
        assert args.compare.read_bytes()==data
    print(len(data),sha(data))
