"""No-target routing, exact indegree control and cross-panel splits."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from math import factorial
import json
import sys
from diversity_data import HERE, PAIR, inspect, digest, require


def splits(panels,pair=PAIR):
    for source in pair:
        target, = (k for k in pair if k!=source)
        a = panels[source].subset(pair[source])
        b = panels[target].subset(pair[target])
        yield "transfer_"+target, "all", a, tuple(range(len(a.tasks))), b, tuple(range(len(b.tasks)))
    for name,p in panels.items():
        groups = [k.rsplit("-",1)[0] for k in p.tasks]
        for g in sorted(set(groups)):
            train = tuple(k for k,q in enumerate(groups) if q!=g)
            held = tuple(k for k,q in enumerate(groups) if q==g)
            yield "project_"+name,g,p,train,p,held


def successful(panel,train):
    out = []
    for t in panel.responses:
        bits = 0
        for k in train:
            bits = 2*bits+t[k][0]
        out.append(bits)
    return out


def choose(bits,clients):
    n = len(bits)
    require(n>=2 and len(set(clients))==len(clients)==n,"roster")
    success = [x.bit_count() for x in bits]
    order = sorted(range(n),key=lambda j:(-success[j],clients[j]))
    base,graph,recovered = [],[],[]
    for i in range(n):
        gains = [(bits[j]&~bits[i]).bit_count() for j in range(n)]
        options = [j for j in order if i!=j]
        j = max(options,key=gains.__getitem__)
        base.append(options[0])
        graph.append(j)
        recovered.append(gains[j])
    return dict(global_top=base,learned=graph,training_success=success,training_recovery=recovered)


def fit(p,train):
    bits = successful(p,train)
    return dict(**choose(bits,p.clients),clients=list(p.clients),training=len(train),
                input_sha256=digest([[p.tasks[i] for i in train],bits]))


def plan(panels,splitter=splits):
    out = {}
    for key,g,p,train,_,_ in splitter(panels):
        out.setdefault(key,{})[g] = fit(p,train)
    return out


@lru_cache(maxsize=65536)
def avoid(n,coeff):
    # coeff contains each remaining source's number of forbidden target copies.
    require(len(coeff)==n and sum(coeff)<=n and all(x>=0 for x in coeff),"counts")
    poly = [1]
    for c in coeff:
        if c:
            poly = [a-b*c for a,b in zip(poly+[0],[0]+poly)]
    return sum(v*factorial(n-i) for i,v in enumerate(poly))


def probabilities(graph):
    n = len(graph)
    require(n>1 and all(type(j) is int and 0<=j<n and i!=j for i,j in enumerate(graph)),"graph")
    hist = Counter(graph)
    c = [hist[j] for j in range(n)]
    total = avoid(n,tuple(sorted(c)))
    require(total>0,"no assignments")
    matrix = []
    for i in range(n):
        row = [F(0)]*n
        for j in hist:
            if j!=i:
                coeff = tuple(sorted(c[k]-int(k==j) for k in range(n) if k!=i))
                row[j] = F(c[j]*avoid(n-1,coeff),total)
        require(sum(row)==1,"source mass")
        matrix.append(row)
    require([sum(v) for v in zip(*matrix)]==c,"destination mass")
    count = total
    for value in c:
        count //= factorial(value)
    return matrix,count


if __name__=="__main__":
    _,panels = inspect(sys.argv[1])
    print(json.dumps(plan(panels),sort_keys=True,separators=(",",":")))
