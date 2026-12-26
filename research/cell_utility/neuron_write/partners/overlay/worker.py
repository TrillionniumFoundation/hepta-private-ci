"""One process per library. Each directed data pipe has one writer and one reader."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from time import process_time_ns
from ...directory.routing import ACK,REG,REQ,entry,EMPTY,need,request,resolve,serve
from .topology import Scheme,SIZE
from .book import register,Book

PRIMARY = "short24"


def send(outbound,queues):
    for j,pipe in outbound.items():
        for data in queues.get(j,()):
            pipe.send_bytes(data)
        # Empty frames coordinate phase boundaries only. Count separately.
        pipe.send_bytes(b"")


class Vertex:
    def __init__(self,i,inbound,outbound):
        self.i,self.inbound,self.outbound = i,inbound,outbound
        self.scheme = Scheme("four")
        need(set(outbound)==set(self.scheme.g[i]))
        self.executor = ThreadPoolExecutor(max_workers=1)

    def step(self,queues,kind):
        for j,frames in queues.items():
            need(j in self.outbound and all(frames))
            self.used.add(j)
            self.sent[kind] += sum(map(len,frames))
            self.count[kind] += len(frames)
        job = self.executor.submit(send,self.outbound,queues)
        inbox = []
        for j,pipe in self.inbound.items():
            while True:
                packet = pipe.recv_bytes()
                if not packet:
                    self.delimiters += 1
                    break
                self.received[kind] += len(packet)
                inbox.append((j,packet))
        job.result()
        return inbox

    def broadcast(self,own):
        index = {self.i:own}
        flow = [own]
        for _ in range(3):
            queues = defaultdict(list)
            for packet in flow:
                owner = REG.unpack_from(packet)[1]
                for neighbor in self.scheme.children[owner][self.i]:
                    queues[neighbor].append(packet)
            flow = []
            for j,packet in self.step(queues,"registration"):
                owner = REG.unpack_from(packet)[1]
                need(owner not in index and self.scheme.paths[owner][self.i][-1]==(j,self.i))
                index[owner] = packet
                flow.append(packet)
        need(len(index)==SIZE)
        return Book(PRIMARY,list(index.values()),self.version)

    def forward(self,packets,reply):
        delivered = []
        kind = "answer" if reply else "query"
        def target(buf):
            return (ACK if reply else REQ).unpack_from(buf)[1 if reply else 2]
        for _ in range(3):
            queues = defaultdict(list)
            for p in packets:
                dst = target(p)
                need(dst!=self.i and dst<SIZE)
                j = self.scheme.paths[self.i][dst][0][1]
                queues[j].append(p)
            packets = []
            for origin,p in self.step(queues,kind):
                dst = target(p)
                need(self.scheme.paths[origin][dst][0]==(origin,self.i))
                (delivered if dst==self.i else packets).append(p)
        need(not packets)
        return delivered

    def run(self,v,gate,tasks):
        start = process_time_ns()
        self.sent,self.received,self.count = Counter(),Counter(),Counter()
        self.used = set()
        self.delimiters = 0
        self.version = v
        idx = self.broadcast(register(PRIMARY,self.i,v,gate))
        requests,plans,mine = [],{},{}
        for q,text in tasks:
            need(q not in plans)
            plans[q] = dict.fromkeys(sorted(idx.query(self.i,text)),v)
            mine[q] = entry(gate,self.i,text)
            for j in plans[q]:
                requests.append(request(q,self.i,j,v,text.encode()))
        arrived = self.forward(requests,False)
        responses = [serve(p,{self.i:(v,gate)}) for p in arrived]
        replies = defaultdict(list)
        for p in self.forward(responses,True):
            q = ACK.unpack(p)[0]
            need(q in plans)
            replies[q].append(p)
        rows = {}
        for q,plan in plans.items():
            need(len(replies[q])==len(plan))
            hits = resolve(q,self.i,plan,replies[q])
            if mine[q]!=EMPTY:
                hits[self.i] = mine[q]
            rows[q] = hits
        return dict(sent=self.sent,received=self.received,count=self.count,used=len(self.used),
                    delimiters=self.delimiters,rows=rows,cpu_ns=process_time_ns()-start,
                    logical=len(set(j for z in plans.values() for j in z)),requests=len(requests))


def worker(i,command,inbound,outbound):
    v = Vertex(i,inbound,outbound)
    try:
        command.send(i)
        while True:
            args = command.recv()
            if args is None:
                return
            command.send(v.run(*args))
    finally:
        v.executor.shutdown()
        for conn in [*inbound.values(),*outbound.values(),command]:
            conn.close()
