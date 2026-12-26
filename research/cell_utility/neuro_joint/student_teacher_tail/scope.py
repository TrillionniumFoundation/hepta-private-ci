"""Construct a support witness under the old public schedule and audit every price shift."""
from fractions import Fraction as Q
import json

from . import refine as a

p,l,x,check = a.p,a.l,a.x,a.check
np = a.np


def teacher_rows(expected):
    # The eight rational blind moments distinguish the eight code laws for this frozen menu.
    moments = json.loads((x.source.HERE/"certificate.json").read_bytes())["audit"]["modes"][x.a.PRE]["moments"]
    keys = [sum(Q(weight,96)*x.multiplier(240,code) for weight,code in zip(row,x.ALPHABET,strict=True))
            for row,_ in l.profiles()]
    check(len(set(keys))==8)
    actors = [keys.index(Q(row[0])) for row in moments]
    check(x.digest(bytes(actors))==expected)
    return actors


def witness(actors,line,rate,low,high):
    # A mathematical positive-probability prefix, not a hunt for a random seed.
    w = l.steps(rate).tolist()
    probs = [Q(1,132),Q(1,132)]
    actor = score = 0
    hits = [0,0]
    codes = []
    for step in range(1,l.PERIODS+1):
        blind,color = l.profiles()[actors[actor]]
        if step<=p.m.B:
            code = 4
        else:
            code = next(i for i,count in enumerate(blind) if count>0)
            score += w[code]
            for j,threshold in enumerate((low,high)):
                if not hits[j] and score>=threshold-line[p.m.N-step]:
                    hits[j] = step
        for j,frac in enumerate((Q(64,256),Q(3,256))):
            probs[j] *= ((1-frac)*blind[code]+frac*color[code])/96
        symbol = x.ALPHABET[code]
        actor = (actor+1+symbol)%len(actors)
        codes.append(symbol)
    check(all(v>0 for v in probs))
    check(hits[0]==0 and p.m.B<hits[1]<p.m.N)
    effect = [a.prev.old.gain(z,1)*(p.m.N-hits[1]) for z in (64,3)]
    check(effect[0]<0<effect[1])
    return dict(events=p.m.N-1,teacher_initial=0,scheduled="(teacher+1+code)%132",
                first=hits,rates=[64,3],probability=list(map(str,probs)),advantage=list(map(str,effect)),
                codes=x.digest(bytes(codes)),price_before=low,price_after=high)


def changes(low,high,limits,old_info):
    budget = [v>>(a.HIGH-a.LOW) for v in limits]
    before = a.prices(low,budget)
    after = a.prices(high,limits)
    earlier = [i for i,(v,w) in enumerate(zip(before,after,strict=True)) if v!=w]
    check(all(v>=w for v,w in zip(before,after,strict=True)))
    check(p.summarize(np.asarray(before,dtype="<i4"))==old_info["prices"])
    previous = [high[j-1]-l.SHORT-v for j,v in zip(after,limits,strict=True)]
    ambiguous = sum(v<=0 for v in previous)
    packed = a.compact(after)
    check(a.restore(packed,len(after))==after)
    delta = [old-new for old,new in zip(before,after,strict=True)]
    worst = delta.index(max(delta))
    data = dict(previous_unresolved=old_info["ambiguous"],updated=len(earlier),unresolved=ambiguous,
                minimum_gap=min(previous),range=[min(after),max(after)],previous_zero=old_info["never"],
                remaining_zero=sum(high[j]==0 for j in after),largest_change=max(delta),
                largest_prefix=p.q.c.unpack(worst.to_bytes(2,"little")),prefix_index=worst,
                bits=packed[4],bytes=len(packed),sha256=x.digest(packed),
                digest=p.summarize(np.asarray(after,dtype="<i4")))
    return data,(before,after)
