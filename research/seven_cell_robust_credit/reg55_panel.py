"""Parity against all bit patterns, exact two-label losses, and interval-certified Q32 constants."""
from hashlib import sha256
from fractions import Fraction as F
from itertools import permutations,product
import json
from pathlib import Path
import random
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,wire
from reg55_math import P,Q,certificate,coefficients

BAD=2**64-1
ROOT=Path(__file__).resolve().parent


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="c8ad6b3d6bd1e615d1c7b2fe323f573d0ebdbe0f0a0a16e06517238755ac6570")
    check((ROOT/"reg55_native.json").read_bytes()==text)
    handles=[]
    fn={}
    for name,item in json.loads(text)["artifacts"].items():
        check(sha256((ROOT/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:{"panelhead":3,"panelpick":3}[name]}))
    return handles,fn["panelhead"],fn["panelpick"]


def freeze(head,p,a):
    check(type(a) is int and a in (0,1) and type(p) is int and p==3*Q//4)
    bank=[head(p,a,j) for j in range(3)]
    check(0<=bank[0]<bank[1]<bank[2]<=Q)
    return bank


def decide(pick,p,bank,observations):
    check(type(p) is int and p==3*Q//4 and len(bank)==3)
    check(len(observations)==2 and all(type(y) is int and y in (0,1) for y in observations))
    best=p
    for q in bank:
        check(type(q) is int and 0<=q<=Q)
        best=pick(best,q,sum(observations))
        check(best<=Q)
    return best


def direct(p,q,k):
    def loss(x):
        return (2-k)*x*x+k*(Q-x)**2
    return q if loss(q)<loss(p) else p


def run(folder):
    handles,head,pick=load(folder)
    proof=certificate()
    check(handles and wire(proof)==(ROOT/"reg55_math.json").read_bytes())
    p=int(P*Q)
    panels=[freeze(head,p,a) for a in range(2)]
    check(panels==proof["q32"])
    results=[]
    kept=0
    for a,b,c in product(range(2),repeat=3):
        candidate=panels[a]
        expected=candidate[b+c]
        for bank in permutations(candidate):
            actual=decide(pick,p,bank,(b,c))
            best=p
            for q in bank:
                best=direct(best,q,b+c)
            check(actual==expected==best)
        kept+=int(expected==p)
        results.append([a,b,c,expected,expected==p])
    check(kept==1)
    seq=coefficients([[F(x,Q) for x in row] for row in panels])
    check(list(map(str,seq))==proof["risk"])
    banned=0
    for parent,a,i in product([0,p-1,p,p+1,Q,Q+1,BAD],[0,1,2,BAD],[0,1,2,3,BAD]):
        if parent!=p or a>1 or i>2:
            check(head(parent,a,i)==BAD)
            banned+=1
    log=sha256()
    total=rejected=ties=0
    def trial(x,y,k):
        nonlocal total,rejected,ties
        value=pick(x,y,k)
        if max(x,y)>Q or k>2:
            check(value==BAD)
            rejected+=1
        else:
            check(value==direct(x,y,k))
            if x+y==k*Q and x!=y:
                check(value==x)
                ties+=1
        total+=1
        log.update(wire([x,y,k,value]))
    edge=[0,1,Q//4,Q//2,p,Q-1,Q,Q+1,BAD]+sum(panels,[])
    for x,y,k in product(edge,edge,[0,1,2,3,BAD]):
        trial(x,y,k)
    rng=random.Random(557622)
    for _ in range(16384):
        x=rng.randrange(Q+1)
        trial(x,rng.randrange(Q+1),rng.randrange(3))
        trial(x,Q-x,1)
    return dict(patterns=results,head_invalid=banned,orders=len(results)*6,
                step_checks=total,ties=ties,step_invalid=rejected,digest=log.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
