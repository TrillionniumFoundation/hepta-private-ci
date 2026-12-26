"""Exact singleton and two-ordinal forms. One table per endpoint and active window."""
from io import BytesIO
from math import isqrt
from sys import getsizeof
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_meter.codec import BASE,SUPPORT
from ..direct_flight_windowcode.codec import catalogue,pack,unpack
from ..direct_flight_shortcut.quick import CODECS

GENERAL_SEND,GENERAL_READ = CODECS["ordinal_fast"]
PARTY = tuple(s for cabin,s in PROFILES)
check(len(PARTY)==3 and 0<min(PARTY)<=max(PARTY)<=16,"passenger bound")


class Table:
    __slots__ = ("keys","index")

    def __init__(self,due):
        self.keys = catalogue(due)
        self.index = {k:i for i,k in enumerate(self.keys)}

    def size(self):
        return getsizeof(self)+getsizeof(self.keys)+getsizeof(self.index)


def short_price(k,v):
    s = PARTY[k%3]
    check(0<=v<65536,"price")
    return -1 if v%s or v>=4096*s else v//s


def encode(full,table):
    n = len(full)
    if not n:
        return b""
    if n>2:
        return pack(full,table.keys)
    if n==1:
        k = next(iter(full))
        i,v = table.index[k],full[k]
        p = short_price(k,v)
        if p>=0:
            return ((BASE<<16)+(i<<12)+p).to_bytes(3,"big")
        return (bytes([BASE+2])+(i<<16|v).to_bytes(3,"big"))
    a,b = sorted(full)
    x,y = table.index[a],table.index[b]
    r = x+y*(y-1)//2
    u,v = full[a],full[b]
    p,q = short_price(a,u),short_price(b,v)
    if p>=0 and q>=0:
        return bytes([BASE+3])+((2<<34)|(r<<24)|(p<<12)|q).to_bytes(5,"big")
    return bytes([BASE+3])+((3<<42)|(r<<32)|(u<<16)|v).to_bytes(6,"big")


def unpack_small(wire,table):
    check(wire and BASE<=wire[0]<=BASE+3,"price header")
    if wire[0]<=BASE+1:
        check(len(wire)>=3,"singleton")
        number = ((wire[0]-BASE)<<16)+(wire[1]<<8)+wire[2]
        k = table.keys[number>>12]
        return {k:(number&4095)*PARTY[k%3]},3
    if wire[0]==BASE+2:
        check(len(wire)>=4 and wire[1]<32,"wide")
        k = table.keys[wire[1]]
        v = wire[2]*256+wire[3]
        check(short_price(k,v)<0,"noncanonical width")
        return {k:v},4
    check(len(wire)>=2,"count")
    tag = wire[1]>>2
    if tag not in (2,3):
        return unpack(wire,table.keys)
    width,n = (12,6) if tag==2 else (16,7)
    check(len(wire)>=n,"two prices")
    word = int.from_bytes(wire[1:n],"big")&((1<<(8*(n-1)-6))-1)
    rank = word>>(width*2)
    check(rank<496,"pair rank and padding")
    y = (1+isqrt(1+8*rank))//2
    x = rank-y*(y-1)//2
    a,b = table.keys[x],table.keys[y]
    mask = (1<<width)-1
    u,v = (word>>width)&mask,word&mask
    if tag==2:
        u,v = u*PARTY[a%3],v*PARTY[b%3]
    else:
        check(short_price(a,u)<0 or short_price(b,v)<0,"wide pair")
    return {a:u,b:v},n


def send(t,edges,up,parts,answers,full,mask,table):
    check(1<=t<=144 and t%12,"active")
    if not parts and not answers:
        support = SUPPORT.encode(t,mask)
        return encode(full,table)+support if full else support
    return GENERAL_SEND(t,edges,up,parts,answers,full,mask,table.keys)


def read(t,edges,up,wire,table):
    check(1<=t<=144 and t%12 and wire,"active")
    first = wire[0]
    if first<BASE:
        parser = BytesIO(wire)
        full = {}
    elif first<BASE+4:
        full,n = unpack_small(wire,table)
        check(n<len(wire) and wire[n]<BASE,"support field")
        parser = BytesIO(wire)
        parser.seek(n)
    else:
        return GENERAL_READ(t,edges,up,wire,table.keys)
    mask,_ = SUPPORT.receive(t,parser.read)
    check(not parser.read(),"trailing")
    return (),{},full,mask
