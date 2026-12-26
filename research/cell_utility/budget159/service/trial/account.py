"""Exact accounting of the historical loss atoms and future product-law mass."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from .gate import HERE, MEMBERS, N
from .simulator import GROUPS, PROB
from .train import read
from ..support import check, margin, LEVELS, counts, TOTAL, integrate

SCALE=3200


def received(folder,group,ref):
    hist=Counter()
    for j in MEMBERS:
        arr=read(folder,str(j)+'.json')[group]
        size=good=0
        for c,s,t,m in arr:
            check(c==0 or 14<=c<=240)
            check(m>0 and s in (-1,0,1) and abs(s)==abs(t))
            check(c>0 or s==0)
            size+=m*abs(s)
            good+=m*(t==1)
            hist[c,s,t]+=m
        check(size==N and good==ref['counts'][j])
    u=ref['usage']
    check(sum(hist.values())==u['tasks'])
    check(u['calls']==u['tasks']+6*u['attempts'])
    check(hist[0,0,0]==u['tasks']-u['attempts'])
    check(sum(c*m for (c,s,t),m in hist.items())==u['fee_800'])
    check(sum(m for (c,s,t),m in hist.items() if s>0)==u['correct_without_normalization'])
    check(sum(m for (c,s,t),m in hist.items() if s!=t)==u['reverse'])
    check(sum(m for (c,s,t),m in hist.items() if c and not s)==u['read_failure'])
    return hist


def losses(hist,mode):
    pmf=Counter()
    for (c,observed,normalized),m in hist.items():
        reward={'alternating':observed,'straight':normalized,'reverse':-normalized}[mode]
        pmf[c-800*reward]+=m
    return pmf


def future(arm,p):
    if not arm:
        return Counter({0:1}),0,1
    q=p if arm>0 else 1-p
    a,b=q.numerator,q.denominator
    size=TOTAL*100*b
    pmf=Counter()
    extra=0
    for c,f,m in counts():
        if margin(c,f,LEVELS[abs(arm)-1])<=0:
            continue
        pmf[c]+=m*f*b
        pmf[c+800]+=m*(100-f)*(b-a)
        pmf[c-800]+=m*(100-f)*a
        extra+=6*m*100*b
    pmf[0]+=size-sum(pmf.values())
    check(pmf[0]*4>=size*3)
    return pmf,extra,size


def curve(pmf,extra):
    """Support at every nonnegative loss tick, in 1/3200 task units."""
    size=sum(pmf.values())
    y=-4*sum(x*m for x,m in pmf.items())-32*extra
    count=sum(m for x,m in pmf.items() if x>0)
    y-=20*sum(x*m for x,m in pmf.items() if x>0)
    values=[y]
    for u in range(1,1041):
        y+=20*count-size
        values.append(y)
        count-=pmf[u]
    check(count==0)
    return values


def crossover(first,second,den):
    check(len(first)==len(second) and max(first)<=0 and den>0)
    pairs=[((-a*den)//b+1,t) for t,(a,b) in enumerate(zip(first,second)) if b>0]
    if not pairs:
        return None
    n,t=min(pairs)
    def at(m):
        return max(a*den+b*m for a,b in zip(first,second))
    check(at(n-1)<=0<at(n))
    return dict(first_positive=n,witness_tick=t,before=at(n-1),after=at(n),
                denominator=den*SCALE)


def describe(hist,mode,extra,rows,second,den):
    pmf=losses(hist,mode)
    first=curve(pmf,extra)
    mean=-sum(x*m for x,m in pmf.items())
    check(sum(pmf.values())==rows and pmf[0]*2>=rows and max(first)<=0)
    return dict(reward_800=mean,peak_tick=first.index(max(first)),
                historical_gain=float(F(max(first),SCALE*rows)),
                history_total_3200=max(first),at_zero_3200=first[0],
                isolated_additive_budget=((-max(first)*den)//max(second)+1
                                          if max(second)>0 else None),
                joint=crossover(first,second,den),
                histogram=[[x,m] for x,m in sorted(pmf.items())])


def ledger(folder):
    h=read(HERE,'history.json')
    out={}
    for group,p in zip(GROUPS,PROB):
        ref=h[group]
        arm=ref['arms']['primary']
        hist=received(folder,group,ref)
        pmf,extra,den=future(arm,p)
        second=curve(pmf,extra)
        x=F(max(second),den*SCALE)
        q=p if arm>0 else 1-p
        check(x==(integrate(LEVELS[abs(arm)-1],q)['gain'] if arm else 0))
        u=ref['usage']
        row=out[group]=dict(future_gain=float(x),arm=arm,rows=u['tasks'],
                            additional_calls=u['calls']-u['tasks'],
                            fee_800=u['fee_800'])
        for mode in ('alternating','straight','reverse'):
            row[mode]=describe(hist,mode,row['additional_calls'],row['rows'],second,den)
    return out


if __name__=='__main__':
    print(json.dumps(ledger(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
