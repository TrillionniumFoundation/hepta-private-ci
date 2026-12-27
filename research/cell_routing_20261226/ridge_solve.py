"""Coordinator. Its public function needs only four triangles and a terminal event table."""
from pathlib import Path
import json
import sys
from time import perf_counter_ns

from native_life import need
from ridge_gram import VIEWS,canonical,digest,recover

SCALE = 1<<40
WINDOWS = (("script","single"),("free","once"))


def exact(a,b):
    """Bareiss elimination and integer back substitution with one common denominator."""
    n = len(b)
    need(0<=n<=64 and len(a)==n,"length")
    if not n:
        return 1,[]
    need(all(len(r)==n and all(type(v) is int for v in r) for r in a)
         and all(len(r)==4 and all(type(v) is int and v in (0,1) for v in r) for r in b),"system")
    need(all(a[i][j]==a[j][i] for j in range(n) for i in range(j)),"symmetric")
    t = [x+y for x,y in zip(a,b,strict=True)]
    prev = 1
    for k in range(n):
        diag = t[k][k]
        need(diag>0,"leading minor")
        for i in range(k+1,n):
            z = t[i][k]
            for j in range(k+1,n+4):
                t[i][j],rest = divmod(t[i][j]*diag-z*t[k][j],prev)
                need(rest==0,"minor division")
            t[i][k] = 0
        prev = diag
    den = prev
    numer = [[0]*4 for i in range(n)]
    for i in reversed(range(n)):
        for u in VIEWS:
            rhs = t[i][n+u]*den-sum(t[i][j]*numer[j][u] for j in range(i+1,n))
            numer[i][u],rest = divmod(rhs,t[i][i])
            need(rest==0,"rational back substitution")
    for i in range(n):
        for u in VIEWS:
            need(sum(a[i][j]*numer[j][u] for j in range(n))==den*b[i][u],"exact solution")
    return den,numer


def nearest(x,q):
    need(type(x) is int and type(q) is int and q>0,"nearest")
    a,b = divmod(x,q)
    return a+int(2*b>q or (2*b==q and a%2==1))


def labels(train,mode):
    rows = train[mode]
    need(len(rows)==64,"training")
    out = []
    for i,(s,q) in enumerate(rows):
        need(all(type(v) is int and 0<=v<16 and v.bit_count()<=2 for v in (s,q)) and
             (not s or not q or s==q),"admission")
        if s or q:
            out.append((i,s or q))
    if mode=="single":
        need(rows==[[0,y] for x,y in train["script"]],"first source removed")
        need(out==[(i,y) for i,(x,y) in enumerate(train["script"]) if y],"withdrawal")
    return out


def solve(k,train,mode):
    keep = labels(train,mode)
    ids = [i for i,_ in keep]
    y = [[(code>>c)&1 for c in VIEWS] for _,code in keep]
    a = [[k[i][j]+4*int(i==j) for j in ids] for i in ids]
    d,t = exact(a,y)
    q = [[nearest(v*SCALE,d) for v in r] for r in t]
    for u in VIEWS:
        # ||alpha|| <= ||Y|| / 4. Also verify the norm of the reconstructed primal.
        count = sum(r[u] for r in y)
        norm = sum(row[u]**2 for row in t)
        product = sum(row[u]*target[u] for row,target in zip(t,y,strict=True))
        need(16*norm<=count*d*d and 0<=16*(d*product-4*norm)<=count*d*d,"norms")
    for r,encoded in zip(t,q,strict=True):
        for v,z in zip(r,encoded,strict=True):
            need(abs(z)<=2*SCALE and 2*abs(d*z-SCALE*v)<=d,"Q40")
    return q,(ids,d,t)


def bridge(rows,train,modes):
    need(modes in WINDOWS and set(train)==set(modes)|({"gold"} if modes==WINDOWS[0] else set()),"modes")
    k = recover(rows,train)
    header = dict(grams=[digest(r) for r in sorted(rows,key=lambda r:r["view"])],
                  profile="public-dual-ridge-q40-v1",labels=digest(train))
    broadcast = dict(header=header,updates={})
    audit = {}
    for mode in modes:
        begin = perf_counter_ns()
        q,(ids,den,t) = solve(k,train,mode)
        ns = perf_counter_ns()-begin
        broadcast["updates"][mode] = q
        audit[mode] = dict(n=len(ids),q40=len(ids)*32,det_bits=den.bit_length(),ns=ns,
                           rational=digest([ids,den,t]),sent=digest(q))
    return broadcast,dict(pairs=4*2080,training=digest(train),joint=digest(broadcast),solve=audit)


def main(directory,table):
    rows = [json.loads((directory/f"gram_{i}.json").read_bytes()) for i in VIEWS]
    train = json.loads(table.read_bytes())
    modes = WINDOWS[int("free" in train)]
    b,a = bridge(rows,train,modes)
    (directory/"return.json").write_bytes(canonical(b)+b"\n")
    (directory/"solution.json").write_bytes(canonical(a)+b"\n")
    print(canonical(a).decode())


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
