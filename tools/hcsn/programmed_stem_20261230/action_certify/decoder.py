"""Role programming from LCD traces. No world labels enter the runtime reader."""
from controller import Cell
from isolate import check,HERE
import json
R=json.loads((HERE/"ROLES.json").read_bytes())
OPS="+-*"


def calibrate(read,short,cell):
    table=R["short" if short else "long"]
    obs=[read(k) for k in ["AC",*table["word"],"AC"]]
    features=obs[4:-1:2]
    scores=[]
    for code in table["code"]:
        count=0
        for v,c in zip(features,code):
            b=int(v!=c)
            count+=b if cell.arm=="direct" else cell.mul(b,1)
        scores.append(count)
    candidates=[i for i,n in enumerate(scores) if n<=table["radius"]]
    k=R["profiles"][candidates[0]] if len(candidates)==1 else None
    return k,features


def install(cell,identity):
    check(identity in R["profiles"],"valid role code")
    before=cell.field()
    if cell.arm=="direct":
        cell.direct={k:OPS[identity.index(k)] for k in OPS}
    else:
        cell.weight=[[int(k==physical) for physical in identity] for k in OPS]
    after=cell.field()
    delta=sum(u!=v for a,b in zip(before,after) for u,v in zip(a,b))
    check(delta<=6 and all(sum(row)==1 for row in after),"bounded route")
    cell.edits=[[before,after,delta]]
    return delta


def challenge(read,cell):
    # No automatic repair can erase the evidence of an ambiguous first attempt.
    sequence,branch=cell.parser.parse("Add 2 and 2")
    check(sequence=="2+2=" and branch is None,"fixed task")
    key=cell.route(sequence[1])
    shown=[read(k) for k in ["AC","2",key,"2","=","AC"]]
    expected=cell.signature(2,2)[0]
    ok=shown[1]==shown[3]==2 and shown[4]==expected
    return key,shown,ok
