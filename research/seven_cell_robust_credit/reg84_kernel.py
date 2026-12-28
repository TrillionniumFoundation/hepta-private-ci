"""Parent supplied by the host and fixed before A."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg83_cpu import solve,nearest
from reg84_cases import WEIGHTS
Q=1<<32
P=3*Q//4
BAD=(1<<64)-1

HERE=Path(__file__).resolve().parent
PIN="0d949c4ce65c6bb2a31f2cd441fb29fb9c84a8b42ae9e6dfbfa4a919ca305dc3"


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(HERE/"reg84_native.json").read_bytes())
    fn={}
    arities={"grouphead":5,"priorpoint":2,"transfercount":3,"panelpick":3}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:arities[name]}))
    check(set(fn)==set(arities))
    return fn


def bank(fn,m,u,a,p):
    alpha=1+u+a
    expected=solve(Q,alpha,3+m-alpha,p)
    menu=[fn["grouphead"](m,u,a,i,p) for i in range(3)]
    check(menu==[expected[1],expected[0],expected[2]])
    return menu


def choose(fn,p,menu,k):
    item=p
    for candidate in menu:
        square=lambda x:(2*x-Q*k)**2
        selected=fn["panelpick"](item,candidate,k)
        check(selected==min((item,candidate),key=square))
        item=selected
    check(item==menu[(1,0,2)[k]])
    return item


def validate(fn):
    points=count=menus=bad=0
    for m in range(1201):
        for u in range(m+1):
            check(fn["priorpoint"](m,u)==nearest(Q*(1+u),m+2))
            points+=1
            for strength in WEIGHTS:
                value=fn["transfercount"](m,u,strength)
                check(value==(2*strength*(u+1)+m+2)//(2*m+4))
                count+=1
        for u in {0,m//2,m}:
            for a,p in product((0,1),(0,Q//2-1,Q//2,Q//2+1,Q,nearest(Q*(1+u),m+2))):
                menu=bank(fn,m,u,a,p)
                for k in (0,1,2):
                    choose(fn,p,menu,k)
                menus+=1
    for m,u in product((0,1200,1201,BAD),repeat=2):
        if not u<=m<=1200:
            check(fn["priorpoint"](m,u)==BAD)
            bad+=1
        for strength in (0,256,257,BAD):
            if not (u<=m<=1200 and strength<=256):
                check(fn["transfercount"](m,u,strength)==BAD)
                bad+=1
        for a,i,p in product((0,1,2,BAD),(0,1,2,3,BAD),(0,Q,Q+1,BAD)):
            if not (u<=m<=1200 and a<=1 and i<3 and p<=Q):
                check(fn["grouphead"](m,u,a,i,p)==BAD)
                bad+=1
    return dict(points=points,count=count,menus=menus,invalid=bad)


if __name__=="__main__":
    handles=[]
    sys.stdout.buffer.write(wire(validate(load(Path(sys.argv[1]),handles))))
