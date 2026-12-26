"""Prove each endpoint used the successor in its last installed model."""
from collections import Counter
from itertools import combinations
import multiprocessing
from time import perf_counter_ns,process_time_ns

from ..direct_process.protocol import BILL
from ..direct_shrink.schedule import roster
from ..direct_socket.client import Cluster as Base
from ..direct_socket.wire import COMMITTED,DUMP,PROOF,receipt
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,WAVES,feedback
from ..model import check
from ..sparse_ingress.codec import encode
from ..transport.client import pair
from ..transport.frames import HEADER,HELLO,receive,transmit
from .protocol import ARMS,CLOCK,COST,TIMES
from .worker import worker


def validate(proofs,expected):
    calls,clock = Counter(),Counter()
    prior = roster(expected.root)
    check(len(proofs)==8,"diagnostics")
    charge = 0
    for owner,data in enumerate(proofs):
        values = CLOCK.unpack_from(data)
        counts = dict(zip(COST,values[:len(COST)],strict=True))
        times = dict(zip(TIMES,values[len(COST):],strict=True))
        check(counts["forward"]==counts["backward"]==1 and counts["local_bytes"]>0
              and not counts["forward_fallback"] and not counts["backward_fallback"],"projection")
        check(times["cpu"]>=times["price_cpu"]>0 and times["native"]>0,"timers")
        calls.update(counts)
        clock.update(times)
        clock["owner"+str(owner)] += times["cpu"]
        slot = prior.index(owner)
        links = expected.links if not slot else [expected.links[slot-1]]
        payload = expected.declared+b"".join(links)+expected.models[owner]
        check(data[CLOCK.size:]==payload,"role, messages and installed model")
        # Each descriptor was made from actual read/write lengths by this endpoint.
        begin = CLOCK.size+len(expected.declared)
        for i in range(len(links)):
            charge += sum(BILL.unpack_from(data,begin+i*BILL.size)[:5])
    check(charge==2*sum(expected.bill.values()),"two live sides")
    return dict(calls),dict(clock)


def open_links(n):
    result = {}
    start = perf_counter_ns()
    try:
        for edge in list(combinations(range(8),2))[:n]:
            result[edge] = pair()
    except BaseException:
        for a,b in result.values():
            a.close()
            b.close()
        raise
    return result,perf_counter_ns()-start


class Cluster(Base):
    def __enter__(self):
        # Same host, raw seven-pair construction only, without spawning a second cluster.
        control,self.clock["seven_ns"] = open_links(7)
        for a,b in control.values():
            a.close()
            b.close()
        begin = perf_counter_ns()
        ctx = multiprocessing.get_context("spawn")
        links,self.clock["mesh_ns"] = open_links(28)
        self.clock["client_pairs_ns"] = 0
        try:
            for owner in range(8):
                t = perf_counter_ns()
                child,handle = pair()
                self.clock["client_pairs_ns"] += perf_counter_ns()-t
                self.sockets.append(handle)
                peers = {b:left for (a,b),(left,right) in links.items() if a==owner}
                peers.update({a:right for (a,b),(left,right) in links.items() if b==owner})
                check(len(peers)==7,"mesh")
                proc = ctx.Process(target=worker,args=(child,owner,peers,self.records))
                try:
                    proc.start()
                    self.children.append(proc)
                finally:
                    child.close()
                for sock in peers.values():
                    sock.close()
            for i,sock in enumerate(self.sockets):
                *_,raw = receive(sock,i,version=0,seq=0,kinds=(HELLO,),n=0)
                check(not raw,"ready")
        except BaseException:
            self.close()
            raise
        finally:
            for a,b in links.values():
                a.close()
                b.close()
        self.cost["launch"] = 8*HEADER.size
        self.clock["launch_ns"] = perf_counter_ns()-begin
        return self

    def wave(self,blocks,phase,arm,first,expected):
        check(len(blocks)==8 and phase==self.version%WAVES,"stream")
        cpu = process_time_ns()
        begin = perf_counter_ns()
        self.version += 1
        version = self.version
        start = bytes([first]) if phase==0 else b""
        head = CONFIG.pack(ARMS.index(arm),phase)+start
        features = [head+encode(x) for x,_,_ in blocks]
        packed = perf_counter_ns()
        sent_bytes = sum(transmit(sock,version,0,ASK,i,len(blocks[i][0]),features[i])
                         for i,sock in enumerate(self.sockets))
        sent = perf_counter_ns()
        answers = [receive(sock,i,version=version,seq=0,kinds=(ANSWER,),n=len(blocks[i][0]))[-1]
                   for i,sock in enumerate(self.sockets)]
        predicted = perf_counter_ns()
        check(answers==expected.answers,"pre-label answer")
        lengths = 0
        for i,sock in enumerate(self.sockets):
            y = blocks[i][1]
            lengths += transmit(sock,version,1,FEED,i,len(y),feedback(y,0)[1:])
        delivered = perf_counter_ns()
        root = expected.root
        *_,response = receive(self.sockets[root],root,version=version,seq=1,kinds=(COMMITTED,),n=1)
        receipt(response,expected.take)
        confirmed = perf_counter_ns()
        before_audit = process_time_ns()
        ask = sum(transmit(sock,version,2,DUMP,i,0) for i,sock in enumerate(self.sockets))
        proofs = [receive(sock,i,version=version,seq=2,kinds=(PROOF,),n=1)[-1]
                  for i,sock in enumerate(self.sockets)]
        received = perf_counter_ns()
        usage,workers = validate(proofs,expected)
        self.seq = [2]*8
        finished = perf_counter_ns()
        clocks = dict(pack=packed-begin,send=sent-packed,predictions=predicted-begin,
                      feedback=delivered-predicted,wait=confirmed-delivered,update=confirmed-predicted,
                      confirmed=confirmed-begin,audit=received-confirmed,validate=finished-received,
                      total=finished-begin,cpu=before_audit-cpu,audit_cpu=process_time_ns()-before_audit)
        frames = dict(features=sent_bytes-8*len(head),configuration=8*CONFIG.size,initial=8*len(start),
                      answers=sum(HEADER.size+len(v) for v in answers),feedback=lengths,
                      training=sum(expected.bill.values()),confirmation=HEADER.size+len(response),
                      audit=ask+sum(HEADER.size+len(v) for v in proofs))
        frames["total"] = sum(frames.values())
        return frames,usage,clocks,workers
