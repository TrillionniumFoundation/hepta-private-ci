"""Each spawned worker sees its own feature rows, then feedback, then peer messages."""
from contextlib import ExitStack
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_history.system import solution
from ..direct_history.wire import ACK,encode,pack,stats,unpack
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import encode as lexical,restore as direction,separate
from ..direct_personal.edit import dual
from ..direct_projection.rectangles import METHODS,make
from ..direct_schur.exact import P,aggregate,decode as terms,encode as reply
from ..direct_schur.project import DIRECTION,INSTALL,SCALAR,TERMS,choose,model,verify_product
from ..direct_shrink.metric import IDX,estimate
from ..direct_socket.wire import COMMITTED,DUMP,PROOF
from ..direct_socket.worker import load
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,WAVES,restore,start
from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import decode
from ..transport.frames import BYE,HEADER,HELLO,STOP,TIMEOUT,receive,transmit
from .protocol import COST,STATS,Link


def update(rows,x,raw,state,channels,node,method,calls,seq):
    cpu = process_time_ns()
    begin = perf_counter_ns()
    flag,y = restore(raw,len(x))
    check(flag==1,"admission")
    rows.append((x,y))
    a,labels = (np.concatenate(q) for q in zip(*rows,strict=True))
    check(1<=len(labels)<=512 and len(rows)==seq,"prefix")
    index = perf_counter_ns()
    own = stats(x[:,IDX],y)
    gradient = lexical(signal(a,labels,IDX)[0],4)
    summed = perf_counter_ns()
    if node:
        packet = encode(own,len(y),node,seq)[0]
        op = HEADER.unpack_from(packet)[3]
        channels[0].send(op,packet[HEADER.size:]+gradient,len(y))
    else:
        state += own
        values = [direction(gradient,4)]
        for link in channels:
            h,g = separate(link.take(),link.node,seq,P,4)
            state += h
            values.append(g)
    gathered = perf_counter_ns()
    if not node:
        base = unpack(pack(solution(state,P),8),P,8)
        proposal,_ = estimate(a[:,65:],int(state[0]),np.sum(values,axis=0),"diagonal")
        vector = lexical(proposal,4)
    fitted = perf_counter_ns()
    if node:
        vector = channels[0].take()[HEADER.size:]
    else:
        for link in channels:
            link.send(DIRECTION,vector)
    v = direction(vector,4)
    delivered = perf_counter_ns()
    item = make(method,a,labels,calls)
    prepared = perf_counter_ns()
    exact = item.reduce(v)
    projected = perf_counter_ns()
    if node:
        channels[0].send(TERMS,reply(exact))
    else:
        centers,radii = [exact],[[0]*(P+2)]
        for link in channels:
            center,radius = terms(link.take()[HEADER.size:])
            centers.append(center)
            radii.append(radius)
    received = perf_counter_ns()
    accepted = None
    if not node:
        choices,decision,_,_ = choose(state,base,v,aggregate(centers),aggregate(radii))
        accepted = decision["take"]
        beta,alpha = choices["guard"]
        final = pack(beta,8)+SCALAR.pack(alpha)
    solved = perf_counter_ns()
    if node:
        final = channels[0].take()[HEADER.size:]
    else:
        for link in channels:
            link.send(INSTALL,final)
    beta = unpack(final[:-SCALAR.size],P,8)
    alpha, = SCALAR.unpack(final[-SCALAR.size:])
    verify_product(v,alpha)
    shared = model(beta,v,alpha)
    installed = perf_counter_ns()
    local = dual(a,labels,shared)
    check(np.isfinite(local).all(),"local edit")
    updated = perf_counter_ns()
    if node:
        channels[0].send(ACK,b"\x01")
    else:
        for link in channels:
            link.take()
    complete = perf_counter_ns()
    used = process_time_ns()-cpu
    counts = [item.cost[k] for k in COST]
    ticks = [begin,index,summed,gathered,fitted,delivered,prepared,projected,
             received,solved,installed,updated,complete]
    durations = [b-a for a,b in zip(ticks[:-1],ticks[1:],strict=True)]
    data = STATS.pack(*counts,*durations,used,item.clock["native"])
    return shared,local,accepted,data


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
                shared = local = start().astype(float)
                rows,method = [],METHODS[code]
                state = np.zeros(P*(P+3)//2,"<i8") if node==0 else None
            check(METHODS[code]==method and phase==len(rows),"panel continuity")
            x = decode(raw[CONFIG.size:],n,320)
            contract(x)
            design = np.c_[np.ones(n),x]
            answer = b"".join(np.clip(design@w,0.,1.).astype("<f8").tobytes() for w in (shared,local))
            transmit(client,v,0,ANSWER,node,n,answer)
            *_,labels = receive(client,node,version=v,seq=1,kinds=(FEED,),n=n)
            channels = [Link(sock,node or i,v,phase+1,node==0) for i,sock in enumerate(links,1)]
            shared,local,take,counters = update(rows,design,labels,state,channels,node,method,calls,phase+1)
            proofs = b"".join(link.export() for link in channels)
            if node==0:
                transmit(client,v,1,COMMITTED,0,1,bytes([take]))
            *_,request = receive(client,node,version=v,seq=2,kinds=(DUMP,),n=0)
            check(not request,"diagnostics")
            params = np.stack((shared,local)).astype("<f8").tobytes()
            transmit(client,v,2,PROOF,node,1,counters+proofs+params)
            del raw,labels,counters,answer,channels,proofs,params
