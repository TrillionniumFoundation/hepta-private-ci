"""A slot-specific partial quote precedes optional complete prices and support."""
from io import BytesIO
from ..direct_flight.simulator import check
from ..direct_flight_carry.codec import BASE,SUPPORT
from ..direct_flight_meter.codec import narrow,read16,exact,SLOTS

MARKER = BASE+4
LAST = 86398
LAG = 2700


def valid(t):
    slot,side,u,time,amount,high = t
    return (0 <= slot < SLOTS and side in (0,1) and 0 <= u < 20 and
            1+side*LAG <= time <= LAST-(1-side)*LAG and 0 <= amount < high < 65536)


def pack(t):
    check(valid(t),"fields")
    slot,side,u,time,p,d = t
    return (slot<<55 | side<<54 | u<<49 | time<<32 | p<<16 | d).to_bytes(8,"big")


def unpack(raw):
    check(len(raw)==8,"width")
    w = int.from_bytes(raw,"big")
    row = w>>55, w>>54 & 1, w>>49 & 31, w>>32 & 131071, w>>16 & 65535, w & 65535
    check(valid(row),"payload")
    return row


def prefix(halves):
    if not halves:
        return b""
    check(0 < len(halves) < 32768 and len(set(halves))==len(halves),"count")
    return (bytes([MARKER])+(32768+len(halves)).to_bytes(2,"big")+
            b"".join(map(pack,sorted(halves))))


def decode(seq,raw):
    check(seq in range(1,145) and raw,"range")
    stream = BytesIO(raw)
    halves = ()
    if raw[0]==MARKER and len(raw)>1 and raw[1] & 128:
        check(seq%12,"expired")
        n = int.from_bytes(exact(stream.read,3)[1:],"big") & 32767
        check(n,"empty extra")
        halves = tuple(unpack(exact(stream.read,8)) for _ in range(n))
        check(halves==tuple(sorted(set(halves))),"ordered")
    at = stream.tell()
    first = exact(stream.read,1)[0]
    if first < BASE:
        stream.seek(at)
        prices = {}
    else:
        check(seq%12,"expired")
        prices = read16(first,stream.read)
    support,_ = SUPPORT.receive(seq,stream.read)
    check(not stream.read(),"trailing")
    return halves,prices,support


def transfer(seq,halves,prices):
    # Serialization trial on a nonempty support suffix. Count incremental prefixes only.
    mask = 1 << (seq % 384)
    half,whole = prefix(halves),narrow(prices)
    raw = half+whole+SUPPORT.encode(seq,mask)
    h,w,s = decode(seq,raw)
    check(tuple(sorted(halves))==h and prices==w and mask==s,"recovered")
    return h,w,len(half),len(whole)
