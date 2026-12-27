"""Rational simplex for a fixed menu of conditional activations. No external solvers."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import base64
import json
import struct
import zlib

HERE = Path(__file__).resolve().parent
PAIRS = (3,5,6)
PANELS = (0,1,2,3)
COSTS = (1,2,4)
N = 70


def check(ok):
    if not ok:
        raise ValueError("invalid finite menu or unsound pivot")


def extract():
    data = json.loads((HERE/"conditional_eval.json").read_bytes())
    stamp = json.loads((HERE/"conditional_lock.json").read_bytes())
    check(data["action_lock"]==stamp["sha256"])
    tab = data["tables"]
    check(tab["shape"]==[221,4,10,3] and tab["fields"]==["changed","rescued","damaged"])
    raw = zlib.decompress(base64.b64decode(tab["zlib_uint16le"],validate=True))
    check(sha256(raw).hexdigest()==tab["sha256"] and len(raw)==221*4*10*6)
    rows = list(struct.iter_unpack("<HHH",raw))
    def read(row):
        return [rows[40*row+10*k+j] for k in PANELS for j in range(4,10)]
    full = [a-b for _,a,b in read(7)]
    check(min(full)>0)
    menu = {s:[read(8+i*71+j) for j in range(N+1)] for i,s in enumerate(PAIRS)}
    for k,v in menu.items():
        check(all(row==(0,0,0) for row in v[0]))
        check(all(a+b<=c for item in v for c,a,b in item))
    return tab["sha256"],full,menu


def simplex(A,b,c):
    """Max c*x for A*x <= b, x >= 0, b >= 0. Last column is RHS."""
    m,n = len(b),len(c)
    check(len(A)==m and m>0 and n>0 and min(b)>=0 and all(len(row)==n for row in A))
    T = [[F(v) for v in row]+[F(i==j) for j in range(m)]+[F(b[i])] for i,row in enumerate(A)]
    T.append(list(map(F,c))+[F(0)]*(m+1))
    basis = list(range(n,n+m))
    seen = set()
    while True:
        key = tuple(sorted(basis))
        check(key not in seen)
        seen.add(key)
        entering = next((j for j,q in enumerate(T[-1][:-1]) if q>0),None)
        if entering is None:
            break
        choices = [(T[i][-1]/T[i][entering],basis[i],i) for i in range(m) if T[i][entering]>0]
        check(choices)
        _,_,i = min(choices)
        pivot = T[i][entering]
        T[i] = [a/pivot for a in T[i]]
        nz = [(j,a) for j,a in enumerate(T[i]) if a]
        for r,row in enumerate(T):
            if r==i or not row[entering]:
                continue
            coef = row[entering]
            for j,a in nz:
                row[j] -= coef*a
        basis[i] = entering
        check(all(row[-1]>=0 for row in T[:-1]))
    x = [F(0)]*n
    for i,id_ in enumerate(basis):
        if id_<n:
            x[id_] = T[i][-1]
    return x,[-v for v in T[-1][n:n+m]],-T[-1][-1],len(seen)-1


def compact(v):
    return [[j,str(x)] for j,x in enumerate(v) if x]


def optimize(full,items,dev,cost):
    coords = [6*k+j for k in dev for j in range(6)]
    G = [[item[q][1]-item[q][2] for item in items[1:]] for q in coords]
    A = [[1]*N]+G+[[-v for v in row] for row in G]
    b = [1]+[full[q] for q in coords]+[0]*len(coords)
    c = [sum(item[q][1]-cost*item[q][2] for q in coords) for item in items[1:]]
    x,u,val,pivots = simplex(A,b,c)
    prob = [1-sum(x)]+x
    check(min(prob)>=0 and sum(a*b for a,b in zip(x,c))==val)
    dual = [[-1,str(u[0])]] if u[0] else []
    for offset in (0,1):
        for j,q in enumerate(coords):
            v = u[1+offset*len(coords)+j]
            if v:
                dual.append([q+24*offset,str(v)])
    return dict(prob=compact(prob),dual=dual,value=str(val),pivots=pivots)


def run():
    identity,full,menu = extract()
    tables = {}
    for cost in COSTS:
        outcomes = {}
        for held in (None,*PANELS):
            train = [k for k in PANELS if k!=held]
            reports = {}
            for pair in PAIRS:
                reports[str(pair)] = optimize(full,menu[pair],train,cost)
            outcomes["all" if held is None else str(held)] = reports
        tables[str(cost)] = outcomes
    return dict(source=identity,solutions=tables)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
