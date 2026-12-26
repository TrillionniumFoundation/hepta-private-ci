"""Benchmark client. Only socket descriptors, image references and worker identity are inherited."""
from collections import Counter
from hashlib import sha256
import multiprocessing
from time import perf_counter_ns

from ..direct_live.client import Cluster as Base
from ..direct_live.protocol import pack_rows
from ..model import check
from ..transport.client import pair
from ..transport.frames import HEADER,HELLO,receive,transmit
from .wire import COMMITTED,CONFIG,DUMP,METHODS,PROOF,TRAIN,plan,receipt
from .worker import COSTS,STATS,TIMES,worker


def validate(proofs,expected,method):
    cost,clock = Counter(),[]
    for node,raw in enumerate(proofs):
        values = STATS.unpack_from(raw)
        counts = dict(zip(COSTS,values[:len(COSTS)],strict=True))
        timing = dict(zip(TIMES,values[len(COSTS):],strict=True))
        clock.append(timing)
        cost.update(counts)
        if method=="integer":
            check(not any(counts.values()),"arbitrary integer baseline")
        else:
            check(counts["forward"]==3*expected.count and counts["backward"]==expected.count
                  and not counts["forward_fallback"] and not counts["backward_fallback"],
                  "native coverage")
        links = expected.links if node==0 else (expected.links[node-1],)
        check(raw[STATS.size:]==b"".join(links)+expected.state,"installed state and transcript")
    check(len(proofs)==8,"all diagnostics")
    return dict(cost),clock


class Cluster(Base):
    def __init__(self,records):
        super().__init__()
        self.records = records
        self.seq = [0]*8

    def __enter__(self):
        start = perf_counter_ns()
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
        self.clock["launch_ns"] = perf_counter_ns()-start
        self.cost["launch"] = 8*HEADER.size
        return self

    def update(self,rows,cap,method,expected):
        start = perf_counter_ns()
        self.version += 1
        version = self.version
        count,base = plan(cap)
        check(count==expected.count and len(rows)==8,"panel")
        config = CONFIG.pack(METHODS.index(method),cap)
        messages = [config+pack_rows(a[:,1:].astype("<f4"),y.astype("<f4")) for a,y in rows]
        prepared = perf_counter_ns()
        ingress = 0
        for node,sock in enumerate(self.sockets):
            ingress += transmit(sock,version,0,TRAIN,node,len(rows[node][1]),messages[node])
        sent = perf_counter_ns()
        *_,raw = receive(self.sockets[0],0,version=version,seq=0,kinds=(COMMITTED,),n=1)
        receipt(raw,expected.state[count-1])
        ready = perf_counter_ns()
        request = 0
        for node,sock in enumerate(self.sockets):
            request += transmit(sock,version,1,DUMP,node,0)
        proofs = [receive(sock,node,version=version,seq=1,kinds=(PROOF,),n=1)[-1]
                  for node,sock in enumerate(self.sockets)]
        received = perf_counter_ns()
        costs,workers = validate(proofs,expected,method)
        end = perf_counter_ns()
        peer = sum(expected.paid.values())
        size = dict(ingress=ingress,legacy=base,terminal=peer-base,client_confirmation=HEADER.size+1,
                    audit=request+sum(HEADER.size+len(raw) for raw in proofs))
        size["total"] = sum(size.values())
        record = dict(cost=costs,frames=size,steps=count,cap=cap,by_operation=expected.paid,
                      states=sha256(expected.state).hexdigest(),
                      streams=sha256(b"".join(expected.links)).hexdigest())
        times = dict(pack=prepared-start,send=sent-prepared,wait=ready-sent,confirmed=ready-start,
                     audit=received-ready,verify=end-received,total=end-start,workers=workers)
        return record,times
