"""Spawned workers receive features, respond, then receive the latest feedback."""
from contextlib import ExitStack
from math import fsum
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_packed.adapter import Packed
from ..direct_socket.training import step
from ..direct_socket.wire import ACK,COMMITTED,DUMP,METHODS,PROOF,TERMINAL,Peer,receipt
from ..direct_socket.worker import COSTS,STATS,load
from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import decode
from ..transport.frames import BYE,HELLO,STOP,TIMEOUT,receive,transmit
from .protocol import ANSWER,ASK,CONFIG,FEED,ROUND,WAVES,restore,start


def predict(x,beta):
    # Products of two finite binary32 values are exact in binary64.
    contributions = x.astype(float)*beta[1:].astype(float)
    result = [fsum([float(beta[0]),*row]) for row in contributions]
    return np.clip(result,0.,1.).astype("<f8").tobytes()


def train(history,x,raw,current,channels,node,method,calls):
    cpu = process_time_ns()
    begin = perf_counter_ns()
    count,y = restore(raw,len(x))
    history.append((x,y))
    xx,yy = (np.concatenate(v) for v in zip(*history,strict=True))
    check(len(yy)<=512,"prefix size")
    decoded = perf_counter_ns()
    if count:
        a = np.c_[np.ones(len(yy)),xx]
        item = prepare(a,yy) if method=="integer" else Packed(a,yy,calls[method])
    prepared = perf_counter_ns()
    d = 4.+8.*(a*a).sum(axis=0) if count and node==0 else None
    models,decisions = [current],bytearray()
    ready = perf_counter_ns()
    for seq in range(1,count+1):
        current,decision = step(item,current,d,channels,node,seq)
        models.append(current)
        decisions.append(decision)
    finished = perf_counter_ns()
    if count:
        if node:
            channels[0].send(ACK,count,bytes([decision]))
        else:
            for ch in channels:
                receipt(ch.take(ACK,count),decision)
    done = perf_counter_ns()
    for ch in channels:
        check(7*sum(ch.cost.values())==ROUND*count+(TERMINAL if count else 0),"peer traffic")
    used = process_time_ns()-cpu
    native = count>0 and method!="integer"
    totals = tuple(item.cost[k] for k in COSTS) if native else (0,)*len(COSTS)
    kernel = item.clock["native"] if native else 0
    numbers = STATS.pack(*totals,decoded-begin,prepared-decoded,ready-prepared,
                         finished-ready,done-finished,used,kernel)
    return models,bytes(decisions),numbers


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
            check(code<len(METHODS) and phase==version%WAVES,"wave")
            version = v
            if phase==0:
                current,history,method = start(),[],METHODS[code]
            check(METHODS[code]==method and phase==len(history),"panel continuity")
            x = decode(raw[CONFIG.size:],n,320)
            contract(x)
            transmit(client,v,0,ANSWER,node,n,predict(x,current))
            *_,feedback = receive(client,node,version=v,seq=1,kinds=(FEED,),n=n)
            channels = [Peer(sock,node or i,v,node==0) for i,sock in enumerate(links,1)]
            models,decisions,numbers = train(history,x,feedback,current,channels,node,method,calls)
            current = models[-1]
            if node==0:
                transmit(client,v,1,COMMITTED,0,1,decisions[-1:] or bytes([0]))
            *_,request = receive(client,node,version=v,seq=2,kinds=(DUMP,),n=0)
            check(not request,"audit")
            data = numbers+b"".join(ch.export() for ch in channels)
            data += decisions+np.stack(models).astype("<f4").tobytes()
            transmit(client,v,2,PROOF,node,1,data)
            del models,decisions,data,channels,numbers,feedback,raw
