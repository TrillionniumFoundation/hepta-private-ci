"""Thirty-two contexts. The order and reliability of each stream are required."""
from time import perf_counter_ns
from ..direct_compose_loop.wire import DECISION,GET,ACK,END
from ..direct_compose_wave.wire import read,encode
from ..direct_compose_wave.planner import OPEN
from ..direct_repeated.study import check

FORMATS = ("indexed","count","phase")
OPS = (OPEN,GET,ACK,DECISION,DECISION+1,DECISION+2)
ESC = 126


class Reader:
    """One buffered command stream up to and including a batch barrier."""
    def __init__(self,peer):
        self.peer = peer
        self.buf = b""
        self.pos = self.reads = 0

    def byte(self):
        if self.pos==len(self.buf):
            self.buf = self.peer.peer.recv(4096)
            if not self.buf:
                raise EOFError("command stream ended")
            self.peer.got += len(self.buf)
            self.reads += 1
            self.pos = 0
        self.pos += 1
        return self.buf[self.pos-1]


class Context:
    def __init__(self,fmt,size):
        check(fmt in FORMATS and 0<size<=DECISION,"profile")
        self.fmt,self.size = fmt,size
        self.base = self.escapes = 0
        self.states = {}
        self.seen = set()

    def accept(self,k,op,first):
        check(0<=k<self.size and op in OPS,"command")
        if first and not self.states:
            check(op==OPEN and k>=self.base,"alignment")
            self.base = k//32*32
        check(self.base<=k<self.base+32,"position")
        old = self.states.get(k)
        if op==OPEN:
            check(k not in self.seen,"already activated")
            self.seen.add(k)
        elif op==GET:
            check(old==OPEN,"query phase")
        elif op==ACK:
            check(old==GET,"receipt phase")
        else:
            check(old in (OPEN,ACK),"selection phase")
            del self.states[k]
            return
        self.states[k] = op

    def encode(self,items):
        if not items:
            return b""
        check(len(items)<=64,"block")
        if self.fmt=="indexed":
            return encode(items)
        first_open = not self.states
        if self.fmt=="count":
            out = bytearray([len(items)+128*first_open])
        else:
            out = bytearray()
        for j,(k,op) in enumerate(items):
            old_base = self.base
            self.accept(k,op,j==0)
            anchor = j==0 and first_open
            if self.fmt=="count":
                out.append(k if anchor else 32*OPS.index(op)+(k-self.base))
            else:
                flag = 128*(j==len(items)-1)
                if anchor:
                    gap = k-old_base
                    if gap<124:
                        out.append(flag+gap)
                    else:
                        out.extend((flag+ESC,k))
                        self.escapes += 1
                else:
                    tag = 0 if op in (OPEN,GET,ACK) else 1+op-DECISION
                    out.append(flag+32*tag+(k-self.base))
        return bytes(out)

    def decode(self,byte):
        n = byte()
        if n==END and not self.states:
            return None
        if self.fmt=="indexed":
            check(0<n<=64,"count")
            commands = [(byte(),byte()) for _ in range(n)]
            for j,(k,op) in enumerate(commands):
                self.accept(k,op,j==0)
            return commands
        commands = []
        anchor = not self.states
        if self.fmt=="count":
            check((n>=128)==anchor and 0<(n&127)<=64,"header")
            for j in range(n&127):
                v = byte()
                if anchor and j==0:
                    k,op = v,OPEN
                else:
                    check(v<32*len(OPS),"tag")
                    k,op = self.base+v%32,OPS[v//32]
                self.accept(k,op,j==0)
                commands.append((k,op))
            return commands
        for j in range(64):
            v = n if j==0 else byte()
            tag = v&127
            if anchor and j==0:
                if tag==ESC:
                    k = byte()
                    check(k-self.base>=124,"redundant escape")
                    self.escapes += 1
                else:
                    check(tag<124,"anchor")
                    k = self.base+tag
                op = OPEN
            else:
                k = self.base+tag%32
                choice = tag//32
                if choice:
                    op = DECISION+choice-1
                else:
                    phase = self.states.get(k)
                    check(phase!=ACK,"missing decision")
                    op = OPEN if phase is None else GET if phase==OPEN else ACK
            self.accept(k,op,j==0)
            commands.append((k,op))
            if v&128:
                return commands
        raise ValueError("missing terminal flag")

    def close(self):
        check(not self.states and self.escapes<=2,"incomplete")


def schedule(tasks,peers,codec,mode,contexts):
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
        for peer,commands,context in zip(peers,block,contexts,strict=True):
            data = context.encode(commands)
            if data:
                peer.send(data)
        now = perf_counter_ns()
        finished.update((index,now) for index in final)
        if len(finished)==len(tasks):
            return finished,iteration
        for peer,requests in zip(peers,pending,strict=True):
            for task in requests:
                for dest,code in task.advance(read(peer,task,codec,mode)):
                    deferred[dest].append((task.index,code))
    raise ValueError("window did not terminate")
