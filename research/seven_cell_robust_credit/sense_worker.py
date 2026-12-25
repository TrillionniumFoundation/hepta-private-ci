"""One policy per worker. No test file or future observation is an input argument."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from sense_fit import ARM6,C,COHORT,GRID,IDX,PREFIX
from sense_fine import Fine
from sense_native import Engine
from sense_prepare import HERE,N,check,dump,digest,load
from sense_source import LOCK

ARMS=(*ARM6,"per_grid","per_six","inherited","fine")
TUNED="ef4c80399a790e91e271dd65f40babe069d8e1a5abdc74ad293bcce26ace8792"


def get(source,size):
    result=source.read(size)
    check(len(result)==size,"short packet")
    return result


def send(out,b):
    out.write(b)
    out.flush()


def read_inputs(visible,work):
    check(digest(HERE/"sense_lock.json")==LOCK and digest(HERE/"sense_fine.json")==TUNED,"fit manifest")
    fit=json.loads((HERE/"sense_lock.json").read_bytes())
    check({name:digest(HERE/name) for name in fit["code"]}==fit["code"],"training programs")
    fine=json.loads((HERE/"sense_fine.json").read_bytes())
    check(fine["source"]==digest(HERE/"sense_fine.py") and fine["rules"]==digest(HERE/"SENSE_DETAIL.md"),"extra")
    check(digest(visible/"prefix.bin")==PREFIX and digest(work/"heads.json")==fit["heads"],"state")
    history=load(visible/"prefix.bin",87)
    models=json.loads((work/"heads.json").read_bytes())
    check(len(history)==len(models)==N,"population")
    return [list(x) for x in history],models,fine


def weights(model,arm):
    if arm in ARM6:
        return IDX[ARM6.index(arm)]
    return model[{"per_grid":"choice","per_six":"simple","inherited":"inherited"}[arm]]


def order(machine,extra,policy,fine,t,model,past,index):
    if policy=="fine":
        expert=next(j for j,stop in enumerate(COHORT[1:]) if index<stop)
        a,b=fine["choices"][expert]["current"]
    else:
        i=weights(model,policy)
        if i>=25:
            return i-25
        a,b=GRID[i]
    if b:
        event=machine.context(past,t,model["scale"])
    else:
        event=0
    # A missing context falls back to the pooled value. With b=0 its
    # denominator may change the margin but not its sign.
    if policy=="fine":
        return extra.score(model["state"],t%7,event,a,b)
    return machine.score(model["state"],t%7,event,a,b)


def run(machine,extra,arm,visible,work,reader,writer):
    check(arm in ARMS,"strategy")
    histories,models,fine=read_inputs(visible,work)
    proof=sha256()
    order_trace=sha256()
    paid=0
    for t in C:
        orders=bytes(order(machine,extra,arm,fine,t,m,h,i) for i,(m,h) in enumerate(zip(models,histories,strict=True)))
        check(all(v in (0,1) for v in orders),"order bit")
        send(writer,orders)
        n=sum(orders)
        payload=get(reader,n*8)
        pos=0
        forecasts=bytearray()
        for h,bit in zip(histories,orders,strict=True):
            check(len(h)==t,"release boundary")
            packet=payload[pos:pos+8] if bit else None
            prediction=machine.action(h[-1],packet)
            pos+=8*bit
            forecasts+=struct.pack("<q",prediction)
        send(writer,forecasts)
        check(pos==len(payload),"all delivered")
        now=get(reader,8*N)
        for history,(number,) in zip(histories,struct.iter_unpack("<q",now),strict=True):
            history.append(number)
        order_trace.update(orders)
        proof.update(orders+payload+forecasts+now)
        paid+=n
    check(not reader.read(1),"no extra inputs")
    return dict(orders=order_trace.hexdigest(),transcript=proof.hexdigest(),paid=paid,calls=dict(machine.calls),
                fine_calls=extra.calls,actions=N*len(C))


if __name__=="__main__":
    arm=sys.argv[1]
    folder,fine_library,visible,models=map(Path,sys.argv[2:])
    api=Engine(folder.resolve())
    try:
        other=Fine(fine_library.resolve(),api)
        send(sys.stdout.buffer,dump(run(api,other,arm,visible,models,sys.stdin.buffer,sys.stdout.buffer)))
    finally:
        api.close()
