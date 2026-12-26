"""Three fixed clarification trees, with integer endpoint values for two marker conventions."""
from bisect import bisect_left
from fractions import Fraction as F
from itertools import product

import numpy as np

from prefix import root
from ..student_dialogue import control as c,measure
from ..student_collision import train as old

CASES=tuple(product(range(4),range(4),range(2)))
CHOICES=(None,0,1)
CHANNEL="mild"
SCALE=measure.SCALE*3
FIELDS=("complete","covered","wrong_proposal","questions")


def select(bank,s,v,j):
    return bank[s,v,CHOICES[j],CHANNEL,2]


def terminal(node,i,y):
    answer=lambda mask:c.reply(CHANNEL,i,mask)
    vals=np.zeros(len(FIELDS),dtype=np.int64)
    total=0
    for prob,a,q,_ in c.paths(node,answer,True):
        weight=prob*measure.SCALE
        c.check(weight.denominator==1)
        vals+=weight.numerator*np.array([a==y,a!=c.ABSTAIN,a!=y and a in c.env.WRITES,q],np.int64)
        total+=weight.numerator
    c.check(total==measure.SCALE)
    return vals


def endpoints(bank,labels):
    out=np.zeros((len(CASES),3,2,len(FIELDS)),dtype=np.int64)
    for z,(s,v,b) in enumerate(CASES):
        for j in range(3):
            node=select(bank,s,v,j)
            for i in range(4):
                orientation=int((i!=v)!=bool(b))
                out[z,j,orientation]+=terminal(node,i,labels[s][i])*(3 if i==v else 1)
    return out


def utility(values):
    ok,cov,wrong,q=values
    return int(10*(ok-wrong)-(SCALE-cov)-q)


class Selector:
    def __init__(self,endpoints):
        scores=[[(utility(a),utility(b)) for a,b in row] for row in endpoints]
        # p denotes current agreement. For a fixed input each tree is affine in p.
        cuts={F(0),F(1)}
        for row in scores:
            for j,(a,b) in enumerate(row):
                for u,v in row[:j]:
                    slope=(a-b)-(u-v)
                    if slope:
                        point=F(v-b,slope)
                        if 0<point<1:
                            cuts.add(point)
        self.cuts=sorted(cuts)
        probes=[self.cuts[0]]
        for a,b in zip(self.cuts,self.cuts[1:]):
            probes.extend([(a+b)/2,b])
        self.profiles=[]
        self.ids=[]
        for p in probes:
            choices=[]
            for row in scores:
                values=[a*p+b*(1-p) for a,b in row]
                choices.append(values.index(max(values)))
            if choices not in self.profiles:
                self.profiles.append(choices)
            self.ids.append(self.profiles.index(choices))
        zero=[0]*len(CASES)
        if zero not in self.profiles:
            self.profiles.append(zero)
        self.blind=self.profiles.index(zero)

    def index(self,p):
        c.check(0<=p<=1)
        k=bisect_left(self.cuts,p)
        return self.ids[2*k-int(self.cuts[k]!=p)]

    def summarize(self):
        return dict(cuts=[str(p) for p in self.cuts],profiles=len(self.profiles),
                    digest=root([self.profiles,self.ids,self.blind]))
