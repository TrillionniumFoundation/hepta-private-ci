"""The trusted benchmark client sends all owner data and per-task requests over local streams."""
import multiprocessing
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..sparse_ingress.codec import encode
from ..transport.client import Cluster as Prior,pair
from ..transport.frames import BYE,HEADER,HELLO,STOP,TIMEOUT,receive,transmit
from .protocol import AUDIT,BILL,CONFIG,FEATURES,FLUSH,LOAD,MODES,N,REPLY,SNAPSHOT,pack_rows,worker


class Cluster(Prior):
    def __enter__(self):
        start = perf_counter_ns()
        ctx = multiprocessing.get_context("spawn")
        links = [pair() for _ in range(7)]
        try:
            for node in range(8):
                handle,child = pair()
                self.sockets.append(handle)
                peers = tuple(a for a,b in links) if not node else (links[node-1][1],)
                proc = ctx.Process(target=worker,args=(child,node,peers))
                proc.start()
                self.children.append(proc)
                child.close()
                for sock in peers:
                    sock.close()
            for node,sock in enumerate(self.sockets):
                *_,raw = receive(sock,node,version=0,seq=0,kinds=(HELLO,),n=0)
                check(not raw,"ready")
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

    def fit(self,x,y,ids,mode):
        start = perf_counter_ns()
        self.version += 1
        self.seq = [0]*8
        self.mode = mode
        config = CONFIG.pack(MODES.index(mode),len(x))
        ingress = 0
        for node,sock in enumerate(self.sockets):
            rows = ids%8==node
            v = config+pack_rows(x[rows],y[rows])
            ingress += transmit(sock,self.version,0,LOAD,node,int(rows.sum()),v)
        *_,data = receive(self.sockets[0],0,version=self.version,seq=0,kinds=(SNAPSHOT,),n=1)
        check(len(data)==BILL.size+8*N,"snapshot")
        upload,distribution = BILL.unpack_from(data)
        beta = np.frombuffer(data[BILL.size:],"<f8").copy()
        timing = perf_counter_ns()-start
        size = dict(ingress=ingress,remote=upload,distribution=distribution,
                    diagnostic=HEADER.size+len(data))
        size["total"] = sum(size.values())
        return beta,size,timing

    def predict(self,x):
        start = perf_counter_ns()
        ingress = 0
        central = self.mode=="raw"
        nodes = (0,) if central else range(8)
        for node in nodes:
            block = x if central else x[:,node::8].copy()
            self.seq[node] += 1
            ingress += transmit(self.sockets[node],self.version,self.seq[node],FEATURES,
                                node,len(x),encode(block))
        *_,reply = receive(self.sockets[0],0,version=self.version,seq=self.seq[0],kinds=(REPLY,),n=len(x))
        check(len(reply)==len(x)*8,"probabilities")
        p = np.frombuffer(reply,"<f8").copy()
        tick = perf_counter_ns()-start
        partial = 0 if central else 7*(HEADER.size+7*len(x))
        size = dict(ingress=ingress,partial=partial,answer=HEADER.size+len(reply))
        size["total"] = sum(size.values())
        return p,size,tick

    def flush(self,n):
        start = perf_counter_ns()
        self.seq[0] += 1
        sent = transmit(self.sockets[0],self.version,self.seq[0],FLUSH,0,0)
        *_,raw = receive(self.sockets[0],0,version=self.version,seq=self.seq[0],n=0,kinds=(AUDIT,))
        check(len(raw)==n*8,"integer audit")
        values = np.frombuffer(raw,"<i8").copy()
        return values,sent+HEADER.size+len(raw),perf_counter_ns()-start

    def __exit__(self,ty,value,tb):
        start = perf_counter_ns()
        try:
            if ty is None:
                for i,sock in enumerate(self.sockets):
                    transmit(sock,self.version,self.seq[i]+1,STOP,i,0)
                for i,sock in enumerate(self.sockets):
                    *_,response = receive(sock,i,version=self.version,seq=self.seq[i]+1,kinds=(BYE,),n=0)
                    check(not response,"shutdown")
                for child in self.children:
                    child.join(TIMEOUT)
                    check(child.exitcode==0,"worker")
                self.cost["shutdown"] = 16*HEADER.size
        finally:
            self.close()
        self.clock["shutdown_ns"] = perf_counter_ns()-start
