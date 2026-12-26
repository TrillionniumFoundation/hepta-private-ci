from io import BytesIO
from struct import Struct
from ..direct_flight.simulator import check
from ..direct_flight_meter.codec import SLOTS,BASE,SUPPORT,narrow,read16,exact
from ..direct_flight_half.codec import MARKER,pack,unpack

HEADER = Struct("!BH")
PRICE = Struct("!HH")


def encode(t,upload,reply,ordinary,mask):
    check(t%12 and len(upload)<=1 and len(reply)<=SLOTS and not reply.keys() & ordinary.keys(),"bounds")
    prefix = b""
    if upload or reply:
        prefix = HEADER.pack(MARKER,32768+512*len(upload)+len(reply))
        prefix += b"".join(map(pack,upload))
        prefix += b"".join(PRICE.pack(k,v) for k,v in sorted(reply.items()))
    return prefix+narrow(ordinary)+SUPPORT.encode(t,mask),len(prefix)


def decode(t,raw):
    check(t%12 and raw,"date")
    b = BytesIO(raw)
    items,answer = (),{}
    if raw[0]==MARKER and len(raw)>1 and raw[1]&128:
        _,word = HEADER.unpack(exact(b.read,3))
        check(32768<word<33792 and (word&511)<=SLOTS,"count")
        if word&512:
            items = (unpack(exact(b.read,8)),)
        last = -1
        for _ in range(word&511):
            k,v = PRICE.unpack(exact(b.read,4))
            check(last<k<SLOTS,"answer slot")
            answer[k] = v
            last = k
    stop = b.tell()
    first = exact(b.read,1)[0]
    if first < BASE:
        b.seek(stop)
        full = {}
    else:
        full = read16(first,b.read)
    mask,_ = SUPPORT.receive(t,b.read)
    check(not b.read() and not answer.keys() & full.keys(),"complete")
    return items,answer,full,mask


def send(t,upload,answers,full):
    mask = 1<<(t%384)
    raw,used = encode(t,upload,answers,full,mask)
    parts,aid,ordinary,received = decode(t,raw)
    check((tuple(upload),answers,full,mask)==(parts,aid,ordinary,received),"transmission")
    return parts,aid,ordinary,used,len(raw)-used-len(SUPPORT.encode(t,mask))
