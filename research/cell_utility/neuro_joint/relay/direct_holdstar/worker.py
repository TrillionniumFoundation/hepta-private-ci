"""No client role on later waves. Every endpoint uses its own last acknowledged notice."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns

import numpy as np

from ..direct_bitpack.codec import receive as read_packet,send
from ..direct_bitstar.worker import binaries as earlier
from ..direct_single.codec import Native
from ..direct_history.system import solution
from ..direct_history.wire import ACK,pack,stats,unpack
from ..direct_lexical.diagnostic import signal
from ..direct_lexical.wire import encode as lexical,restore as direction
from ..direct_personal.edit import dual
from ..direct_projection.rectangles import make
from ..direct_rotate.schedule import SWITCH
from ..direct_rows.measure import measure
from ..direct_schur.exact import P,aggregate,decode as terms,encode as reply
from ..direct_schur.project import INSTALL,SCALAR,TERMS,choose,model,verify_product
from ..direct_shrink.metric import IDX,estimate
from ..direct_shrink.schedule import roster
from ..direct_socket.wire import COMMITTED,DUMP,PROOF
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,WAVES,restore,start
from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import decode
from ..transport.frames import BYE,HEADER,HELLO,STOP,TIMEOUT,receive,transmit
from .protocol import (ARMS,CLOCK,COST,HELD,Channel,Position,Prior,announced,current,offer,plan,
                       restore_offer,restore_upload,retaining,upload)


def binaries(records):
    original,images = records
    calls,counts = earlier(original)
    kernels = {}
    for method,path,identity in images:
        check(sha256(Path(path).read_bytes()).hexdigest()==identity,"codec image")
        kernels[method] = Native(path)
    check(set(kernels)=={"hia","c"},"codecs")
    return calls,counts,kernels


def update(owner,peers,version,seq,position,arm,rows,x,data,labels,calls,kernels,lex,base):
    cpu = process_time_ns()
    begin = perf_counter_ns()
    mode,codec = arm
    kernel = lex[codec]
    rule = "cycle"
    root = position.root
    order = roster(root)
    remote = owner!=root
    slot = order.index(owner)
    previous = current(base,mode,seq,slot)
    if remote:
        links = [Channel(peers[root],slot,version,seq,False)]
    else:
        links = [Channel(peers[i],j,version,seq,True) for j,i in enumerate(order[1:],1)]
    linked = perf_counter_ns()
    _,y = restore(b"\x01"+labels,len(x))
    pending = [*rows,(x,y)]
    a,b = (np.concatenate(q) for q in zip(*pending,strict=True))
    check(1<=len(b)<=512 and len(pending)==seq,"prefix")
    collected = perf_counter_ns()
    pricing = process_time_ns()
    _,info,_ = measure(slot or 1,data,y.astype("<f4"))
    c = min(info["lengths"].values())
    price_cpu = process_time_ns()-pricing
    quoted = perf_counter_ns()
    state = stats(a[:,IDX],b)
    g = lexical(signal(a,b,IDX)[0],4)
    measured = perf_counter_ns()
    packet = send(codec,slot or 1,seq,state,c,g,kernels)
    check(c>=len(packet),"local full opening not covered")
    lexical_cpu = 0
    if remote:
        ts = process_time_ns()
        opcode,summary = upload(packet,slot,seq,mode,kernel,previous)
        lexical_cpu += process_time_ns()-ts
        check(len(summary)+HEADER.size<=len(packet),"local fee")
    encoded = perf_counter_ns()
    if remote:
        links[0].send(opcode,summary,len(b))
    else:
        messages = [link.take() for link in links]
    gathered = perf_counter_ns()
    if not remote:
        credits,sizes = [0]*8,[0]*8
        credits[root],sizes[root] = c,len(packet)
        vectors = [direction(g,4)]
        flags = []
        for i,owner_id in enumerate(order[1:]):
            ts = process_time_ns()
            blob,flag = restore_upload(messages[i],i+1,seq,mode,kernel)
            lexical_cpu += process_time_ns()-ts
            flags.append(flag)
            check(len(messages[i])<=len(blob),"normalized fee")
            value,h,v = read_packet(codec,blob,i+1,seq,kernels)
            state += h
            vectors.append(v)
            credits[owner_id],sizes[owner_id] = value,len(blob)
    restored = perf_counter_ns()
    if not remote:
        successor,charge = plan(position,rule,seq,credits,sizes)
    selected = perf_counter_ns()
    if remote:
        message = links[0].take()
        ts = process_time_ns()
        vector = restore_offer(message,slot,seq,mode,kernel,previous,opcode==HELD)
        lexical_cpu += process_time_ns()-ts
    else:
        base = unpack(pack(solution(state,P),8),P,8)
        proposal,_ = estimate(a[:,65:],int(state[0]),np.sum(vectors,axis=0),"diagonal")
        vector = lexical(proposal,4)
        ts = process_time_ns()
        outgoing = offer(vector,seq,mode,kernel,previous,flags)
        lexical_cpu += process_time_ns()-ts
        for link,(kind,payload) in zip(links,outgoing,strict=True):
            link.send(kind,payload)
    v = direction(vector,4)
    delivered = perf_counter_ns()
    item = make("inline" if codec=="hia" else "c",a,b,calls)
    prepared = perf_counter_ns()
    exact = item.reduce(v)
    projected = perf_counter_ns()
    if remote:
        links[0].send(TERMS,reply(exact))
    else:
        centers,radii = [exact],[[0]*(P+2)]
        for link in links:
            center,radius = terms(link.take()[HEADER.size:])
            centers.append(center)
            radii.append(radius)
    received = perf_counter_ns()
    accepted = None
    if not remote:
        choices,decision,_,_ = choose(state,base,v,aggregate(centers),aggregate(radii))
        accepted = decision["take"]
        beta,alpha = choices["guard"]
        final = pack(beta,8)+SCALAR.pack(alpha)
    solved = perf_counter_ns()
    if remote:
        blob = links[0].take()[HEADER.size:]
        successor = announced(position,rule,seq,blob[-SWITCH.size:])
        final = blob[:-SWITCH.size]
    else:
        for link in links:
            link.send(INSTALL,final+successor.notice())
    beta = unpack(final[:-SCALAR.size],P,8)
    alpha, = SCALAR.unpack(final[-SCALAR.size:])
    verify_product(v,alpha)
    shared = model(beta,v,alpha)
    installed = perf_counter_ns()
    local = dual(a,b,shared)
    check(np.isfinite(local).all(),"local edit")
    updated = perf_counter_ns()
    if remote:
        links[0].send(ACK,bytes([successor.root]))
    else:
        for link in links:
            link.take()
        spent = sum(sum(link.lengths) for link in links)
        check(spent==charge if mode=="raw" else spent<=charge-21,"realized fee")
    retained = Prior(seq,vector) if retaining(mode) else None
    complete = perf_counter_ns()
    used = process_time_ns()-cpu
    ticks = [begin,linked,collected,quoted,measured,encoded,gathered,restored,selected,
             delivered,prepared,projected,received,solved,installed,updated,complete]
    times = [r-l for l,r in zip(ticks[:-1],ticks[1:],strict=True)]
    counter = CLOCK.pack(*[item.cost[k] for k in COST],*times,used,price_cpu,item.clock["native"],lexical_cpu)
    proof = counter+successor.emit()+b"".join(link.export() for link in links)
    return shared,local,accepted,proof,successor,pending,retained


def worker(client,owner,peers,records):
    with ExitStack() as stack:
        check(set(peers)==set(range(8))-{owner},"complete peer set")
        for sock in (client,*peers.values()):
            stack.callback(sock.close)
            sock.settimeout(TIMEOUT)
        calls,kernels,lex = binaries(records)
        version = 0
        transmit(client,0,0,HELLO,owner,0)
        while True:
            v,s,kind,n,raw = receive(client,owner,kinds=(ASK,STOP))
            if kind==STOP:
                check(v==version and version%WAVES==0 and s==(3 if v else 1)
                      and n==0 and not raw,"shutdown")
                transmit(client,v,s,BYE,owner,0)
                return
            check(v==version+1 and s==0 and 0<n<=512 and len(raw)>CONFIG.size,"session")
            code,phase = CONFIG.unpack_from(raw)
            check(code<len(ARMS) and phase==version%WAVES,"wave")
            version = v
            if phase==0:
                shared = local = start().astype(float)
                position = Position(raw[CONFIG.size])
                check(position.root<8,"first root")
                rows,arm,base = [],ARMS[code],None
            check(arm==ARMS[code] and phase==len(rows),"continuity")
            original = decode(raw[CONFIG.size+int(phase==0):],n,320)
            contract(original)
            x = np.c_[np.ones(n),original]
            answer = b"".join(np.clip(x@w,0.,1.).astype("<f8").tobytes() for w in (shared,local))
            transmit(client,v,0,ANSWER,owner,n,answer)
            *_,labels = receive(client,owner,version=v,seq=1,kinds=(FEED,),n=n)
            current = position.root
            shared,local,take,proof,position,rows,base = update(
                owner,peers,v,phase+1,position,arm,rows,x,original,labels,calls,kernels,lex,base)
            if owner==current:
                transmit(client,v,1,COMMITTED,owner,1,bytes([take]))
            *_,request = receive(client,owner,version=v,seq=2,kinds=(DUMP,),n=0)
            check(not request,"diagnostics")
            params = np.stack((shared,local)).astype("<f8").tobytes()
            transmit(client,v,2,PROOF,owner,1,proof+params)
