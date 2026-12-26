import os,socket
from collections import Counter
from datetime import timedelta
from heapq import heappop,heappush
from time import process_time_ns
from ..direct_bit_pipe.channel import Channels,exact,TICK,DRAIN,FINISH,OPEN,CLOSED
from ..direct_repeated.study import check,IDS,bit
from .codec import pack,unpack,size


INLINE = (b"\x88",b"\x89")
ASSIGN = (b"\x00",b"\x01")


def worker(sock,teacher,batch,dates,tasks,lag):
    start = process_time_ns()
    tick = last = -1
    drained = False
    pending,heap = [],[]
    sock.sendall(OPEN)

    def issue(subscribe):
        nonlocal last
        check(last<tick and 0<=tick<len(dates),"assignment ordinal")
        last = tick
        if subscribe:
            pending.append(tick)
            if lag is not None:
                heappush(heap,(dates[tick][4][teacher]+timedelta(seconds=lag),tick))

    while True:
        header = exact(sock,1)
        if header==FINISH:
            check(drained,"unfinished")
            sock.sendall(CLOSED+(process_time_ns()-start).to_bytes(8,"big"))
            return
        check(not drained,"after drain")
        if header in ASSIGN:
            issue(ASSIGN.index(header))
            continue
        if header==DRAIN:
            check(tick+1==len(dates),"drain")
            drained = True
        else:
            check(header==TICK or header in INLINE,"clock")
            tick += 1
            check(tick<len(dates),"extra tick")
        ended = set()
        while heap and (drained or heap[0][0]<=dates[tick][0]):
            _,seq = heappop(heap)
            ended.add(seq)
        items = []
        for j,seq in enumerate(pending):
            if seq in ended:
                key,trial = dates[seq][1:3]
                items.append((j,bit(tasks[key][teacher][trial])))
        check(len(items)==len(ended),"ready")
        raw = pack(len(pending),items,batch)
        pending = [s for s in pending if s not in ended]
        if header in INLINE:
            issue(INLINE.index(header))
        sock.sendall(raw)


class Wire(Channels):
    def __init__(self,batch,dates,tasks,lag):
        self.batch = batch
        self.frames,self.sizes = Counter(),Counter()
        self.children = []
        self.links = [socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM) for _ in IDS]
        for a,b in self.links:
            a.settimeout(15)
            b.settimeout(15)
        for i in IDS:
            pid = os.fork()
            if pid==0:
                try:
                    for j,(a,b) in enumerate(self.links):
                        a.close()
                        if i!=j:
                            b.close()
                    worker(self.links[i][1],i,batch,dates,tasks,lag)
                    self.links[i][1].close()
                except BaseException:
                    os._exit(1)
                os._exit(0)
            self.children.append(pid)
        self.io = [a for a,b in self.links]
        for a,b in self.links:
            b.close()

    def pulse(self,pending,teacher=None,subscribe=None,drain=False):
        for i in IDS:
            code = DRAIN if drain else INLINE[subscribe] if i==teacher else TICK
            self.send(i,"drain" if drain else "inline" if i==teacher else "clock",code)
        answers = []
        for i,sock in enumerate(self.io):
            n = len(pending[i])
            if self.batch:
                first = exact(sock,1)
                raw = first+exact(sock,size(n,first[0]))
            else:
                raw = bytearray()
                while True:
                    code = exact(sock,1)[0]
                    raw.append(code)
                    if code==255:
                        break
                    if code==254:
                        raw.extend(exact(sock,1))
                    check(len(raw)<=2*n,"too many results")
            items = unpack(n,raw,self.batch)
            for pos,z in items:
                answers.append((pending[i][pos],z))
            for pos,z in reversed(items):
                pending[i].pop(pos)
            self.add("in_batch" if self.batch else "in_rank",len(raw))
        return sorted(answers)
