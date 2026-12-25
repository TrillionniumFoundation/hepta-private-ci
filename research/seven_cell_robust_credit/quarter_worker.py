"""The worker receives the trained state and three free observations per series via a pipe."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from quarter_fit import ARMS,BLOCK,FIRST,HERE,N,POOLED,RECORD,Machine,check,digest,layout,pin
from quarter_past import LOCK
from quarter_prepare import HORIZON
from sense_worker import get,send

TAIL=struct.Struct("<3q")


def book():
    ref=HERE/"quarter_lock.json"
    check(digest(ref)==LOCK,"selection")
    known=json.loads(ref.read_bytes())
    check({n:digest(HERE/n) for n in known["code"]}==known["code"],"pinned fit")
    return known


def pattern(api,rec,arm,active):
    state=rec[:5]
    local,free,four,adopt=rec[5:]
    check(local<5 and free<3 and four<4 and adopt<2,"selector")
    if arm=="combined":
        arm="inherited" if adopt else "free"
    if arm=="local":
        arm=ARMS[local]
    simple={"skip":0,"always":3,"season":1,"linear":2,"free":free,"four":four}
    if arm in simple:
        return bytes([simple[arm]]*4)
    g=state[0]
    if arm=="transfer":
        return bytes([api.call("day",g)*3]*4)
    j,t={**active,"fixed":FIRST,"phase":(0,0),"pooled":POOLED}[arm]
    return bytes(3*api.buy(api.cut(g,state[1+(dx-1)%4],j),t) for dx in range(4))


def input_value(past,r):
    if r==1:
        return past[-3]
    if r==2:
        return 3*past[-1]-2*past[-2]
    return past[-1]


def run(api,arm,reader,writer):
    check(arm in ARMS,"strategy")
    plan=book()
    models=get(reader,N*RECORD.size)
    check(pin(models)==plan["records"],"model")
    history=[list(x) for x in TAIL.iter_unpack(get(reader,N*TAIL.size))]
    paths=[pattern(api,v,arm,plan["groups"][i//BLOCK]["current"]) for i,v in enumerate(RECORD.iter_unpack(models))]
    stream=sha256()
    total=0
    for step in range(HORIZON):
        route=bytes(x[step%4] for x in paths)
        send(writer,route)
        bought=route.count(3)
        parcels=get(reader,8*bought)
        off=0
        output=bytearray()
        for past,r in zip(history,route,strict=True):
            parcel=None
            if r==3:
                parcel=parcels[off:off+8]
                off+=8
            result=api.action(input_value(past,r),parcel)
            output+=struct.pack("<q",result)
        check(off==len(parcels),"charges")
        send(writer,output)
        revealed=get(reader,8*N)
        for past,(x,) in zip(history,struct.iter_unpack("<q",revealed),strict=True):
            past.append(x)
        stream.update(route+parcels+output+revealed)
        total+=bought
    check(not reader.read(1),"trailing input")
    return dict(orders=total,stream=stream.hexdigest(),calls=dict(api.calls))


if __name__=="__main__":
    _,arm,old,new=sys.argv
    machine=Machine(Path(old),Path(new))
    try:
        print(json.dumps(run(machine,arm,sys.stdin.buffer,sys.stdout.buffer),sort_keys=True))
    finally:
        machine.close()
