"""On-demand sender with isolated sessions indexed inside one reliable stream."""
import socket,sys,json
from time import perf_counter_ns,process_time_ns
from struct import pack
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_compose_state.simulator import env
from ..direct_compose_schema.codec import Codec
from ..direct_compose_rank.candidate import frame
from ..direct_compose_loop.wire import BEGIN,END,ACK,DECISION,GET,FIN,difference
from ..direct_compose_loop.worker import reply
from .planner import OPEN
from .wire import Counted


class Active:
    def __init__(self,fetch,size,codec,mode):
        check(0<size<=DECISION,"group count")
        self.size = size
        self.fetch = fetch
        self.codec = codec
        self.mode = mode
        self.seen = set()
        self.states = {}
        self.service = self.encode = self.writes = self.frames = self.receipts = 0

    def apply(self,k,code):
        check(0<=k<self.size,"index")
        if code==OPEN:
            check(k not in self.seen and len(self.states)<32,"activation")
            self.seen.add(k)
            t = process_time_ns()
            c = self.fetch(k)
            self.writes += c.count
            self.states[k] = (c,OPEN)
            body = frame(c,"local")+(pack(">I",len(c.delta)) if c.rows else b"")
            self.service += process_time_ns()-t
            return body
        check(k in self.states,"inactive")
        c,phase = self.states[k]
        if code==GET:
            check(phase==OPEN and c.rows,"state")
            t = process_time_ns()
            body = self.codec.encode(c.delta,self.mode)
            self.encode += process_time_ns()-t
            self.frames += 1
            self.states[k] = (c,GET)
            return body
        if code==ACK:
            check(phase==GET,"receipt")
            self.receipts += 1
            self.states[k] = (c,ACK)
            return b""
        check(DECISION<=code<DECISION+3 and phase!=GET,"decision")
        del self.states[k]
        return b""

    def finish(self):
        check(not self.states and self.frames==self.receipts,"unfinished")
        return dict(service_ns=self.service,encode_ns=self.encode,writes=self.writes,
                    calls=len(self.seen),frames=self.frames,receipts=self.receipts)


def serve(peer,fetch,size,codec):
    reports = []
    while True:
        code = peer.code()
        if code==FIN:
            peer.message(FIN)
            return reports
        check(code==BEGIN,"begin")
        flag = peer.code()
        check(flag<4,"profile")
        batch = Active(fetch,size,codec,("raw","zlib")[flag%2])
        peer.message(ACK)
        before,sent = peer.counts(),peer.sends
        start = process_time_ns()
        last = -1
        while True:
            n = peer.code()
            if n==END:
                break
            if flag>=2:
                check(1<=n<=64,"count")
                body = peer.receive(n*2)
                data = b"".join(batch.apply(k,c) for k,c in zip(body[::2],body[1::2],strict=True))
                if data:
                    peer.send(data)
            else:
                check(last<n,"duplicate")
                last = n
                peer.send(batch.apply(n,OPEN))
                step = peer.code()
                if step==GET:
                    peer.send(batch.apply(n,step))
                    check(peer.code()==ACK,"acknowledgment")
                    batch.apply(n,ACK)
                    step = peer.code()
                check(DECISION<=step<DECISION+3,"selection")
                batch.apply(n,step)
        row = batch.finish()
        row["cpu_ns"] = process_time_ns()-start
        row["counts"] = difference(before,peer.counts())
        row["counts"][1] -= 1
        row["sends"] = peer.sends-sent
        reports.append(row)
        peer.message(END)


def worker(fd,archive,domain,slot):
    t,cpu = perf_counter_ns(),process_time_ns()
    peer = Counted(socket.socket(fileno=int(fd)))
    try:
        data = sys.stdin.buffer.read()
        fixtures = json.loads(data)
        engine = env(archive,domain)
        codec = Codec()
        check(peer.receive(4)==bytes([2,int(slot),int(domain=="retail"),0]),"setup")
        opening = dict(bootstrap=len(data),wall_ns=perf_counter_ns()-t,cpu_ns=process_time_ns()-cpu)
        peer.message(ACK)
        blocks = serve(peer,lambda i:reply(engine,fixtures[i]),len(fixtures),codec)
        return dict(opening=opening,blocks=blocks,total=peer.counts())
    finally:
        peer.peer.close()


if __name__=="__main__":
    print(encoded(worker(*sys.argv[1:])).decode())
