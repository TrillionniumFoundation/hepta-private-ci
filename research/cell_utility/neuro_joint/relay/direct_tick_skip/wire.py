import os,socket
from collections import Counter
from datetime import timedelta
from heapq import heappop,heappush
from time import process_time_ns
from ..direct_bit_pipe.channel import Channels,exact,OPEN,CLOSED
from ..direct_repeated.study import check,IDS,bit
from ..direct_tick_fold.codec import pack,unpack,size
from .code import POLL,PLAIN,REPORT,DRAIN,TERMINATE,encode,decode


def worker(sock,teacher,dates,tasks,lag):
    start = process_time_ns()
    sock.sendall(OPEN)
    last = tick = -1
    pending,heap = [],[]
    drained = False
    while True:
        head = exact(sock,1)
        if head==TERMINATE:
            check(not pending or drained,"outstanding")
            sock.sendall(CLOSED+(process_time_ns()-start).to_bytes(8,"big"))
            return
        check(not drained,"after terminal")
        if head==DRAIN:
            drained = True
        else:
            cmd = head+exact(sock,1) if head[0]>=210 else head
            tick,kind = decode(tick,cmd)
            check(tick<len(dates),"clock")
            if kind!=POLL:
                check(last<tick,"duplicate")
                last = tick
                if kind==REPORT:
                    pending.append(tick)
                    if lag is not None:
                        heappush(heap,(dates[tick][4][teacher]+timedelta(seconds=lag),tick))
                continue
        ended = set()
        while heap and (drained or heap[0][0]<=dates[tick][0]):
            _,seq = heappop(heap)
            ended.add(seq)
        answers = []
        for pos,seq in enumerate(pending):
            if seq in ended:
                k,t = dates[seq][1:3]
                answers.append((pos,bit(tasks[k][teacher][t])))
        check(len(ended)==len(answers),"unmatched")
        payload = pack(len(pending),answers,True)
        pending = [s for s in pending if s not in ended]
        sock.sendall(payload)


class Wire(Channels):
    def __init__(self,dates,tasks,lag):
        self.prev = [-1]*3
        self.escapes = 0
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
                    worker(self.links[i][1],i,dates,tasks,lag)
                    self.links[i][1].close()
                except BaseException:
                    os._exit(1)
                os._exit(0)
            self.children.append(pid)
        self.io = [a for a,b in self.links]
        for a,b in self.links:
            b.close()

    def command(self,i,tick,kind):
        data = encode(self.prev[i],tick,kind)
        self.prev[i] = tick
        self.escapes += int(len(data)==2)
        self.send(i,"poll" if kind==POLL else "assign",data)

    def fetch(self,peers,tick,pending):
        for i in peers:
            check(pending[i],"empty poll")
            if tick is None:
                self.send(i,"drain",DRAIN)
            else:
                self.command(i,tick,POLL)
        replies = []
        for i in peers:
            n = len(pending[i])
            count = exact(self.io[i],1)
            raw = count+exact(self.io[i],size(n,count[0]))
            self.add("in_drain" if tick is None else "in_batch",len(raw))
            items = unpack(n,raw,True)
            for pos,z in items:
                replies.append((pending[i][pos],z))
            for pos,_ in reversed(items):
                pending[i].pop(pos)
        return sorted(replies)

    def shutdown(self):
        for i in IDS:
            self.send(i,"finish",TERMINATE)
        total = 0
        for i in IDS:
            raw = self.read(i,"done_cpu",9)
            check(raw[:1]==CLOSED,"shutdown")
            total += int.from_bytes(raw[1:],"big")
        return total
