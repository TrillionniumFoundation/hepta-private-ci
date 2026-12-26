"""Independent absorbing-boundary dynamic program, using a terminal credit on timely exits."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
import json
import sys

from ..student_teacher_lag import verify as lag

HERE=Path(__file__).parent
a,check,G,D,Q0,R,S=lag.a,lag.check,lag.G,lag.D,lag.Q0,lag.R,lag.S
T=a.T


def apply_credit(rows,c,credit,q=Q0):
    """Pay V when the monitor hits the absorbing boundary with >=32 effective slots left."""
    check(1<=c<=571 and 0<=credit[0]<=credit[1]<=G)
    check(len(rows)==2 and all(len(row)==2*R+1 and sum(row)<=S and min(row)>=0 for row in rows))
    mass=min(map(sum,rows))
    loss=S-mass
    fixed=credit[0]*S//G
    residual=Q(credit[1],G)-Q(fixed,S)
    products=[]
    for row in rows:
        middle=lag.raw_dot(row[R-c+1:R+c])
        sums=[0]+list(accumulate(row))
        reset=[sums[-1]-sums[R+x+1] for x in range(c)]
        exit_rate=[sums[R+x-c+1] for x in range(c)]
        products.append((middle,reset,exit_rate))
    values=[0]*c
    out=[[0,0]]
    for n in range(1,62):
        terminal=fixed if n>=33 else 0
        active=lag.raw_dot(values)
        transitions=[]
        for factor,reset,exits in products:
            packed=(active*factor).to_bytes(30*(3*c-2),"big")
            mid=packed[(c-1)*30:(2*c-1)*30]
            row=[(int.from_bytes(mid[x*30:x*30+30],"big")+values[0]*reset[x]+terminal*exits[x])//S
                 for x in range(c)]
            transitions.append(row)
        peak=values[0]
        check(terminal<=peak and peak==max(values))
        values=[S+((D-q)*max(x,y)+q*peak)//D for x,y in zip(*transitions,strict=True)]
        check(values[0]<=n*S)
        low,high=a.r.interval(values[0],n,loss,True)
        out.append(a.r.span((low,min(n,high+residual*(n>=33)))))
    return out


def timed_gate(weights,tails,rule,early,late):
    """Enumerate support with both the immediate payment and the second-step supremum."""
    kind,s,left,right=rule
    check(kind==a.WINDOW and right<=R and left>=-R)
    ordinary=[[0,0],[0,0]]
    strongest=[0,0]
    denominator=D*T
    for index,count in enumerate(weights[0]):
        if not count:
            continue
        jump=index-R
        if jump>=right:
            reward=[x*denominator for x in early]
        elif jump>=left:
            winners=max(tail[a.index(s-jump)] for tail in tails[2:])
            success=(D-Q0)*winners+Q0*T*int(R>=s-jump)
            reward=[x*success for x in late]
        else:
            continue
        for h in (0,1):
            strongest[h]=max(strongest[h],reward[h])
            for i in (0,1):
                ordinary[i][h]+=weights[i+2][index]*reward[h]
    def precise(h):
        score=(D-Q0)*max(j[h] for j in ordinary)+Q0*T*strongest[h]
        return Q(score,denominator**2*8*G)
    return a.r.span((max(0,precise(0)-2*a.E),min(1,precise(1)+2*a.E)))


def endpoints(series,credit):
    # Before acceptance one can condition on the acceptance time or fallback.
    # After acceptance scan all actual cuts with zero and one prior commitment.
    unqueued=[series[63-t] for t in range(2,64)]
    queued=[a.add(a.ONE,series[63-t]) for t in range(3,64)]
    already_done=[a.add(a.ONE,credit),credit,a.ONE,[0,0]]
    peak=queued[0]
    branches=unqueued+queued+already_done
    check(all(row[0]<=peak[1] for row in branches))
    top=max(row[1] for row in branches)
    return dict(peak=peak,upper=top,histories=len(branches),accepted=unqueued[0],
                at_31=queued[28],at_32=queued[29],at_33=queued[30])


def run(raw,packet):
    source=(HERE/"selection.json").read_bytes()
    selection=json.loads(source)
    check(all(sha256((HERE/key).read_bytes()).hexdigest()==dig for key,dig in selection["files"].items()))
    check(selection["grid"]==G and selection["pressure"]==Q0 and selection["pressure_scale"]==D)
    table,totals,moves,rows=lag.audit.read(raw,packet)
    loss=S-min(map(sum,rows[2:]))
    columns=[a.v.v.columns(row,a.W,False) for row in rows[2:]]
    tails=a.read(totals)
    width={(item["m"],item["offset"]):item for item in selection["widths"]}
    parameters={}
    for family in selection["tables"].values():
        for item in family["picks"].values():
            key=(item["m2"],item["h2"])
            check(key not in parameters or parameters[key]==item["second"])
            parameters[key]=item["second"]
    @lru_cache(None)
    def base(c):
        return apply_credit(rows[2:],c,[0,0])
    @lru_cache(None)
    def gate(tick,rule):
        return timed_gate(totals,tails,rule,base(477)[30-tick],base(477)[29-tick])
    second=a.add(a.ONE,base(477)[28])
    check(second[1]<=8*G)
    output={}
    for key,rules in sorted(parameters.items()):
        report=width[key]
        rates=[gate(tick,tuple(rule)) for tick,rule in enumerate(rules,1)]
        check(rates==report["rates"])
        conditional,_=a.v.conditional(table,columns,moves,loss,rates,Q0)
        value=[8*x for x in conditional]
        check(value==report["backup"]["value"])
        @lru_cache(None)
        def at(cap):
            return endpoints(apply_credit(rows[2:],cap,value),value)
        bills={}
        for label,row in report["limits"].items():
            family={}
            for name,cap in (("selected",row["cap"]),("adjacent",row["cap"]+1),("original",477)):
                if label=="exact":
                    detail=at(cap)
                    lo,hi=detail["peak"]
                else:
                    credit={"binned":report["rounded"],"rate":a.r.combined(report["risk"],second),
                            "expected":value}[label]
                    lo,hi=a.add(a.ONE,base(cap)[60],credit)
                measure=[max(lo,second[0]),max(hi,second[1])]
                lag.audit.fits(measure,row[name])
                if name=="selected":
                    check(measure[1]<=8*G)
                    if label=="exact":
                        check(detail["upper"]<=8*G)
                if name=="adjacent":
                    check(measure[0]>8*G)
                family[name]=measure
            bills[label]=family
        name=f"{key[0]}-{key[1]}"
        output[name]=dict(enter=value,records=bills,exact_cut=at(report["limits"]["exact"]["cap"]))
        print(name,value,bills["exact"],file=sys.stderr,flush=True)
    return dict(selection=sha256(source).hexdigest(),grid=G,second=second,results=output)


if __name__=="__main__":
    print(json.dumps(run(*(Path(x).read_bytes() for x in sys.argv[1:3])),sort_keys=True,indent=2))
