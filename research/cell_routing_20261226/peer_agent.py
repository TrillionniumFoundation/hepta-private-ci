"""Local state and wire codec for a closed, two-preference experiment. No external I/O."""
from hashlib import sha256
import json
import struct

HEADER = struct.Struct("<4sIIIII")
PREF = struct.Struct("<QQ")
ACK = struct.Struct("<IHH")
VERSION = 1


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def basis_for(basis,model):
    return [[a,b,sa[model],sb[model]] for a,b,sa,sb in basis]


class Codec:
    """Agreement on schema and acceptance of each preference is an external precondition."""
    def __init__(self,basis):
        require(len(basis)==2 and len({(a,b) for a,b,_,_ in basis})==2,"preference count")
        self.rows = {}
        self.bounds = {}
        for i,(a,b,sa,sb) in enumerate(basis):
            require(all(type(v) is int for v in (a,b,sa,sb)) and a!=b,"preference")
            require(0<=a<2**64 and 0<=b<2**64 and -(2**46)<=sa<=sb<2**46,"range")
            self.rows[1<<i] = PREF.pack(a,b)
            self.bounds[1<<i] = sb-sa+1
        self.payloads = {m:b"".join(r for bit,r in self.rows.items() if bit&m) for m in (1,2,3)}
        self.lookup = {v:k for k,v in self.payloads.items()}

    def encode(self,sender,receiver,turn,bits):
        require(bits in self.payloads and sender!=receiver,"sender")
        data = self.payloads[bits]
        return HEADER.pack(b"HTP1",VERSION,sender,receiver,turn,len(data)//PREF.size)+data

    def decode(self,sender,receiver,turn,raw):
        require(type(raw) is bytes and len(raw) in (40,56) and sender!=receiver,"packet size")
        expected = b"HTP1",VERSION,sender,receiver,turn,(len(raw)-HEADER.size)//PREF.size
        require(HEADER.unpack_from(raw)==expected,"header")
        bits = self.lookup.get(raw[HEADER.size:])
        require(bits is not None,"unknown or noncanonical preference")
        return bits

    def update(self,weights,bits):
        require(bits in (0,1,2,3),"unmapped")
        return tuple(max(weights[k-1],self.bounds[k] if k&bits else 0) for k in (1,2))

    def inspect(self,weights):
        require(len(weights)==2 and all(type(weights[k-1]) is int and
                weights[k-1] in (0,self.bounds[k]) for k in (1,2)),"local correction")
        return sum(k for k in (1,2) if weights[k-1])


def acknowledge(sender,receiver,turn):
    return ACK.pack(turn,sender,receiver)


def task(codec,weights,raw):
    require(type(raw) is bytes and len(raw)==12,"task frame")
    slot = codec.inspect(weights)
    i = 3*slot
    tag,calls,writes = raw[i:i+3]
    passed,asked = tag&1,tag>>1
    require(asked in (0,1,2) and not slot&asked and writes<=calls,"feedback")
    return codec.update(weights,asked),[slot,passed,asked,calls,writes]


def accept(codec,weights,sender,receiver,turn,packet):
    bits = codec.decode(sender,receiver,turn,packet)
    return codec.update(weights,bits),bits,acknowledge(sender,receiver,turn)


def response(codec,weights,sender,receiver,turn,confirmed):
    mask = codec.inspect(weights)
    require(confirmed in (0,1,2,3),"cache")
    send = mask & ~confirmed
    return codec.encode(sender,receiver,turn,send) if send else b""
