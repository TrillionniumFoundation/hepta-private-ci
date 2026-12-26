"""Client owns the original feature matrix. No feature or weight arrays cross via pickle."""
import multiprocessing
import socket
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..reduction.range.decision.refine.budget.protocol import status_read
from .actors import worker
from .frames import (
    BYE,CENTRAL,CLIENT_MODES,COMPRESSED,COUNTERS,FULL,HEADER,HELLO,MODEL,
    READY,SINGLE,STANDALONE,STATUS,STOP,TIMEOUT,model_bytes,receive,transmit)


def pair():
    a,b = socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    a.settimeout(TIMEOUT)
    b.settimeout(TIMEOUT)
    return a,b


class Cluster:
    def __init__(self):
        self.children = []
        self.sockets = []
        self.version = 0
        self.seq = [0]*9
        self.cost = {}
        self.clock = {}

    def __enter__(self):
        start = perf_counter_ns()
        ctx = multiprocessing.get_context("spawn")
        links = [pair() for _ in range(7)]
        try:
            for node in range(9):
                handle,child = pair()
                self.sockets.append(handle)
                if node==STANDALONE:
                    inner = ()
                elif node==0:
                    inner = tuple(a for a,b in links)
                else:
                    inner = (links[node-1][1],)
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
        self.cost["launch"] = 9*HEADER.size
        return self

    def load(self,version,p):
        start = perf_counter_ns()
        sent = []
        for node,s in enumerate(self.sockets):
            raw = model_bytes(p,node)
            sent.append(transmit(s,version,0,MODEL,node,0,raw))
        for node,s in enumerate(self.sockets):
            *_,body = receive(s,node,version=version,seq=0,kinds=(READY,),n=0)
            check(body==b"","ready")
        self.version = version
        self.seq = [0]*9
        self.clock[str(version)] = perf_counter_ns()-start
        self.cost[str(version)] = dict(central=sent[-1]+HEADER.size,
                                       distributed=sum(sent[:8])+8*HEADER.size)

    def request(self,x,mode):
        check(mode in CLIENT_MODES and x.dtype==np.float32 and x.shape[1]==320,"mode")
        n = len(x)
        check(0<n<=512 and (mode!=COMPRESSED or n>1) and (mode!=SINGLE or n==1),"input")
        check(self.version>0,"model")
        start = perf_counter_ns()
        central = mode==CENTRAL
        root = STANDALONE if central else 0
        nodes = (root,) if central else range(8)
        sent = 0
        for node in nodes:
            vector = x if central else x[:,node::8]
            raw = vector.astype("<f4",copy=False).tobytes()
            self.seq[node] += 1
            sent += transmit(self.sockets[node],self.version,self.seq[node],mode,node,n,raw)
        *_,body = receive(self.sockets[root],root,version=self.version,seq=self.seq[root],
                          kinds=(STATUS,),n=n)
        frames,asks,responses = COUNTERS.unpack(body[:COUNTERS.size])
        wire = body[COUNTERS.size:]
        status = status_read(wire,n)
        elapsed = perf_counter_ns()-start
        check(sent==1280*n+len(nodes)*HEADER.size,"ingress")
        inner = asks+responses+len(wire)
        if mode==CENTRAL:
            check((frames,asks,responses)==(0,0,0),"central")
        elif mode==FULL:
            check((frames,asks,responses)==(7,0,280*n),"full")
        else:
            check(frames in (21,35,49) and inner<=(40 if mode==SINGLE else 35)*n,"compressed")
        framing = (len(nodes)+1+frames)*HEADER.size
        total = sent+HEADER.size+len(body)+frames*HEADER.size+asks+responses
        check(total==1280*n+framing+inner+COUNTERS.size,"total")
        return status,dict(steps=n,ingress=1280*n,status=len(wire),inner=inner,
                           requests=asks,responses=responses,metadata=framing,
                           counters=COUNTERS.size,total=total),elapsed

    def close(self):
        for s in self.sockets:
            s.close()
        for proc in self.children:
            if proc.is_alive():
                proc.terminate()
            proc.join(5)
            if proc.is_alive():
                proc.kill()
                proc.join()

    def __exit__(self,ty,value,tb):
        start = perf_counter_ns()
        try:
            if ty is None:
                for node,s in enumerate(self.sockets):
                    transmit(s,self.version,self.seq[node]+1,STOP,node,0)
                for node,s in enumerate(self.sockets):
                    *_,body = receive(s,node,version=self.version,seq=self.seq[node]+1,kinds=(BYE,),n=0)
                    check(body==b"","shutdown")
                for proc in self.children:
                    proc.join(TIMEOUT)
                    check(proc.exitcode==0,"worker exit")
                self.cost["shutdown"] = 18*HEADER.size
        finally:
            self.close()
        self.clock["shutdown_ns"] = perf_counter_ns()-start
