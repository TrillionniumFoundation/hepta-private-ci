"""Integer reduced costs for the posted one-price certificate at every timeout."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_adaptive import fit as f

B,G,M,P,check,t=f.b,f.G,f.M,f.PRICE,f.check,f.t
UNIT=P*G
BUDGET=G*f.LIMIT
HERE=Path(__file__).parent


@dataclass(frozen=True,slots=True)
class Option:
    deficit:int
    risk:int
    score:int
    code:int


@dataclass(frozen=True,slots=True)
class Branch:
    hi:int
    price:int
    fee:int
    table:list


def data(raw,base,packet):
    selection=json.loads((f.HERE/"selection.json").read_bytes())
    audit=json.loads((f.HERE/"audit.json").read_bytes())
    check(audit["selection"]==sha256((f.HERE/"selection.json").read_bytes()).hexdigest())
    check(selection["files"]==f.identity() and selection["grid"]==G and selection["price_scale"]==P)
    model=B.inputs(raw,base,packet)
    branches={}
    for m in range(1,M+1):
        cert=selection["details"][str(m)]["certificate"]
        check(cert["upper"]==audit["upper"][m-1])
        weights=list(cert["weights"].items())
        check(len(weights)<=1)
        key,price=weights[0] if weights else (None,0)
        coef=selection["cuts"][key]["weights"] if key else [0]*m
        rows=[]
        peaks=[]
        for j in range(m):
            menu=model["actions"][j]
            risk={u:coef[j]*model["gates"][u][0] for u in menu}
            net={u:interval[1]*UNIT-risk[u]*price for u,interval in menu.items()}
            peak=max(net.values())
            peaks.append(peak)
            options=[Option(peak-net[u],risk[u],menu[u][1],u) for u in menu]
            rows.append(sorted(options,key=lambda r:(r.deficit,r.risk,-r.score,r.code)))
        fee=model["fees"][m-1][0]
        total=price*BUDGET-fee*UNIT+sum(peaks)
        check(-((-total)//UNIT)==cert["upper"])
        branches[m]=Branch(total,price,fee,rows)
    return model,selection,branches


def trim(branch,bound):
    slack=branch.hi-bound*UNIT
    if slack<0:
        return []
    return [[x for x in row if x.deficit<=slack] for row in branch.table]


def sizes(branch,bound):
    return [len(row) for row in trim(branch,bound)]


def run(raw,base,packet):
    _,selection,branches=data(raw,base,packet)
    target=selection["selected"]["resource"][0]
    best=selection["upper"]
    return dict(initial={m:sizes(b,target) for m,b in branches.items()},
                slack={d:sizes(branches[15],best-d) for d in (10**z for z in range(3,11))})


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:4])),sort_keys=True))
