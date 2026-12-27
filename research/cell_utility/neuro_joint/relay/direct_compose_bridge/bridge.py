"""Only deterministic synthetic bytes. This file also runs on standard input."""
from base64 import b64decode,b64encode
from hashlib import sha256
from struct import pack,unpack
from time import perf_counter_ns,process_time_ns
import json,sys,zlib

SIZES = (256,1024,4096)


def check(ok):
    if not ok:
        raise ValueError("synthetic fixture mismatch")


def sample(slot,n):
    check(slot in (0,1) and n in SIZES)
    item = bytes((i*i+7*i+3+29*slot+n//32)%251 for i in range(113))
    return (item*((n+112)//113))[:n]


def emit(slot):
    data = []
    for n in SIZES:
        value = sample(slot,n)
        for kind,body in enumerate((value,zlib.compress(value,6))):
            data.extend((pack(">BBHH",slot,kind,n,len(body)),body))
    return b"".join(data)


def receive(slot,packet):
    pos = 0
    replies = []
    for n in SIZES:
        for kind in (0,1):
            source,codec,size,length = unpack(">BBHH",packet[pos:pos+6])
            check((slot,kind,n)==(source,codec,size))
            pos += 6
            body = packet[pos:pos+length]
            check(len(body)==length)
            pos += length
            value = zlib.decompress(body) if kind else body
            check(value==sample(slot,n))
            replies.append(pack(">BBH",slot,kind,n)+sha256(value).digest())
    check(pos==len(packet))
    return b"".join(replies)


def verify(slot,receipt):
    wanted = b"".join(pack(">BBH",slot,k,n)+sha256(sample(slot,n)).digest()
                      for n in SIZES for k in (0,1))
    check(receipt==wanted)
    return len(SIZES)*2


def process(job):
    action = job["action"]
    begin,started = perf_counter_ns(),process_time_ns()
    if action=="send":
        payload = emit(job["slot"])
        result = dict(data=b64encode(payload).decode(),binary=len(payload),frames=6)
    elif action=="receive":
        check(len(job["packets"])==2)
        payloads = [b64decode(p,validate=True) for p in job["packets"]]
        receipts = [receive(i,p) for i,p in enumerate(payloads)]
        result = dict(acks=[b64encode(p).decode() for p in receipts],frames=12,
                      binary_in=sum(map(len,payloads)),binary_out=sum(map(len,receipts)))
    else:
        check(action=="verify")
        receipt = b64decode(job["receipt"],validate=True)
        result = dict(confirmed=verify(job["slot"],receipt),binary=len(receipt))
    result.update(cpu_ns=process_time_ns()-started,wall_ns=perf_counter_ns()-begin)
    return result


if __name__=="__main__":
    print(json.dumps(process(json.loads(sys.argv[1])),separators=(",",":"),sort_keys=True))
