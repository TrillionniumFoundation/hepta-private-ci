"""Independent integer verification of the second-generation exclusion and the witnesses."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from lineage_rule import GRID
from lineage_source import check,wire

D=6144
PIN="8cb3905778281a8474af0132e8b32fdf10389ccc6e451da7037c463572d9ba5b"


def product(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def price(zero,one,x):
    return zero*x*x+one*(D-x)**2


def verify(raw,exact,claim):
    path,weights,prev,rows,ref=raw
    actions=[GRID[j] for j in path]
    total=sum(weights)
    check(len(weights)==len(actions)==462 and len(rows)==192 and min(weights)>0)
    cost=rounding=base=0
    hits=[0]*462
    for a,b,*p in rows:
        values=[product(v,p) for v in actions]
        q=(sum(values)+231)//462
        g=2*(a*q-b*(D-q))
        cost+=price(a,b,q)
        base+=g*q
        rounding+=abs(g)//2
        hits=[x+g*y for x,y in zip(hits,values,strict=True)]
    check(cost==ref[1] and claim["controls"]==ref)
    minimum=product(sorted(weights),sorted(hits,reverse=True))
    h=cost-base-rounding+(minimum+total-1)//total
    check(claim["hard"]==h and exact["free"]>=h)
    u=cost-base-rounding+min(hits)
    check(claim["flexible"]==u)
    universe=set(path)
    for k in ("cell","heads"):
        c=claim[k]
        x=c["witness"]
        ids=universe if k=="cell" else {i for i,w in enumerate(GRID) if max(w)==6}
        check(all(j in ids and type(n) is int and n>0 for j,n in x))
        check(len({j for j,n in x})==len(x) and sum(n for j,n in x)==65536)
        score=0
        for a,b,*p in rows:
            q=(sum(product(GRID[j],p)*n for j,n in x)+32768)//65536
            score+=price(a,b,q)
        vertex=min(sum(price(a,b,product(GRID[j],p)) for a,b,*p in rows) for j in ids)
        check(score==c["high"]<=vertex==c["vertex"])
    return h,u


def run(folder):
    def load(name):
        return json.loads((folder/name).read_bytes())
    inp=zlib.decompress(base64.b64decode(load("reg48_pack.json")["payload"],validate=True))
    check(sha256(inp).hexdigest()==PIN)
    data=json.loads(inp)["cases"]
    test=load("reg48_cert.json")["ledger"]
    upper=load("reg48_hull.json")
    rows=upper["rows"]
    verified=[verify(x,y,z) for x,y,z in zip(data,test,rows,strict=True)]
    result={}
    for label,first in (("six",0),("four",2)):
        cuts=[s*3 for s in range(first,6) if s!=3]
        lhs=sum(verified[j][0]-1-rows[j]["controls"][-1] for j in cuts)
        rhs=sum(verified[j][0]-verified[j][1] for j in cuts)
        check(0<lhs<rhs and lhs==upper[label][0]["deficit"] and rhs==upper[label][0]["width"])
        ret=[]
        for g in range(3):
            low={}
            for key in ("cell","heads"):
                for f in ("high","vertex"):
                    values=[]
                    for exclude in [None,*range(first,6)]:
                        selected=[rows[3*k+g] for k in range(first,6) if k!=exclude]
                        values.extend(sum(t["controls"][j]-t[key][f] for t in selected) for j in range(5))
                    low[key+"_"+f]=min(values)
            check(low["cell_vertex"]>0 and low["cell_high"]>0 and low["heads_high"]>0)
            ret.append(low)
        result[label]=dict(verified=ret,necessary=[lhs,rhs])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
