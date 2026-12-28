"""Predeclared frame and exact integer arithmetic. No C labels on this machine."""
from bisect import bisect_right
from collections import defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
from lineage_source import check,digest,wire

Q=1<<24
BASE=(4,4,4,4)
ADAPT=("inherit","zeroH","zeroU","zeroBoth")
SMALL=("uniform","global","repo","length","joint","fixed64")
EXTERNAL=("logistic","trees")
ALL=ADAPT+SMALL+EXTERNAL
HERE=Path(__file__).resolve().parent


def data():
    frame=json.loads((HERE/"reg108_frame.json").read_bytes())
    train=json.loads((HERE/"reg108_mask.json").read_bytes())
    check(digest(frame)=="c946f6fb784c967f0f47da2652a1c5760ad11109364f934c9f98ab75d6dc1809")
    check(digest(train)=="feb1dc0cae624b5a17ce98892bb0c43c3210e698be7eaca57b4173d66b5422ec")
    features=[(g,bisect_right((700,900,1100,1300,1600,2000),n)) for g,n,v in frame["codes"]]
    dates=[]
    t=0
    for row in frame["calendar"]:
        groups=[]
        for count in row:
            groups.append(list(range(t,t+count)))
            t+=count
        dates.append(groups)
    hidden={i for a,d,b,c in dates for i in c}
    check(len(hidden)==184 and t==731 and len(train["masked"])==9)
    for s in train["masked"]:
        check(len(s)==t and set(s)<=set("01-?") and {i for i,v in enumerate(s) if v=="?"}==hidden)
    return features,dates,train["masked"]


def targets(ids,row):
    return [(i,int(row[i])) for i in ids if row[i]!="-"]


def integer(p,q):
    return int((2*p.numerator*q+p.denominator)//(2*p.denominator))


def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]


def fitted(features,hist):
    counts=defaultdict(lambda:[0,0])
    def tags(g,z):
        return (None,(g,None),(None,z),(g,z))
    for i,y in hist:
        for k in tags(*features[i]):
            counts[k][0]+=1
            counts[k][1]+=y
    n,m=counts[None]
    prior=F(m+1,n+2)
    def center(key,p,k):
        n,s=counts[key]
        return (s+k*p)/(n+k)
    cached={}
    def query(i):
        g,z=features[i]
        if (g,z) not in cached:
            r=center((g,None),prior,16)
            l=center((None,z),prior,16)
            m=center((g,z),(r+l)/2,8)
            fixed=center((g,None),prior,64)
            cached[g,z]=(tuple(integer(v,1<<20) for v in (prior,r,l,m)),integer(fixed,Q))
        return cached[g,z]
    return query


def score(values,b):
    return sum((v-y*Q)**2 for v,(_,y) in zip(values,b,strict=True))
