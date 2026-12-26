"""Range-checked exact products with per-call fallback to arbitrary-precision rows."""
from collections import Counter
import ctypes
from struct import Struct
from time import perf_counter_ns

from ..direct_line.dyadic import integers,prepare
from ..model import check


PAIR = Struct("<Hq")
END = Struct("<I")
LIMIT = 1<<127


def vector(values):
    return b"".join(v.to_bytes(16,"little",signed=True) for v in values)


def unpack(data):
    check(len(data)%16==0,"width")
    return [int.from_bytes(data[i:i+16],"little",signed=True) for i in range(0,len(data),16)]


def layout(rows):
    if not 1<=len(rows)<=512 or sum(map(len,rows))>66048:
        return None
    ends,pairs = bytearray(),bytearray()
    largest = 0
    for row in rows:
        total = 0
        for j,v in row:
            if not -(1<<63)<=v<1<<63:
                return None
            pairs.extend(PAIR.pack(j,v))
            total += abs(v)
        largest = max(largest,total)
        ends.extend(END.pack(len(pairs)//PAIR.size))
    return bytes(ends),bytes(pairs),largest


def transpose(rows,n):
    cols = [[] for _ in range(n)]
    for i,row in enumerate(rows):
        for j,v in row:
            cols[j].append((i,v))
    return cols


def invoke(call,ends,data,args,initial):
    out = ctypes.create_string_buffer(initial,len(initial))
    status = call(ends,len(ends),data,len(data),args,len(args),out,len(initial))
    return status,out.raw


class Native:
    def __init__(self,a,y,call):
        self.cost = Counter()
        self.clock = Counter()
        start = perf_counter_ns()
        self.source = prepare(a,y)
        split = perf_counter_ns()
        self.forward = layout(self.source.a)
        self.backward = layout(transpose(self.source.a,a.shape[1]))
        self.call = call
        self.clock.update(integer=split-start,layout=perf_counter_ns()-split)
        self.cost["retained_bytes"] = sum(len(v[0])+len(v[1]) for v in
                                           (self.forward,self.backward) if v is not None)

    def product(self,packed,values,name):
        start = perf_counter_ns()
        peak = max(map(abs,values),default=0)
        if packed is None or peak>=LIMIT or peak*packed[2]>=LIMIT:
            self.cost[name+"_fallback"] += 1
            self.clock["range"] += perf_counter_ns()-start
            return None
        ends,data,_ = packed
        fit = perf_counter_ns()
        raw = vector(values)
        output = ctypes.create_string_buffer(4*len(ends))
        arguments = (ends,len(ends),data,len(data),raw,len(raw),output,4*len(ends))
        ready = perf_counter_ns()
        rc = self.call(*arguments)
        delivered = perf_counter_ns()
        check(rc==0,"native call")
        result = unpack(output.raw)
        done = perf_counter_ns()
        self.clock.update(range=fit-start,pack=ready-fit,native=delivered-ready,unpack=done-delivered)
        self.cost[name] += 1
        self.cost["local_bytes"] += len(ends)+len(data)+len(raw)+4*len(ends)
        return result

    def residual(self,x,subtract=True):
        coeff,e = integers(x)
        values = self.product(self.forward,coeff,"forward")
        if values is None:
            return self.source.residual(x,subtract)
        scale = self.source.exponent+e
        if subtract:
            values = [v-(b<<scale) for v,b in zip(values,self.source.labels,strict=True)]
        return values,scale

    def gradient(self,residual):
        values,e = residual
        result = self.product(self.backward,values,"backward")
        if result is None:
            return self.source.gradient(residual)
        return [v<<(447-self.source.exponent-e) for v in result]
