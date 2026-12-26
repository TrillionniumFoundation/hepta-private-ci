"""Application-level messages for an isolated four-process simulation."""
from collections import Counter
from datetime import timedelta
from heapq import heappush,heappop
import os,socket
from time import process_time_ns,perf_counter_ns
from ..direct_repeated.study import check,bit,IDS
from ..direct_queue.state import announce,confirm


TICK,DRAIN,FINISH,ACK,OPEN,CLOSED = b"\x80",b"\x81",b"\x82",b"\xff",b"\xfe",b"\xfd"
MODES = ("push","stop","known","ready","counter_sync","counter")


def exact(s,n):
    data = bytearray()
    while len(data)<n:
        block = s.recv(n-len(data))
        if not block:
            raise EOFError("incomplete response")
        data.extend(block)
    return bytes(data)


def packet(seq,i,subscribe):
    code = int.from_bytes(announce(seq,i),"big")
    check(code<8192,"slot")
    return (2*code+int(subscribe)).to_bytes(2,"big")


def query(seq,i):
    code = int.from_bytes(announce(seq,i),"big")
    check(code<8192,"slot")
    return (16384+code).to_bytes(2,"big")


def worker(s,i,mode,dates,tasks,lag):
    start = process_time_ns()
    s.sendall(OPEN)
    tick = last = -1
    drained = False
    pending,waiting,returned = [],{},set()
    while True:
        head = exact(s,1)
        if head==FINISH:
            check(drained or mode=="counter","drain first")
            s.sendall(CLOSED+(process_time_ns()-start).to_bytes(8,"big"))
            return
        if head in (TICK,DRAIN):
            check(not drained and mode!="counter","clock")
            if head==DRAIN:
                check(tick==len(dates)-1,"final release")
                drained = True
            else:
                tick += 1
                check(tick<len(dates),"tick")
            while pending and (drained or pending[0][0]<=dates[tick][0]):
                _,seq = heappop(pending)
                key,t = dates[seq][1:3]
                req = announce(seq,i)
                if mode in ("push","stop"):
                    s.sendall(confirm(req,bit(tasks[key][i][t])))
                else:
                    waiting[seq] = (key,t)
                    if mode=="ready":
                        s.sendall(req)
            s.sendall(ACK)
            continue
        check(not drained,"closed")
        code = int.from_bytes(head+exact(s,1),"big")
        if 16384<=code<24576:
            seq,teacher = divmod(code-16384,3)
            check(i==teacher and seq in waiting and seq not in returned,"unknown request")
            key,t = waiting.pop(seq)
            returned.add(seq)
            s.sendall(confirm(announce(seq,i),bit(tasks[key][i][t])))
            continue
        check(code<16384,"message")
        raw,subscribe = divmod(code,2)
        seq,teacher = divmod(raw,3)
        check(i==teacher and last<seq<len(dates) and (mode=="counter" or seq==tick),"assignment")
        check(not subscribe or mode not in ("counter_sync","counter"),"static arm")
        last = seq
        if subscribe and lag is not None:
            heappush(pending,(dates[seq][4][i]+timedelta(seconds=lag),seq))


class Channels:
    def __init__(self,mode,dates,tasks,lag):
        check(mode in MODES,"protocol")
        self.mode = mode
        self.frames = Counter()
        self.sizes = Counter()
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
                    worker(self.links[i][1],i,mode,dates,tasks,lag)
                    self.links[i][1].close()
                except BaseException:
                    os._exit(1)
                os._exit(0)
            self.children.append(pid)
        self.io = [a for a,b in self.links]
        for a,b in self.links:
            b.close()

    def add(self,tag,n):
        self.frames[tag] += 1
        self.sizes[tag] += n

    def send(self,i,tag,payload):
        self.io[i].sendall(payload)
        self.add("out_"+tag,len(payload))

    def read(self,i,tag,n):
        raw = exact(self.io[i],n)
        self.add("in_"+tag,n)
        return raw

    def start(self):
        for i in IDS:
            check(self.read(i,"open",1)==OPEN,"worker init")

    def pulse(self,drain=False):
        answers = []
        for i in IDS:
            self.send(i,"drain" if drain else "tick",DRAIN if drain else TICK)
        for i in IDS:
            while True:
                high = exact(self.io[i],1)
                if high==ACK:
                    self.add("in_marker",1)
                    break
                raw = high+exact(self.io[i],1)
                check(self.mode in ("ready","push","stop"),"unexpected response")
                self.add("in_ready" if self.mode=="ready" else "in_push",2)
                answers.append((i,raw))
        return answers

    def shutdown(self):
        for i in IDS:
            self.send(i,"finish",FINISH)
        total = 0
        for i in IDS:
            raw = self.read(i,"done_cpu",9)
            check(raw[:1]==CLOSED,"terminal")
            total += int.from_bytes(raw[1:],"big")
        return total

    def close(self):
        for s in self.io:
            s.close()
        codes = [os.waitpid(pid,0)[1] for pid in self.children]
        check(codes==[0,0,0],"incomplete worker")
