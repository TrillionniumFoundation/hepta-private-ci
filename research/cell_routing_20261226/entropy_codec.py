"""One lossless packet at a time. This module also runs in the local peer relays."""
from array import array
from struct import Struct
import sys
import zlib

PLAIN = Struct("<IIII")
WIRE = Struct("<IIIIB")
MAGIC = 0x31564348
P = 2081
LIMIT = 8*P


def valid(ok):
    if not ok:
        raise ValueError("invalid coded vector")


def form(magic,n):
    offset = magic-MAGIC
    valid(sys.byteorder=="little" and offset in (0,16,272,64))
    if offset==0:
        valid(n==4*P)
        return 0,2
    if offset==64:
        valid(8<=n<=LIMIT and n%8==0)
        return 0,8
    valid(10<=n<=2*P+8 and n%2==0)
    return 8,2


def planes(b,k):
    return b"".join(b[j::k] for j in range(k))


def restore(b,k):
    valid(len(b)%k==0)
    n = len(b)//k
    out = bytearray(len(b))
    for j in range(k):
        out[j::k] = b[n*j:n*(j+1)]
    return bytes(out)


def zigzag(b):
    return array("H",((x<<1)^(x>>15) for x in memoryview(b).cast("h")))


def rice(values):
    # Fixed-width low bits followed by unary quotients. One k for this packet.
    n = len(values)
    mid = max(0,(sum(values)//n).bit_length()-1)
    size,k = min(((j+1)*n+sum(x>>j for x in values),j)
                 for j in range(max(0,mid-1),min(16,mid+2)))
    if size>=16*n:
        return None
    out = bytearray()
    x = count = 0
    mask = (1<<k)-1
    for code in values:
        advance = k+(code>>k)
        x |= ((code&mask)|(1<<advance))<<count
        count += advance+1
        while count>=8:
            out.append(x&255)
            x >>= 8
            count -= 8
    if count:
        out.append(x)
    valid(len(out)==(size+7)//8)
    return 16+k,bytes(out)


def unrice(buf,n,k):
    valid(0<=k<16)
    mask = (1<<k)-1
    word = available = at = 0
    out = array("h")
    for _ in range(n):
        while available<k:
            valid(at<len(buf))
            word |= buf[at]<<available
            at += 1
            available += 8
        low = word&mask
        word >>= k
        available -= k
        high = 0
        while not word:
            high += available
            valid(at<len(buf) and high<=65535>>k)
            word = buf[at]
            at += 1
            available = 8
        zeros = (word&-word).bit_length()-1
        high += zeros
        valid(high<=65535>>k)
        word >>= zeros+1
        available -= zeros+1
        v = (high<<k)+low
        out.append((v>>1)^-(v&1))
    valid(at==len(buf) and available<8 and word==0)
    return out.tobytes()


def encode(packet):
    magic,i,j,n = PLAIN.unpack_from(packet)
    valid(n==len(packet)-PLAIN.size and i<26)
    lead,width = form(magic,n)
    prefix = packet[PLAIN.size:PLAIN.size+lead]
    b = packet[PLAIN.size+lead:]
    options = [(0,b),(1,zlib.compress(b,3)),(2,zlib.compress(planes(b,width),3))]
    if lead:
        folded = zigzag(b)
        options.append((3,zlib.compress(planes(folded.tobytes(),2),3)))
        extra = rice(folded)
        if extra:
            options.append(extra)
    kind,body = min(options,key=lambda v:len(v[1]))
    return WIRE.pack(magic,i,j,lead+len(body),kind)+prefix+body


def decode(packet,n):
    magic,i,j,length,kind = WIRE.unpack_from(packet)
    valid(i<26 and length==len(packet)-WIRE.size and 0<length<=n<=LIMIT)
    lead,width = form(magic,n)
    prefix = packet[WIRE.size:WIRE.size+lead]
    b = packet[WIRE.size+lead:]
    if kind in (1,2,3):
        d = zlib.decompressobj()
        b = d.decompress(b,n-lead+1)
        valid(d.eof and not d.unused_data and not d.unconsumed_tail and len(b)==n-lead)
        if kind!=1:
            b = restore(b,width)
        if kind==3:
            valid(lead==8)
            b = array("h",((x>>1)^-(x&1) for x in memoryview(b).cast("H"))).tobytes()
    elif kind>=16:
        valid(lead==8)
        b = unrice(b,(n-lead)//2,kind-16)
    else:
        valid(kind==0)
    valid(len(prefix)+len(b)==n)
    return PLAIN.pack(magic,i,j,n)+prefix+b


def take(stream,head):
    h = stream.read(head.size)
    if not h:
        return b""
    valid(len(h)==head.size)
    n = head.unpack(h)[3]
    valid(0<n<=LIMIT)
    data = stream.read(n)
    valid(len(data)==n)
    return h+data


def relay(args,source,sink):
    import subprocess
    child = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        out = sink
        initial = take(child.stdout,PLAIN)
        k = sum(bool(x) for x in memoryview(initial)[PLAIN.size:PLAIN.size+2*P].cast("H"))
        valid(0<k<=P)
        packet = encode(initial)
        valid(decode(packet,4*P)==initial)
        out.write(packet)
        out.flush()
        while True:
            packet = take(source,WIRE)
            if not packet:
                break
            n = 8*k if WIRE.unpack_from(packet)[0]==MAGIC+64 else 8+2*k
            restored = decode(packet,n)
            child.stdin.write(restored)
            child.stdin.flush()
            reply = take(child.stdout,PLAIN)
            encoded = encode(reply)
            valid(decode(encoded,n)==reply)
            out.write(encoded)
            out.flush()
        child.stdin.close()
        valid(child.wait(timeout=5)==0)
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()
        child.stdin.close()
        child.stdout.close()



def pool(root,ids):
    from concurrent.futures import ThreadPoolExecutor
    import socket
    def single(i,fd):
        with socket.socket(fileno=int(fd)) as link:
            with link.makefile("rb") as r,link.makefile("wb") as w:
                relay([root+"/peer",str(i),root+"/"+str(i)],r,w)
    with ThreadPoolExecutor(max_workers=len(ids)) as threads:
        list(threads.map(single,range(len(ids)),ids))


if __name__=="__main__":
    pool(sys.argv[1],sys.argv[2:])
