"""Nine subprocesses: seven senders, a shard root and a central control."""
import numpy as np

from ..gradient_bounds.protocol import Endpoint,decide
from ..model import check,sigmoid
from ..reduction.range.decision.refine.budget.protocol import status_frame
from ..reduction.range.decision.verifier import receive as decode_full
from ..reduction.tree import parts,readout
from .frames import (
    ASK,BYE,CENTRAL,COMPRESSED,COUNTERS,FULL,HELLO,INITIAL,MODEL,READY,REPLY,
    SINGLE,STANDALONE,STATUS,STOP,TIMEOUT,receive,transmit,unpack_input,unpack_model)


def exact(total,p):
    return status_frame((sigmoid(readout(total,p)[0])>.5).astype(int))


def central(x,p):
    local = parts(x,p)[1]
    total = local[0].copy()
    for v in local[1:]:
        total += v
    return exact(total,p),COUNTERS.pack(0,0,0)


def sender(link,node,version,seq,kind,x,p):
    values = x@p["w"]
    n = len(values)
    if kind==FULL:
        transmit(link,version,seq,INITIAL,node,n,values.astype("<f8").tobytes())
        return
    state = Endpoint(values,p["power"],p["width"])
    transmit(link,version,seq,INITIAL,node,n,state.exchange(None))
    while not state.done:
        *_,request = receive(link,node,version=version,seq=seq,kinds=(ASK,),n=n)
        raw = state.exchange(request)
        transmit(link,version,seq,REPLY,node,n,raw)


def reduce(links,version,seq,kind,x,p):
    n = len(x)
    frames = outgoing = incoming = 0
    def exchange(request):
        nonlocal frames,outgoing,incoming
        if request is not None:
            for node,link in enumerate(links,1):
                transmit(link,version,seq,ASK,node,n,request)
                outgoing += len(request)
                frames += 1
        expected = INITIAL if request is None else REPLY
        replies = []
        for node,link in enumerate(links,1):
            *_,body = receive(link,node,version=version,seq=seq,kinds=(expected,),n=n)
            replies.append(body)
            frames += 1
            incoming += len(body)
        return replies

    local = x@p["w"]
    if kind==FULL:
        for raw in exchange(None):
            local += decode_full(raw,n)
        wire = exact(local,p)
    else:
        cap = (40 if kind==SINGLE else 35)*n
        wire,ledger = decide(local,p["power"],p,cap,True,exchange)
        check(ledger["accepted"] and ledger["debit"]==incoming+outgoing+len(wire),"inner ledger")
    return wire,COUNTERS.pack(frames,outgoing,incoming)


def worker(client,node,links):
    client.settimeout(TIMEOUT)
    for link in links:
        link.settimeout(TIMEOUT)
    transmit(client,0,0,HELLO,node,0)
    seq = version = 0
    modes = (CENTRAL,) if node==STANDALONE else (FULL,COMPRESSED,SINGLE)
    model = None
    try:
        while True:
            v,s,k,n,raw = receive(client,node,kinds=(MODEL,STOP,*modes))
            if k==STOP:
                check(v==version and s==seq+1 and not raw and n==0,"stop")
                transmit(client,v,s,BYE,node,n)
                return
            if k==MODEL:
                check(s==0 and v>version and n==0,"version")
                model = unpack_model(raw,node)
                version,seq = v,s
                transmit(client,v,seq,READY,node,0)
                continue
            check(model is not None and v==version and s==seq+1,"sequence")
            check(k not in (SINGLE,COMPRESSED) or (n==1)==(k==SINGLE),"profile")
            seq = s
            x = unpack_input(raw,n,node)
            if node==STANDALONE:
                wire,counts = central(x,model)
            elif not node:
                wire,counts = reduce(links,v,s,k,x,model)
            else:
                sender(links[0],node,v,s,k,x,model)
                continue
            transmit(client,v,s,STATUS,node,n,counts+wire)
    finally:
        for link in links:
            link.close()
        client.close()
