"""Fixed-n exact directional tests and prices. A trial is one independent approved household."""
from fractions import Fraction as Q
from functools import lru_cache
from math import comb
import json

from . import policy as p

check=p.check
NS=(0,1,2,4,8,16,32,64,128)
TRUTH=(Q(0),Q(1,10),Q(1,4),Q(1,2),Q(3,4),Q(9,10),Q(1))
ALPHA=Q(1,40)
POWER=Q(19,20)
CENTERS={"after":2,"total":3}


def threshold(loss,roster):
    return (loss+p.PAY*CENTERS[roster])/(1+loss)


@lru_cache(None)
def counts(n,prob):
    check(n>=0 and 0<=prob<=1)
    u,v=prob.numerator,prob.denominator
    return tuple(comb(n,k)*u**k*(v-u)**(n-k) for k in range(n+1)),v**n


@lru_cache(None)
def cutoff(n,bound):
    # The largest rejected count is one less than this critical value.
    mass,d=counts(n,bound)
    total=0
    for k in reversed(range(n+1)):
        total+=mass[k]
        if total*ALPHA.denominator>ALPHA.numerator*d:
            return k+1
    raise ArithmeticError("tail sum")


def tail(n,cut,prob):
    mass,d=counts(n,prob)
    return Q(sum(mass[cut:]),d)


def action(n,k,gate):
    check(0<=k<=n)
    if max(k,n-k)<gate:
        return "reject"
    return "first" if k>n-k else "last" if k<n-k else "slot"


def good_cut(n,bound):
    return max(cutoff(n,bound),n//2+1)


def reuse(delta,cost):
    if delta<=0:
        return None
    return int(cost//delta)+1


def evaluate(n,prob,loss,roster):
    bound=threshold(loss,roster)
    gate=cutoff(n,bound)
    mass,d=counts(n,prob)
    tally={k:0 for k in ("first","last","slot","reject")}
    for k,v in enumerate(mass):
        tally[action(n,k,gate)]+=v
    rates={k:Q(v,d) for k,v in tally.items()}
    channel=p.Channel()
    choices={key:p.aggregate(code,prob,channel) for key,code in
        (("first","FF"),("last","LL"),("slot","FL"),("reject","XX"),("ask",("FLX","FLX")))}
    chosen=p.mix((v,choices[k]) for k,v in rates.items())
    value=chosen.value(loss,channel)
    costs=n*p.PAY
    bases={k:choices[k].value(loss,channel) for k in ("reject","slot","ask")}
    bases["off"]=Q(0)
    gain={k:value-b for k,b in bases.items()}
    bad=sum((rate for key,rate in rates.items() if key!="reject" and
             (key in ("first","slot") and prob<=bound or key in ("last","slot") and 1-prob<=bound)),Q(0))
    check(bad<=2*ALPHA)
    return dict(gate=gate,threshold=str(bound),rates={k:str(v) for k,v in rates.items()},bad=str(bad),
                score=chosen.save(loss,channel),cost=str(costs),gain={k:str(v) for k,v in gain.items()},
                reuse={k:reuse(v,costs) for k,v in gain.items()})


def frontier(loss,roster):
    """Prospective grid over fixed sample sizes, no sequential peeking."""
    null=threshold(loss,roster)
    alt=Q(9,10)
    same=None
    rows=[]
    for n in range(1,513):
        k=good_cut(n,null)
        if k<=n and same is None:
            same=n
        prob=tail(n,k,alt)
        rows.append(prob)
        if prob>=POWER:
            check(same is not None and null**same<=ALPHA<null**(same-1))
            peak=max(rows[:-1],default=Q(0))
            check(peak<POWER)
            return dict(null=str(null),unanimous=same,first_power=n,gate=k,at=str(prob),
                        previous=str(rows[-2] if n>1 else 0),best_previous=str(peak),
                        exact_tail=str(tail(n,k,null)),earlier_rows=len(rows)-1)
    raise ArithmeticError("increase analysis cap")


def failures():
    loss,roster=4,"total"
    null=threshold(loss,roster)
    n=frontier(loss,roster)["unanimous"]
    check(cutoff(n,null)==n)
    c=p.Channel()
    # Every teacher replays the same underlying bit. Individual marginals remain exactly null.
    duplicate=dict(n=n,one_tail=str(null),claimed_independent=str(null**n),
                   selected_either_direction="1")
    # Permission is issued only when the first-mentioned reservation is the intended one.
    selected=dict(approved_first="1",population_first="1/2",
                  deployment=p.aggregate("FF",Q(1,2),c).save(loss,c))
    # Perfect support with a known previous orientation, then a complete reversal.
    drift=dict(train=p.aggregate("FF",Q(1),c).save(loss,c),
               next=p.aggregate("FF",Q(0),c).save(loss,c))
    # A persistent bad respondent gives a whole stream of inverted answers with probability 0.1.
    stuck=dict(marginal="9/10",fail_probability="1/10",
               conditional=p.aggregate(("FLX","FLX"),Q(1,2),p.Channel(Q(0))).save(loss,p.Channel(Q(0))))
    return dict(duplicate=duplicate,selection=selected,drift=drift,shared_answer=stuck)


def run():
    limits={}
    table={}
    for loss in p.PENALTY:
        for scope in CENTERS:
            name=f"{loss}/{scope}"
            limits[name]=frontier(loss,scope)
            for n in NS:
                for value in TRUTH:
                    table[f"{name}/{n}/{value}"]=evaluate(n,value,loss,scope)
    series={}
    for key,row in table.items():
        series[key]=[row["gate"],row["threshold"],*row["rates"].values(),row["bad"],*row["score"].values(),
                     row["cost"],*row["gain"].values(),*row["reuse"].values()]
    columns=["cut","threshold","first","last","slot","reject_rate","bad",
             "hit","wrong","reject","read","ask","net","cost",
             "gain_reject","gain_slot","gain_ask","gain_off",
             "reuse_reject","reuse_slot","reuse_ask","reuse_off"]
    check(all(len(row)==len(columns) for row in series.values()))
    return dict(limits=limits,diagnostics=failures(),columns=columns,series=series)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
