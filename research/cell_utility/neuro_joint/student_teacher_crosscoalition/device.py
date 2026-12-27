"""A logical owner of eight historical labels for the local three-pipe experiment."""
from struct import Struct
import sys

HEADER = Struct(">IBH")
LOAD,JOIN,DROP,CLEAR,QUIT,READY = range(1,7)


def require(value):
    if not value:
        raise ValueError("invalid state, sequence or frame")


def exact(stream,size):
    data = stream.read(size)
    if len(data)!=size:
        raise EOFError("short frame")
    return data


def send(stream,serial,tag,payload=b""):
    stream.write(HEADER.pack(serial,tag,len(payload))+payload)
    stream.flush()
    return HEADER.size+len(payload)


def receive(stream):
    serial,tag,n = HEADER.unpack(exact(stream,HEADER.size))
    return serial,tag,exact(stream,n)


def context(prefix):
    idx = 0
    posterior = []
    seen = False
    while idx<len(prefix):
        first = prefix[idx]
        idx += 1
        if first<2:
            seen |= first==0
            continue
        require(first<=6 and idx<len(prefix))
        count = prefix[idx]
        idx += 1
        require(1<=count<=224 and idx+count<=len(prefix))
        require(sorted(prefix[idx:idx+count])==list(range(32,32+count)))
        idx += count
        role = first-2
        if idx==len(prefix):
            broad = 6*role+3*(count>1)+min(2,len(posterior))
            return (48*broad+8*(posterior[-1] if posterior else 5)+4*seen
                    +2*(2 in posterior)+(4 in posterior))
        posterior.append(role)
        seen = False
    raise ValueError("missing completed batch")


def unpack_size(packet,k):
    require(k<len(packet))
    n = packet[k]
    if n:
        return n,k+1
    require(k+3<=len(packet))
    n = int.from_bytes(packet[k+1:k+3],"big")
    require(n>255)
    return n,k+3


def slim(packet):
    """Remove H after exact recomputation. Retain a single target bit per example."""
    output = bytearray([0])
    idx = 0
    for j in range(8):
        require(idx+4<=len(packet))
        h = int.from_bytes(packet[idx:idx+2],"big")
        n,y = packet[idx+2:idx+4]
        require(y<=2)
        if y==2:
            output[0] |= 1<<j
        output.append(n)
        idx += 4
        if n==0:
            require(idx+2<=len(packet))
            output.extend(packet[idx:idx+2])
            n = int.from_bytes(packet[idx:idx+2],"big")
            require(n>255)
            idx += 2
        require(idx+n<=len(packet) and h==context(packet[idx:idx+n]))
        output.extend(packet[idx:idx+n])
        idx += n
    require(idx==len(packet) and len(output)==len(packet)-23)
    return bytes(output)


class Device:
    def __init__(self):
        self.serial = 0
        self.pending = None
        self.joined = False
        self.finished = False

    def apply(self,serial,tag,packet=b""):
        require(not self.finished and serial==self.serial+1)
        require((tag==LOAD)==bool(packet))
        reply = b""
        if tag==LOAD:
            require(self.pending is None)
            self.pending = slim(packet)
        elif tag==JOIN:
            require(not self.joined and self.pending is not None)
            self.joined = True
            reply = self.pending
        elif tag==DROP:
            require(self.joined)
            self.joined = False
        elif tag==CLEAR:
            require(self.pending is not None and not self.joined)
            self.pending = None
        else:
            require(tag==QUIT and self.pending is None)
            self.finished = True
        self.serial = serial
        return reply


if __name__=="__main__":
    owner = Device()
    send(sys.stdout.buffer,0,READY)
    while not owner.finished:
        seq,verb,body = receive(sys.stdin.buffer)
        try:
            answer = owner.apply(seq,verb,body)
        except ValueError:
            send(sys.stdout.buffer,seq,0)
        else:
            send(sys.stdout.buffer,seq,verb,answer)
        del body
