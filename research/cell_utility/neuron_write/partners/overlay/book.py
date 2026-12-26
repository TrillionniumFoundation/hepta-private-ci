"""Truncated CRC values are permissive indexes only. They do not authenticate or hide queries."""
from collections import defaultdict
from struct import Struct
import zlib

from ...directory.routing import FIRST,FULL,REG,LEN,Directory,encode,need
from ...scope.registry import words
from ..policy import SIZE

MODES = ("full","first","short16","short24","short32")
BITS = {m:int(m[-2:])//8 for m in MODES if m.startswith("short")}
GROUP = Struct(">HH")


def octets(tokens):
    buf = bytearray()
    for w in tokens:
        v = w.encode("utf8")
        buf.extend(LEN.pack(len(v)))
        buf.extend(v)
    return buf


def code(tokens,width):
    return zlib.crc32(octets(tokens)).to_bytes(4,"big")[-width:]


def register(mode,i,v,gate):
    if mode not in BITS:
        need(mode in ("full","first"))
        return encode(FULL if mode=="full" else FIRST,i,v,gate)
    width = BITS[mode]
    buckets = defaultdict(set)
    for n in gate.names:
        need(len(n)>0)
        buckets[len(n)].add(code(n,width))
    need(0<=i<SIZE and v>0 and 1<=len(gate.names)<=32)
    buf = bytearray(REG.pack(width+1,i,v,len(buckets)))
    for length,keys in sorted(buckets.items()):
        buf.extend(GROUP.pack(length,len(keys)))
        for key in sorted(keys):
            buf.extend(key)
    return bytes(buf)


def parse(data,width):
    need(len(data)>=REG.size)
    mark,i,v,n = REG.unpack_from(data)
    need(mark==width+1 and i<SIZE and v>0 and 1<=n<=32)
    pos,prev = REG.size,0
    values = []
    for _ in range(n):
        need(pos+GROUP.size<=len(data))
        length,count = GROUP.unpack_from(data,pos)
        pos += GROUP.size
        need(length>prev and 1<=count<=32 and pos+count*width<=len(data))
        prev = length
        old = b""
        for _ in range(count):
            x = data[pos:pos+width]
            need(x>old)
            values.append((length,x))
            pos += width
            old = x
    need(pos==len(data) and len(values)<=32)
    return i,v,values


class Book:
    def __init__(self,mode,packets,epoch):
        self.short = BITS.get(mode)
        if self.short:
            self.table = defaultdict(lambda:defaultdict(set))
            registered = {}
            for data in packets:
                i,v,values = parse(data,self.short)
                need(i not in registered)
                registered[i] = v
                for n,k in values:
                    self.table[n][k].add(i)
        else:
            need(mode in ("full","first"))
            self.directory = Directory(FULL if mode=="full" else FIRST,packets)
            registered = self.directory.versions
        need(registered==dict.fromkeys(range(SIZE),epoch))

    def query(self,i,text):
        if not self.short:
            return self.directory.peers(i,text,self.directory.versions)
        need(0<=i<SIZE)
        peers = set()
        seq = words(text)
        for n,table in self.table.items():
            for j in range(len(seq)-n+1):
                peers.update(table.get(code(seq[j:j+n],self.short),()))
        peers.discard(i)
        return peers
