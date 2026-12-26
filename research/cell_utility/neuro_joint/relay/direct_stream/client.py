"""Issue a wave's prediction requests before computing its label-dependent credit."""
import multiprocessing
from time import perf_counter_ns

from ..direct_socket.client import Cluster as Base,validate
from ..direct_socket.wire import COMMITTED,DUMP,METHODS,PROOF,TERMINAL,receipt
from ..model import check
from ..sparse_ingress.codec import encode
from ..transport.client import pair
from ..transport.frames import HEADER,HELLO,receive,transmit
from .protocol import ANSWER,ASK,CONFIG,FEED,ROUND,SCHEDULE,WAVES,feedback,schedule
from .worker import worker


class Cluster(Base):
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

    def wave(self,blocks,phase,before,method,expected):
        check(len(blocks)==8 and phase==self.version%WAVES,"stream phase")
        start = perf_counter_ns()
        self.version += 1
        version = self.version
        config = CONFIG.pack(METHODS.index(method),phase)
        requests = [config+encode(x) for x,_,_ in blocks]
        packed = perf_counter_ns()
        ingress = 0
        for node,sock in enumerate(self.sockets):
            ingress += transmit(sock,version,0,ASK,node,len(blocks[node][0]),requests[node])
        sent = perf_counter_ns()
        answers = [receive(sock,node,version=version,seq=0,kinds=(ANSWER,),n=len(blocks[node][0]))[-1]
                   for node,sock in enumerate(self.sockets)]
        predicted = perf_counter_ns()
        check(answers==expected.prediction,"prediction mismatch")
        # The prediction barrier precedes any label-dependent scheduling.
        bill = schedule(before,blocks)
        check(bill==expected.bill,"credit")
        count = bill["count"]
        paid = perf_counter_ns()
        labels = 0
        for node,sock in enumerate(self.sockets):
            y = blocks[node][1]
            labels += transmit(sock,version,1,FEED,node,len(y),feedback(y,count))
        delivered = perf_counter_ns()
        *_,raw = receive(self.sockets[0],0,version=version,seq=1,kinds=(COMMITTED,),n=1)
        receipt(raw,expected.training.state[count-1] if count else 0)
        ready = perf_counter_ns()
        request = 0
        for node,sock in enumerate(self.sockets):
            request += transmit(sock,version,2,DUMP,node,0)
        proofs = [receive(sock,node,version=version,seq=2,kinds=(PROOF,),n=1)[-1]
                  for node,sock in enumerate(self.sockets)]
        received = perf_counter_ns()
        costs,workers = validate(proofs,expected.training,method)
        self.seq = [2]*8
        end = perf_counter_ns()
        frames = dict(features=ingress-8*CONFIG.size,configuration=8*CONFIG.size,
                      answers=sum(HEADER.size+len(q) for q in answers),schedule=SCHEDULE,
                      feedback=labels-SCHEDULE,training=ROUND*count,terminal=TERMINAL if count else 0,
                      confirmation=HEADER.size+1,audit=request+sum(HEADER.size+len(q) for q in proofs))
        frames["total"] = sum(frames.values())
        check(sum(expected.training.paid.values())+SCHEDULE==bill["spent"],"charged")
        record = dict(usage=costs,frames=frames,bill=bill,by_operation=expected.training.paid)
        times = dict(pack=packed-start,features=sent-packed,wait_predictions=predicted-sent,
                     predicted=predicted-start,credit=paid-predicted,feedback=delivered-paid,
                     wait_update=ready-delivered,update=ready-paid,confirmed=ready-start,
                     audit=received-ready,verify=end-received,total=end-start,workers=workers)
        return record,times
