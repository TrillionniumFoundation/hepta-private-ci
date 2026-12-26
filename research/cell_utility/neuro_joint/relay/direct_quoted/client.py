"""Trusted controller with separate prediction, billing, confirmation and audit barriers."""
import multiprocessing
from time import perf_counter_ns

from ..direct_process.client import validate as validate_base
from ..direct_socket.client import Cluster as Base
from ..direct_socket.wire import COMMITTED,DUMP,PROOF,receipt
from ..direct_stream.protocol import ANSWER,ASK,CONFIG,FEED,SCHEDULE,WAVES,feedback
from ..model import check
from ..sparse_ingress.codec import encode
from ..transport.client import pair
from ..transport.frames import HEADER,HELLO,receive,transmit
from ..direct_process.protocol import schedule
from .stream import ARMS,EXTRA,ROOT
from .worker import worker


def validate(proofs,expected,method,mode,before):
    old,local,fresh = expected
    clean = []
    total = cpu = peak = 0
    for node,raw in enumerate(proofs):
        elapsed,used,credit = EXTRA.unpack_from(raw)
        if node and mode=="peer":
            check(credit==fresh[node-1] and elapsed>0,"actual peer declaration")
            total += elapsed
            peak = max(peak,elapsed)
            cpu += used
        else:
            check(not (elapsed or used or credit),"pricing owner")
        raw = raw[EXTRA.size:]
        if not node:
            data = raw[:ROOT.size]
            if mode=="peer":
                wanted = ROOT.pack(*fresh,local["charged"],local["balance"],local["exposure"])
                check(data==wanted and before==local["before"],"actual root quotes and charge")
            else:
                check(data==bytes(ROOT.size),"client pricing")
            raw = raw[ROOT.size:]
        clean.append(raw)
    calls,clock = validate_base(clean,old,method)
    clock.update(quote=total,quote_peak=peak,quote_cpu=cpu,cpu_inclusive=clock["training_cpu"]+cpu)
    return calls,clock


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

    def wave(self,blocks,phase,before,arm,expected):
        mode,method = arm
        base,local,_ = expected
        check(len(blocks)==8 and phase==self.version%WAVES,"stream")
        start = perf_counter_ns()
        self.version += 1
        version = self.version
        config = CONFIG.pack(ARMS.index(arm),phase)
        requests = [config+encode(x) for x,_,_ in blocks]
        packed = perf_counter_ns()
        features = 0
        for node,sock in enumerate(self.sockets):
            features += transmit(sock,version,0,ASK,node,len(blocks[node][0]),requests[node])
        sent = perf_counter_ns()
        answers = [receive(sock,node,version=version,seq=0,kinds=(ANSWER,),n=len(blocks[node][0]))[-1]
                   for node,sock in enumerate(self.sockets)]
        predicted = perf_counter_ns()
        check(answers==base.answers,"old prediction")
        # Price and schedule fresh rows only after receiving all pre-label answers.
        pricing = 0
        if mode=="client":
            bill,pricing = schedule(blocks,phase+1,before)
            check(bill==base.ledger,"natural schedule")
        paid = perf_counter_ns()
        labels = 0
        for node,sock in enumerate(self.sockets):
            y = blocks[node][1]
            raw = feedback(y,bill[5]) if mode=="client" else feedback(y,0)[1:]
            labels += transmit(sock,version,1,FEED,node,len(y),raw)
        delivered = perf_counter_ns()
        *_,msg = receive(self.sockets[0],0,version=version,seq=1,kinds=(COMMITTED,),n=1)
        receipt(msg,base.take)
        ready = perf_counter_ns()
        request = 0
        for node,sock in enumerate(self.sockets):
            request += transmit(sock,version,2,DUMP,node,0)
        proofs = [receive(sock,node,version=version,seq=2,kinds=(PROOF,),n=1)[-1]
                  for node,sock in enumerate(self.sockets)]
        received = perf_counter_ns()
        cost,workers = validate(proofs,expected,method,mode,before)
        self.seq = [2]*8
        end = perf_counter_ns()
        offset = SCHEDULE if mode=="client" else 0
        debit = bill[2] if offset else local["charged"]
        balance = bill[3] if offset else local["balance"]
        check(sum(base.charged.values())-SCHEDULE+offset==debit,"training debit")
        frames = dict(features=features-8*CONFIG.size,configuration=8*CONFIG.size,
                      answers=sum(HEADER.size+len(raw) for raw in answers),feedback=labels-offset,
                      training=debit,confirmation=HEADER.size+len(msg),
                      audit=request+sum(HEADER.size+len(raw) for raw in proofs))
        frames["total"] = sum(frames.values())
        times = dict(pack=packed-start,features=sent-packed,wait_predictions=predicted-sent,
                     predicted=predicted-start,credit=pricing,quote=paid-predicted-pricing,
                     feedback=delivered-paid,wait_update=ready-delivered,update=ready-paid,
                     confirmed=ready-start,audit=received-ready,verify=end-received,total=end-start)
        return balance,frames,cost,times,workers
