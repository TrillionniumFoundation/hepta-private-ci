"""Nested suffix supports. Exact counts with a bounded number of remote lookups.

Byte framing is deterministic and local. No network or transport is implied.
"""
from collections import Counter
from hashlib import sha256
from struct import pack,unpack_from

from byte_cell import ALPHABET,MAXIMUM,TOTAL,merge,wire
from massive_panel import require


def issue(prefix,start):
    require(0<=start<=len(prefix)<=MAXIMUM,"range")
    return bytes([start,len(prefix)])+prefix


def suffix(prefix,k):
    return prefix[-k:] if k else b""


def serve(cell,message):
    start,size = message[:2]
    key = message[2:]
    require(size==len(key) and start<=size<=MAXIMUM,"request")
    raw = bytearray()
    for k in range(start,size+1):
        counts = cell.get(suffix(key,k))
        if counts is None:
            break
        symbols = sorted((y,n) for y,n in counts.items() if y!=TOTAL)
        require(1<=len(symbols)<=len(ALPHABET),"row")
        raw.extend(pack("<H",len(symbols)))
        for y,n in symbols:
            require(y in ALPHABET and 0<n<2**32,"entry")
            raw.extend(pack("<HI",y,n))
    return bytes(raw)


def include(additions,prefix,start,blob):
    offset = 0
    while offset<len(blob):
        require(start<=len(prefix) and offset+2<=len(blob),"encoding")
        count, = unpack_from("<H",blob,offset)
        offset += 2
        require(1<=count<=len(ALPHABET) and offset+6*count<=len(blob),"length")
        key = suffix(prefix,start)
        row = additions.setdefault(key,Counter())
        prev = -1
        for _ in range(count):
            y,n = unpack_from("<HI",blob,offset)
            require(y in ALPHABET and y>prev and n>0,"value")
            row[y] += n
            row[TOTAL] += n
            prev = y
            offset += 6
        start += 1


def directory_wire(lookup):
    h = sha256()
    size = 0
    for k,mask in sorted(lookup.items()):
        require(len(k)<=MAXIMUM and 0<mask<256,"directory entry")
        row = bytes([len(k)])+k+bytes([mask])
        h.update(row)
        size += len(row)
    return dict(keys=len(lookup),bytes=size,sha256=h.hexdigest())


class Directory:
    def __init__(self,cells,b):
        require(1<=len(cells)<=8 and type(b) is int and 0<=b<=len(cells),"budget")
        self.b = b
        owners = {}
        sizes = []
        for i,cell in enumerate(cells):
            sizes.append(wire(cell))
            for k,row in cell.items():
                require(not k or k[1:] in cell,"not suffix closed")
                owners[k] = owners.get(k,0)|(1<<i)
        hot,first = {},{}
        for k,mask in owners.items():
            if mask.bit_count()>b:
                hot[k] = merge([{k:c[k]} for c in cells if k in c])[k]
            elif not k or owners[k[1:]].bit_count()>b:
                first[k] = mask
        # Neither all owner sets nor merged tail counts survive compilation.
        self.hot = hot
        self.first = first
        self.sizes = dict(cells=sizes,shared=wire(hot),index=directory_wire(first))
        self.sizes["cold_sync_bytes"] = sum(r["bytes"] for r in sizes)
        self.sizes["router_bytes"] = self.sizes["shared"]["bytes"]+self.sizes["index"]["bytes"]
        self.requests = self.responses = 0
        self.calls = [0]*(len(cells)+1)
        self.loads = [0]*len(cells)

    def rows(self,keys,remote,restrict=None):
        prefix = keys[-1]
        require(len(keys)==len(prefix)+1,"key length")
        result = {}
        mask = 0
        for start,k in enumerate(keys):
            require(k==suffix(prefix,start),"order")
            if k in self.hot:
                result[k] = self.hot[k]
                continue
            mask = self.first.get(k,0)
            if restrict is not None:
                mask &= restrict
            if mask:
                request = issue(prefix,start)
                for i in range(len(self.loads)):
                    if mask>>i&1:
                        blob = remote(i,request)
                        require(bool(blob),"empty routing response")
                        include(result,prefix,start,blob)
                        self.loads[i] += 1
                        self.requests += len(request)
                        self.responses += len(blob)
            break
        calls = mask.bit_count()
        require(calls<=self.b,"budget")
        self.calls[calls] += 1
        return result

    def summary(self):
        require(sum(i*n for i,n in enumerate(self.calls))==sum(self.loads),"conservation")
        return dict(b=self.b,calls=self.calls,loads=self.loads,requests=self.requests,
                    responses=self.responses,sizes=self.sizes)
