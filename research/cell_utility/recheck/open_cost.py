"""Cost of partial stages, not new device runs. Require the two fixed input objects."""
from hashlib import sha1
from itertools import permutations
import json
import subprocess as sp
import sys

REV = "765914c663cf7396a89c3439cec782738d14735d"
DIR = "research/cell_routing_20261226"
PINS = {"s":"87b207600c62d4a374a2c05f4d0d01542c6722fb","q":"8ef73abd571429fb16367d5a439b935eb6727a3b"}
ARMS = ("direct","guarded","quadratic","entropy")


def need(v):
    if not v:
        raise ValueError("record")


def load(repo,k):
    data = sp.check_output(["git","--no-lazy-fetch","-C",repo,"show",f"{REV}:{DIR}/last_edit_{k}.json"])
    need(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==PINS[k])
    return json.loads(data)


def smaller(a,b):
    # All positive integers n for which a+b*n < 0.
    if b==0:
        return [1,None] if a<0 else []
    if b<0:
        return [max(1,a//(-b)+1),None]
    last = (-1-a)//b
    return [1,last] if last>=1 else []


def overlap(groups_a,groups_b):
    need(groups_a.keys()==groups_b.keys())
    lower = upper = 0
    for g,(n,x) in groups_a.items():
        m,y = groups_b[g]
        need(n==m and 0<=x<=n and 0<=y<=n)
        lower += max(0,x+y-n)
        upper += min(x,y)
    return [lower,upper]


def compare(a,b):
    shared = overlap(a["groups"],b["groups"])
    def better(cx,cy):
        return smaller(a["upfront"]*cy-b["upfront"]*cx,a["replay"]*cy-b["replay"]*cx)
    return dict(lower_cost=better(1,1),lower_per_success=better(a["solved"],b["solved"]),
                gained=[a["solved"]-i for i in shared[::-1]],lost=[b["solved"]-i for i in shared[::-1]])


def audit(d,key):
    need(d["key"]==key)
    study = d["study"]
    gold = study["details"]["gold"]
    init = study["initial"]["calls"]
    extra = gold["extra"]
    need((init[0],extra[0],gold["source"])==(96,108,dict(gold=64,q=0,s=0)))
    capture = init[2]+extra[2]
    rows = {}
    for name in ARMS:
        v = d["results"]["gold_"+name]
        g = {a:b[:2] for a,b in v["counts"].items()}
        n,c,calls,*rest = map(sum,zip(*v["counts"].values(),strict=True))
        need(sorted(p[0] for p in g.values())==[10,10,10,16,16,16])
        need(0<c<=n==78 and c==v["change"][0] and n+calls==v["decisions"][0])
        need(0<=v["decisions"][2]<=v["execution"]<=v["wall"])
        train = gold["training"][name]
        need(train["rows"]==176 and not v["verify"]["changes"])
        f,i,e = gold["ns"][name],v["install"]["ns"],v["execution"]
        need(all(type(t) is int and t>0 for t in (f,i,capture,e)))
        rows[name] = dict(fit=f,install=i,capture=capture,replay=e,upfront=f+i+capture,
                          one=f+i+capture+e,solved=c,groups=g,calls=calls,train=train["correct"])
    return dict(input=PINS[key],rows=rows,
                pairs={a+"_vs_"+b:compare(rows[a],rows[b]) for a,b in permutations(ARMS,2)},
                other_sources={k:u["source"] for k,u in study["details"].items() if k!="gold"})


if __name__=="__main__":
    print(json.dumps({key:audit(load(sys.argv[1],key),key) for key in PINS},sort_keys=True,indent=2))
