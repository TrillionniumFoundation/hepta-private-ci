"""Independent batch protocol. Scores are withheld until every eligible row commits."""
from hashlib import sha256
import re

from sample_calendar import check,slots,wire

UNIT=1<<32
ASSIGN="5d2d7905cb03f3e7649e57f82d95956e1aab2c4c66cc34f79f99e54bcec50828"


def valid(x):
    return isinstance(x,str) and re.fullmatch("[0-9a-f]{64}",x) and x!="0"*64


def synthetic(ix):
    check(ix in (3,4))
    result={}
    for i in range(16 if ix==3 else 2):
        key=sha256(wire(["simulation-v1",ix,i])).hexdigest()
        result[key]=[i%2,(i//2)%2,(i//4)%2]
    return result


def collect(ix,base):
    if ix in (3,4):
        return synthetic(ix)
    from sample_calendar import prepare
    check(ix in (0,1,2))
    data=prepare(base)
    check(sha256(wire(data)).hexdigest()==ASSIGN)
    return {k:data["rows"][k]["y"] for k,_,_ in slots(ix)}


def active(ix,items):
    check(len(items)==len(dict(items)))
    ids={k for k,_,_ in slots(ix)} if ix<3 else set(synthetic(ix))
    check(set(dict(items))==ids)
    for k,a in items:
        check(valid(k) and (a is None or (type(a) is int and a in (0,1))))
    return {k:a for k,a in items if a is not None}


def panel(ix,data):
    return [[k,None if None in y else y[0]] for k,y in sorted(data.items())]


def request(batch,stage,rows):
    tag,items=batch
    check(tag==stage and list(rows)==[v[0] for v in items])
    for k,run,key,p,q,kept in items:
        check(run.startswith("forecast." if stage=="B" else "use.") and valid(run.split(".",1)[1]))
        check(valid(key) and type(kept) is bool and type(p) is type(q) is int)
        check(0<q<UNIT and p==(q if kept else rows[k]*UNIT))
        if stage=="B":
            check(not kept)
    for i in (0,1,2):
        check(len(set(v[i] for v in items))==len(rows))
    return items


def release(data,batch,stage,rows):
    j=1 if stage=="B" else 2
    items=request(batch,stage,rows)
    if j==2:
        for k,_,_,_,_,kept in items:
            check(kept==(data[k][0]!=data[k][1]))
    return [stage,[[k,key,data[k][j]] for k,_,key,*_ in items]]


def answers(reply,stage,items):
    tag,values=reply
    check(tag==stage and len(items)==len(values))
    for (k,run,key,*_),[ticket,stamp,y] in zip(items,values,strict=True):
        check((k,key)==(ticket,stamp) and type(y) is int and y in (0,1))
    return {k:f"VALUE {k} {stage} {stamp} {y}\n".encode()
            for k,stamp,y in values}


def verify_finish(finished,batch,data):
    check(finished[0]=="done" and len(finished[1])==len(batch[1]))
    for actual,item in zip(finished[1],batch[1],strict=True):
        k,run,key,p,q,kept=item
        a,b,c=data[k]
        row,head,decision=actual
        check(row==["sample."+k,a*UNIT,run,key,p,q,c*UNIT,kept])
        check(valid(head) and decision==("kept" if kept else "used") and kept==(a!=b))
    return sha256(wire(finished)).hexdigest()
