"""Local peer links carrying score sums and a separate, reliable completion flag."""
from dataclasses import dataclass
import struct
from time import perf_counter_ns

from . import basis

check,n = basis.check,basis.n
d = basis.previous.d
PREFIX = 128
RAW,PACKED,DROP,TREE = b"U",b"P",b"D",b"T"
MODES = RAW,PACKED,DROP,TREE
GRANT,STOP,REVOKE,EXIT,STATUS = b"G",b"S",b"R",b"X",b"?"
OK,NO = b"yes",b"no"
RECEIPT = struct.Struct("<5I3Q")
PUBLICATION = struct.Struct(f"<B{n.ARMS}I")


def path(group,myself,tree):
    size = len(group)
    check(1<=size<=16 and tuple(sorted(set(group)))==group and myself in group)
    k = group.index(myself)
    if not tree:
        check(size==16)
        return tuple(("both",group[k^stride],stride) for stride in (1,2,4,8))
    edges = []
    for stride in (1,2,4,8):
        part = k%(2*stride)
        if part==0 and k+stride<size:
            edges.append(("add",group[k+stride],min(stride,size-k-stride)))
        elif part==stride:
            edges.append(("send",group[k-stride],min(stride,size-k)))
    spread = [("take" if op=="send" else "send",peer,size) for op,peer,count in reversed(edges)]
    return tuple(edges+spread)


def receive(conn,limit):
    if not conn.poll(30):
        raise TimeoutError("reliable local relay did not answer")
    return conn.recv_bytes(limit)


@dataclass
class Traffic:
    data:int = 0
    payload:int = 0
    missing:int = 0
    flags:int = 0
    coding:int = 0

    def packet(self,raw,codec,row,count):
        if row is None:
            buf = b""
            self.missing += 1
        else:
            start = perf_counter_ns()
            buf = n.ROW.pack(*row) if raw else codec.encode(row,count)
            self.coding += perf_counter_ns()-start
        self.data += 1
        self.payload += len(buf)
        return buf

    def decode(self,raw,codec,buf,count):
        if not buf:
            return None
        start = perf_counter_ns()
        row = n.ROW.unpack(buf) if raw else codec.restore(buf,count)
        check(all(0<=v<=110*count for v in row))
        self.coding += perf_counter_ns()-start
        return row


def reduce(me,links,command,local,kernel,codec):
    mode,group = command[:1],tuple(command[1:])
    check(mode in MODES)
    route = path(group,me,mode==TREE)
    calls,ticks = kernel.calls,kernel.ticks
    traffic = Traffic()
    value = local
    start = perf_counter_ns()
    for stage,(op,peer,units) in enumerate(route):
        conn = links[peer]
        count = units*PREFIX
        if op in ("both","send"):
            pending = None if mode==DROP and stage==3 else value
            conn.send_bytes(traffic.packet(mode==RAW,codec,pending,count))
        if op!="send":
            incoming = traffic.decode(mode==RAW,codec,receive(conn,n.ROW.size),count)
            if op=="take":
                value = incoming
            elif value is None or incoming is None:
                value = None
            else:
                value = kernel.aggregate([value,incoming])
    # This relies on a separate reliable completion phase. No failover during the vote.
    ready = value is not None
    for op,peer,units in route:
        conn = links[peer]
        if op in ("both","send"):
            conn.send_bytes(bytes([ready]))
            traffic.flags += 1
        if op!="send":
            flag = receive(conn,1)
            check(flag in (b"\0",b"\1"))
            ready = ready and flag==b"\1"
    elapsed = perf_counter_ns()-start
    receipt = RECEIPT.pack(traffic.data,traffic.payload,traffic.missing,traffic.flags,
                           kernel.calls-calls,kernel.ticks-ticks,traffic.coding,elapsed)
    model = PUBLICATION.pack(n.winner(value),*value) if ready else None
    return receipt,model


def train(seed,slot,model,codec):
    kind,idx = d.source(slot)
    tape = d.t.s.stream(seed,kind,idx,PREFIX)
    block = d.Block.unpack(d.snapshot(tape,(PREFIX,),model),PREFIX)
    codec.encode(block.scores,PREFIX)
    return block.scores


def worker(me,slot,control,links,seed,model,kernel,codec):
    local = published = None
    retired = False
    try:
        while True:
            command = control.recv_bytes(64)
            answer = NO
            if command==GRANT and local is None and not retired:
                local = train(seed,slot,model,codec)
                answer = OK
            elif command==STATUS:
                answer = published if published else NO
            elif command==EXIT:
                control.send_bytes(OK if retired and published is None and local is None else NO)
                return
            elif local is not None:
                if command==STOP:
                    published = None
                    answer = OK
                elif command==REVOKE and published is None:
                    local,retired = None,True
                    answer = OK
                elif command[:1] in MODES and published is None:
                    answer,published = reduce(me,links,command,local,kernel,codec)
            control.send_bytes(answer)
            del answer
    finally:
        for conn in links.values():
            conn.close()
        control.close()
