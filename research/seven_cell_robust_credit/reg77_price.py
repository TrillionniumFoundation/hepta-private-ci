"""Is a paid follow-up useful at minimax, including prices between the solved games?"""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from lineage_source import check,digest,wire
from reg77_check import CODES,T,W,paths

A=16*W


def weights(x):
    p={i:F(z) for i,z in x["primal"].items()}
    q={int(i):F(z) for i,z in x["dual"].items()}
    check(min([*p.values(),*q.values()])>0 and sum(p.values())==sum(q.values())==1)
    return p,q,F(x["value"])


def compute():
    proof=json.loads(Path(__file__).with_name("reg77_game.json").read_bytes())
    p,q,value=weights(proof["no_read"])
    table=list(paths())
    fixed=[r for r in CODES if set(r)<=set("01")]
    support=list(q)
    check(len(p)==len(q)==3 and set(p)<=set(fixed))
    tight=[]
    for k,rows in enumerate(table):
        # The free oracle has the lowest possible loss. This bounds regret at every price.
        best=min(x[0] for x in rows.values())
        ref=min(rows[i][0] for i in fixed)
        gap=sum(w*rows[i][0] for i,w in p.items())-best
        check(gap<=value*A)
        if gap==value*A:
            tight.append(k)
            check(ref==best)
    check(sorted(support)==tight)
    # Subtract the first indifference equation and eliminate q[2] using normalization.
    h,i,j=list(p)
    def row(r):
        e=[table[k][r][0]-table[k][h][0] for k in support]
        check(sum(x*q[k] for x,k in zip(e,support,strict=True))==0)
        return [e[0]-e[2],e[1]-e[2]]
    x,y=row(i),row(j)
    det=x[0]*y[1]-x[1]*y[0]
    check(det!=0)
    price={}
    for r in CODES:
        gain=sum(w*(table[k][h][0]-table[k][r][0]) for k,w in q.items())
        reads=sum(w*table[k][r][1] for k,w in q.items())
        if reads:
            price[r]=gain/(16*reads)
        else:
            check(gain<=0)
    cutoff=max(price.values())
    check(cutoff>0)
    # At active totals the no-read oracle attains even the free optimum.
    # Thus these exact mixed lower bounds remain valid at any higher price.
    for r in CODES:
        v=sum(w*(table[k][r][0]+16*cutoff*table[k][r][1]-min(t[0] for t in table[k].values()))
              for k,w in q.items())/A
        check(v>=value)
    witness=[r for r,v in price.items() if v==cutoff]
    return dict(cutoff=str(cutoff),tight=tight,determinant=str(det),value=str(value),
                witness=witness,best_one_prefix={r:str(v) for r,v in price.items()
                if sum(x in "23" for x in r)==1 and v==cutoff},source=digest(proof))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(compute()))
