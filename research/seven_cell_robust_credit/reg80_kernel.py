"""Verified native selectors for the two frozen new test sets."""
from hashlib import sha256
from fractions import Fraction as F
from itertools import product
from math import isqrt
import json
from pathlib import Path

from lineage_arithmetic import sealed_load
from lineage_source import check,digest
from reg80_lock import read,make,nearest
from reg80_calendar import calendar

HERE=Path(__file__).resolve().parent
Q=1<<32
P=Q*3//4
BAD=2**64-1
PIN="29e5a60981a82d323b4979e45eebe54f73894444997e95b10f620b95f9bf5d10"


def free(n):
    # Round the free 3-observation finite rule with two rational enclosures.
    size=10**38
    bot=isqrt(size**2*3*(n-3)//(n-1))
    def at(scale):
        h=F(scale,size)
        slope=(1-h/(n-3))/(3+h)
        return [round(Q*(F(1,2)+slope*(k-F(3,2)))) for k in range(4)]
    check(at(bot)==at(bot+1))
    return at(bot)


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(HERE/"reg80_native.json").read_bytes())
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:4 if name=="stagehead" else 3}))
    return fn


def select(fn,bank,b,d):
    best=P
    def loss(x):
        return (x-Q*b)**2+(x-Q*d)**2
    for x in bank:
        pred=fn["panelpick"](best,x,b+d)
        check(pred==(x if loss(x)<loss(best) else best))
        best=pred
    check(best==min([P,*bank],key=loss))
    return best


def carry(fn,m,u,a):
    cols=[fn["stagehead"](m,u,a,i) for i in range(3)]
    check(cols==[nearest(1+u+a+k,5+m) for k in (1,0,2)])
    return cols


def refs(fn,field,lock):
    n=lock["populations"][field]["n"]
    panel=lock["populations"][field]["panel"]
    table=fn["lingpanel" if field=="multilingual" else "imagepanel"]
    low=free(n)
    prior=read("reg79_review")["table"]["panelhead"]
    rows=[]
    for a,b,d in product((0,1),repeat=3):
        bank=[table(P,a,i) for i in range(3)]
        check(bank==panel[a])
        s=a+b+d
        entry=dict(finite=select(fn,bank,b,d),old=prior[4*a+2*b+d],
                   gated=select(fn,carry(fn,0,0,a),b,d),laplace=nearest(1+s,5),
                   jeffreys=Q*(2*s+1)//8,unconstrained=low[s],
                   legacy=a*Q if a==b else P)
        check(entry["finite"]==panel[a][b+d])
        rows.append(entry)
    return {k:[v[k] for v in rows] for k in rows[0]}


def validate(fn):
    count=0
    for m in range(121):
        for u in range(m+1):
            for a in (0,1):
                carry(fn,m,u,a)
                count+=3
    bad=0
    for m,u,a,j in product((0,120,121,BAD),(0,120,121,BAD),(0,1,2,BAD),(0,1,2,3,BAD)):
        if not (u<=m<=120 and a<2 and j<3):
            check(fn["stagehead"](m,u,a,j)==BAD)
            bad+=1
    check(make()==read("reg80_lock") and calendar()==read("reg80_calendar"))
    return [count,bad]
