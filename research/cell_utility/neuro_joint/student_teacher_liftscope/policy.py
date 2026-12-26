"""A paid clarification may branch once before any reservation detail is read."""
from dataclasses import dataclass,asdict
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product
import json

PAY=Q(1,50)
PENALTY=(0,1,4)
ACT=("X","F","L")
CUTS={"unknown":(Q(0),Q(1)),"adverse":(Q(0),Q(1,4)),"pooled":(Q(3,4),)*2,
      "reliable":(Q(3,4),Q(1)),"direct":(Q(1),)*2,"fair":(Q(1,2),)*2}


def check(ok):
    if not ok:
        raise ArithmeticError("decision law violated")


@dataclass(frozen=True)
class Channel:
    accuracy:Q=Q(9,10)
    missing:Q=Q(0)
    price:Q=Q(2,25)

    def __post_init__(self):
        check(0<=self.missing<=1 and 0<=self.accuracy<=1 and self.price>=0)


@dataclass(frozen=True)
class Row:
    hit:Q=Q(0)
    wrong:Q=Q(0)
    reject:Q=Q(0)
    read:Q=Q(0)
    ask:Q=Q(0)

    def value(self,loss,channel):
        check(self.hit+self.wrong+self.reject==1)
        return self.hit-loss*self.wrong-(1+self.read)*PAY-channel.price*self.ask

    def save(self,loss,channel):
        return {k:str(v) for k,v in dict(**asdict(self),net=self.value(loss,channel)).items()}


def mix(entries):
    entries=list(entries)
    check(sum(p for p,_ in entries)==1)
    return Row(*(sum(p*getattr(row,key) for p,row in entries) for key in Row.__dataclass_fields__))


def response(code,truth,slot,channel):
    """F = first-mentioned, L = last-mentioned. Slot denotes the first-mentioned item's read position."""
    check(truth in "FL" and slot in (0,1) and set(code)<=set(ACT))
    def decide(action,paid):
        seen=0 if action=="X" else 1+int((slot==1)==(action=="F"))
        return Row(*map(Q,(action==truth,action!="X" and action!=truth,action=="X",seen,paid)))
    if len(code)==1:
        return decide(code,False)
    check(len(code)==3)
    p=channel.accuracy if truth=="F" else 1-channel.accuracy
    present=1-channel.missing
    return mix(((present*p,decide(code[0],True)),
                (present*(1-p),decide(code[1],True)),(channel.missing,decide(code[2],True))))


@lru_cache(None)
def case(code,p,slot,channel):
    return mix(((p,response(code,"F",slot,channel)),(1-p,response(code,"L",slot,channel))))


def aggregate(pair,p,channel):
    return mix((Q(1,2),case(code,p,slot,channel)) for slot,code in enumerate(pair))


def available(channel,questions):
    if not questions:
        return ACT
    missing=ACT if channel.missing>0 else ("X",)
    return ACT+tuple("".join(v) for v in product(ACT,ACT,missing))


def best(interval,loss,channel,questions,conditional=False):
    """Tie-break on worst refusal-adjusted utility, then fewer errors, calls and enumeration order."""
    left,right=interval
    check(0<=left<=right<=1)
    choices=available(channel,questions)
    def score(rows):
        return (min(row.value(loss,channel) for row in rows),-max(r.wrong for r in rows),
                -max(r.ask for r in rows),-max(r.read for r in rows))
    if conditional:
        pair=tuple(max(choices,key=lambda code:score([case(code,p,slot,channel) for p in interval]))
                   for slot in (0,1))
    else:
        pair=max(product(choices,repeat=2),key=lambda t:score([aggregate(t,p,channel) for p in interval]))
    endpoints=[aggregate(pair,p,channel) for p in interval]
    each=[case(code,p,slot,channel) for slot,code in enumerate(pair) for p in interval]
    return dict(code=pair,worst=str(score(endpoints)[0]),slot_worst=str(score(each)[0]),
                left=endpoints[0].save(loss,channel),right=endpoints[1].save(loss,channel))


def boundary():
    channel=Channel()
    table={}
    for loss in PENALTY:
        for key,interval in CUTS.items():
            for questions in (False,True):
                for conditional in (False,True):
                    label="/".join((str(loss),key,"ask" if questions else "direct",
                                    "slot" if conditional else "mean"))
                    table[label]=best(interval,loss,channel,questions,conditional)
    sensitivity={}
    alternatives=(Channel(Q(1,10)),Channel(Q(1,2)),Channel(Q(4,5)),Channel(Q(1)),
                  Channel(missing=Q(1,2)),Channel(missing=Q(1)),Channel(price=Q(2,5)))
    for i,alt in enumerate(alternatives):
        functions={}
        for loss in PENALTY:
            fixed=("FLX","FLX")
            functions[loss]=dict(updated=best(CUTS["unknown"],loss,alt,True),
                frozen=aggregate(fixed,Q(1,2),alt).save(loss,alt))
        sensitivity[i]=dict(channel=[str(v) for v in asdict(alt).values()],laws=functions)
    original={}
    for label,pair in (("slot","FL"),("first","FF"),("last","LL"),("reject","XX"),
                       ("ask",("FLX","FLX"))):
        original[label]={str(q):aggregate(pair,q,channel).save(0,channel) for q in (Q(0),Q(1,2),Q(3,4),Q(1))}
    return dict(choices=table,original=original,sensitivity=sensitivity)


if __name__=="__main__":
    print(json.dumps(boundary(),sort_keys=True,indent=2))
