"""Exact suffix routing for the public byte experiment. Does not export user data."""
from collections import ChainMap,Counter
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from byte_cell import MAXIMUM,TOTAL,contexts,wire as encode_counts
from byte_mix import Head
from massive_panel import require

N=4


def wire(table):
    return encode_counts({k:Counter(row) for k,row in table.items()})


def validate(table):
    for k,row in table.items():
        require(type(k) is bytes and len(k)<=MAXIMUM and
                (not k or k[1:] in table) and
                all(type(a) is int and type(v) is int and v>0 for a,v in row.items()),"path")
    return wire(table)


def encoded(pairs):
    payload=bytearray()
    for k,(a,b) in sorted(pairs.items()):
        require(type(k) is bytes and len(k)==2 and 0<=a<N and 0<=b<N and a!=b,"placement")
        payload+=k+bytes((a,b))
    return bytes(payload)


def place(buckets):
    sizes={k:wire(bucket)["bytes"] for k,bucket in buckets.items()}
    demand={k:bucket[k][TOTAL] for k,bucket in buckets.items()}
    volume=sum(sizes.values())
    visits=sum(demand.values())
    # Clear the two shared denominators exactly.
    w={k:visits*sizes[k]+volume*demand[k] for k in sizes}
    load=[0]*N
    routed={}
    for key in sorted(w,key=lambda k:(-w[k],k)):
        a,b=sorted(range(N),key=lambda i:(load[i],i))[:2]
        routed[key]=(a,b)
        load[a]+=w[key]
        load[b]+=w[key]
    return routed,dict(numerators=load,denominator=volume*visits or 1)


@dataclass(frozen=True)
class Reply:
    slot:int
    request:bytes
    payload:bytes

    def pack(self):
        return bytes([self.slot])+self.request+self.payload


def packet(version,path):
    require(type(path) is bytes and 2<=len(path)<=MAXIMUM,"length")
    return bytes.fromhex(version)+bytes([len(path)])+path


def encode_row(k,row):
    return b"".join(bytes([len(k)])+k+a.to_bytes(2,"little")+v.to_bytes(4,"little")
                    for a,v in sorted(row.items()) if a!=TOTAL)


def parse(keys,raw):
    require(type(raw) is bytes and 0<len(raw)<=5*257*(7+MAXIMUM),"row extent")
    table={}
    last=0
    i=0
    while i<len(raw):
        n=raw[i]
        key=raw[i+1:i+1+n]
        require(2<=n<len(keys) and i+n+7<=len(raw) and keys[n]==key,"row key")
        a=int.from_bytes(raw[i+1+n:i+3+n],"little")
        v=int.from_bytes(raw[i+3+n:i+7+n],"little")
        row=table.setdefault(key,Counter())
        require(a<=256 and v>0 and a not in row and (n==2 or key[1:] in table),"row contents")
        row[a]=v
        row[TOTAL]+=v
        last=max(last,n)
        i+=7+n
    require(2<=last<=MAXIMUM and
            b"".join(encode_row(k,r) for k,r in sorted(table.items(),key=lambda p:len(p[0])))==raw,
            "canonical rows")
    return table


class Server:
    def __init__(self,version,slot,short,buckets):
        self.slot=slot
        self.version=version
        self.keys=frozenset(buckets)
        table=dict(short)
        for entries in buckets.values():
            table.update(entries)
        self.bytes=validate(table)["bytes"]
        self.content={k:encode_row(k,r) for k,r in table.items()}
        require(sum(map(len,self.content.values()))==self.bytes,"serialized size")

    def get(self,request):
        require(type(request) is bytes and len(request)>33 and request==packet(self.version,request[33:]),
                "not a current route")
        path=request[33:]
        require(path[-2:] in self.keys,"no selected bucket")
        payload=b"".join(self.content.get(k,b"") for k in contexts(path)[2:])
        return Reply(self.slot,request,payload).pack()


class Deployment:
    def __init__(self,table,orientation=None):
        image=validate(table)
        # Isolate the published snapshot from every training site.
        short={}
        buckets={}
        for k,row in table.items():
            if len(k)<2:
                short[k]=MappingProxyType(dict(row))
            else:
                buckets.setdefault(k[-2:],{})[k]=MappingProxyType(dict(row))
        self.short=Head(MappingProxyType(short))
        self.short_bytes=validate(short)["bytes"]
        pairs,self.load=place(buckets)
        if orientation is not None:
            order=orientation(dict(pairs),{k:t[k][TOTAL] for k,t in buckets.items()})
            require(pairs.keys()==order.keys() and all(type(order[k]) is tuple and
                    len(order[k])==2 and set(v)==set(order[k])
                    for k,v in pairs.items()),"replicas moved")
            pairs=dict(order)
        self.routes=MappingProxyType(pairs)
        layout=encoded(pairs)
        self.routing_bytes=len(layout)
        self.version=sha256(b"suffix-v1/"+bytes.fromhex(image["sha256"])+layout).hexdigest()
        self.servers=tuple(Server(self.version,i,short,{k:buckets[k] for k,t in pairs.items() if i in t})
                           for i in range(N))
        lengths=[s.bytes for s in self.servers]
        require(sum(lengths)==2*(image["bytes"]-self.short_bytes)+N*self.short_bytes,"copies")
        self.storage=dict(servers=lengths,router=self.routing_bytes,short=self.short_bytes,
                          total=sum(lengths)+self.routing_bytes+self.short_bytes,full=image["bytes"],
                          layout_buckets=len(pairs))
        self.demand=[0]*N
        for k,pair in self.routes.items():
            self.demand[pair[0]]+=buckets[k][k][TOTAL]

    def read(self,keys,offline=()):
        require(keys and keys==contexts(keys[-1]),"keys")
        k=keys[-1][-2:]
        if k not in self.routes:
            return None
        slot=next((i for i in self.routes[k] if i not in offline),None)
        require(slot is not None,"no replica")
        request=packet(self.version,keys[-1])
        response=self.servers[slot].get(request)
        view=self.accept(keys,slot,response)
        return slot,view,len(request),len(response)

    def accept(self,keys,slot,response):
        request=packet(self.version,keys[-1])
        expected=bytes([slot])+request
        require(slot in self.routes.get(keys[-1][-2:],()) and keys==contexts(keys[-1]) and
                type(response) is bytes and response.startswith(expected),"wrong reply")
        table=parse(keys,response[len(expected):])
        return Head(ChainMap(table,self.short.table))
