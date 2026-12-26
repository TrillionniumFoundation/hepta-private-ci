"""One binary envelope for direct and dictionary rows under all three representations."""
from collections import defaultdict
from math import prod
import zlib

from stream_owner import require
from ..student_teacher_sufficient import storage
from . import codec as k

x = k.x
MODES = ("positions","statistics","nine")
RADIX = (688,3,258**10,257**10,2**10,2**90)
SIZE = ((prod(RADIX)-1).bit_length()+7)//8
LIMIT = 2**20


def number(n):
    require(type(n) is int and 0<=n<LIMIT,"small unsigned integer")
    out = bytearray()
    while n>=128:
        out.append(128+(n%128))
        n //= 128
    out.append(n)
    return bytes(out)


class Reader:
    def __init__(self,data):
        self.data = data
        self.i = 0

    def take(self,n):
        start = self.i
        self.i += n
        require(0<=n and self.i<=len(self.data),"length")
        return self.data[start:self.i]

    def number(self):
        total = 0
        for j in range(3):
            v = self.take(1)[0]
            total += (v%128)<<(7*j)
            if v<128:
                require(total<LIMIT and (j==0 or v>0),"unsigned field")
                return total
        raise ValueError("length")

    def field(self):
        return self.take(self.number())

    def done(self):
        require(self.i==len(self.data),"trailing payload")


def field(data):
    return number(len(data))+data


def pack(row,mode):
    if mode=="nine":
        return k.pack(row)
    if mode=="statistics":
        v = 0
        for digit,base in zip(storage.row_data(row,True),RADIX,strict=True):
            require(x.s.number(digit,base),"digit")
            v = v*base+digit
        return v.to_bytes(SIZE,"big")
    key,scope,n,past,refs,target = storage.row_data(row,False)
    return (number(key)+number(scope)+number(n)+field(bytes(past))+field(bytes(refs))+
            number(len(target))+b"".join(number(i+16) for i in target))


def unpack(task,raw,mode):
    if mode=="nine":
        return k.unpack(task,raw)
    if mode=="statistics":
        require(len(raw)==SIZE,"score row width")
        n = int.from_bytes(raw,"big")
        digits = []
        for base in reversed(RADIX):
            n,digit = divmod(n,base)
            digits.append(digit)
        require(not n,"numeric range")
        return storage.restore(task,tuple(reversed(digits)),True)
    data = Reader(raw)
    key,scope,n = data.number(),data.number(),data.number()
    past,refs = tuple(data.field()),tuple(data.field())
    target = tuple(data.number()-16 for _ in range(data.number()))
    data.done()
    return storage.restore(task,[key,scope,n,past,refs,target],False)


def serialize(local,mode,pool):
    require(mode in MODES and type(pool) is bool,"representation")
    codes = {}
    body = bytearray(number(len(local)))
    for name,trials in sorted(local.items()):
        body.extend(number(x.l.SOURCES.index(name))+number(len(trials)))
        for trial in trials:
            task = trial[0].task
            body.extend(number(task)+number(len(trial)))
            for row in trial:
                require(row.task==task,"task")
                raw = pack(row,mode)
                body.extend(number(codes.setdefault(raw,len(codes))) if pool else field(raw))
    return (bytes([1,MODES.index(mode),int(pool)])+number(len(codes))+
            b"".join(map(field,codes))+bytes(body))


def restore(blob,mode,pool):
    require(type(blob) is bytes and len(blob)<=LIMIT,"local archive")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(blob,LIMIT+1)
    require(decoder.eof and not decoder.unused_data and len(raw)<=LIMIT,"compressed size")
    data = Reader(raw)
    require(data.take(3)==bytes([1,MODES.index(mode),int(pool)]),"type tag")
    table = [data.field() for _ in range(data.number())]
    require(len(table)==len(set(table)) and (pool or not table),"row dictionary")
    local,decoded = defaultdict(list),{}
    for _ in range(data.number()):
        label = data.number()
        require(label<len(x.l.SOURCES),"teacher")
        key = x.l.SOURCES[label]
        for _ in range(data.number()):
            task,count = data.number(),data.number()
            require(task<256 and 0<count<=511,"trial")
            items = []
            for _ in range(count):
                if pool:
                    j = data.number()
                    require(j<len(table),"dictionary index")
                    if (task,j) not in decoded:
                        decoded[task,j] = unpack(task,table[j],mode)
                    row = decoded[task,j]
                else:
                    row = unpack(task,data.field(),mode)
                items.append(row)
            local[key].append(tuple(items))
    data.done()
    return local
