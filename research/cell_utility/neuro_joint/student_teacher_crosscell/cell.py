"""Local, trusted simulator. The worker receives only its assigned authorized records."""
import json
from struct import Struct
import sys
import zlib

import numpy as np

from . import core as u

check=u.check
SIZE=Struct("<I")
N=u.N
OWNER=u.OWNERS
MOMENT=OWNER*u.WIDTH*4
HEAD=(OWNER+1)*N*4


def send(pipe,body):
    check(0<len(body)<=2**20)
    packed=zlib.compress(body,1)
    message=SIZE.pack(len(packed))+packed
    check(pipe.write(message)==len(message))
    pipe.flush()
    return len(message)


def receive(pipe):
    size,=SIZE.unpack(pipe.read(SIZE.size))
    check(0<size<=2**20)
    payload=pipe.read(size)
    check(len(payload)==size)
    body=zlib.decompress(payload)
    check(len(body)<=2**20)
    return body,SIZE.size+size


def encode(records):
    return b"".join(bytes([owner,len(x)])+x.tobytes() for owner,x in records)


def decode(body):
    records=[]
    while body:
        owner,n=body[:2]
        check(owner<OWNER and n in (1,4,11))
        length=n*(N+1)
        records.append((owner,np.frombuffer(body[2:length+2],dtype="u1").reshape(n,N+1)))
        body=body[length+2:]
    check(len(records)==24)
    return records


def pack32(x):
    check(x.min()>=-(1<<31) and x.max()<(1<<31))
    return x.astype("<i4").tobytes()


def unpack_fit(body):
    check(len(body)==MOMENT+HEAD+2)
    a=np.frombuffer(body[:MOMENT],dtype="<i4").reshape(OWNER,-1).astype(np.int64)
    w=np.frombuffer(body[MOMENT:-2],dtype="<i4").reshape(OWNER+1,N).astype(np.int64)
    return a,w,list(body[-2:])


def worker(stdin,stdout,stderr):
    ticks=[]
    for _ in u.CONFIG:
        raw,_=receive(stdin)
        stamp=u.now()
        records=decode(raw)
        stats=u.moment(records)
        models,computed=u.fit(stats)
        first=u.elapsed(stamp)
        send(stdout,pack32(stats)+pack32(models)+bytes(computed))
        all_heads,_=receive(stdin)
        stamp=u.now()
        weights=np.frombuffer(all_heads,dtype="<i4").reshape(OWNER+1,4,N).astype(np.int64)
        panel,digest=u.validation(records,weights)
        ticks.append([first,u.elapsed(stamp)])
        send(stdout,pack32(panel)+digest)
    check(stdin.read(1)==b"")
    print(json.dumps(ticks),file=stderr)


if __name__=="__main__":
    worker(sys.stdin.buffer,sys.stdout.buffer,sys.stderr)
