"""Verify the finite obstruction and the twenty-producer clipped decision."""
from fractions import Fraction as F
from math import comb
import json
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
from ..simultaneous import B,Q,FULL,check,tails
from ...power import rounded
from .overlap import pmf,product

HERE=Path(__file__).resolve().parent
OWNERS=20
PILOT=8
LOW=3601
WIDTH=46
CUT=450


def experiment(binary):
    payload=[]
    for low in (True,False):
        for prob in (Q,FULL):
            p=pmf(B,prob,1<<58)
            data=([sum(p[:3546])]+p[3546:3624] if low else
                  [sum(p[3702:])]+p[3624:3702][::-1])
            check(len(data)==79 and sum(data)<=1<<58)
            payload.extend(data)
    res=sp.check_output([binary],input=" ".join(map(str,payload)),text=True)
    rows=[list(map(int,line.split())) for line in res.splitlines()]
    check([x[0] for x in rows]==list(range(2,15)))
    value=F(sum(comb(16,j)*v for j,a,b,v in rows)*comb(18,2)*2,3*(1<<116))
    missed=value-F(31,1000)
    check(missed>F(1,20))
    return dict(rows=rows,density=str(value),miss=str(missed),
                lower=rounded((missed,missed))[0],weight=31,owners=19)


def bounded_count(count):
    check(type(count) is int and 0<=count<=B)
    return min(WIDTH,max(0,count-LOW))


def gate(records):
    """Each tuple is the pilot and full count, in one direction."""
    n=len(records)
    check(n in (OWNERS-1,OWNERS))
    for a,b in records:
        check(type(a) is int and type(b) is int and 0<=a<=PILOT and a<=b<=a+B-PILOT)
    early=120-PILOT*(OWNERS-n)
    def yes(row):
        return sum(a for a,_ in row)>=early and sum(bounded_count(b) for _,b in row)>=CUT
    pos=yes(records)
    neg=yes([(PILOT-a,B-b) for a,b in records])
    check(not (pos and neg))
    return int(pos)-int(neg)


def probabilities(p,bits=48):
    """Downward-rounded distribution. An upper tail bound uses one minus the lower cdf."""
    v=pmf(B,p,1<<bits)
    x=[sum(v[:LOW+1]),*v[LOW+1:LOW+WIDTH],sum(v[LOW+WIDTH:])]
    check(sum(x)==sum(v) and len(x)==WIDTH+1)
    n=OWNERS-1
    raw,width=product(x,n,bits)
    data=raw.to_bytes((n*WIDTH+1)*width,"little")
    out=[int.from_bytes(data[j:j+width],"little") for j in range(0,len(data),width)]
    check(sum(out)==sum(v)**n)
    return out,1<<(n*bits)


def feasible():
    q,u=probabilities(Q)
    p,v=probabilities(FULL)
    wrong=1-F(sum(q[:CUT-WIDTH]),u)
    power=F(sum(p[CUT+WIDTH:]),v)
    # Near the wrong direction at rate <=1/2, any nonzero score needs >= LOW+1.
    # 3**100 < 2**159, so 2**(0.59 B - LOW - 1) < 2**-1100.
    check(3**100<2**159 and 59*B-100*(LOW+1)<-110000 and CUT>WIDTH)
    bound=wrong+F(OWNERS-1,1<<1100)
    fail=1-tails((OWNERS-1)*PILOT,FULL,119)[0][0]
    fair=2*tails((OWNERS-1)*PILOT,F(1,2),111)[0][1]
    check(bound<F(1,1000) and power-fail>F(19,20))
    def high(x):
        return rounded((x,x))[1]
    def low(x):
        return rounded((x,x))[0]
    return dict(owners=OWNERS,b=B,clip=[LOW,LOW+WIDTH],cut=CUT,
                pilot=PILOT,full_pilot=120,retained_pilot=112,
                false_upper=high(bound),pilot_miss_upper=high(fail),
                fair_continue_upper=high(fair),power_before_pilot=low(power),
                power_lower=low(power-fail))


def run():
    with TemporaryDirectory() as folder:
        out=Path(folder)/"split"
        sp.run(["c++","-O3","-Wall","-Wextra","-Werror","-std=c++17",
                HERE/"split.cc","-o",out],check=True)
        return dict(necessary=experiment(out),sufficient=feasible(),q=str(Q),p=str(FULL),
                    unit=10**21,payment=False,model="one arbitrary report, one retained-only erasure")


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
