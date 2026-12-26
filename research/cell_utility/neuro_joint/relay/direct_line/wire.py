"""All client-independent training messages in an ordered synchronous round."""
from collections import Counter
import math
from struct import Struct

import numpy as np

from ..direct_shards.wire import COUNT,N,body,frame
from ..model import check
from ..transport.frames import HEADER


PART,TOTAL,INIT,ANCHOR,GRAD,PROPOSE,QUAD,STEP,DELTA,TAKE = range(50,60)
LENGTHS = (65,)+(32,)*8
EXP = Struct("<9h")
LINE = Struct("<ddd")
SCALAR = Struct("<f")
BOUND = Struct("<d")
EXPONENT = 447


def width(bits):
    check(bits in (4,8),"width")
    return EXP.size+(N*bits+7)//8


def wire_plan(start,search,diagonal,cap):
    h = HEADER.size
    q,v = width(start),width(search)
    setup = 7*(2*(h+COUNT.size)+2*h+q*(2+int(diagonal)))
    step = 7*(6*h+2*v+LINE.size+SCALAR.size+BOUND.size+1)
    return dict(setup=setup,step=step,cap=cap,rounds=max(0,(cap-setup)//step))


def encode(exponents,codes,bits):
    high = (1<<(bits-1))-1
    check(len(codes)==N and min(codes)>=-high and max(codes)<=high,"code")
    q = np.asarray(codes,"i1")
    if bits==4:
        z = np.r_[q.view("u1"),np.uint8(0)]&15
        raw = (z[::2]|(z[1::2]<<4)).tobytes()
    else:
        raw = q.tobytes()
    pkt = EXP.pack(*exponents)+raw
    check(len(pkt)==width(bits),"payload")
    return pkt


def decode(raw,bits):
    check(len(raw)==width(bits),"width")
    exponents = EXP.unpack_from(raw)
    if bits==4:
        v = np.frombuffer(raw,"u1",offset=EXP.size)
        check(v[-1]<16,"padding")
        q = np.empty(N,"i1")
        q[::2] = v&15
        q[1::2] = v[:-1]>>4
        q[q>=8] -= 16
    else:
        q = np.frombuffer(raw,"i1",offset=EXP.size)
    check(int(q.min())>-(1<<(bits-1)),"reserved code")
    return np.repeat(exponents,LENGTHS),q


def vector(values,bits):
    check(values.shape==(N,) and np.isfinite(values).all(),"finite vector")
    high = (1<<(bits-1))-1
    exponents,codes = [],[]
    offset = 0
    for size in LENGTHS:
        v = values[offset:offset+size].astype(float)
        peak = float(abs(v).max())
        e = max(-149,math.frexp(peak)[1]-(bits-1)) if peak else -149
        if peak>math.ldexp(high,e):
            e += 1
        check(-149<=e<=127,"exponent")
        exponents.append(e)
        codes.extend(np.rint(np.ldexp(v,-e)).astype(np.int64).tolist())
        offset += size
    return encode(exponents,codes,bits)


def value(raw,bits):
    e,q = decode(raw,bits)
    check(min(e)>=-149 and max(e)<=127,"exponent")
    v = np.ldexp(q.astype(float),e)
    check(np.max(abs(v))<=np.finfo(np.float32).max,"overflow")
    x = v.astype("<f4")
    check(np.array_equal(v,x),"binary32")
    return x


def nearest(x,shift):
    if not shift:
        return x
    q,r = divmod(abs(x),1<<shift)
    half = 1<<(shift-1)
    q += int(r>half or (r==half and q&1))
    return -q if x<0 else q


def gradient(integers,bits):
    high = (1<<(bits-1))-1
    exponents,codes = [],[]
    offset = 0
    for size in LENGTHS:
        v = integers[offset:offset+size]
        peak = max(map(abs,v))
        shift = max(0,peak.bit_length()-(bits-1))
        shift += int(peak>high<<shift)
        exponents.append(shift-EXPONENT)
        codes.extend(nearest(x,shift) for x in v)
        offset += size
    return encode(exponents,codes,bits)


def enclosure(raw,bits):
    e,q = decode(raw,bits)
    shifts = (e+EXPONENT).tolist()
    check(0<=min(shifts) and max(shifts)<=768,"gradient exponent")
    centers = [v<<s for v,s in zip(q.tolist(),shifts,strict=True)]
    radii = [(1<<s)//2 for s in shifts]
    return centers,radii


class Ledger:
    def __init__(self,plan):
        self.plan = plan
        self.costs = Counter()

    def transfer(self,op,node,raw,seq=0):
        check(1<=node<8,"remote")
        msg = frame(op,node,1,raw,seq=seq)
        self.costs[str(op)] += len(msg)
        check(sum(self.costs.values())<=self.plan["cap"],"budget")
        return body(msg,op,node,1,seq=seq)

    def receipt(self,steps):
        paid = sum(self.costs.values())
        check(steps==self.plan["rounds"] and
              paid==self.plan["setup"]+steps*self.plan["step"]<=self.plan["cap"],"receipt")
        return dict(costs=dict(self.costs),spent=paid)
