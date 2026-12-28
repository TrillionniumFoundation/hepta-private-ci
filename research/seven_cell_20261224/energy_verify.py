"""Recompute every update and receipt with rational state and interval-rounded exponentials."""
from decimal import Decimal,localcontext
from fractions import Fraction as F
from pathlib import Path
import math
import sys

from room_data import check,digest,encode
from site_data import HERE,read
from energy_online import manifest

U = 1<<22
ARMS = ["original","bias","gain","both","last","mean","trend","zero","frequency"]


def interval(p,loss):
    # Bracket exp(-loss/2) after subtracting a common offset. Denote 10^60 by K.
    # Floor the nonnegative exponent magnitude at 64 places. Decimal.exp is
    # correctly rounded at 90 digits. One unit at scale K covers its error.
    tiny = min(loss)
    K = 10**60
    intervals = []
    with localcontext() as ctx:
        ctx.prec = 90
        for a in loss:
            n = ((a-tiny)*10**64)//(2*U**2)
            lower = (-Decimal(n+1).scaleb(-64)).exp()
            upper = (-Decimal(n).scaleb(-64)).exp()
            intervals.append((max(0,int(lower*K)-1),min(K,int(upper*K)+2)))
    lo,hi = zip(*intervals,strict=True)
    def half(num,den):
        return (num*2+den)//(2*den)
    total = lambda w:sum(a*b for a,b in zip(w,p,strict=True))
    low,high = half(total(lo),sum(hi)),half(total(hi),sum(lo))
    check(low==high,"ambiguous rounding")
    return low


def audit(log):
    expected = read(HERE/"energy_frozen.json")
    check(manifest()==expected,"pins")
    fixed = read(HERE/"energy_streams.json")
    selection = read(HERE/"energy_select.json")
    winner = min(ARMS,key=selection["loss_q44"].get)
    check(fixed["arms"]==ARMS and winner==selection["winner"],"roster")
    rows,events,online = fixed["p"],log["events"],log["mixed"]
    n = len(events)
    check(n==392 and set(events)<={0,1} and log["process_lengths"]==[196,196]
          and log["native_updates"]==n*9,"population")
    cumulative,discount = [0]*9,[F(0)]*9
    name = digest(encode(expected))
    check(name==log["origin"],"origin")
    amounts = {}
    pages = {}
    def retain(file,obj):
        raw = encode(obj)
        amounts[file] = len(raw)
        pages[file] = digest(raw)
        return pages[file]
    prior = retain("s000",dict(next=0,parent=name,loss=cumulative,discount=[0]*9))
    boundaries = [prior]
    roster = ARMS+["uniform","cumulative","discounted"]
    losses = {k:[] for k in roster}
    physical = 0
    for i,(p,y,q,t) in enumerate(zip(rows,events,online,fixed["physical_q24"],strict=True)):
        check(len(p)==9 and all(type(v)==int and 0<=v<=U for v in p) and
              abs(4*p[0]-t)<=18 and 0<=t<=4*U,"fixed stream")
        check(q==[(2*sum(p)+9)//18,interval(p,cumulative),interval(p,discount)],"decisions")
        proof = retain(f"p{i:03d}",dict(i=i,prior=prior,p=p,mixed=q))
        receipt = retain(f"r{i:03d}",dict(i=i,y=y,proof=proof))
        for k,z in zip(roster,p+q,strict=True):
            losses[k].append((z-U*y)**2)
        physical += (t-4*U*y)**2
        for j,k in enumerate(ARMS):
            cumulative[j] += losses[k][-1]
            discount[j] = F(15,16)*discount[j]+losses[k][-1]
        scaled = [x*16**(i+1) for x in discount]
        check(all(v.denominator==1 for v in scaled),"dyadic")
        prior = retain(f"s{i+1:03d}",dict(next=i+1,parent=receipt,loss=cumulative,
                                        discount=[v.numerator for v in scaled]))
        if i+1 in (196,392):
            boundaries.append(prior)
    check(boundaries==log["checkpoints"] and digest(encode(sorted(pages.items())))==
          log["retained_digest"] and len(pages)==log["records"],"cold continuity")
    for k,prefix in (("actions","p"),("states","s"),("feedback","r")):
        check(sum(size for tag,size in amounts.items() if tag[0]==prefix)==log["sizes"][k],
              "bytes")
    check(log["largest_state"]==max(amounts.values()),"checkpoint size")
    totals = {k:sum(v) for k,v in losses.items()}
    means = {k:t/(n*U**2) for k,t in totals.items()}
    regrets = {k:(totals["cumulative"]-totals[k])/U**2 for k in ARMS}
    limit = 2*math.log(9)+n/U
    check(max(regrets.values())<=limit,"cumulative regret")
    primary = all(totals[winner]<totals[k] for k in ("original","frequency","zero","last"))
    secondary = {k:totals[k]<min(totals[winner],totals["uniform"])
                 for k in ("cumulative","discounted")}
    return dict(n=n,positives=sum(events),winner=winner,primary=primary,
                secondary=any(secondary.values()),passes=secondary,mean=means,
                physical_q48=physical,physical_brier=physical/(16*n*U**2),
                regret=regrets,upper=limit,q44=totals,
                blocks={k:[sum(v[i:i+49]) for i in range(0,n,49)] for k,v in losses.items()},
                decisions=digest(encode(log)),checked_weighted_roundings=2*n)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(audit(read(sys.argv[1]))))
