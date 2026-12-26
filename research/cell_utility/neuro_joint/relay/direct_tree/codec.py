"""Combine exact dyadic bins after the original, already quantized owner signals."""
from dataclasses import dataclass
from fractions import Fraction as F
from struct import Struct

import numpy as np

from ..direct_bitpack.codec import RECORDS,reference
from ..direct_lexical.wire import EXP,restore,width
from ..direct_schur.exact import P,REPLY,aggregate,decode,power
from ..direct_shards.wire import COUNT
from ..model import check
from ..transport.frames import HEADER


BUNDLE,SUM,TERMS,MERGED = 108,109,110,111
PART = Struct("<HH")
TOTAL = Struct("<HB")
OWNER = Struct("<IH")
SCALE = Struct("<h")
WIDTH = Struct("<H")
BOTH = Struct("<ff")
TAIL = width(4)


def integer_bits(values):
    # Two's complement packed in the smallest common signed width, with all-zero width 0.
    low,high = min(values),max(values)
    size = 0 if low==high==0 else max(max(0,high),max(0,~low)).bit_length()+1
    check(size<=288,"integer width")
    mask = (1<<size)-1
    z = 0
    for value in reversed(values):
        z = (z<<size)|(value&mask)
    return WIDTH.pack(size)+z.to_bytes((size*len(values)+7)//8,"little")


def integers(raw,number):
    check(len(raw)>=2,"missing width")
    size, = WIDTH.unpack_from(raw)
    n = (size*number+7)//8
    check(size<=288 and len(raw)>=n+2,"field bytes")
    code = int.from_bytes(raw[2:n+2],"little")
    mask,sign = (1<<size)-1,(1<<size)>>1
    values = []
    for _ in range(number):
        d = code&mask
        values.append(d-(1<<size) if d&sign else d)
        code >>= size
    check(not code and integer_bits(values)==raw[:n+2],"noncanonical field")
    return values,raw[n+2:]


def pack_counts(z):
    n = int(z[0])
    check(1<=n<=1536 and z.shape==(170,),"group counts")
    x = z.tolist()
    code = bits = 0
    for t,(at,i,j,alias) in enumerate(RECORDS):
        a,b = x[i],x[j]
        low,high = (0,n) if t<17 else (max(0,a+b-n),min(a,b))
        check(low<=x[at]<=high and x[at]==x[alias],"counts")
        code |= (x[at]-low)<<bits
        bits += (high-low).bit_length()
    check(bits<=1547,"count capacity")
    return code.to_bytes((bits+7)//8,"little")


def unpack_counts(n,raw):
    check(1<=n<=1536 and 3<=len(raw)<=194,"count bound")
    z = [n]+[0]*169
    code = int.from_bytes(raw,"little")
    for t,(at,i,j,alias) in enumerate(RECORDS):
        low,high = ((0,n) if t<17 else (max(0,z[i]+z[j]-n),min(z[i],z[j])))
        size = (high-low).bit_length()
        z[at] = z[alias] = low+(code&((1<<size)-1))
        code >>= size
        check(z[at]<=high,"count code")
    x = np.asarray(z,"<i8")
    check(not code and pack_counts(x)==raw,"count padding or length")
    return x


def units(raw):
    # One integer represents an exact multiple of 2^-149, even for extreme exponents.
    g = restore(raw,4)
    return [int(v) for v in np.ldexp(g,149)]


def pack_signal(values):
    check(len(values)==256,"signals")
    result = []
    for j in range(0,256,32):
        v = values[j:j+32]
        shift = min([(x&-x).bit_length()-1 for x in v if x]+[276])
        result.append(SCALE.pack(shift-149)+integer_bits([x>>shift for x in v]))
    return b"".join(result)


def unpack_signal(raw):
    values = []
    for _ in range(8):
        check(len(raw)>=4,"signal")
        e, = SCALE.unpack_from(raw)
        check(-149<=e<=127,"exponent")
        v,raw = integers(raw[2:],32)
        values.extend(q<<(e+149) for q in v)
    check(not raw and max(map(abs,values))<=21<<276,"aggregate signal")
    return values


@dataclass
class Input:
    state: np.ndarray
    lexical: list
    prices: list


def owner(state,credit,signal):
    n = int(state[0])
    raw = COUNT.pack(credit)+reference(n,state=state)[1]+signal
    return n,raw


def read_owner(n,raw):
    check(3<=len(raw)-4-TAIL<=175,"owner")
    c, = COUNT.unpack_from(raw)
    check(c>=24,"credit")
    h = reference(n,raw=raw[4:-TAIL])[1]
    return Input(h,units(raw[-TAIL:]),[(c,len(raw)+HEADER.size)])


def pool(inputs):
    return Input(np.sum([v.state for v in inputs],axis=0),aggregate([v.lexical for v in inputs]),
                 [p for v in inputs for p in v.prices])


def bundle(raw_inputs):
    check(2<=len(raw_inputs)<=3,"group size")
    return b"".join(PART.pack(n,len(blob))+blob for n,blob in raw_inputs)


def combine(value):
    count = pack_counts(value.state)
    prices = b"".join(OWNER.pack(*v) for v in value.prices)
    return TOTAL.pack(int(value.state[0]),len(count))+prices+count+pack_signal(value.lexical)


def receive_group(kind,raw,k):
    check(k in (2,3) and kind in (BUNDLE,SUM),"summary format")
    if kind==BUNDLE:
        inputs = []
        for _ in range(k):
            check(len(raw)>=PART.size,"part")
            n,size = PART.unpack_from(raw)
            check(len(raw)>=size+PART.size,"incomplete part")
            inputs.append(read_owner(n,raw[PART.size:PART.size+size]))
            raw = raw[PART.size+size:]
        check(not raw,"trailing bundle")
        return pool(inputs)
    start = TOTAL.size+k*OWNER.size
    check(len(raw)>=start,"missing prices")
    n,size = TOTAL.unpack_from(raw)
    prices = [OWNER.unpack_from(raw,TOTAL.size+i*OWNER.size) for i in range(k)]
    check(all(171<=u<=343 and c>=24 for c,u in prices),"group prices")
    state = unpack_counts(n,raw[start:start+size])
    lexical = unpack_signal(raw[start+size:])
    return Input(state,lexical,prices)


def reply(values):
    parsed = [REPLY.unpack(item) for item in values]
    low = min(row[0] for row in parsed)
    codes = [sum(row[j]<<(row[0]-low) for row in parsed) for j in range(1,P+1)]
    return (b"".join(SCALE.pack(row[0]) for row in parsed)+integer_bits(codes)
            +b"".join(item[-BOTH.size:] for item in values))


def receive_reply(kind,raw,k):
    check(k in (2,3) and kind in (TERMS,MERGED),"reply format")
    if kind==TERMS:
        check(len(raw)==k*REPLY.size,"bundle length")
        values = [decode(raw[i*REPLY.size:(i+1)*REPLY.size]) for i in range(k)]
        return tuple(aggregate(list(group)) for group in zip(*values,strict=True))
    check(len(raw)>=2*k+2+BOTH.size*k,"merged length")
    scales = [SCALE.unpack_from(raw,2*i)[0] for i in range(k)]
    check(all(-149<=s<=127 for s in scales),"reply exponents")
    codes,tail = integers(raw[2*k:],P)
    check(len(tail)==BOTH.size*k,"scalar length")
    low = min(scales)
    check(max(map(abs,codes))<=sum(127<<(s-low) for s in scales),"cross terms")
    q = [v*power(low) for v in codes]
    r = [sum(power(e)/2 for e in scales)]*P
    values = [(F(0),F(0)) for _ in range(2)]
    for i,s in enumerate(scales):
        d,e = BOTH.unpack_from(tail,BOTH.size*i)
        center,radius = decode(REPLY.pack(s,*([0]*P),d,e))
        values = [(a+x,b+y) for (a,b),x,y in zip(values,center[-2:],radius[-2:],strict=True)]
    return q+[v[0] for v in values],r+[v[1] for v in values]
