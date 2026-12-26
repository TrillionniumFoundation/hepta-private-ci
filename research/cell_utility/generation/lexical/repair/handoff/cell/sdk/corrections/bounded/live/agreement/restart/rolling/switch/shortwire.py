"""Private local transport comparisons. Every branch has its own receiver and counter."""
from collections import Counter
from contextlib import closing, contextmanager, ExitStack
from io import BytesIO
import json
import subprocess
import sys
from time import perf_counter_ns as now

from prefix import encoded
from stream_owner import require
from .codec import FIXED, PACKED
from .protocol import Consumer, current, HEADER, REF, SIZE, OK, DENY, StructError
from .trial import Link

STYLES = ("original", "short", "cached")


def number(x):
    require(type(x) is int and 0 <= x < 2**63, "unsigned integer")
    return bytes([x]) if x < 128 else bytes([128 | (x & 127)]) + number(x >> 7)


def exact(stream, n):
    data = stream.read(n)
    require(len(data) == n, "incomplete")
    return data


def take(stream):
    x = 0
    for i in range(9):
        byte = exact(stream, 1)[0]
        x |= (byte & 127) << (7*i)
        if byte < 128:
            require(i == 0 or byte != 0, "noncanonical")
            return x
    raise ValueError("integer overflow")


def blob(data):
    require(0 < len(data) <= 1_000_000, "packet length")
    return number(len(data))+data


def readblob(stream):
    n = take(stream)
    require(0 < n <= 1_000_000, "packet length")
    return exact(stream, n)


def putfield(i, value):
    if i in (0, 1, 3):
        raw = bytes.fromhex(value)
        require(raw.hex() == value, "exact identity")
        return blob(raw)
    if i in (2, 4):
        return number(value)
    require(i == 5 and len(value) == 5, "five scores")
    return b"".join(n.to_bytes(3, "big") for n in value)


def getfield(i, stream):
    if i in (0, 1, 3):
        return readblob(stream).hex()
    if i in (2, 4):
        return take(stream)
    return [int.from_bytes(exact(stream, 3), "big") for _ in range(5)]


def request(raw, table):
    op = raw[:1]
    if op in (b"B", b"D"):
        key, name, version, *scores = json.loads(raw[1:])
        fields = version+scores
        require(len(fields) == 5+int(op == b"B") and len(name) == 1, "identity")
        old = table.get((op, name), ())
        mask = sum((1 << i) for i, (x,y) in enumerate(zip(fields, old)) if x == y)
        part = b"".join(putfield(i, value) for i, value in enumerate(fields) if not (mask >> i & 1))
        return op+number(key)+name.encode("ascii")+bytes([mask])+part
    if op in (b"P", b"S", b"V"):
        key, kind, lane = REF.unpack(raw[1:5])
        require(kind <= PACKED and lane < 2, "model or receipt")
        tag = (b"P", b"S", b"V").index(op)*16+128+kind*2+lane
        head = bytes([tag])+number(key)
        if op == b"V":
            require(len(raw) == 5, "lookup")
            return head
        count = HEADER.unpack(raw[1:7])[-1]
        return head+bytes([count-1])+raw[7:]
    require(op in (b"I", b"T", b"F", b"Z"), "operation")
    return raw


def restore(data, table):
    op, stream = data[:1], BytesIO(data[1:])
    if op in (b"B", b"D"):
        key, name, mask = take(stream), exact(stream,1).decode("ascii"), exact(stream,1)[0]
        old = table.get((op, name), ())
        n = 5+int(op == b"B")
        require(mask < 1 << n and (not mask or len(old) == n), "unmatched cache")
        fields = [old[i] if mask >> i & 1 else getfield(i, stream) for i in range(n)]
        raw = op+encoded([key,name,fields[:5],*fields[5:]])
    elif 128 <= op[0] < 176:
        flag = op[0]-128
        mode, kind, lane = flag >> 4, (flag & 15)//2, flag & 1
        key = take(stream)
        if mode == 2:
            raw = b"V"+REF.pack(key,kind,lane)
        else:
            count = exact(stream,1)[0]+1
            raw = (b"P",b"S")[mode]+HEADER.pack(key,kind,lane,count)+stream.read()
    else:
        raw = data
    require(request(raw,table) == data, "canonical request")
    return raw


def remember(table, data, reply):
    if data[:1] in (b"B",b"D") and reply == OK:
        _, name, version, *scores = json.loads(data[1:])
        table[data[:1],name] = version+scores


