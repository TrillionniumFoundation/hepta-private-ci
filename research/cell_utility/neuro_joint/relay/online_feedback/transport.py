"""Eight spawned workers. Only the root receives outcomes and returns probability snapshots."""
import multiprocessing
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..native_edit.native import Native
from ..sparse_ingress.codec import decode,encode
from ..transport.client import Cluster as Prior,pair
from ..transport.frames import (
    BYE,HEADER,HELLO,MODEL,READY,STOP,TIMEOUT,receive,transmit)
from .session import MODES,START,TOKEN,Session,emit,labels,model_bytes,unpack


BEGIN,INPUT,PROJECTION,PREDICT,FEEDBACK,ACK,DELETE = range(40,47)


def worker(client,node,links):
    native = None if node else Native()
    client.settimeout(TIMEOUT)
    for link in links:
        link.settimeout(TIMEOUT)
    transmit(client,0,0,HELLO,node,0)
    version = seq = 0
    model = session = None
    try:
        while True:
            v,s,k,n,raw = receive(client,node,kinds=(MODEL,BEGIN,INPUT,DELETE,STOP))
            if k==DELETE:
                check(node==0 and v==version and s==seq and n==0 and raw==b"\x03"
                      and session is not None,"delete")
                transmit(client,v,s,ACK,node,0,session.withdraw())
                continue
            if k==MODEL:
                check(s==0 and v>version and n==0 and
                      (node or session is None or session.finished),"version")
                model = unpack(raw,node)
                version,seq,session = v,0,None
                transmit(client,v,s,READY,node,0)
                continue
            check(v==version and s==seq+1,"sequence")
            seq = s
            if k==STOP:
                check(n==0 and not raw and (node or session is None or session.finished),"stop")
                transmit(client,v,s,BYE,node,n)
                return
            check(model is not None,"model")
            if k==BEGIN:
                check(n==0 and (not node or not raw) and
                      (node or session is None or session.finished),"begin")
                session = True if node else Session(native,model,raw)
                transmit(client,v,s,ACK,node,0)
                continue
            check(session is not None,"missing session")
            x = decode(raw,n,40)
            if node:
                transmit(links[0],v,s,PROJECTION,node,n,emit(x,model))
                continue
            packets = []
            for index,link in enumerate(links,1):
                *_,frame = receive(link,index,version=v,seq=s,kinds=(PROJECTION,),n=n)
                packets.append(frame)
            reply = session.predict(x,packets)
            transmit(client,v,s,PREDICT,node,n,reply)
            *_,feedback = receive(client,node,version=v,seq=s,kinds=(FEEDBACK,),n=n)
            transmit(client,v,s,ACK,node,n,session.feedback(feedback))
    finally:
        for link in links:
            link.close()
        client.close()


class Cluster(Prior):
    def __enter__(self):
        start = perf_counter_ns()
        self.seq = [0]*8
        ctx = multiprocessing.get_context("spawn")
        links = [pair() for _ in range(7)]
        try:
            for node in range(8):
                handle,child = pair()
                self.sockets.append(handle)
                inner = (links[node-1][1],) if node else tuple(a for a,b in links)
                proc = ctx.Process(target=worker,args=(child,node,inner))
                proc.start()
                self.children.append(proc)
                child.close()
                for s in inner:
                    s.close()
            for node,s in enumerate(self.sockets):
                *_,body = receive(s,node,version=0,seq=0,kinds=(HELLO,),n=0)
                check(body==b"","hello")
        except BaseException:
            self.close()
            raise
        finally:
            for a,b in links:
                a.close()
                b.close()
        self.clock["launch_ns"] = perf_counter_ns()-start
        self.cost["launch"] = 8*HEADER.size
        return self

    def __exit__(self,ty,value,tb):
        super().__exit__(ty,value,tb)
        self.cost["shutdown"] = 16*HEADER.size

    def load(self,version,p,hi):
        start = perf_counter_ns()
        cost = 0
        for node,s in enumerate(self.sockets):
            cost += transmit(s,version,0,MODEL,node,0,model_bytes(p,hi,node))
        for node,s in enumerate(self.sockets):
            *_,body = receive(s,node,version=version,seq=0,kinds=(READY,),n=0)
            check(not body,"ready")
        self.version,self.seq = version,[0]*8
        self.clock[str(version)] = perf_counter_ns()-start
        self.cost[str(version)] = cost+8*HEADER.size

    def begin(self,mode,skip,sizes):
        raw = START.pack(MODES.index(mode),int(skip),*sizes)
        for i,s in enumerate(self.sockets):
            self.seq[i] += 1
            transmit(s,self.version,self.seq[i],BEGIN,i,0,b"" if i else raw)
        for i,s in enumerate(self.sockets):
            *_,reply = receive(s,i,version=self.version,seq=self.seq[i],kinds=(ACK,),n=0)
            check(not reply,"session")
        return 16*HEADER.size+len(raw)

    def batch(self,x,fetch,last):
        n = len(x)
        ingress = 0
        for i,s in enumerate(self.sockets):
            self.seq[i] += 1
            raw = encode(x[:,i::8])
            ingress += len(raw)
            transmit(s,self.version,self.seq[i],INPUT,i,n,raw)
        root = self.sockets[0]
        seq = self.seq[0]
        *_,raw = receive(root,0,version=self.version,seq=seq,kinds=(PREDICT,),n=n)
        check(len(raw)==TOKEN+16*n,"prediction")
        prob = np.frombuffer(raw,"<f8",offset=TOKEN).reshape(n,2)
        check(np.all((prob>=0)&(prob<=1)),"probability")
        # The outcome accessor is not invoked until the complete prediction
        # has been decoded. Every reply must echo a fresh receipt.
        feedback = labels(raw,fetch())
        transmit(root,self.version,seq,FEEDBACK,0,n,feedback)
        *_,ack = receive(root,0,version=self.version,seq=seq,kinds=(ACK,),n=n)
        check(len(ack)==(241*8 if last else 0),"ack")
        beta = np.frombuffer(ack,"<f8")
        check(np.isfinite(beta).all(),"snapshot")
        charges = dict(rows=n,batches=1,ingress=ingress,projection=35*n,probability=8*n,
                       diagnostic=8*n,snapshot=len(ack),labels=len(feedback)-TOKEN,
                       tokens=2*TOKEN,framing=18*HEADER.size)
        return prob,beta,charges

    def withdraw(self):
        root,seq = self.sockets[0],self.seq[0]
        transmit(root,self.version,seq,DELETE,0,0,b"\x03")
        *_,body = receive(root,0,version=self.version,seq=seq,kinds=(ACK,),n=0)
        check(len(body)==241*8,"delete")
        return np.frombuffer(body,"<f8"),2*HEADER.size+1+len(body)
