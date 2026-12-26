"""A local client, eight whole-task feedback owners, seven remote inference workers."""
from struct import Struct

import numpy as np

from ..direct_shards.fit import stats,solve_model
from ..direct_shards.wire import COUNT,N,compact,restore,integers,integer_blob,quantize
from ..model import check
from ..reduction.range.codecs import contract
from ..sparse_ingress.codec import encode,decode
from ..transport.frames import BYE,HEADER,HELLO,STOP,TIMEOUT,receive,transmit


LOAD,UPLOAD,SHARD,ACCEPT,SNAPSHOT,FEATURES,PARTIAL,REPLY = range(70,78)
FLUSH,AUDIT = 78,79
MODES = ("sparse","raw","model")
CONFIG = Struct("<BI")
BILL = Struct("<II")
BITS,Q = 24,1<<24


def pack_rows(x,y):
    check(0<len(x)<=512 and len(y)==len(x) and np.isin(y,(0,1)).all(),"labels")
    return np.packbits(y.astype("u1"),bitorder="little").tobytes()+encode(x)


def unpack_rows(raw,n):
    check(0<n<=512 and len(raw)>=(n+7)//8,"payload")
    size = (n+7)//8
    labels = np.unpackbits(np.frombuffer(raw[:size],"u1"),bitorder="little")
    check(not labels[n:].any(),"tail")
    x = decode(raw[size:],n,320)
    contract(x)
    return x,labels[:n].astype(np.float32)


def contribution(mode,total,x,y):
    check(mode in MODES and 0<len(x)<=total,"assignment")
    if mode=="raw":
        return pack_rows(x,y)
    v = stats(x,y)
    if mode=="sparse":
        return compact(v)
    beta,_ = solve_model(v,4.*len(x)/total)
    return beta.astype("<f8").tobytes()


def aggregate(mode,total,x,y,peers):
    check(mode in MODES and len(peers)==7,"roster")
    n = len(x)
    sizes = [n]
    initial = stats(x,y)
    if mode=="model":
        state = (n/total)*solve_model(initial,4.*n/total)[0]
    else:
        state = initial
    for count,packet in peers:
        check(0<count<=512 and len(packet)>=COUNT.size and COUNT.unpack_from(packet)==(count,),
              "owner")
        body = packet[COUNT.size:]
        if mode=="model":
            check(len(body)==8*N,"model bytes")
            v = np.frombuffer(body,"<f8")
            check(np.isfinite(v).all(),"local model")
            state += (count/total)*v
        elif mode=="sparse":
            state += restore(body)
        else:
            state += stats(*unpack_rows(body,count))
        sizes.append(count)
    check(sum(sizes)==total,"population")
    beta = state if mode=="model" else solve_model(state)[0]
    check(np.linalg.norm(beta)<=21.,"coefficient norm")
    return beta


def remote_fit(link,node,version,mode,total,x,y):
    upload = COUNT.pack(len(y))+contribution(mode,total,x,y)
    transmit(link,version,0,UPLOAD,node,len(x),upload)
    if mode=="raw":
        return None
    *_,model = receive(link,node,version=version,seq=0,kinds=(SHARD,),n=1)
    check(len(model)==160,"shard")
    w = np.frombuffer(model,"<i4").astype(np.int64)
    check(np.max(abs(w))<=21*Q,"weight")
    transmit(link,version,0,ACCEPT,node,1)
    return w


def root_fit(links,version,mode,total,x,y):
    peers = []
    upload = distribute = 0
    for node,link in enumerate(links,1):
        *_,n,payload = receive(link,node,version=version,seq=0,kinds=(UPLOAD,))
        peers.append((n,payload))
        upload += HEADER.size+len(payload)
    beta = aggregate(mode,total,x,y,peers)
    weights = quantize(beta,BITS)
    local = weights
    if mode!="raw":
        for node,link in enumerate(links,1):
            raw = weights[1+node::8].astype("<i4").tobytes()
            distribute += transmit(link,version,0,SHARD,node,1,raw)
        for node,link in enumerate(links,1):
            *_,reply = receive(link,node,version=version,seq=0,kinds=(ACCEPT,),n=1)
            check(not reply,"model acknowledgement")
            distribute += HEADER.size
        local = np.r_[weights[0],weights[1::8]]
    return local,BILL.pack(upload,distribute)+beta.astype("<f8").tobytes()


def serve(client,node,links,mode,version,seq,n,raw,model):
    check(model is not None and n>0 and (mode!="raw" or node==0),"unloaded worker")
    central = mode=="raw"
    x = decode(raw,n,320 if central else 40)
    if central:
        contract(x)
    else:
        check(np.all(np.linalg.norm(x[:,8:].astype(float),axis=1)<=1.000001),"local input")
    z = quantize(x,BITS)
    if node:
        partial = z@model
        check(np.max(abs(partial))<64*Q*Q,"partial bound")
        transmit(links[0],version,seq,PARTIAL,node,n,integer_blob(partial,7))
        return
    total = z@model[1:]+model[0]*Q
    if not central:
        for index,link in enumerate(links,1):
            *_,blob = receive(link,index,version=version,seq=seq,kinds=(PARTIAL,),n=n)
            part = integers(blob,n,7)
            check(np.max(abs(part))<64*Q*Q,"partial bound")
            total += part
    probabilities = np.clip(total/(Q*Q),0.,1.)
    transmit(client,version,seq,REPLY,0,n,probabilities.astype("<f8").tobytes())
    return total.astype("<i8").tobytes()


def worker(client,node,links):
    client.settimeout(TIMEOUT)
    for link in links:
        link.settimeout(TIMEOUT)
    version = seq = 0
    mode = model = None
    evidence = []
    transmit(client,0,0,HELLO,node,0)
    try:
        while True:
            v,s,k,n,raw = receive(client,node,kinds=(LOAD,FEATURES,FLUSH,STOP))
            if k==LOAD:
                check(v==version+1 and s==0 and not evidence and len(raw)>=CONFIG.size,"version")
                code,total = CONFIG.unpack_from(raw)
                check(code<len(MODES) and 0<n<=total<=4096,"configuration")
                x,y = unpack_rows(raw[CONFIG.size:],n)
                mode,version,seq = MODES[code],v,0
                model = None
                if node:
                    model = remote_fit(links[0],node,v,mode,total,x,y)
                else:
                    model,snapshot = root_fit(links,v,mode,total,x,y)
                    transmit(client,v,0,SNAPSHOT,0,1,snapshot)
                    del snapshot
                del x,y
                continue
            check(v==version and s==seq+1,"sequence")
            seq = s
            if k==FLUSH:
                check(node==0 and evidence and n==0 and not raw,"audit")
                transmit(client,v,s,AUDIT,0,0,b"".join(evidence))
                evidence.clear()
                continue
            if k==STOP:
                check(not raw and n==0 and not evidence,"shutdown")
                transmit(client,v,s,BYE,node,0)
                return
            result = serve(client,node,links,mode,v,s,n,raw,model)
            if node==0:
                evidence.append(result)
    finally:
        for link in links:
            link.close()
        client.close()
