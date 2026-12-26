"""One immutable policy. Its free history and paid parcels are the only time-series inputs."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from month_fit import HERE,C,MODEL,N,POLICIES,Month,check,digest,pin

LOCK="64211b766cf2b85da47c915b4343d8da77d6c7e98b4c3229cce3796fc3f118dc"
CHUNK=1000
TAIL=struct.Struct("<11q")


def reference():
    file=HERE/"month_lock.json"
    check(digest(file)==LOCK,"training manifest")
    known=json.loads(file.read_bytes())
    check(all(digest(HERE/n)==v for n,v in known["source"].items()),"unchanged selection code")
    return known


def receive(stream,size):
    raw=stream.read(size)
    check(len(raw)==size,"short message")
    return raw


def respond(stream,data):
    stream.write(data)
    stream.flush()


def pattern(arm,record):
    b,free,four,nested,h,g,p,n,d,j=record
    check(0<b<=4 and free<=2 and four<=3 and nested in (0,4,6,7),"route")
    if arm in ("before","half","after"):
        bit={"before":1,"half":2,"after":4}[arm]
        arm="paid" if nested&bit else "free"
    if arm in ("skip","always","season","linear","free","four"):
        r={"skip":0,"always":3,"season":1,"linear":2,"free":free,"four":four}[arm]
        return bytes([r])*C
    mask={"paid":h,"pooled":g,"phase":p}[arm]
    path=bytes(3*((mask>>(i%12))&1) for i in range(C))
    check(arm!="paid" or path.count(3)==n,"precommitted volume")
    return path


def run(api,arm,reader,writer):
    ref=reference()
    check(arm in POLICIES and N%CHUNK==0,"layout")
    models=receive(reader,MODEL.size*N)
    check(pin(models)==ref["models"],"heads")
    record=MODEL.iter_unpack(models)
    proof=sha256()
    paths=sha256()
    orders=0
    for _ in range(N//CHUNK):
        batch=[pattern(arm,next(record)) for _ in range(CHUNK)]
        history=[list(r) for r in TAIL.iter_unpack(receive(reader,TAIL.size*CHUNK))]
        for j in range(C):
            routes=bytes(r[j] for r in batch)
            paths.update(routes)
            respond(writer,routes)
            count=routes.count(3)
            orders+=count
            parcels=receive(reader,count*8)
            offset=0
            submits=bytearray()
            for r,h in zip(routes,history,strict=True):
                check(len(h)==11+j,"release clock")
                value=h[-1]
                if r==1:
                    value=h[-11]
                elif r==2:
                    value=3*h[-1]-2*h[-2]
                paid=parcels[offset:offset+8] if r==3 else None
                submits+=struct.pack("<q",api.action(value,paid))
                offset+=8*(r==3)
            check(offset==len(parcels),"delivery")
            respond(writer,submits)
            now=receive(reader,8*CHUNK)
            for h,(v,) in zip(history,struct.iter_unpack("<q",now),strict=True):
                h.append(v)
            proof.update(routes+parcels+submits+now)
    check(not reader.read(1),"trailing bytes")
    return dict(transcript=proof.hexdigest(),routes=paths.hexdigest(),orders=orders,calls=dict(api.calls))


if __name__=="__main__":
    api=Month(*map(Path,sys.argv[2:]))
    try:
        print(json.dumps(run(api,sys.argv[1],sys.stdin.buffer,sys.stdout.buffer),sort_keys=True))
    finally:
        api.close()
