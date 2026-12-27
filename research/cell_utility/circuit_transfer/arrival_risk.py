"""Population of fixed public prompts. Randomness refers only to enabling a policy."""
from fractions import Fraction as F
from itertools import combinations
from math import comb
from pathlib import Path
import json
import sys
import arrival_wait as w


def summarize(raw):
    data = w.readout(raw,0)
    stats = []
    for a,b in zip(w.ENDS,w.ENDS[1:]):
        scores = w.scores([v[a:b] for v in data])
        hist = {}
        for x,y in zip(data[0][a:b],data[3][a:b]):
            row = tuple(v-u for u,v in zip(x[4:],y[4:]))
            hist[row] = hist.get(row,0)+1
        stats.append(dict(n=b-a,counts=scores,changes=[[list(k),v] for k,v in sorted(hist.items())]))
    return stats


def cap(data):
    gains = [[tuple(r-p for r,p in zip(t["counts"][k],t["counts"][0])) for t in data]
             for k in range(8)]
    w.check(len(data)==4 and all(min(x[4:])>0 for x in gains[7]))
    w.check(gains[7][2][2]==-3)
    # Every proper singleton can only stay at 0 or enable itself.
    for k in (1,2,4):
        w.check(min(min(x[4:]) for x in gains[k])<0)
    # At the SQ node, second panel's third new language forces S and Q out.
    w.check([gains[k][1][6] for k in (1,2,3)]==[-4,-1,0])
    # SM cannot enable any available nonempty subset.
    w.check([gains[k][0][6] for k in (1,4,5)]==[-3,-6,-6])
    # QM cannot use Q or QM, and M alone cannot dominate 0.
    w.check([gains[k][3][4] for k in (2,4,6)]==[-1,0,-1] and gains[4][0][6]<0)
    sq = [v for group in gains[3] for v in group[4:]]
    full = [v for group in gains[7] for v in group[4:]]
    w.check(min(sq)>=0)
    p = min([F(1)]+[F(f,s) for f,s in zip(full,sq) if s>0])
    w.check(p==F(1,4) and all(0<=p*s<=f for f,s in zip(full,sq)))
    w.check((gains[3][0][5],gains[7][0][5])==(8,2))
    return p,sum(sq),sum(full),[g[4:] for g in gains[7]]


def probability(hist,cols,high,p):
    """Exact probability in the specified coordinates. One draw per source prompt."""
    den,good = p.denominator,p.numerator
    state = {(0,)*len(cols):1}
    n = 0
    for row,count in hist:
        inc = tuple(row[j] for j in cols)
        if not any(inc):
            continue
        for _ in range(count):
            n += 1
            nxt = {}
            for a,m in state.items():
                b = tuple(x+y for x,y in zip(a,inc))
                nxt[a] = nxt.get(a,0)+m*(den-good)
                nxt[b] = nxt.get(b,0)+m*good
            state = nxt
    total = den**n
    w.check(sum(state.values())==total)
    return F(sum(m for a,m in state.items() if all(0<=x<=high[i] for i,x in zip(cols,a))),total)


def symmetric_loss(m,p):
    # Two iid Binomial(m,p) variables. Count the strict lower triangle.
    tie = sum((comb(m,j)*p**j*(1-p)**(m-j))**2 for j in range(m+1))
    return (1-tie)/2


def bracket(m):
    lo,hi,den = 0,25000000,100000000
    while lo+1<hi:
        mid = (lo+hi)//2
        if symmetric_loss(m,F(mid,den))<=F(1,20):
            lo = mid
        else:
            hi = mid
    w.check(symmetric_loss(m,F(lo,den))<=F(1,20)<symmetric_loss(m,F(hi,den)))
    return F(lo,den),F(hi,den)


def calculate(data):
    wait = json.loads(Path(__file__).with_name("arrival_wait.json").read_bytes())
    w.check(wait["10"]["counts"]==[[sum(panel["counts"][k][j] for panel in data)
                                   for j in range(10)] for k in w.ALL])
    p,gain,all_gain,upper = cap(data)
    factors = []
    joint = F(1)
    for panel,limit in zip(data,upper):
        hist = panel["changes"]
        w.check(sum(n for _,n in hist)==panel["n"])
        w.check(all(n>0 and len(row)==6 and set(row)<={-1,0,1} for row,n in hist))
        for j in range(6):
            w.check(sum(n*row[j] for row,n in hist)==panel["counts"][3][j+4]-panel["counts"][0][j+4])
        value,pair = min((probability(hist,c,limit,p),c) for c in combinations(range(6),2))
        joint *= value
        factors.append(dict(cols=[c+1 for c in pair],upper=str(value)))
    witness = data[1]["changes"]
    m = sum(n for row,n in witness if row[2]==1)
    w.check(m==sum(n for row,n in witness if row[2]==-1) and m>0)
    lo,hi = bracket(m)
    return dict(full_gain=all_gain,sq_gain=gain,cap=str(p),expected_extra=str(p*gain),
                trial_upper=str(joint),factors=factors,balanced_pairs=m,
                loss_at_cap=str(symmetric_loss(m,p)),boundary=[str(lo),str(hi)],
                necessary_extra_upper=str(hi*gain),strict_ten_possible=False)


if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--summarize":
        result = summarize(bytes.fromhex(sys.stdin.read().strip()))
    else:
        result = calculate(json.loads(Path(__file__).with_name("arrival_hist.json").read_bytes()))
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
