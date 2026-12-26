"""Trusted controller with separate prediction, billing, confirmation and audit barriers."""
from collections import Counter
import multiprocessing
from time import perf_counter_ns

from ..direct_projection.rectangles import METHODS
from ..direct_socket.client import Cluster as Base
from ..direct_socket.wire import COMMITTED,DUMP,PROOF,receipt
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,SCHEDULE,WAVES,feedback
from ..model import check
from ..sparse_ingress.codec import encode
from ..transport.client import pair
from ..transport.frames import HEADER,HELLO,receive,transmit
from .protocol import COST,STATS,TIMES,schedule
from .worker import worker


def validate(proofs,expected,method):
    check(len(proofs)==8,"all diagnostics")
    calls,clocks = Counter(),Counter()
    for node,data in enumerate(proofs):
        values = STATS.unpack_from(data)
        counts = dict(zip(COST,values[:len(COST)],strict=True))
        times = dict(zip(TIMES,values[len(COST):],strict=True))
        calls.update(counts)
        clocks.update(times)
        if method in ("inline","c"):
            check(counts["forward"]==counts["backward"]==1 and counts["local_bytes"]>0 and
                  not counts["forward_fallback"] and not counts["backward_fallback"],"native")
        else:
            check(not any(counts.values()) and times["native"]==0,"integer")
        links = expected.links if not node else [expected.links[node-1]]
        check(data[STATS.size:]==b"".join(links)+expected.models[node],"transcript and models")
    return dict(calls),dict(clocks)


class Cluster(Base):
    def __enter__(self):
        tick = perf_counter_ns()
        ctx = multiprocessing.get_context("spawn")
        links = [pair() for _ in range(7)]
        try:
            for node in range(8):
                handle,child = pair()
                self.sockets.append(handle)
                peers = tuple(a for a,b in links) if not node else (links[node-1][1],)
                proc = ctx.Process(target=worker,args=(child,node,peers,self.records))
                try:
                    proc.start()
                    self.children.append(proc)
                finally:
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
        self.clock["launch_ns"] = perf_counter_ns()-tick
        self.cost["launch"] = 8*HEADER.size
        return self

    def wave(self,blocks,phase,before,method,expected):
        check(len(blocks)==8 and phase==self.version%WAVES,"stream")
        start = perf_counter_ns()
        self.version += 1
        version = self.version
        config = CONFIG.pack(METHODS.index(method),phase)
        requests = [config+encode(x) for x,_,_ in blocks]
        packed = perf_counter_ns()
        features = 0
        for node,sock in enumerate(self.sockets):
            features += transmit(sock,version,0,ASK,node,len(blocks[node][0]),requests[node])
        sent = perf_counter_ns()
        answers = [receive(sock,node,version=version,seq=0,kinds=(ANSWER,),n=len(blocks[node][0]))[-1]
                   for node,sock in enumerate(self.sockets)]
        predicted = perf_counter_ns()
        check(answers==expected.answers,"old prediction")
        # Price and schedule fresh rows only after receiving all pre-label answers.
        bill,pricing = schedule(blocks,phase+1,before)
        check(bill==expected.ledger,"natural schedule")
        paid = perf_counter_ns()
        labels = 0
        for node,sock in enumerate(self.sockets):
            y = blocks[node][1]
            labels += transmit(sock,version,1,FEED,node,len(y),feedback(y,bill[5]))
        delivered = perf_counter_ns()
        *_,msg = receive(self.sockets[0],0,version=version,seq=1,kinds=(COMMITTED,),n=1)
        receipt(msg,expected.take)
        ready = perf_counter_ns()
        request = 0
        for node,sock in enumerate(self.sockets):
            request += transmit(sock,version,2,DUMP,node,0)
        proofs = [receive(sock,node,version=version,seq=2,kinds=(PROOF,),n=1)[-1]
                  for node,sock in enumerate(self.sockets)]
        received = perf_counter_ns()
        cost,workers = validate(proofs,expected,method)
        self.seq = [2]*8
        end = perf_counter_ns()
        check(sum(expected.charged.values())==bill[2],"training debit")
        frames = dict(features=features-8*CONFIG.size,configuration=8*CONFIG.size,
                      answers=sum(HEADER.size+len(raw) for raw in answers),feedback=labels-SCHEDULE,
                      training=bill[2],confirmation=HEADER.size+len(msg),
                      audit=request+sum(HEADER.size+len(raw) for raw in proofs))
        frames["total"] = sum(frames.values())
        times = dict(pack=packed-start,features=sent-packed,wait_predictions=predicted-sent,
                     predicted=predicted-start,credit=pricing,quote=paid-predicted-pricing,
                     feedback=delivered-paid,wait_update=ready-delivered,update=ready-paid,
                     confirmed=ready-start,audit=received-ready,verify=end-received,total=end-start)
        return bill[3],frames,cost,times,workers