def shrink(raw):
    if len(raw) == 2 and raw[:1] in (OK, b"D") and raw[1] < 2:
        return bytes([240+2*int(raw[:1] == b"D")+raw[1]])
    return raw


def expand(data):
    if len(data) == 1 and 240 <= data[0] < 244:
        return (b"D" if data[0] >= 242 else OK)+bytes([data[0] & 1])
    return data


def frame(style, data):
    return SIZE.pack(len(data))+data if style == "original" else blob(data)


def receive(style, stream):
    if style != "original":
        return readblob(stream)
    size, = SIZE.unpack(exact(stream, 4))
    require(0 < size <= 1_000_000, "size")
    return exact(stream, size)


class Reader(Consumer):
    def accept(self, data):
        # A static code still needs the same active, purpose-bound authorization and stamp.
        if data[:1] == b"D":
            key, name, version = json.loads(data[1:])
            require(key not in self.models, "allocated slot")
            owner, grant = self.owners[name]
            with owner.host._transaction():
                require(current(owner,grant) == version, "stale static registration")
            self.models[key] = name, version, None, None
            return OK
        return super().accept(data)

    def access(self, ref, callback):
        require(self.models[ref[0]][2] is not None or ref[1] in (FIXED, PACKED), "no model approved")
        return super().access(ref,callback)


def serve(style):
    table, totals = {}, Counter()
    with closing(Reader()) as reader:
        while True:
            payload = receive(style, sys.stdin.buffer)
            raw = None
            try:
                raw = payload if style == "original" else restore(payload,table)
                response = reader.accept(raw)
                if style == "cached":
                    remember(table,raw,response)
                if raw == b"Z":
                    response = encoded(dict(**json.loads(response), processed=totals))
            except (PermissionError, ValueError, KeyError, StructError, OverflowError):
                response = DENY
            reply = frame(style,response if style == "original" else shrink(response))
            sys.stdout.buffer.write(reply)
            sys.stdout.buffer.flush()
            totals.update(n=1, received=len(frame(style,payload)), sent=len(reply))
            if raw == b"Z":
                return


class Pipe(Link):
    def __init__(self, child, style):
        super().__init__(child)
        self.table, self.style = {}, style
        self.identity = Counter()

    def ask(self, kind, packet):
        start = now()
        style = self.style
        data = packet if style == "original" else request(packet,self.table)
        wire = frame(style,data)
        self.child.stdin.write(wire)
        self.child.stdin.flush()
        reply = receive(style, self.child.stdout)
        raw = reply if style == "original" else expand(reply)
        self.account[kind].update(n=1,sent=len(wire),received=len(frame(style,reply)),ns=now()-start)
        if style == "cached":
            if packet[:1] == b"B" and raw == OK:
                _, name, version, q = json.loads(packet[1:])
                prior = self.table.get((b"B",name))
                self.identity.update(bind=1, reuse_q=int(bool(prior) and prior[5] == q),
                                     reuse_full=int(prior == version+[q]))
            remember(self.table,packet,raw)
        if packet == b"Z":
            seen = json.loads(raw)["processed"]
            before = sum((v for k,v in self.account.items() if k != "close"), Counter())
            require((seen["n"],seen["sent"],seen["received"]) ==
                    (before["n"],before["received"],before["sent"]), "independent wire totals")
        return raw


class Compare(Link):
    def __init__(self, pipes):
        super().__init__(pipes[0].child)
        self.pipes = pipes

    def ask(self, kind, packet):
        replies = [p.ask(kind,packet) for p in self.pipes]
        if packet == b"Z":
            rows = [json.loads(raw) for raw in replies]
            self.results = dict(zip(STYLES,rows))
            require(all(x["stats"] == rows[0]["stats"] for x in rows), "different application")
        else:
            require(all(raw == replies[0] for raw in replies), "transport changed outcome")
        return replies[0]


@contextmanager
def channels():
    pipes = []
    with ExitStack() as stack:
        try:
            for style in STYLES:
                child = stack.enter_context(subprocess.Popen(
                    [sys.executable,"-B","-m",__package__+".shortwire",style],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE))
                pipes.append(Pipe(child, style))
            yield Compare(pipes)
        finally:
            for pipe in pipes:
                if pipe.child.poll() is None:
                    pipe.child.stdin.close()
                    pipe.child.wait(timeout=30)


if __name__ == "__main__":
    serve(sys.argv[1])
