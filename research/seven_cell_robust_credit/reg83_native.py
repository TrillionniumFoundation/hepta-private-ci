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
Q=1<<32
P=3*Q//4
BAD=(1<<64)-1

HERE=Path(__file__).resolve().parent
PIN="71724be9c01d91a5bbf484d4961e356fe3643fa5d8beea9c27881424ea041e03"


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(HERE/"reg83_native.json").read_bytes())
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:3 if name=="panelpick" else (5 if name=="movinghead" else 4)}))
    check(set(fn)=={"projecthead","panelpick","movinghead"})
    return fn


def bank(fn,m,u,a,p):
    alpha=1+u+a
    expected=solve(Q,alpha,3+m-alpha,p)
    menu=[fn["movinghead"](m,u,a,i,p) for i in range(3)]
    check(menu==[expected[1],expected[0],expected[2]])
    if p==P:
        check(menu==[fn["projecthead"](m,u,a,i) for i in range(3)])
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


def test(fn):
    good=bad=forced=retained=0
    domain=sha256()
    for m in range(121):
        for u,a in product(range(m+1),range(2)):
            r=nearest(Q*(1+u),m+2)
            parents={0,1,Q//4,Q//2-1,Q//2,Q//2+1,P,Q-1,Q,r,max(0,r-1),min(Q,r+1)}
            for p in sorted(parents):
                menu=bank(fn,m,u,a,p)
                ans=[choose(fn,p,menu,k) for k in range(3)]
                good+=1
                forced+=len(set(ans))==1
                retained+=sum(x==p for x in ans)
                domain.update(wire([m,u,a,p,*ans]))
    for m,u,a,i,p in product((0,120,121,BAD),(0,120,121,BAD),(0,1,2,BAD),(0,1,2,3,BAD),(0,Q,Q+1,BAD)):
        if not (u<=m<=120 and a<2 and i<3 and p<=Q):
            check(fn["movinghead"](m,u,a,i,p)==BAD)
            bad+=1
    return dict(cases=good,proposals=good*3,invalid=bad,comparisons=good*9,constant=forced,
                same_as_parent=retained,domain=domain.hexdigest())


if __name__=="__main__":
    handles=[]
    sys.stdout.buffer.write(wire(test(load(Path(sys.argv[1]),handles))))
