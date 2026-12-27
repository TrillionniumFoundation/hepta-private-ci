"""Independent ordered replies. A command block never shares candidate data."""
from ..direct_repeated.study import check
from ..direct_compose_loop.wire import Stream,DECISION,GET
from .planner import OPEN
from time import perf_counter_ns


class Counted(Stream):
    def __init__(self,peer):
        super().__init__(peer)
        self.sends = 0

    def send(self,body):
        super().send(body)
        self.sends += 1


def read(peer,task,codec,mode):
    slot,kind = task.pending
    if kind==OPEN:
        row = peer.receive(3)
        if row[1]:
            row += peer.receive(4)
        return row
    n = task.sizes[slot]
    return codec.decode(peer.read_frame(mode,n),mode,n)


def encode(commands):
    check(0<len(commands)<=64,"command count")
    out = bytearray([len(commands)])
    for index,code in commands:
        check(0<=index<DECISION,"task number")
        out.extend((index,code))
    return bytes(out)


def serial(task,peers,codec,mode):
    for _ in range(6):
        slot,kind = task.pending
        peer = peers[slot]
        peer.message(task.index if kind==OPEN else GET)
        for i,code in task.advance(read(peer,task,codec,mode)):
            peers[i].message(code)
        if task.answer is not None:
            return {task.index:perf_counter_ns()},len(task.events)
    raise ValueError("serial did not terminate")


def schedule(tasks,peers,codec,mode):
    check(1<=len(tasks)<=32,"window")
    check(len({t.index for t in tasks})==len(tasks),"duplicate task")
    finished = {}
    deferred = [[],[],[]]
    for iteration in range(1,8):
        block = deferred
        deferred = [[],[],[]]
        pending = [[],[],[]]
        final = []
        for task in tasks:
            if task.index in finished:
                continue
            if task.answer is not None:
                final.append(task.index)
                continue
            i,kind = task.pending
            pending[i].append(task)
            block[i].append((task.index,kind))
        for peer,commands in zip(peers,block,strict=True):
            if commands:
                peer.send(encode(commands))
        now = perf_counter_ns()
        finished.update((index,now) for index in final)
        if len(finished)==len(tasks):
            return finished,iteration
        for peer,requests in zip(peers,pending,strict=True):
            for task in requests:
                for dest,code in task.advance(read(peer,task,codec,mode)):
                    deferred[dest].append((task.index,code))
    raise ValueError("window did not terminate")
