"""Task-boundary preserving local transport. Hashes check integrity, not sender identity."""
from dataclasses import dataclass
from hashlib import sha256
import struct
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude.signals import check
from ..native_edit import engine
from ..order_windows.worker import rule
from ..order_windows.withdraw import fresh
from . import events, ticks

ASK=struct.Struct("<4sIIIII")
ANSWER=struct.Struct("<4sIIII?dd")
WIDTH=385
DIGEST=32
CAP=256*1024


def seal(payload):
    return payload+sha256(payload).digest()


def inspect_frame(packet):
    check(DIGEST<len(packet)<CAP and sha256(packet[:-DIGEST]).digest()==packet[-DIGEST:])
    return packet[:-DIGEST]


def send(data,version):
    data.valid()
    check(0<version<2**31)
    header=ASK.pack(b"ERQ1",version,data.anchors,len(data.sessions),len(data.lengths),len(data.raw))
    return seal(b"".join((header,data.sessions.astype("<i4",copy=False).tobytes(),
                          data.lengths.astype("<i4",copy=False).tobytes(),
                          np.packbits(data.raw,axis=1,bitorder="little").tobytes(),
                          (data.y>0).astype(np.uint8).tobytes())))


def read(packet):
    body=inspect_frame(packet)
    check(len(body)>=ASK.size)
    magic,version,anchors,tasks,episodes,rows=ASK.unpack_from(body)
    check(magic==b"ERQ1" and 0<version<2**31 and 1<=anchors<=tasks<=103 and
          tasks<=episodes<=rows<=16384)
    index=ASK.size+4*(tasks+episodes)
    check(len(body)==index+9*rows)
    sessions=np.frombuffer(body,dtype="<i4",count=tasks,offset=ASK.size)
    lengths=np.frombuffer(body,dtype="<i4",count=episodes,offset=ASK.size+4*tasks)
    z=np.frombuffer(body,dtype=np.uint8,count=8*rows,offset=index).reshape(rows,8)
    labels=np.frombuffer(body,dtype=np.uint8,count=rows,offset=index+8*rows)
    check(labels.max()<=1)
    x=np.unpackbits(z,axis=1,bitorder="little")
    return version,events.Events(x,2.*labels-1.,lengths,sessions,anchors).valid()


def stamp(graph,cache):
    digest=sha256()
    for v in (graph.sums,graph.edges,cache):
        digest.update(v.astype("<i4",copy=False))
    return digest.digest()


def finish(packet,version,data,key,params,report):
    header=ANSWER.pack(b"ERA1",version,len(data.sessions),len(data.lengths),len(data.raw),
                       report["reached"],report["objective"],report["target"])
    return seal(header+packet[-DIGEST:]+key+np.asarray(params,dtype="<f8").tobytes())


@dataclass
class Receiver:
    committed: int=0

    def accept(self,packet,out,version,data,key,params,report):
        check(version==self.committed+1)
        check(packet==send(data,version))
        body=inspect_frame(out)
        check(len(body)==ANSWER.size+2*DIGEST+8*WIDTH)
        magic,rev,tasks,episodes,rows,reached,loss,target=ANSWER.unpack_from(body)
        check((magic,rev,tasks,episodes,rows)==
              (b"ERA1",version,len(data.sessions),len(data.lengths),len(data.raw)))
        check(body[ANSWER.size:ANSWER.size+2*DIGEST]==packet[-DIGEST:]+key)
        check(reached==report["reached"] and abs(report["objective"]-loss)<1e-6 and
              abs(report["target"]-target)<1e-6 and reached==(loss<=target))
        result=np.frombuffer(body,dtype="<f8",offset=ANSWER.size+2*DIGEST).copy()
        check(np.max(np.abs(result-params))<1e-7)
        self.committed=version
        return result


def run(cache_lib,fit_lib):
    packet=sys.stdin.buffer.read(CAP)
    version,data=read(packet)
    graph=events.initial(data)
    cache,_=ticks.heat(ticks.link(cache_lib),data.raw,data.lengths,graph.edges)
    x=ticks.channels(data.raw,data.lengths,cache)
    params,report,_=fresh(engine.link(fit_lib),x,data.y,rule(len(data.sessions)))
    sys.stdout.buffer.write(finish(packet,version,data,stamp(graph,cache),params,report))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run(*sys.argv[1:])
