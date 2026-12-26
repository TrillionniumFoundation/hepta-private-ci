"""Integer measure of the idealized five-question law. No archive or random draw here."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from ..student_teacher_fresh import replay as old

a,g,check = old.a,old.g,old.check
KINDS = old.d.KINDS
DEN = 3*12**3
PER_KIND_AND_STATE = 12*DEN**3
TOTAL = 2*len(KINDS)*PER_KIND_AND_STATE
CHANNELS = {"base":(0,0),"query":(1,0),"item":(0,1),"both":(1,1)}


def independent(kind):
    # For a fixed named target and color, 12 equiprobable (name,color) pairs per item.
    counts = Counter()
    for size in (1,2,3):
        for goods in product(range(12),repeat=size):
            title = kind in ("color","every") and any(v//3==0 for v in goods)
            option = kind=="color" and any(v%3==0 for v in goods)
            same = kind=="color" and 0 in goods
            counts[int(title),int(option),int(same)] += 12**(3-size)
    check(sum(counts.values())==DEN)
    return counts


def audit():
    missing = lambda x:sum(x**k for k in (1,2,3))/3
    no_name,no_color,absent = map(missing,(F(3,4),F(2,3),F(1,2)))
    both = 1-no_name-no_color+absent
    exact = 1-missing(F(11,12))
    probabilities = {(0,0,0):absent,(1,0,0):no_color-absent,(0,1,0):no_name-absent,
                     (1,1,0):both-exact,(1,1,1):exact}
    counts = independent("color")
    check(all(F(counts[k],DEN)==p for k,p in probabilities.items()) and sum(probabilities.values())==1)
    check(independent("every")=={(1,0,0):(1-no_name)*DEN,(0,0,0):no_name*DEN})
    return dict(name=str(1-no_name),color=str(1-no_color),both=str(both),
                same=str(exact),separate=str(both-exact))


@dataclass(frozen=True)
class World:
    kind:str
    before:int
    mentions:tuple
    observed:tuple
    truth:int

    def text(self):
        return ("cancel" if self.before else "return")+(" also" if self.kind in ("every","pair") else "")

    def project(self,channel):
        query,item = CHANNELS[channel]
        flags = a.policy.flags(self.text())
        start = (*flags,self.mentions,int(query and self.kind=="color"))
        rows = tuple(row if item else row[:-1] for row in self.observed)
        return (start,*rows)


def order(kind,j,before,eligible,fields):
    mention = j==0 if kind=="single" else j<=1 if kind=="pair" else False
    pending = bool(before)==(j in eligible)
    name,color,same = fields
    return (int(mention),int(pending),int(not pending),name,name,color,same)


def build():
    # An ordered compatible pair names the anchor first and its same-state peer second.
    out = Counter()
    for kind in KINDS:
        law = independent(kind)
        anchor_fields = (1,1,1) if kind=="color" else (1,0,0) if kind=="every" else (0,0,0)
        for before in (0,1):
            for anchor,other in product(range(4),repeat=2):
                if anchor==other:
                    continue
                if kind=="single" and anchor!=0:
                    continue
                if kind=="pair" and (anchor,other)!=(0,1):
                    continue
                multiplier = 4 if kind=="single" else 12 if kind=="pair" else 1
                pair = (anchor,other)
                for extras in product(law,repeat=3):
                    independent_rows = iter(extras)
                    weight = multiplier
                    payload = []
                    for j in range(4):
                        if j==anchor:
                            values = anchor_fields
                        else:
                            values = next(independent_rows)
                            weight *= law[values]
                        payload.append(order(kind,j,before,pair,values))
                    answer = 1<<anchor
                    if kind=="pair" or (kind=="every" and payload[other][3]):
                        answer |= 1<<other
                    marks = tuple(bool(row[0]) for row in payload)
                    out[World(kind,before,marks,tuple(payload),answer)] += weight
    check(sum(out.values())==TOTAL)
    for kind in KINDS:
        for before in (0,1):
            check(sum(w for x,w in out.items() if x.kind==kind and x.before==before)==PER_KIND_AND_STATE)
    return out
