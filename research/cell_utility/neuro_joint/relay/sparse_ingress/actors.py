"""Sparse and raw feature paths. Exact and split inference use the same local features."""
from ..model import check
from ..split_residual.protocol import Endpoint,decide
from ..transport.actors import central,reduce,sender
from ..transport.frames import (
    ASK,BYE,CENTRAL,COMPRESSED,COUNTERS,FULL,HELLO,INITIAL,MODEL,READY,REPLY,
    SINGLE,STANDALONE,STATUS,STOP,TIMEOUT,receive,transmit,unpack_input,unpack_model)
from .codec import decode


SPARSE = 16


def send_split(link,node,version,seq,x,p):
    n = len(x)
    state = Endpoint(x@p["w"],p["power"],p["width"])
    transmit(link,version,seq,INITIAL,node,n,state.exchange(None))
    while not state.done:
        *_,request = receive(link,node,version=version,seq=seq,kinds=(ASK,),n=n)
        raw = state.exchange(request)
        transmit(link,version,seq,REPLY,node,n,raw)


def split(links,version,seq,kind,x,p):
    n = len(x)
    frames = outgoing = incoming = 0
    def exchange(request):
        nonlocal frames,outgoing,incoming
        if request is not None:
            for node,link in enumerate(links,1):
                transmit(link,version,seq,ASK,node,n,request)
                outgoing += len(request)
                frames += 1
        replies = []
        expected = INITIAL if request is None else REPLY
        for node,link in enumerate(links,1):
            *_,body = receive(link,node,version=version,seq=seq,kinds=(expected,),n=n)
            replies.append(body)
            incoming += len(body)
            frames += 1
        return replies
    cap = (40 if kind==SINGLE else 35)*n
    wire,ledger = decide(x@p["w"],p["power"],p,cap,exchange)
    check(ledger["accepted"] and ledger["debit"]==incoming+outgoing+len(wire),"split ledger")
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
            kinds = (MODEL,STOP,*modes,*(k|SPARSE for k in modes))
            v,s,k,n,raw = receive(client,node,kinds=kinds)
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
            seq = s
            if k&SPARSE:
                x = decode(raw,n,320 if node==STANDALONE else 40).astype(float)
                k &= ~SPARSE
            else:
                x = unpack_input(raw,n,node)
            check(k not in (SINGLE,COMPRESSED) or (n==1)==(k==SINGLE),"profile")
            if node==STANDALONE:
                wire,counts = central(x,model)
            elif not node:
                wire,counts = (reduce if k==FULL else split)(links,v,s,k,x,model)
            else:
                if k==FULL:
                    sender(links[0],node,v,s,k,x,model)
                else:
                    send_split(links[0],node,v,s,x,model)
                continue
            transmit(client,v,s,STATUS,node,n,counts+wire)
    finally:
        for link in links:
            link.close()
        client.close()
