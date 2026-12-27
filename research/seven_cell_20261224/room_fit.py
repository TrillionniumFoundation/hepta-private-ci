"""Two-step empirical Bayes control. All risk masses share the training denominator."""
from collections import Counter
import ctypes as c
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from room_data import ARCHIVE, HERE, PRICES, Q, TRAIN, check, digest, encode, training

X,Z = range(8),range(2)
LIMIT = 1<<20
RMAX = 1<<44
ERROR = (1<<59)+1


def native(directory,k,arity):
    p = Path(directory).resolve()/(k+".so")
    info = json.loads((HERE/"room_build.json").read_bytes())["modules"][k]
    check(digest(p.read_bytes())==info["shared_sha256"],"library")
    func = getattr(c.CDLL(str(p)),k)
    func.argtypes = [c.c_uint64]*arity
    func.restype = c.c_uint64
    return func


def rounded(f):
    return (f.numerator*Q+f.denominator//2)//f.denominator


def edges(libs):
    risk = native(libs,"room_risk",2)
    choice = native(libs,"room_choice",4)
    count = Counter()
    for n in [*range(0,129), LIMIT-1,LIMIT,LIMIT+1,(1<<64)-1]:
        for s in sorted({0,1,n//2,max(n-1,0),n,n+int(n<2**64-1)}):
            valid = 0<s<n<=LIMIT
            ref = (rounded(F(s*(n-s),n))<<23)|rounded(F(s,n)) if valid else 0
            check(risk(n,s)==ref,"risk edge")
            count["risk_"+str(valid)] += 1
    vals = [0,1,Q-1,Q,Q+1,RMAX,RMAX+1,(1<<64)-1]
    for x,y,n,p in product(vals,vals,[0,1,2,LIMIT,LIMIT+1],vals):
        valid = x<=RMAX and y<=RMAX and 0<n<=LIMIT and p<=Q
        ref = 2*min(x,y+n*p)+int(y+n*p<x) if valid else ERROR
        check(choice(x,y,n,p)==ref,"choice edge")
        count["choice_"+str(valid)] += 1
    return dict(count)


def model(path):
    rows = list(training(path))
    counts = Counter(u+v for u,v in zip(rows[::2],rows[1::2]))
    table = {k:1+256*counts[k] for k in product(X,Z,Z,X,Z,Z)}
    check(len(table)==1024 and sum(table.values())<=LIMIT,"support")
    return table,len(rows)//2


def fit(table,libs):
    risk = native(libs,"room_risk",2)
    choice = native(libs,"room_choice",4)
    probs, mass, log = {}, {}, []
    def leaf(key,i,x,z=None,b=None,w=None):
        def match(k):
            return (k[0]==x and (z is None or k[1]==z) and (b is None or k[3]==b)
                    and (w is None or k[4]==w))
        n = sum(a for k,a in table.items() if match(k))
        s = sum(a for k,a in table.items() if match(k) and k[2+3*i])
        actual = risk(n,s)
        r,p = actual>>23, actual & ((1<<23)-1)
        exact = F(s*(n-s),n)
        check(0<s<n<=LIMIT and r==rounded(exact) and p==rounded(F(s,n)),"leaf parity")
        probs[key] = p
        mass[key] = [n,s]
        return n,r,exact

    def combine(*rows):
        return tuple(map(sum,zip(*rows,strict=True)))

    def choose(key,wait,read,fee):
        n,r,t = wait
        m,v,u = read
        check(n==m and 0< n <= LIMIT and max(r,v)<=RMAX and fee<=Q,"support partition")
        ans = choice(r,v,n,fee)
        a = int(v+n*fee<r)
        check(ans==2*min(r,v+n*fee)+a,"control parity")
        exact = u+F(n*fee,Q)
        log.append((fee,key,a,int(exact<t),float((t-exact)/n)))
        return a,(n,ans//2,min(t,exact))

    def add(first,second):
        check(first[0]==second[0],"conditional masses")
        return first[0],first[1]+second[1],first[2]+second[2]

    rows = {}
    for x in X:
        rows[f"a{x}"] = leaf(f"a{x}",0,x)
        for z in Z:
            rows[f"b{x}{z}"] = leaf(f"b{x}{z}",0,x,z)
        for y in X:
            rows[f"c{x}{y}"] = leaf(f"c{x}{y}",1,x,None,y)
            for z in Z:
                rows[f"d{x}{y}{z}"] = leaf(f"d{x}{y}{z}",1,x,None,y,z)
                rows[f"e{x}{z}{y}"] = leaf(f"e{x}{z}{y}",1,x,z,y)
    rules = {}
    for fee in PRICES:
        actions = {}
        for x in X:
            skip = rows[f"a{x}"]
            buy = combine(*(rows[f"b{x}{z}"] for z in Z))
            actions[f"m{x}"],_ = choose(f"m{x}",skip,buy,fee)
            later = []
            for y in X:
                k = f"s{x}{y}"
                cond = combine(*(rows[f"d{x}{y}{w}"] for w in Z))
                actions[k],value = choose(k,rows[f"c{x}{y}"],cond,fee)
                later.append(value)
            saved = combine(*(rows[f"e{x}{z}{y}"] for z in Z for y in X))
            k = f"f{x}"
            actions[k],_ = choose(k,add(skip,combine(*later)),add(buy,saved),fee)
        rules[str(fee)] = actions
    return dict(probs=probs,rules=rules,mass=mass,risks=len(rows),choices=len(log),
                disagreements=[row for row in log if row[2]!=row[3]],
                margins=digest(encode(log)),min_nonzero_gap=min(abs(row[-1]) for row in log if row[-1]))


if __name__=="__main__":
    if sys.argv[1]=="edges":
        print(json.dumps(edges(sys.argv[2]),sort_keys=True))
    else:
        table,pairs = model(sys.argv[1])
        result = fit(table,sys.argv[2])
        result.update(archive=ARCHIVE,training=TRAIN,pairs=pairs,total=sum(table.values()),
                      population=digest(encode(sorted(table.items()))),
                      protocol=digest((HERE/"ROOM_PROTOCOL.md").read_bytes()),
                      sources={f:digest((HERE/f).read_bytes()) for f in
                               ("room_fit.py","room_data.py","room_forecast.py","room_score.py",
                                "room_build.json")})
        sys.stdout.buffer.write(encode(result))
