"""Versioned worker. Confirm installation first, transfer diagnostics on a later command."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from struct import Struct
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_live.protocol import unpack_rows
from ..direct_native.build import entry
from ..direct_packed.adapter import Packed
from ..model import check
from ..transport.frames import BYE,HELLO,STOP,TIMEOUT,receive,transmit
from .training import train
from .wire import COMMITTED,CONFIG,DUMP,METHODS,PROOF,TRAIN,Peer,plan


COSTS = ("forward","backward","forward_fallback","backward_fallback","retained_bytes","local_bytes")
TIMES = ("unpack","matrix","initial","updates","receipt","training_cpu","kernel")
STATS = Struct("<"+"Q"*(len(COSTS)+len(TIMES)))


def load(records):
    calls = {}
    for name,path,identity in records:
        check(name in ("inline","c") and sha256(Path(path).read_bytes()).hexdigest()==identity,
              "native image")
        calls[name] = entry(Path(path))
    check(set(calls)=={"inline","c"},"methods")
    return calls


def fit(links,node,version,n,raw,calls):
    cpu = process_time_ns()
    now = perf_counter_ns()
    code,cap = CONFIG.unpack_from(raw)
    check(code<len(METHODS),"method")
    name = METHODS[code]
    plan(cap)
    x,y = unpack_rows(raw[CONFIG.size:],n)
    a = np.c_[np.ones(n),x]
    y = y.astype(float)
    decoded = perf_counter_ns()
    item = prepare(a,y) if name=="integer" else Packed(a,y,calls[name])
    channels = [Peer(s,node or i,version,node==0) for i,s in enumerate(links,1)]
    prepared = perf_counter_ns()
    models,decisions,stages = train(a,y,item,cap,channels,node)
    used = process_time_ns()-cpu
    counts = tuple(item.cost[k] for k in COSTS) if name!="integer" else (0,)*len(COSTS)
    kernel = item.clock["native"] if name!="integer" else 0
    numbers = STATS.pack(*counts,decoded-now,prepared-decoded,*stages,used,kernel)
    return models,decisions,channels,numbers


def worker(client,node,links,records):
    with ExitStack() as stack:
        for sock in (client,*links):
            stack.callback(sock.close)
            sock.settimeout(TIMEOUT)
        calls = load(records)
        version = 0
        transmit(client,0,0,HELLO,node,0)
        while True:
            v,s,k,n,raw = receive(client,node,kinds=(TRAIN,STOP))
            if k==STOP:
                check(v==version and s==1 and n==0 and not raw,"shutdown")
                transmit(client,v,s,BYE,node,0)
                return
            check(v==version+1 and s==0 and 0<n<=512,"session")
            version = v
            models,decisions,channels,numbers = fit(links,node,v,n,raw,calls)
            if node==0:
                transmit(client,v,0,COMMITTED,0,1,decisions[-1:])
            *_,request = receive(client,node,version=v,seq=1,kinds=(DUMP,),n=0)
            check(not request,"diagnostic request")
            data = numbers+b"".join(ch.export() for ch in channels)
            data += decisions+np.stack(models).astype("<f4").tobytes()
            transmit(client,v,1,PROOF,node,1,data)
            del data,models,decisions,channels,numbers,raw
