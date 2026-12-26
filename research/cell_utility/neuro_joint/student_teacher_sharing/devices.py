"""Simulated grants on local anonymous pipes. The public synthetic generator plays the user."""
from collections import Counter,defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import islice
import multiprocessing
import struct
from types import SimpleNamespace

from ..student_teacher_probe import optimal as op
from . import native as n

i,t,check = n.i,n.i.t,n.check
SIZES = (1,2,4,8,16)
PREFIXES = (128,256,512,1024,2048)
CONDITIONS = tuple(t.s.CASES)
COUNT = t.STREAMS*len(CONDITIONS)
COMMAND = struct.Struct("<BB")
BILL = struct.Struct("<IIIi")
GRANT,COLLECT,SPLIT,WITHDRAW,EXIT = range(5)
OK,NO = b"ok",b"no"


def source(slot):
    check(0<=slot<COUNT)
    return CONDITIONS[slot//t.STREAMS],slot%t.STREAMS


def frozen():
    items = i.branch(i.p.build(),"original")
    support = i.build(items)
    _,policy = op.solve(support,"binary")
    table = SimpleNamespace(admissible={"binary":support.admissible["binary"]},dictionary=support.dictionary)
    return table,policy


@dataclass(frozen=True)
class Block:
    scores:tuple
    correct:int
    reads:int
    bits:int
    points:int

    def pack(self):
        return n.ROW.pack(*self.scores)+BILL.pack(self.correct,self.reads,self.bits,self.points)

    @staticmethod
    def unpack(data,length):
        block = Block(n.ROW.unpack_from(data),*BILL.unpack_from(data,n.ROW.size))
        check(len(data)==n.ROW.size+BILL.size and block.pack()==data)
        check(block.correct<=length and block.reads<=3*length and block.bits<=length+block.reads)
        check(block.points==100*block.correct-2*block.reads-block.bits)
        check(all(0<=x<=110*length for x in block.scores))
        return block


def snapshot(events,checkpoints,model):
    table,policy = model
    scores,totals = [0]*n.ARMS,[0]*4
    records = []
    for j,world in enumerate(events,1):
        vector,(ok,reads,query,items) = op.interact(t.s.Device(world,False),table,"binary",policy)
        scores = [x+y+10 for x,y in zip(scores,vector[:n.ARMS],strict=True)]
        bills = (ok,reads,query+items,100*ok-2*reads-query-items)
        totals = [x+y for x,y in zip(totals,bills,strict=True)]
        if j in checkpoints:
            records.append(Block(tuple(scores),*totals).pack())
    check(len(records)==len(checkpoints))
    return b"".join(records)


def report(seed,slot,opcode,size,model):
    condition,index = source(slot)
    if opcode==COLLECT:
        events = t.s.stream(seed,condition,index,PREFIXES[-1])
        return snapshot(events,PREFIXES,model)
    check(opcode==SPLIT and size in SIZES and index<size)
    count = PREFIXES[-1]//size
    start = index*count
    same = t.s.stream(seed,condition,0,start+count)
    return snapshot(islice(same,start,None),(count,),model)


def worker(conn,seed,slot,model):
    authorized = revoked = False
    cache = {}
    try:
        while True:
            command = COMMAND.unpack(conn.recv_bytes(COMMAND.size))
            opcode,size = command
            if opcode==EXIT:
                conn.send_bytes(OK if revoked and not cache else NO)
                return
            if opcode==GRANT and not revoked and not authorized:
                authorized = True
                answer = OK
            elif opcode==WITHDRAW and authorized:
                cache.clear()
                authorized,revoked = False,True
                answer = OK
            elif authorized and opcode in (COLLECT,SPLIT):
                if command not in cache:
                    cache[command] = report(seed,slot,opcode,size,model)
                answer = cache[command]
            else:
                answer = NO
            conn.send_bytes(answer)
            del answer
    finally:
        conn.close()


class Group:
    def __init__(self):
        self.pipes,self.processes = {},{}
        self.wire = defaultdict(Counter)
        self.peak = 0

    def start(self,slots,seed,model):
        ctx = multiprocessing.get_context("fork")
        for index in slots:
            parent,child = ctx.Pipe()
            task = ctx.Process(target=worker,args=(child,seed,index,model))
            task.start()
            child.close()
            self.pipes[index] = parent
            self.processes[index] = task

    def query(self,slots,kind,opcode,size=0):
        slots = tuple(slots)
        self.peak = max(self.peak,len(slots))
        data = COMMAND.pack(opcode,size)
        for j in slots:
            self.pipes[j].send_bytes(data)
        result = {j:self.pipes[j].recv_bytes(4096) for j in slots}
        # Framed messages are all below 16 KiB. Connection uses a 4-byte size per direction.
        self.wire[kind].update(requests=len(slots),sent=(len(data)+4)*len(slots),
                               received=sum(4+len(v) for v in result.values()))
        return result

    def require(self,slots,kind,opcode,wanted):
        replies = self.query(slots,kind,opcode)
        check(all(value==wanted for value in replies.values()))

    def close(self):
        for j,task in self.processes.items():
            if task.is_alive():
                task.terminate()
            task.join(10)
            self.pipes[j].close()


@contextmanager
def session(slots,seed,model):
    service = Group()
    try:
        service.start(slots,seed,model)
        service.require(slots,"pre_grant",COLLECT,NO)
        service.require(slots,"grant",GRANT,OK)
        yield service
        service.require(slots,"exit",EXIT,OK)
        for process in service.processes.values():
            process.join(15)
            check(process.exitcode==0)
    finally:
        service.close()
