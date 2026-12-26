"""Send every slice straight from the source to the owner, including the root."""
import multiprocessing
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..reduction.range.decision.refine.budget.protocol import status_read
from ..transport.client import Cluster as Prior,pair
from ..transport.frames import (
    CENTRAL,CLIENT_MODES,COMPRESSED,COUNTERS,FULL,HEADER,HELLO,SINGLE,STANDALONE,
    STATUS,receive,transmit)
from .actors import SPARSE,worker
from .codec import encode


class Cluster(Prior):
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

    def request(self,x,mode,sparse):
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
            raw = encode(vector) if sparse else vector.astype("<f4",copy=False).tobytes()
            self.seq[node] += 1
            kind = mode|SPARSE if sparse else mode
            sent += transmit(self.sockets[node],self.version,self.seq[node],kind,node,n,raw)
        *_,body = receive(self.sockets[root],root,version=self.version,seq=self.seq[root],
                          kinds=(STATUS,),n=n)
        frames,asks,responses = COUNTERS.unpack(body[:COUNTERS.size])
        wire = body[COUNTERS.size:]
        status = status_read(wire,n)
        elapsed = perf_counter_ns()-start
        ingress = sent-len(nodes)*HEADER.size
        check(48*n<=ingress<=1072*n if sparse else ingress==1280*n,"ingress")
        inner = asks+responses+len(wire)
        if mode==CENTRAL:
            check((frames,asks,responses)==(0,0,0),"central")
        elif mode==FULL:
            check((frames,asks,responses)==(7,0,280*n),"full")
        else:
            check(frames in (21,49,63) and inner<=(40 if mode==SINGLE else 35)*n,"split")
        framing = (len(nodes)+1+frames)*HEADER.size
        total = sent+HEADER.size+len(body)+frames*HEADER.size+asks+responses
        check(total==ingress+framing+inner+COUNTERS.size,"total")
        return status,dict(steps=n,ingress=ingress,status=len(wire),inner=inner,
                           requests=asks,responses=responses,metadata=framing,
                           counters=COUNTERS.size,total=total),elapsed
