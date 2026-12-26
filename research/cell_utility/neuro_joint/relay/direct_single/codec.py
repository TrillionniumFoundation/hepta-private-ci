"""Two symbols per encoder lookup, one decoder pass with canonical mode checking."""
from ..direct_absolute.codec import BITS,CODES,SCRATCH,SIZE,EXP,Native as Prior,prefix,scale_bytes,tables
from ..direct_bitpack.codec import WORD,invoke
from ..direct_moments.replay import delta,tick
from ..model import check


EXPORTS = (("pack_lex",16384),("unpack_lex",16384))


def table():
    single = tables()
    lengths,options = [],[[] for _ in range(4)]
    for byte in range(256):
        a,b = byte&15,byte>>4
        legal = a!=8 and b!=8
        x,y = (WORD.unpack_from(single,v*8)[0] for v in (a,b))
        lengths.append(x+y if legal else 0)
        for k in range(4):
            x,y = (WORD.unpack_from(single,128*(k+1)+8*v)[0] for v in (a,b))
            width = (x&255)+(y&255)
            bits = (x>>8)|((y>>8)<<(x&255))
            options[k].append(width+(bits<<8) if legal else 0)
    return single+b"\0"+b"".join(WORD.pack(j) for row in [lengths,*options] for j in row)


start = tick()
TABLE = table()
BUILD = delta(start,tick())
check(len(TABLE)==11152,"table size")


def arguments(write,data):
    check(len(data)==CODES if write else 34<=len(data)<=130,"coefficient size")
    return TABLE,bytes(8),data if write else data.ljust(SCRATCH,b"\0"),bytes(SCRATCH if write else CODES)


class Native(Prior):
    def encode(self,raw):
        check(len(raw)==SIZE,"raw length")
        scales = scale_bytes(EXP.unpack_from(raw))
        bits,wire = invoke(self.write,arguments(True,raw[16:]))
        check(272<=bits<=BITS,"pack")
        return scales[:3]+wire[:2]+scales[3:]+wire[2:(bits+7)//8]

    def decode(self,data):
        scales,wire = prefix(data)
        bits,raw = invoke(self.read,arguments(False,wire))
        check(272<=bits<=BITS and (bits+7)//8==len(wire),"unpack")
        check(not bits%8 or wire[-1]>>(bits%8)==0,"terminal bits")
        return scales+raw
