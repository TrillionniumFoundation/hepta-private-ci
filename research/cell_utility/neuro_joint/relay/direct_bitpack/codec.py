"""One-pass bit widths, original integer layout. Kernel buffers are private to each call."""
import ctypes
from itertools import combinations
from struct import Struct
import sys

import numpy as np

from ..direct_bids.bids import BASE
from ..direct_lexical.wire import restore
from ..direct_moments.codec import POSITIONS,TAIL,receive as prior_receive,send as prior_send
from ..direct_shards.wire import COUNT,body,frame
from ..model import check
from ..transport.frames import HEADER


TYPE = 107
MAX_BITS = 17*10+136*9
CAP = (MAX_BITS+7)//8
SCRATCH = CAP+8      # includes a whole aligned or unaligned load at the final offset
SIZE = 170*8
WORD = Struct("<Q")
VARS = tuple(range(1,18))
METHODS = ("legacy","pair","python","hia","c")
NATIVE = METHODS[-2:]


def records():
    for j in VARS:
        at = POSITIONS.index((0,j))
        diag = POSITIONS.index((j,j)) if j!=17 else at
        yield (at,0,0,diag)
    for i,j in combinations(VARS,2):
        at = POSITIONS.index((i,j))
        yield (at,POSITIONS.index((0,i)),POSITIONS.index((0,j)),at)


# These constant kernel tables are never copied from a wire packet.
RECORDS = tuple(records())
TABLE = b"".join(WORD.pack(8*v) for row in RECORDS for v in row)+bytes(i.bit_length() for i in range(513))
check(len(TABLE)==5409 and sys.byteorder=="little","layout")


def valid(raw,bits):
    check(17<=bits<=MAX_BITS and len(raw)==(bits+7)//8,"packet length")
    if bits%8:
        check(raw[-1]>>(bits%8)==0,"padding")


def reference(n,*,state=None,raw=None):
    check(1<=n<=512 and (state is None)!=(raw is None),"format")
    writing = state is not None
    if writing:
        z = state.tolist()
        check(len(z)==170 and z[0]==n,"state")
        code = 0
    else:
        z = [n]+[0]*169
        check(0<len(raw)<=CAP,"length")
        code = int.from_bytes(raw,"little")
    bits = 0
    for index,(at,i,j,alias) in enumerate(RECORDS):
        low,high = (0,n) if index<17 else (max(0,z[i]+z[j]-n),min(z[i],z[j]))
        size = (high-low).bit_length()
        if writing:
            check(low<=z[at]<=high and z[alias]==z[at],"integer bounds")
            code |= (z[at]-low)<<bits
        else:
            value = (code>>bits)&((1<<size)-1)
            check(value<=high-low,"unused combination")
            z[at] = z[alias] = low+value
        bits += size
    if writing:
        raw = code.to_bytes((bits+7)//8,"little")
    valid(raw,bits)
    return bits,raw if writing else np.asarray(z,dtype="<i8")


def arguments(n,writing,source):
    check(1<=n<=512,"rows")
    if writing:
        check(len(source)==SIZE and WORD.unpack_from(source)==(n,),"history count")
        return TABLE,WORD.pack(n),source,bytes(SCRATCH)
    check(0<len(source)<=CAP,"packed count")
    return TABLE,WORD.pack(n),source.ljust(SCRATCH,b"\0"),bytes(SIZE)


def invoke(call,args):
    table,meta,data,initial = args
    dst = ctypes.create_string_buffer(initial,len(initial))
    bits = call(table,len(table),meta,len(meta),data,len(data),dst,len(dst))
    return bits,dst.raw


class Native:
    def __init__(self,path):
        self.lib = ctypes.CDLL(str(path))
        self.write,self.read = self.lib.pack_counts,self.lib.unpack_counts
        for call in (self.write,self.read):
            call.argtypes = (ctypes.c_void_p,ctypes.c_uint64)*4
            call.restype = ctypes.c_uint64

    def __call__(self,n,*,state=None,raw=None):
        check((state is None)!=(raw is None),"direction")
        if state is not None:
            bits,output = invoke(self.write,arguments(n,True,state.tobytes()))
            result = output[:(bits+7)//8]
            valid(result,bits)
        else:
            bits,output = invoke(self.read,arguments(n,False,raw))
            valid(raw,bits)
            result = np.frombuffer(output,"<i8").copy()
            check(result[0]==n,"restored count")
        return bits,result


def send(method,node,seq,state,credit,signal,kernels):
    if method in ("legacy","pair"):
        return prior_send(method,node,seq,state,credit,signal)
    check(state.shape==(170,) and state.dtype==np.dtype("<i8") and 1<=node<=7 and
          BASE<=credit<1<<32 and len(signal)==TAIL,"transmit")
    n = int(state[0])
    _,raw = kernels[method](n,state=state)
    return frame(TYPE,node,n,COUNT.pack(credit)+raw+signal,bits=4,seq=seq)


def receive(method,blob,node,seq,kernels):
    if method in ("legacy","pair"):
        return prior_receive(blob,node,seq)
    check(BASE+TAIL<len(blob)<=BASE+TAIL+CAP and 1<=node<=7,"receive")
    n = HEADER.unpack_from(blob)[5]
    data = body(blob,TYPE,node,n,bits=4,seq=seq)
    c, = COUNT.unpack_from(data)
    check(BASE<=c,"credit")
    _,state = kernels[method](n,raw=data[COUNT.size:-TAIL])
    return c,state,restore(data[-TAIL:],4)
