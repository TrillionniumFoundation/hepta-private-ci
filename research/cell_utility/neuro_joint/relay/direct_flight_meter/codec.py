"""Optional price prefix and unchanged support field for either agreed width."""
from io import BytesIO
from ..direct_flight.simulator import check
from ..direct_flight_bucket.bucket import exact
from ..direct_flight_carry.codec import BASE,SUPPORT,prefix,entries
from ..direct_flight_witness.price import SLOTS,INF

WIDTHS = (16,32)


def eligible(width,value):
    check(width in WIDTHS, "price width")
    return 0 <= value < (INF if width == 32 else 1 << 16)


def narrow(values):
    n = len(values)
    check(n <= SLOTS, "count")
    if not n:
        return b""
    word = 0
    for k,x in sorted(values.items()):
        check(0 <= k < SLOTS and eligible(16,x), "narrow price")
        word = word << 25 | k << 16 | x
    if n == 1:
        return ((BASE << 24)+word).to_bytes(4,"big")
    return (bytes([BASE+min(4,n)])+(n.to_bytes(2,"big") if n >= 4 else b"")+
            word.to_bytes((n*25+7)//8,"big"))


def read16(first,read):
    mark = first-BASE
    check(0 <= mark <= 4, "reserved")
    if mark < 2:
        n = 1
        word = (mark << 24)+int.from_bytes(exact(read,3),"big")
    else:
        n = mark
        if mark == 4:
            n = int.from_bytes(exact(read,2),"big")
            check(4 <= n <= SLOTS, "length")
        word = int.from_bytes(exact(read,(n*25+7)//8),"big")
    prev,out = SLOTS,{}
    for _ in range(n):
        k,x = word >> 16 & 511,word & 65535
        check(k < prev, "slot")
        out[k] = x
        prev = k
        word >>= 25
    check(word == 0, "padding")
    return out


def transmit(width,t,values):
    # The support mask is incidental to the incremental lengths. Retain a
    # deterministic nonempty value as a cross-field parsing check.
    check(width in WIDTHS and t % 12 != 0, "active round")
    before = SUPPORT.encode(t,1 << (t % 384))
    extra = prefix(values) if width == 32 else narrow(values)
    stream = BytesIO(extra+before)
    first = stream.read(1)[0]
    if first >= BASE:
        after = entries(first,stream.read)[0] if width == 32 else read16(first,stream.read)
    else:
        stream.seek(0)
        after = {}
    mask,n = SUPPORT.receive(t,stream.read)
    check(mask == 1 << (t % 384) and n == len(before) and not stream.read(), "support")
    check(values == after and len(extra) <= (2+width//8)*len(values), "lossless")
    return after,len(extra)
