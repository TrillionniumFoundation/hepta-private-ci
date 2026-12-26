"""Lossless public routing on an explicitly authorized directory snapshot."""
from collections import defaultdict
from struct import Struct
from ..scope.registry import words,occurrences
from ..context.route import EMPTY
from .population import entry

REG = Struct(">BBIH")
LEN = Struct(">H")
REQ = Struct(">IBBIH")
ACK = Struct(">IBBIBb")
FIRST,FULL = 1,2


def need(ok):
    if not ok:
        raise ValueError("inconsistent directory")


def identity(i):
    return type(i) is int and 0<=i<256


def encode(mode,i,version,gate):
    need(mode in (FIRST,FULL) and identity(i) and 0<version<2**32 and 0<len(gate.names)<=32)
    names = set()
    for name,literal in zip(gate.names,gate.literal,strict=True):
        need(name and occurrences(literal,name))
        names.add(name if mode==FULL else name[:1])
    raw = bytearray(REG.pack(mode,i,version,len(names)))
    for name in sorted(names):
        raw.extend(LEN.pack(len(name)))
        for token in name:
            b = token.encode("utf8")
            raw.extend(LEN.pack(len(b)))
            raw.extend(b)
    return bytes(raw)


def decode(raw):
    need(len(raw)>=REG.size)
    mode,i,v,n = REG.unpack_from(raw)
    need(mode in (FIRST,FULL) and v and 1<=n<=32)
    pos = REG.size
    names = []
    def word():
        nonlocal pos
        need(pos+LEN.size<=len(raw))
        value, = LEN.unpack_from(raw,pos)
        pos += LEN.size
        need(value>0)
        return value
    for _ in range(n):
        count = word()
        need(mode==FULL or count==1)
        name = []
        for _ in range(count):
            size = word()
            need(pos+size<=len(raw))
            name.append(raw[pos:pos+size].decode("utf8"))
            pos += size
        names.append(tuple(name))
    need(pos==len(raw) and names==sorted(set(names)))
    return mode,i,v,names


class Directory:
    def __init__(self,mode,packets):
        self.mode = mode
        self.by_first = defaultdict(list)
        self.versions = {}
        for raw in packets:
            kind,i,v,names = decode(raw)
            need(kind==mode and i not in self.versions)
            self.versions[i] = v
            for name in names:
                self.by_first[name[0]].append((name,i))

    def peers(self,caller,text,scope):
        need(identity(caller) and caller in scope)
        for i,v in scope.items():
            need(identity(i) and type(v) is int and self.versions.get(i)==v)
        seq = words(text)
        result = set()
        for p,w in enumerate(seq):
            for name,i in self.by_first.get(w,()):
                if i!=caller and i in scope and seq[p:p+len(name)]==name:
                    result.add(i)
        return result


def request(q,caller,i,v,body):
    need(0<=q<2**32 and identity(caller) and identity(i) and caller!=i and 0<v<2**32 and len(body)<=65535)
    return REQ.pack(q,caller,i,v,len(body))+body


def serve(packet,local):
    need(len(packet)>=REQ.size)
    q,caller,i,v,n = REQ.unpack_from(packet)
    need(i in local and i!=caller and n==len(packet)-REQ.size)
    version,gate = local[i]
    need(v==version)
    rank,j = entry(gate,i,packet[REQ.size:].decode("utf8"))
    return ACK.pack(q,caller,i,v,rank,j%32 if rank else -1)


def resolve(q,caller,plan,frames):
    returned = {}
    for frame in frames:
        need(len(frame)==ACK.size)
        query,origin,i,v,rank,j = ACK.unpack(frame)
        need(query==q and origin==caller and i!=caller and i in plan and plan[i]==v)
        need((rank==0 and j==-1) or (rank in (1,2) and 0<=j<32))
        hit = (rank,i*32+j) if rank else EMPTY
        need(returned.setdefault(i,hit)==hit)
    need(returned.keys()==plan.keys())
    return {i:v for i,v in returned.items() if v!=EMPTY}


def worker(pipe,local):
    try:
        pipe.send_bytes(b"ready")
        while True:
            packet = pipe.recv_bytes()
            if not packet:
                return
            pipe.send_bytes(serve(packet,local))
    finally:
        pipe.close()
