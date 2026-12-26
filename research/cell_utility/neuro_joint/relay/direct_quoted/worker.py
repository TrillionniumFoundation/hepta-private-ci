"""Eight-process worker sharing the previous projected update and explicit staged admission."""
from contextlib import ExitStack
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_process.protocol import Link
from ..direct_process.worker import update
from ..direct_rows.measure import measure
from ..direct_schur.exact import P
from ..direct_socket.wire import COMMITTED,DUMP,PROOF
from ..direct_socket.worker import load
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,WAVES,restore,start
from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import decode
from ..transport.frames import BYE,HELLO,STOP,TIMEOUT,receive,transmit
from .stream import ARMS,EXTRA,ROOT,Group,Quoted


def train(mode,method,rows,x,design,labels,state,links,node,v,seq,calls,before):
    local = mode=="peer"
    quote = cpu = credit = 0
    if local:
        # The extra byte is internal to the old update routine. Its live permission
        # barrier is the final complete quote, before any direction can be sent.
        labels = b"\x01"+labels
        if node:
            start_wall,start_cpu = perf_counter_ns(),process_time_ns()
            _,y = restore(labels,len(x))
            _,info,_ = measure(node,x,y.astype("<f4"))
            credit = min(info["lengths"].values())
            cpu,quote = process_time_ns()-start_cpu,perf_counter_ns()-start_wall
        channels = [Quoted(sock,node or i,v,seq,node==0,credit) for i,sock in enumerate(links,1)]
    else:
        channels = [Link(sock,node or i,v,seq,node==0) for i,sock in enumerate(links,1)]
    group = Group(channels,before) if local and not node else None
    provisional = state.copy() if not node else None
    pending = rows.copy()
    shared,edited,take,counters = update(pending,design,labels,provisional,
                                        group or channels,node,method,calls,seq)
    proofs = b"".join(ch.export() for ch in channels)
    extra = EXTRA.pack(quote,cpu,credit)
    if group is not None:
        extra += group.export()
        before = group.record["balance"]
    elif not node:
        extra += bytes(ROOT.size)
    return shared,edited,take,extra+counters+proofs,before,provisional,pending


def worker(client,node,links,records):
    with ExitStack() as stack:
        for sock in (client,*links):
            stack.callback(sock.close)
            sock.settimeout(TIMEOUT)
        calls = load(records)
        version = 0
        transmit(client,0,0,HELLO,node,0)
        while True:
            v,s,k,n,raw = receive(client,node,kinds=(ASK,STOP))
            if k==STOP:
                check(v==version and version%WAVES==0 and s==(3 if v else 1)
                      and n==0 and not raw,"shutdown")
                transmit(client,v,s,BYE,node,0)
                return
            check(v==version+1 and s==0 and 0<n<=512 and len(raw)>=CONFIG.size,"session")
            code,phase = CONFIG.unpack_from(raw)
            check(code<len(ARMS) and phase==version%WAVES,"wave")
            version = v
            if phase==0:
                shared = local = start().astype(float)
                rows,balance = [],0
                mode,method = ARMS[code]
                state = np.zeros(P*(P+3)//2,"<i8") if node==0 else None
            check(ARMS[code]==(mode,method) and phase==len(rows),"panel continuity")
            x = decode(raw[CONFIG.size:],n,320)
            contract(x)
            design = np.c_[np.ones(n),x]
            answer = b"".join(np.clip(design@w,0.,1.).astype("<f8").tobytes() for w in (shared,local))
            transmit(client,v,0,ANSWER,node,n,answer)
            *_,labels = receive(client,node,version=v,seq=1,kinds=(FEED,),n=n)
            shared,local,take,proofs,balance,state,rows = train(
                mode,method,rows,x,design,labels,state,links,node,v,phase+1,calls,balance)
            if node==0:
                transmit(client,v,1,COMMITTED,0,1,bytes([take]))
            *_,request = receive(client,node,version=v,seq=2,kinds=(DUMP,),n=0)
            check(not request,"diagnostics")
            params = np.stack((shared,local)).astype("<f8").tobytes()
            transmit(client,v,2,PROOF,node,1,proofs+params)
            del raw,labels,answer,proofs,params
