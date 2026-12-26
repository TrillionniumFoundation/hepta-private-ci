"""Exact rate frontiers with fixed-width exception entries. Every option uses the same four heads."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns
import zlib

import numpy as np

from ..student_teacher_crossguard import build as b

g,check=b.g,b.check
HERE=Path(__file__).parent
WIDTH=(2,3,5,5)
TARGET=34
BASE=10
RULES=("safe","strict","strict_sum","common")
FILES=("PLAN.md","__init__.py","fit.py","test_fit.py",
       "../student_teacher_crossguard/models.json","../student_teacher_crossguard/audit.json")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def offers(hits,totals,tag):
    check(tag in RULES)
    result=[]
    for i,values in enumerate(hits):
        changes=values[:,1:]-values[:,0,None]
        if tag=="strict_sum":
            ports=np.where(((changes>0)|(totals[i,:,None]==0)).all(axis=0),
                           changes.sum(axis=0),0)
            picked=0 if max(ports)==0 else 1+int(ports.argmax())
        else:
            picked=g.select(values,totals[i],tag)
        if picked:
            row=list(map(int,changes[:,picked-1]))
            check(sum(row)>0)
            result.append((i,picked,row))
    result.sort(key=lambda t:(-sum(t[2]),t[0]))
    return result


def compress(data):
    payload=json.dumps(data,separators=(",",":"),sort_keys=True).encode()
    return dict(sha256=sha256(payload).hexdigest(),zlib_b64=b64encode(zlib.compress(payload,9)).decode())


def rates(index,actions,mass,kind,reference):
    state,_,totals,hits,_,_=g.grouped(index,actions,mass)
    codes=list(state)
    check(len(codes)==reference["codes"])
    front={}
    for method in RULES:
        ordered=offers(hits,totals,method)
        if method!="strict_sum":
            expected=reference["methods"][method]
            packet=g.serialize(kind,method,{codes[i]:k for i,k,_ in ordered})
            check(sha256(packet).hexdigest()==expected["digest"])
            check([sum(row[d] for _,_,row in ordered) for d in range(4)]==expected["gain"])
        # Each row stores the observed symbol, the one-based action index and the four mass increments.
        front[method]=[[codes[i].hex(),k,*vec] for i,k,vec in ordered]
    benefits=hits.max(axis=2)-hits[:,:,0]
    front["visible"]=[sorted([int(v) for v in row if v>0],reverse=True) for row in benefits.T]
    check([sum(row) for row in front["visible"]]==reference["fully_labeled"])
    return front


def gain(front,method,n):
    if method=="visible":
        return [sum(v[:n]) for v in front[method]]
    return [sum(item[j+2] for item in front[method][:n]) for j in range(4)]


def owners(grid,cap):
    labels=("1","2","3")
    best={}
    for tag,placement in grid.items():
        # Compare observation types at identical packet capacity.
        for method in (*RULES,"visible"):
            scores=[]
            for v,name in enumerate(g.TYPES[:4]):
                seats=(cap-BASE)//WIDTH[v]
                delta=gain(placement[name],method,seats)
                price=BASE+WIDTH[v]*(max((min(seats,len(a)) for a in placement[name]["visible"]))
                                   if method=="visible" else min(seats,len(placement[name][method])))
                scores.append((sum(delta),-price,-v,delta))
            amount,minus,j,achieved=max(scores)
            best.setdefault(method,{})[tag]=(amount,-minus,g.TYPES[-j],achieved)
    result={}
    for method,summary in best.items():
        by_size={}
        for lab in labels:
            tags=[k for k in sorted(summary) if len(set(k))==int(lab)]
            top=max(tags,key=lambda k:(summary[k][0],-summary[k][1]))
            by_size[lab]=dict(count=len(tags),total=sum(summary[k][0] for k in tags),best=top,
                              witness=summary[top])
        result[method]=dict(anchor=summary["012"],groups=by_size)
    return result


def run():
    tick=process_time_ns(),perf_counter_ns()
    identity=files()
    record=(b.HERE/"models.json").read_bytes()
    check(sha256(record).hexdigest()==json.loads((b.HERE/"audit.json").read_bytes())["models"])
    locked=json.loads(record)
    check(locked["files"]==b.files())
    models=json.loads((b.ORIGIN/"models.json").read_bytes())["models"]
    x,base,mass,n=b.catalogs()
    board={}
    for tag,values in sorted(models.items()):
        heads=g.compiled(np.array(values["full"],np.int64))
        paths=(x@heads.T).argmax(axis=1)
        actions=np.column_stack([base,paths])
        columns=list(zip(*(g.keys(row,tuple(map(int,choice))) for row,choice in zip(x,actions,strict=True)),
                         strict=True))
        outcomes=locked["placement"][tag]["table"]
        board[tag]={name:rates(columns[i],actions,mass,i,outcomes[name]) for i,name in enumerate(g.TYPES[:4])}
    sizes={BASE,TARGET}
    for placement in board.values():
        for i,name in enumerate(g.TYPES[:4]):
            panel=placement[name]
            largest=max([len(panel[method]) for method in RULES]+[len(q) for q in panel["visible"]])
            sizes.update(BASE+j*WIDTH[i] for j in range(largest+1))
    # Record summaries compactly, without repeating every frontier witness at every capacity.
    steps={}
    last=None
    for cap in sorted(sizes):
        summary=owners(board,cap)
        if summary!=last or cap==TARGET:
            steps[cap]=summary
        last=summary
    check(len(board)==27 and identity==files())
    result=dict(files=identity,base=BASE,weights=1360,target=TARGET,denominator=n,mixed=4*n,
                endpoint_default=locked["baseline"],profiles=compress(board),changes=compress(steps),
                knots=sorted(steps),first=steps[TARGET],full=last)
    return result,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,clock=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clock,sort_keys=True,indent=2),file=f)
    print(json.dumps(data,sort_keys=True,indent=2))
