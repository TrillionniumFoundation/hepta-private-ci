"""A fixed table per process. No dictionary is trained on the public traces."""
import ctypes
from struct import Struct
import sys

from ..direct_bitpack.codec import WORD,invoke
from ..direct_cache.codec import SIZE
from ..direct_lexical.wire import EXP
from ..model import check


SCALES = Struct("<hB")
SCRATCH = 138
CODES = 128
BITS = 1040
EXPORTS = (("pack_lex",8192),("unpack_lex",8192))


def tables():
    lengths = []
    options = [[0]*16 for _ in range(4)]
    inv = [0]*15
    for digit in range(16):
        if digit==8:                  # reserved signed value
            lengths.append(0)
            continue
        q = digit if digit<8 else digit-16
        z = q*2 if q>=0 else -q*2-1
        inv[z] = digit
        lanes = 0
        for k in range(4):
            if k==3:
                width,v = 4,z
            else:
                run = z>>k
                width = run+1+k
                v = (1+2*(z&((1<<k)-1)))<<run
            lanes += width<<(16*k)
            options[k][digit] = width+(v<<8)
        lengths.append(lanes)
    zeros = bytes(8 if v==0 else (v&-v).bit_length()-1 for v in range(256))
    return b"".join(WORD.pack(j) for row in [lengths,*options] for j in row)+zeros+bytes(inv)


TABLE = tables()
check(sys.byteorder=="little" and len(TABLE)==911,"lookup layout")


def arguments(write,data):
    check(len(data)==128 if write else 34<=len(data)<=130,"coefficient frame")
    return TABLE,bytes(8),data if write else data.ljust(SCRATCH,b"\0"),bytes(SCRATCH if write else CODES)


def scale_bytes(e):
    low = min(e)
    check(low>=-149 and max(e)<=127,"exponents")
    w = (max(e)-low).bit_length()
    diffs = sum((v-low)<<(i*w) for i,v in enumerate(e))
    return SCALES.pack(low,w)+diffs.to_bytes(w,"little")


def prefix(data):
    check(37<=len(data)<=142,"payload length")
    low,w = SCALES.unpack_from(data)
    check(w<=9 and len(data)>=37+w,"scale header")
    spans = int.from_bytes(data[5:5+w],"little")
    e = [low+((spans>>(i*w))&((1<<w)-1)) for i in range(8)]
    check(scale_bytes(e)==data[:3]+data[5:5+w],"scale canonical")
    return EXP.pack(*e),data[3:5]+data[5+w:]


class Native:
    def __init__(self,path):
        self.lib = ctypes.CDLL(str(path))
        self.write,self.read = self.lib.pack_lex,self.lib.unpack_lex
        for call in (self.write,self.read):
            call.argtypes = (ctypes.c_void_p,ctypes.c_uint64)*4
            call.restype = ctypes.c_uint64

    def encode(self,raw):
        check(len(raw)==SIZE,"input")
        e = scale_bytes(EXP.unpack_from(raw))
        bits,buf = invoke(self.write,arguments(True,raw[16:]))
        check(272<=bits<=BITS,"packed length")
        return e[:3]+buf[:2]+e[3:]+buf[2:(bits+7)//8]

    def decode(self,data):
        scales,wire = prefix(data)
        bits,buf = invoke(self.read,arguments(False,wire))
        check(272<=bits<=BITS and (bits+7)//8==len(wire),"unpacked length")
        # Reject padding and non-minimal mode choices by an independent invocation.
        width,again = invoke(self.write,arguments(True,buf))
        check(bits==width and wire==again[:len(wire)],"canonical coefficients")
        return scales+buf
